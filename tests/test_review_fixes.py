"""Regression tests for the final review findings."""

from dataclasses import replace
from datetime import datetime

import google.auth.exceptions
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from journal.demo import sample_trades
from journal.models import TRADE_COLUMNS, Trade, parse_time
from journal.store import MemoryStore, SheetStore, StoreError
from tests.fakes import STORES, FakeSpreadsheet, run_page, run_switch


# 1 — form survives a page switch
def test_form_draft_survives_page_switch():
    STORES["switch"] = MemoryStore()
    at = AppTest.from_function(run_switch, args=("switch",), default_timeout=20).run()
    at.number_input(key="f_entry").set_value(2350.0).run()
    at.radio(key="f_direction").set_value("Sell").run()
    rule_set, d = at.text_input(key="f_rule_set").value, at.date_input(key="f_date").value
    at.session_state["which"] = "list"
    at.run()
    at.session_state["which"] = "form"
    at.run()
    assert not at.exception
    assert at.number_input(key="f_entry").value == 2350.0
    assert at.radio(key="f_direction").value == "Sell"
    assert at.text_input(key="f_rule_set").value == rule_set == "v1"
    assert at.date_input(key="f_date").value == d


def test_edit_mode_survives_page_switch():
    store = MemoryStore([Trade(trade_time=datetime(2026, 12, 10, 14, 0), direction="Buy",
                               entry=2350.0, sl=2345.0, tp=2365.0, rule_set="v1",
                               takeaway="keep me")])
    STORES["switch_edit"] = store
    [t] = store.list_trades()
    at = AppTest.from_function(run_switch, args=("switch_edit",), default_timeout=20)
    at.session_state["edit_id"] = t.id
    at.run()
    at.session_state["which"] = "list"
    at.run()
    at.session_state["which"] = "form"
    at.run()
    assert any("แก้ไขไม้" in x.value for x in at.title)
    assert at.text_area(key="f_takeaway").value == "keep me"
    assert at.number_input(key="f_entry").value == 2350.0


def test_blank_rule_set_warns():
    from journal.calc import validate

    t = Trade(trade_time=datetime(2026, 12, 1), direction="Buy", entry=2350.0, sl=2345.0,
              tp=2365.0, rule_set="")
    assert any("ชุดกฎ" in w for w in validate(t)[1])


# 2 — stale table selection
def test_table_key_changes_with_rows_and_guard():
    from journal.ui_list import selected_id, table_key

    a, b = pd.Index(["x", "y", "z"]), pd.Index(["x", "z"])
    assert table_key("l", a) != table_key("l", b)
    assert table_key("l", a) == table_key("l", pd.Index(["x", "y", "z"]))
    assert selected_id(b, [5]) is None
    assert selected_id(b, [1]) == "z"
    assert selected_id(b, []) is None


# 3 — weekly note editor identity
def test_weekly_editor_key_tracks_weeks_and_notes():
    from journal.ui_summary import weekly_editor_key

    col = "แนวทางปรับปรุงสัปดาห์หน้า"
    df1 = pd.DataFrame({"สัปดาห์": ["2026-W48", "2026-W47"], col: ["", ""]})
    df2 = pd.DataFrame({"สัปดาห์": ["2026-W46", "2026-W45"], col: ["", ""]})
    df3 = pd.DataFrame({"สัปดาห์": ["2026-W48", "2026-W47"], col: ["ลด lot", ""]})
    assert len({weekly_editor_key(df1), weekly_editor_key(df2), weekly_editor_key(df3)}) == 3


# 4 — read failure during an edit keeps the edit
class FlakyStore(MemoryStore):
    broken = False

    def get(self, trade_id):
        if self.broken:
            raise StoreError("โหลดข้อมูลไม่สำเร็จ")
        return super().get(trade_id)

    def list_trades(self):
        if self.broken:
            raise StoreError("โหลดข้อมูลไม่สำเร็จ")
        return super().list_trades()

    def update(self, t, expected_updated_at):
        if self.broken:
            raise StoreError("บันทึกไม่สำเร็จ: เชื่อมต่อ Google Sheet ไม่ได้ ลองใหม่อีกครั้ง")
        return super().update(t, expected_updated_at)


def test_edit_save_with_read_failure_keeps_edit():
    store = FlakyStore([Trade(trade_time=datetime(2026, 12, 10, 14, 0), direction="Buy",
                              entry=2350.0, sl=2345.0, tp=2365.0, rule_set="v1")])
    STORES["flaky"] = store
    [t] = store.list_trades()
    at = AppTest.from_function(run_page, args=("journal.ui_form", "flaky"), default_timeout=20)
    at.session_state["edit_id"] = t.id
    at.run()
    at.text_area(key="f_takeaway").set_value("บทเรียนใหม่").run()
    store.broken = True
    at.button(key="f_save").click().run()
    assert not at.exception
    assert any("แก้ไขไม้" in x.value for x in at.title)
    assert at.text_area(key="f_takeaway").value == "บทเรียนใหม่"
    assert at.session_state["edit_id"] == t.id
    assert at.error


# 5 — assigning an id must not erase unparsed cells
def test_id_assignment_keeps_unparsed_cells():
    ss = FakeSpreadsheet()
    s = SheetStore(ss, clock=lambda: 0.0, now=lambda: "2026-12-12T10:00:00")
    s.list_trades()
    ws = ss.sheets["trades"]
    rec = {h: "" for h in ws.rows[0]}
    rec.update(trade_time="13/12/2026 23:30", exit_price="2360x", entry="2350",
               direction="Buy", status="Closed")
    ws.rows.append([rec[h] for h in ws.rows[0]])
    s._invalidate()
    [t] = s.list_trades()
    stored = dict(zip(ws.rows[0], ws.rows[1]))
    assert stored["id"] == t.id
    assert stored["exit_price"] == "2360x"
    assert stored["trade_time"] == "13/12/2026 23:30"
    assert t.trade_time == datetime(2026, 12, 13, 23, 30)


def test_parse_time_day_first():
    assert parse_time("13/12/2026 23:30") == datetime(2026, 12, 13, 23, 30)
    assert parse_time("13/12/2026") == datetime(2026, 12, 13)
    assert parse_time("1/2/2026 9:05:00") == datetime(2026, 2, 1, 9, 5)


# 6 — google-auth errors are wrapped
def test_google_auth_error_wrapped():
    ss = FakeSpreadsheet()
    s = SheetStore(ss, clock=lambda: 0.0)
    s.list_trades()

    def boom(*a, **k):
        raise google.auth.exceptions.TransportError("refresh failed")
    ss.sheets["trades"].append_row = boom
    with pytest.raises(StoreError):
        s.add(Trade(trade_time=datetime(2026, 12, 1), direction="Buy", entry=1.0, sl=0.5, tp=2.0))


# 7 — latest rule set is the newest trade's
def test_summary_defaults_to_newest_trades_rule_set():
    trades = [replace(t, rule_set="v9") for t in sample_trades()]
    trades.append(replace(trades[0], id="new", rule_set="v10", trade_time=datetime(2030, 1, 1)))
    STORES["rs"] = MemoryStore(trades)
    at = AppTest.from_function(run_page, args=("journal.ui_summary", "rs"), default_timeout=20).run()
    assert at.selectbox(key="s_rule_set").value == "v10"


# 8 — case-insensitive / Thai status, direction, result override
def test_hand_typed_enums_normalised():
    rec = {"status": "closed", "direction": "buy", "result_override": "win", "trade_time": ""}
    t, warnings = Trade.from_record(rec)
    assert (t.status, t.direction, t.result_override) == ("Closed", "Buy", "Win")
    assert warnings == []
    t, _ = Trade.from_record({"status": "ปิด", "direction": "SELL"})
    assert (t.status, t.direction) == ("Closed", "Sell")
    t, warnings = Trade.from_record({"status": "maybe", "direction": "long?"})
    assert t.status == "Open" and t.direction == ""
    assert len(warnings) == 2
