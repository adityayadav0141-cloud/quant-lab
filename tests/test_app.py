from pathlib import Path

from streamlit.testing.v1 import AppTest


def test_dashboard():
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=30).run()
    assert not app.exception and not app.error
    assert len(app.table) == 2
    assert len(app.get("plotly_chart")) == 2
    app.text_input[0].set_value("bad")
    app.button[0].click().run()
    assert app.error and not app.exception
