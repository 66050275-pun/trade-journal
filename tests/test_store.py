from datetime import datetime

import pytest
import requests
import gspread

from journal.models import TRADE_COLUMNS, Trade
from journal.store import ConflictError, MemoryStore, NotFoundError, SheetStore, StoreError
from tests.fakes import FakeSpreadsheet


class Clock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


def sample(**kw) -> Trade:
    base = dict(trade_time=datetime(2026, 12, 12, 14, 30), direction="Buy", entry=2350.0,
                sl=2345.0, tp=2365.0, status="Closed", exit_price=2360.0, rule_set="v1",
                poi=["Order Block (OB)"], takeaway="ok")
    base.update(kw)
    return Trade(**base)


def make_store(ss=None, clock=None):
    ss = ss or FakeSpreadsheet()
    counter = iter(range(10_000))
    now = lambda: f"2026-12-12T10:00:{next(counter):02d}"  # noqa: E731
    return SheetStore(ss, clock=clock or Clock(), now=now), ss


def test_memory_store_crud_and_conflict():
    s = MemoryStore()
    t = s.add(sample())
    assert t.id and t.created_at and t.r_multiple == 2.0
    assert [x.id for x in s.list_trades()] == [t.id]
    t2 = s.update(sample(id=t.id, exit_price=2345.0), expected_updated_at=t.updated_at)
    assert t2.r_multiple == -1.0 and t2.created_at == t.created_at
    with pytest.raises(ConflictError):
        s.update(sample(id=t.id), expected_updated_at="stale")
    s.set_weekly_note("2026-W50", "x")
    assert s.weekly_notes() == {"2026-W50": "x"}
    s.delete(t.id)
    assert s.list_trades() == []
    with pytest.raises(NotFoundError):
        s.delete(t.id)


def test_sheet_creates_worksheets_and_header():
    s, ss = make_store()
    assert s.list_trades() == []
    assert ss.sheets["trades"].rows[0] == list(TRADE_COLUMNS)
    assert ss.sheets["weekly_notes"].rows[0] == ["iso_week", "improvement", "updated_at"]


def test_sheet_add_then_list_roundtrip():
    s, ss = make_store()
    added = s.add(sample())
    ws = ss.sheets["trades"]
    rec = dict(zip(ws.rows[0], ws.rows[1]))
    rec["exit_price"] = "2345"  # hand edit in Sheets: stale r_multiple must be recomputed
    ws.rows[1] = [rec[h] for h in ws.rows[0]]
    s._invalidate()
    [t] = s.list_trades()
    assert t.id == added.id and t.r_multiple == -1.0 and t.result == "Loss"
    assert t.poi == ["Order Block (OB)"]


def test_sheet_reordered_and_missing_columns():
    ss = FakeSpreadsheet()
    ws = ss.add_worksheet("trades", 100, len(TRADE_COLUMNS))
    header = [c for c in reversed(TRADE_COLUMNS) if c != "takeaway"]
    rec = dict(zip(TRADE_COLUMNS, sample(id="x1", updated_at="u1").to_row()))
    ws.rows = [header, [rec[h] for h in header]]
    s, _ = make_store(ss)
    [t] = s.list_trades()
    assert t.id == "x1" and t.entry == 2350.0 and t.takeaway == ""
    assert ws.rows[0][-1] == "takeaway"
    s.update(sample(id="x1", takeaway="new", entry=2351.0), expected_updated_at="u1")
    row = dict(zip(ws.rows[0], ws.rows[1]))
    assert row["takeaway"] == "new" and row["entry"] == "2351" and row["id"] == "x1"


def test_sheet_preserves_unknown_columns_on_update():
    s, ss = make_store()
    t = s.add(sample())
    ws = ss.sheets["trades"]
    ws.rows[0].append("my_note")
    ws.rows[1].append("keep me")
    s._invalidate()
    s.update(sample(id=t.id), expected_updated_at=t.updated_at)
    assert dict(zip(ws.rows[0], ws.rows[1]))["my_note"] == "keep me"


def test_sheet_hand_typed_row_gets_id():
    s, ss = make_store()
    s.list_trades()
    ws = ss.sheets["trades"]
    rec = dict(zip(TRADE_COLUMNS, sample().to_row()))
    ws.rows.append([rec[h] for h in ws.rows[0]])
    ws.rows.append([""] * len(TRADE_COLUMNS))  # blank row is skipped
    s._invalidate()
    [t] = s.list_trades()
    assert t.id
    stored = dict(zip(ws.rows[0], ws.rows[1]))
    assert stored["id"] == t.id and stored["updated_at"]


def test_sheet_bad_cell_warns_not_crash():
    s, ss = make_store()
    s.add(sample())
    ws = ss.sheets["trades"]
    ws.rows[1][TRADE_COLUMNS.index("entry")] = "abc"
    s._invalidate()
    [t] = s.list_trades()
    assert t.entry is None
    assert len(s.warnings) == 1 and "entry" in s.warnings[0]


def test_sheet_cache_30s():
    clock = Clock()
    s, ss = make_store(clock=clock)
    s.list_trades()
    ws = ss.sheets["trades"]
    n0 = ws.get_calls
    clock.t = 29
    s.list_trades()
    assert ws.get_calls == n0
    clock.t = 31
    s.list_trades()
    assert ws.get_calls == n0 + 1
    s.add(sample())
    n1 = ws.get_calls
    s.list_trades()
    assert ws.get_calls == n1 + 1


def test_sheet_update_conflict():
    s, _ = make_store()
    t = s.add(sample())
    s.update(sample(id=t.id, takeaway="device A"), expected_updated_at=t.updated_at)
    with pytest.raises(ConflictError):
        s.update(sample(id=t.id, takeaway="device B"), expected_updated_at=t.updated_at)


def test_sheet_delete_not_found():
    s, ss = make_store()
    t = s.add(sample())
    s.delete(t.id)
    assert len(ss.sheets["trades"].rows) == 1
    with pytest.raises(NotFoundError):
        s.delete(t.id)


def test_sheet_api_error_wrapped():
    s, ss = make_store()
    s.list_trades()
    ss.sheets["trades"].fail_on.add("append")
    with pytest.raises(StoreError) as exc:
        s.add(sample())
    assert "บันทึกไม่สำเร็จ" in str(exc.value)

    resp = requests.Response()
    resp.status_code = 500
    resp._content = b'{"error": {"code": 500, "message": "boom", "status": "INTERNAL"}}'
    ss.sheets["trades"].fail_on.clear()

    def boom(*a, **k):
        raise gspread.exceptions.APIError(resp)
    ss.sheets["trades"].append_row = boom
    with pytest.raises(StoreError):
        s.add(sample())


def test_weekly_notes_upsert():
    s, ss = make_store()
    s.set_weekly_note("2026-W50", "a")
    s.set_weekly_note("2026-W51", "b")
    s.set_weekly_note("2026-W50", "c")
    assert s.weekly_notes() == {"2026-W50": "c", "2026-W51": "b"}
    assert len(ss.sheets["weekly_notes"].rows) == 3
