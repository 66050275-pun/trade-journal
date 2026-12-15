from pathlib import Path

from streamlit.testing.v1 import AppTest

from journal import ui_strategy

APP = str(Path(__file__).resolve().parents[1] / "streamlit_app.py")


def test_simulator_file_has_all_strategies():
    html = ui_strategy.SIM_HTML.read_text(encoding="utf-8")
    assert html.lstrip().startswith("<!DOCTYPE html>")
    for name in ui_strategy.STRATEGIES:
        assert f"name:'{name}'" in html


def _strategy_page():
    from journal import ui_strategy

    ui_strategy.page()


def test_strategy_page_renders():
    at = AppTest.from_function(_strategy_page, default_timeout=20).run()
    assert not at.exception, at.exception
    assert any(t.value == "Trade Strategy" for t in at.title)


def test_strategy_page_in_navigation(monkeypatch):
    monkeypatch.setenv("JOURNAL_DEMO", "1")
    at = AppTest.from_file(APP).run()
    assert not at.exception
    from journal import nav

    page = nav.PAGES["strategy"]
    assert page.title == "Trade Strategy" and page.url_path == "strategy"
