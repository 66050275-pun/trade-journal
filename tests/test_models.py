from datetime import datetime

from journal.models import TRADE_COLUMNS, Trade, parse_float


def full_trade() -> Trade:
    return Trade(
        id="abc", created_at="2026-12-12T10:00:00", updated_at="2026-12-12T10:00:00",
        trade_time=datetime(2026, 12, 12, 14, 30), symbol="XAUUSD", session="London Open",
        news="CPI 20:30", direction="Buy", rule_set="v1", htf_bias="Bullish",
        poi=["BOS / CHoCH", "Liquidity Sweep"], zone=["ซื้อในโซน Discount"],
        vwap=["เหนือ VWAP (มอง Buy)"], volume=["Breakout Volume"], risk_pct=1.0,
        entry=2350.5, sl=2345.0, sl_reason="ใต้ OB", tp=2365.0, tp_reason="Liquidity Pool",
        planned_rr=2.64, status="Closed", exit_price=2360.0, r_manual=None, r_multiple=1.73,
        result="Win", result_override="", link_before="https://tradingview.com/x/a",
        link_after="https://tradingview.com/x/b", followed_plan="ครบ 100%", missed_rules=[],
        missed_note="", emotions=["นิ่ง/มั่นใจ"], emotion_note="", takeaway="รอ Volume",
    )


def test_roundtrip():
    t = full_trade()
    row = t.to_row()
    rec = dict(zip(TRADE_COLUMNS, row))
    assert rec["poi"] == "BOS / CHoCH;Liquidity Sweep"
    assert rec["entry"] == "2350.5"
    back, warnings = Trade.from_record(rec)
    assert warnings == []
    assert back == t


def test_parse_float_variants():
    assert parse_float("2,350.5") == 2350.5
    assert parse_float(" 1.5 ") == 1.5
    assert parse_float("") is None
    assert parse_float("abc") is None


def test_from_record_bad_cells():
    rec = dict(zip(TRADE_COLUMNS, full_trade().to_row()))
    rec["entry"] = "abc"
    rec["trade_time"] = "??"
    del rec["takeaway"]
    t, warnings = Trade.from_record(rec)
    assert t.entry is None and t.trade_time is None
    assert t.takeaway == ""
    assert len(warnings) == 2
    assert any("entry" in w for w in warnings) and any("trade_time" in w for w in warnings)


def test_columns_unique_and_contain_result_override():
    assert len(set(TRADE_COLUMNS)) == len(TRADE_COLUMNS)
    assert TRADE_COLUMNS.index("result_override") == TRADE_COLUMNS.index("result") + 1
