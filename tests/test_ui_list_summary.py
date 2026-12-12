from datetime import date, datetime

import pandas as pd
from streamlit.testing.v1 import AppTest

from journal.calc import recompute
from journal.demo import sample_trades
from journal.models import Trade
from journal.store import MemoryStore
from journal.ui_list import filter_trades, trade_table
from journal.ui_summary import save_note_changes
from tests.fakes import STORES, run_page


def mk(day: int, r, status="Closed", **kw):
    base = dict(trade_time=datetime(2026, 12, day, 10, 0), direction="Buy", entry=2350.0,
                sl=2345.0, tp=2365.0, status=status, r_manual=r, rule_set="v1",
                session="Asia", followed_plan="ครบ 100%")
    base.update(kw)
    return recompute(Trade(**base))


def test_trade_table_columns_and_labels():
    trades = [mk(1, -1.0, id="a"), mk(2, 2.0, id="b", followed_plan="ข้ามขั้นตอน"),
              mk(3, None, status="Open", id="c")]
    df = trade_table(trades)
    assert list(df.columns) == ["วันที่", "Session", "ทิศทาง", "R:R แผน", "R", "ผล", "ป้าย", "ตามแผน"]
    assert list(df.index) == ["c", "b", "a"]  # newest first
    assert df.loc["a", "ป้าย"] == "Good Loss" and df.loc["b", "ป้าย"] == "Bad Win"
    assert df.loc["c", "ผล"] == "Open"
    assert trade_table([]).empty


def test_filter_trades():
    trades = [mk(1, -1.0), mk(2, 2.0, followed_plan="ข้ามขั้นตอน", rule_set="v2"),
              mk(3, None, status="Open", session="NY Open")]
    assert len(filter_trades(trades, only_loss=True)) == 1
    assert len(filter_trades(trades, only_open=True)) == 1
    assert len(filter_trades(trades, only_off_plan=True)) == 1
    assert len(filter_trades(trades, rule_set="v2")) == 1
    assert len(filter_trades(trades, session="NY Open")) == 1
    assert len(filter_trades(trades, result="Win")) == 1
    assert len(filter_trades(trades, start=date(2026, 12, 2), end=date(2026, 12, 2))) == 1


def _app(module, key, store):
    STORES[key] = store
    return AppTest.from_function(run_page, args=(module, key), default_timeout=20)


def test_list_filters_only_losses():
    at = _app("journal.ui_list", "list", MemoryStore(sample_trades())).run()
    assert not at.exception
    at.toggle(key="l_only_loss").set_value(True).run()
    df = at.dataframe[0].value
    assert len(df) > 0 and set(df["ผล"]) == {"Loss"}


def test_summary_renders_progress_text():
    at = _app("journal.ui_summary", "summary", MemoryStore(sample_trades())).run()
    assert not at.exception
    assert any("/ 30 ไม้ที่ปิดแล้ว" in m.value for m in at.markdown)


def test_summary_empty_store_shows_empty_state():
    at = _app("journal.ui_summary", "summary_empty", MemoryStore()).run()
    assert not at.exception
    assert any("ยังไม่มีไม้ที่ปิด" in i.value for i in at.info)


def test_list_empty_store():
    at = _app("journal.ui_list", "list_empty", MemoryStore()).run()
    assert not at.exception
    assert at.info


def test_weekly_note_edit_saves():
    store = MemoryStore()
    col = "แนวทางปรับปรุงสัปดาห์หน้า"
    before = pd.DataFrame({"สัปดาห์": ["2026-W50", "2026-W49"], col: ["", "old"]})
    after = before.copy()
    after.loc[0, col] = "รอ Volume ยืนยัน"
    assert save_note_changes(store, before, after) == 1
    assert store.weekly_notes() == {"2026-W50": "รอ Volume ยืนยัน"}
    assert save_note_changes(store, after, after) == 0


def test_period_range():
    from journal.ui_list import period_range

    today = date(2026, 12, 12)  # Saturday
    assert period_range("ทั้งหมด", today) == (None, None)
    assert period_range("สัปดาห์นี้", today) == (date(2026, 12, 7), None)
    assert period_range("เดือนนี้", today) == (date(2026, 12, 1), None)
    assert period_range("30 วันล่าสุด", today) == (date(2026, 11, 13), None)
    assert period_range("90 วันล่าสุด", today) == (date(2026, 9, 14), None)


def test_summary_includes_trade_added_after_first_render():
    store = MemoryStore(sample_trades())
    at = _app("journal.ui_summary", "summary_add", store).run()
    before = [m.value for m in at.markdown if "/ 30" in m.value][0]
    store.add(mk(31, 1.0, rule_set="v1"))
    at.run()
    after = [m.value for m in at.markdown if "/ 30" in m.value][0]
    assert before != after


def test_list_custom_period_renders():
    at = _app("journal.ui_list", "list_custom", MemoryStore(sample_trades())).run()
    at.selectbox(key="l_period").set_value("กำหนดเอง").run()
    assert not at.exception
    assert len(at.date_input) == 1
