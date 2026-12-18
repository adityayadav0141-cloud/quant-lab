import pytest

from backtester.data import synthetic


@pytest.fixture
def bars():
    return synthetic("2024-01-01", "2024-06-01")


@pytest.fixture
def path(bars):
    def make(*prices):
        frame = bars.iloc[:len(prices)].copy()
        for field in frame:
            frame[field] = list(prices)
        return frame
    return make
