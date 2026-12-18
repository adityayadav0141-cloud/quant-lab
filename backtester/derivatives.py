"""Virtual derivatives ledger. All prices and balances use integer paise."""
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
import io
import json

import pandas as pd

SYMBOLS = {"NIFTY": "NIFTY 50", "BANKNIFTY": "BANK NIFTY", "SENSEX": "SENSEX"}
INITIAL = 100_000_000
FEE = 2000


def paise(value):
    try:
        amount = Decimal(str(value)) * 100
        if not amount.is_finite() or not 0 <= amount <= 10**10:
            raise ValueError
        return int(amount.to_integral_value())
    except (InvalidOperation, ValueError) as exc:
        raise ValueError("Invalid contract price.") from exc


@dataclass(frozen=True, order=True)
class Contract:
    symbol: str
    expiry: date
    kind: str
    strike: int
    lot: int

    def __post_init__(self):
        if (self.symbol not in SYMBOLS or self.kind not in ("FUT", "CE", "PE")
                or type(self.strike) is not int or self.strike < 0
                or (self.kind == "FUT") != (self.strike == 0)
                or type(self.lot) is not int or not 1 <= self.lot <= 100000):
            raise ValueError("Check the contract type, strike and lot size.")

    def __str__(self):
        strike = f" {self.strike / 100:g}" if self.strike else ""
        return f"{SYMBOLS[self.symbol]} · {self.expiry:%d %b %Y}{strike} {self.kind}"


@dataclass(frozen=True)
class Mark:
    contract: Contract
    stamp: datetime
    price: int
    prior: int | None
    source: str

    def __post_init__(self):
        if (self.stamp.tzinfo or self.stamp.date() > self.contract.expiry
                or type(self.price) is not int or self.price <= 0
                or (self.prior is not None and (type(self.prior) is not int or self.prior <= 0))
                or self.source not in ("Manual", "CSV close")):
            raise ValueError("Check price, previous close and expiry date.")


def read_report(raw):
    """Read a downloaded UDiFF equity derivatives CSV, excluding untraded rows."""
    try:
        df = pd.read_csv(io.BytesIO(raw), dtype=str, keep_default_na=False)
        df.columns = df.columns.str.strip()
        df = df[df.TckrSymb.isin(SYMBOLS) & df.FinInstrmTp.isin(["IDF", "IDO"])]
        marks = {}
        for row in df.itertuples(index=False):
            if float(row.TtlTradgVol or 0) <= 0 or not paise(row.ClsPric):
                continue
            future = row.FinInstrmTp == "IDF"
            lot = float(row.NewBrdLotQty)
            if not lot.is_integer():
                raise ValueError
            contract = Contract(row.TckrSymb, date.fromisoformat(row.XpryDt),
                                "FUT" if future else row.OptnTp.strip(),
                                0 if future else paise(row.StrkPric), int(lot))
            stamp = datetime.fromisoformat(row.TradDt).replace(hour=15, minute=30)
            marks[contract] = Mark(contract, stamp, paise(row.ClsPric),
                                   paise(row.PrvsClsgPric or 0) or None, "CSV close")
        if not marks or len({m.stamp for m in marks.values()}) != 1:
            raise ValueError
        return marks
    except (AttributeError, TypeError, ValueError, OverflowError) as exc:
        raise ValueError("Use a single-day unzipped UDiFF F&O CSV with traded index contracts and lot sizes.") from exc


@dataclass
class Book:
    marks: dict = field(default_factory=dict)
    positions: dict = field(default_factory=dict)
    orders: list = field(default_factory=list)
    events: list = field(default_factory=list)

    def update(self, mark):
        c = mark.contract
        for existing, old in self.marks.items():
            if str(existing) == str(c) and existing != c:
                raise ValueError("Lot size differs from the existing contract.")
            if existing == c and mark.stamp < old.stamp:
                raise ValueError("This quote predates the last saved price.")
        self.marks[c] = mark
        self.events.append((mark, 0))

    def pnl(self, day=None, contract=None):
        flow = 0
        opening = {c: n for c, n in self.positions.items() if contract is None or c == contract}
        for mark, delta in self.orders:
            if contract is not None and mark.contract != contract:
                continue
            if day is None or mark.stamp.date() == day:
                c = mark.contract
                opening[c] = opening.get(c, 0) - delta
                flow -= delta * c.lot * mark.price + FEE
        for c, start in opening.items():
            end = self.positions.get(c, 0)
            if not start and not end:
                continue
            m = self.marks[c]
            if day and (m.stamp.date() != day or (start and not m.prior)):
                return None
            flow += c.lot * (end * m.price - start * (m.prior or 0))
        return flow

    def reserve(self, positions=None):
        total = 0
        for c, lots in (self.positions if positions is None else positions).items():
            units = abs(lots) * c.lot
            price = self.marks[c].price
            if c.kind == "FUT":
                total += units * price // 5
            elif lots < 0:
                total += units * (max(c.strike, price) // 5 + price)
            else:
                total += units * price
        return total

    def trade(self, mark, delta):
        c = mark.contract
        if type(delta) is not int or not delta or self.marks.get(c) != mark:
            raise ValueError("Choose whole lots at the latest loaded price.")
        if self.orders and mark.stamp < self.orders[-1][0].stamp:
            raise ValueError("Use a quote at or after the last order time.")
        old = self.positions.get(c, 0)
        new = old + delta
        if old * new < 0:
            raise ValueError("Close the existing position before reversing direction.")
        after = dict(self.positions)
        after[c] = new
        if abs(new) > abs(old):
            if any(self.marks[k].stamp.date() != mark.stamp.date() for k in self.positions):
                raise ValueError("Update all open contracts to this session before increasing exposure.")
            if self.reserve(after) + FEE > INITIAL + self.pnl():
                raise ValueError("Insufficient virtual funds for this order and reserve.")
        if not new:
            del after[c]
        self.positions = after
        self.orders.append((mark, delta))
        self.events.append((mark, delta))

    def dump(self):
        def encode(m):
            c = m.contract
            return [c.symbol, c.expiry.isoformat(), c.kind, c.strike, c.lot,
                    m.stamp.isoformat(), m.price, m.prior, m.source]
        return json.dumps({"events": [[encode(m), n] for m, n in self.events]})

    @classmethod
    def load(cls, data):
        def decode(row):
            symbol, expiry, kind, strike, lot, stamp, price, prior, source = row
            return Mark(Contract(symbol, date.fromisoformat(expiry), kind, strike, lot),
                        datetime.fromisoformat(stamp), price, prior, source)
        try:
            raw = json.loads(data)
            book = cls()
            for row, n in raw["events"]:
                m = decode(row)
                if n:
                    book.trade(m, n)
                else:
                    book.update(m)
            return book
        except (TypeError, KeyError, ValueError, RecursionError, OverflowError) as exc:
            raise ValueError("Invalid F&O save file.") from exc
