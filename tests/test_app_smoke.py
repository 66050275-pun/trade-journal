from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parents[1] / "streamlit_app.py")


def _texts(at) -> str:
    parts = [m.value for m in at.markdown] + [e.value for e in at.error] + [i.value for i in at.info]
    return "\n".join(str(p) for p in parts)


def test_setup_page_without_secrets(monkeypatch):
    monkeypatch.delenv("JOURNAL_DEMO", raising=False)
    at = AppTest.from_file(APP).run()
    assert not at.exception
    assert "SETUP.md" in _texts(at)


def test_password_gate(monkeypatch):
    monkeypatch.setenv("JOURNAL_DEMO", "1")
    at = AppTest.from_file(APP)
    at.secrets["app_password"] = "x"
    at.run()
    assert not at.exception
    assert len(at.text_input) == 1
    at.text_input[0].input("wrong").run()
    assert at.error and not at.title
    at.text_input[0].input("x").run()
    assert not at.exception
    assert any("จดไม้" in t.value for t in at.title)


def test_demo_without_password_shows_first_page(monkeypatch):
    monkeypatch.setenv("JOURNAL_DEMO", "1")
    at = AppTest.from_file(APP).run()
    assert not at.exception
    assert any("โหมดตัวอย่าง" in i.value for i in at.info)
    assert any("จดไม้" in t.value for t in at.title)


def _run_page(module_name: str):
    import importlib

    from journal.demo import sample_trades
    from journal.store import MemoryStore

    importlib.import_module(module_name).page(MemoryStore(sample_trades()))


@pytest.mark.parametrize("module", ["journal.ui_form", "journal.ui_list",
                                    "journal.ui_summary", "journal.ui_calendar",
                                    "journal.ui_strategy"])
def test_demo_each_page_renders(module):
    at = AppTest.from_function(_run_page, args=(module,), default_timeout=20).run()
    assert not at.exception, at.exception


def test_sample_trades_deterministic():
    from journal.demo import sample_trades

    a, b = sample_trades(), sample_trades()
    assert [t.r_multiple for t in a] == [t.r_multiple for t in b]
    assert len(a) == 40
    assert sum(t.status == "Open" for t in a) == 2
    assert any(t.followed_plan == "ข้ามขั้นตอน" for t in a)
