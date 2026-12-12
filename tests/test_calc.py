from datetime import datetime

from journal.calc import auto_result, label, planned_rr, r_multiple, recompute, validate
from journal.models import Trade


def buy(**kw) -> Trade:
    base = dict(trade_time=datetime(2026, 12, 12, 14, 0), direction="Buy", entry=2350.0,
                sl=2345.0, tp=2365.0, status="Open", rule_set="v1")
    base.update(kw)
    return Trade(**base)


def test_planned_rr_buy_sell():
    assert planned_rr("Buy", 2350, 2345, 2365) == 3.0
    assert planned_rr("Sell", 2350, 2355, 2340) == 2.0


def test_r_multiple():
    assert r_multiple("Buy", 2350, 2345, 2360) == 2.0
    assert r_multiple("Buy", 2350, 2345, 2345) == -1.0
    assert r_multiple("Sell", 2350, 2355, 2340) == 2.0


def test_zero_risk_and_missing_give_none():
    assert planned_rr("Buy", 2350, 2350, 2360) is None
    assert r_multiple("Buy", 2350, 2350, 2360) is None
    assert planned_rr("Buy", None, 2345, 2360) is None
    assert r_multiple("Sell", 2350, 2355, None) is None


def test_auto_result_threshold():
    assert auto_result(0.1) == "BE"
    assert auto_result(-0.1) == "BE"
    assert auto_result(0.11) == "Win"
    assert auto_result(-0.5) == "Loss"
    assert auto_result(None) == ""


def test_recompute_manual_r_and_override_win():
    t = recompute(buy(status="Closed", exit_price=2360.0, r_manual=1.5))
    assert t.r_multiple == 1.5 and t.result == "Win" and t.planned_rr == 3.0
    t2 = recompute(buy(status="Closed", exit_price=2360.0, result_override="Loss"))
    assert t2.r_multiple == 2.0 and t2.result == "Loss"


def test_recompute_open_blanks_outcome():
    t = recompute(buy(status="Open", exit_price=2360.0, r_multiple=9.0, result="Win"))
    assert t.r_multiple is None and t.result == "" and t.planned_rr == 3.0


def test_labels():
    def closed(result_r, plan):
        return recompute(buy(status="Closed", r_manual=result_r, followed_plan=plan))
    assert label(closed(-1.0, "ครบ 100%")) == "Good Loss"
    assert label(closed(2.0, "ข้ามขั้นตอน")) == "Bad Win"
    assert label(closed(2.0, "ครบ 100%")) == ""
    assert label(closed(-1.0, "ข้ามขั้นตอน")) == ""
    assert label(recompute(buy(status="Open", followed_plan="ข้ามขั้นตอน"))) == ""


def test_validate_wrong_side_buy_sell():
    errors, _ = validate(buy(sl=2355.0))
    assert errors
    errors, _ = validate(Trade(trade_time=datetime(2026, 12, 12), direction="Sell",
                               entry=2350.0, sl=2345.0, tp=2340.0))
    assert errors
    errors, _ = validate(Trade(trade_time=datetime(2026, 12, 12), direction="Sell",
                               entry=2350.0, sl=2355.0, tp=2340.0))
    assert errors == []
    errors, _ = validate(buy(entry=None))
    assert errors
    errors, _ = validate(buy(sl=2350.0))
    assert errors
    errors, _ = validate(buy(trade_time=None))
    assert errors


def test_validate_closed_needs_exit():
    errors, _ = validate(buy(status="Closed"))
    assert errors
    assert validate(buy(status="Closed", r_manual=1.0))[0] == []
    assert validate(buy(status="Closed", exit_price=2360.0))[0] == []


def test_validate_warnings_rr_and_zone():
    _, warnings = validate(buy(tp=2352.0))
    assert any("R:R" in w for w in warnings)
    _, warnings = validate(buy(zone=["ขายในโซน Premium"]))
    assert any("Premium" in w for w in warnings)
    _, warnings = validate(buy(followed_plan="ข้ามขั้นตอน"))
    assert warnings
    assert validate(buy(zone=["ซื้อในโซน Discount"]))[1] == []
