from dataclasses import replace
from datetime import datetime

from streamlit.testing.v1 import AppTest

from journal.models import Trade
from journal.store import MemoryStore, StoreError
from journal.ui_form import defaults_from_last
from tests.fakes import STORES, run_page


def app(store, key):
    STORES[key] = store
    return AppTest.from_function(run_page, args=("journal.ui_form", key), default_timeout=20)


def fill_buy(at):
    at.radio(key="f_direction").set_value("Buy")
    at.radio(key="f_session").set_value("NY Open")
    at.number_input(key="f_entry").set_value(2350.0)
    at.number_input(key="f_sl").set_value(2345.0)
    at.number_input(key="f_tp").set_value(2365.0)
    return at


def test_new_trade_saves_and_computes():
    store = MemoryStore()
    at = app(store, "new").run()
    fill_buy(at).run()
    at.radio(key="f_status").set_value("Closed").run()
    at.number_input(key="f_exit").set_value(2360.0).run()
    at.button(key="f_save").click().run()
    assert not at.exception
    [t] = store.list_trades()
    assert t.planned_rr == 3.0 and t.r_multiple == 2.0 and t.result == "Win"
    assert t.session == "NY Open" and t.rule_set == "v1"
    assert any("บันทึกแล้ว" in s.value for s in at.success)
    assert at.number_input(key="f_entry").value is None  # form cleared


def test_invalid_sides_blocks_save():
    store = MemoryStore()
    at = app(store, "invalid").run()
    fill_buy(at)
    at.number_input(key="f_sl").set_value(2355.0).run()
    at.button(key="f_save").click().run()
    assert at.error
    assert store.list_trades() == []


class FailingStore(MemoryStore):
    def add(self, t):
        raise StoreError("บันทึกไม่สำเร็จ: เชื่อมต่อ Google Sheet ไม่ได้ ลองใหม่อีกครั้ง")


def test_store_error_keeps_values():
    at = app(FailingStore(), "fail").run()
    fill_buy(at).run()
    at.button(key="f_save").click().run()
    assert any("บันทึกไม่สำเร็จ" in e.value for e in at.error)
    assert at.number_input(key="f_entry").value == 2350.0


def test_edit_conflict_message():
    store = MemoryStore([Trade(trade_time=datetime(2026, 12, 10, 14, 0), direction="Buy",
                               entry=2350.0, sl=2345.0, tp=2365.0, updated_at="u1",
                               session="Asia", rule_set="v1")])
    [t] = store.list_trades()
    at = app(store, "conflict")
    at.session_state["edit_id"] = t.id
    at.run()
    assert at.number_input(key="f_entry").value == 2350.0
    store._trades[t.id] = replace(store._trades[t.id], updated_at="changed-elsewhere")
    at.button(key="f_save").click().run()
    assert any("เครื่องอื่น" in e.value for e in at.error)


def test_edit_saves_changes():
    store = MemoryStore([Trade(trade_time=datetime(2026, 12, 10, 14, 0), direction="Buy",
                               entry=2350.0, sl=2345.0, tp=2365.0, updated_at="u1",
                               session="Asia", rule_set="v1")])
    [t] = store.list_trades()
    at = app(store, "edit")
    at.session_state["edit_id"] = t.id
    at.run()
    at.number_input(key="f_tp").set_value(2360.0).run()
    at.button(key="f_save").click().run()
    assert not at.exception
    [t2] = store.list_trades()
    assert t2.id == t.id and t2.planned_rr == 2.0 and t2.created_at == t.created_at


def test_defaults_from_last():
    assert defaults_from_last([]) == {"rule_set": "v1", "risk_pct": 1.0}
    trades = [Trade(trade_time=datetime(2026, 12, 1), rule_set="v1", risk_pct=1.0),
              Trade(trade_time=datetime(2026, 12, 5), rule_set="v2", risk_pct=0.5),
              Trade(trade_time=None, rule_set="zz", risk_pct=9.0)]
    assert defaults_from_last(trades) == {"rule_set": "v2", "risk_pct": 0.5}
