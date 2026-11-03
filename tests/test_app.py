"""Runs the Streamlit app headlessly and clicks through it."""

from streamlit.testing.v1 import AppTest


def _app():
    at = AppTest.from_file("../app.py", default_timeout=30)
    at.run()
    assert not at.exception
    return at


def test_example_loads_and_shows_miscoordination():
    at = _app()
    metrics = {m.label: m.value for m in at.metric}
    assert metrics["Relay pairs"] == "2"
    assert metrics["Miscoordinated"] == "2"


def test_auto_grade_fixes_example():
    at = _app()
    next(b for b in at.button if b.label == "Auto-grade TMS").click().run()
    assert not at.exception
    metrics = {m.label: m.value for m in at.metric}
    assert metrics["Miscoordinated"] == "0"
    assert any("TMS 0.1 ->" in s.value for s in at.success)
