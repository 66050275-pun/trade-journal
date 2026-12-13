from datetime import datetime

from journal.calc import net_open_risk, position_r, pyramid_ok, recompute, validate
from journal.models import MISSED_RULES, TRADE_COLUMNS, Leg, Trade


def buy(**kw) -> Trade:
    base = dict(trade_time=datetime(2026, 12, 12, 14, 0), direction="Buy", entry=2350.0,
                sl=2345.0, tp=2380.0, status="Closed", exit_price=2370.0, rule_set="v1", lot=0.10,
                legs=[Leg(0.05, 2355.0, 2350.0, None), Leg(0.03, 2360.0, 2355.0, None)])
    base.update(kw)
    return Trade(**base)


def test_roundtrip_with_legs_and_be():
    t = buy(sl_now=2350.0, be_moved=True, be_pts=1200.0, scale_review="เติมตามแผน",
            legs=[Leg(0.05, 2355.0, 2350.0, 2368.0), Leg(0.03, 2360.0, None, None)])
    rec = dict(zip(TRADE_COLUMNS, t.to_row()))
    assert rec["leg2_lot"] == "0.05" and rec["leg3_sl"] == "" and rec["leg4_lot"] == ""
    assert rec["be_moved"] == "ใช่"
    back, warnings = Trade.from_record(rec)
    assert warnings == []
    assert back == t


def test_old_record_without_new_columns_loads_as_no_scale_in():
    old_cols = TRADE_COLUMNS[:TRADE_COLUMNS.index("takeaway") + 1]
    rec = dict(zip(TRADE_COLUMNS, Trade(trade_time=datetime(2026, 12, 1), direction="Buy",
                                        entry=2350.0, sl=2345.0, tp=2360.0).to_row()))
    rec = {k: v for k, v in rec.items() if k in old_cols}
    t, warnings = Trade.from_record(rec)
    assert warnings == [] and t.legs == [] and t.lot is None and t.be_moved is False


def test_be_moved_truthy_values():
    for v in ("ใช่", "yes", "TRUE", "1", "y"):
        assert Trade.from_record({"be_moved": v})[0].be_moved is True
    assert Trade.from_record({"be_moved": ""})[0].be_moved is False


def test_position_r_buy_all_legs_same_exit():
    assert position_r(buy()) == 6.1


def test_position_r_mixed_exits():
    t = buy(legs=[Leg(0.05, 2355.0, 2350.0, None), Leg(0.03, 2360.0, 2355.0, 2358.0)])
    assert position_r(t) == 5.38


def test_position_r_sell():
    t = buy(direction="Sell", entry=2350.0, sl=2355.0, tp=2330.0, exit_price=2340.0,
            legs=[Leg(0.05, 2345.0, 2350.0, None)])
    assert position_r(t) == 2.5


def test_position_r_no_legs_matches_single_formula():
    assert position_r(buy(legs=[], lot=None)) == 4.0


def test_position_r_legs_without_base_lot_is_none():
    assert position_r(buy(lot=None)) is None


def test_recompute_uses_position_r_and_manual_wins():
    assert recompute(buy()).r_multiple == 6.1
    assert recompute(buy(r_manual=3.0)).r_multiple == 3.0
    assert recompute(buy(sl_now=2350.0)).net_risk_r == 0.8


def test_net_open_risk():
    assert net_open_risk(buy(sl_now=2350.0)) == 0.8
    locked = buy(sl_now=2355.0, legs=[Leg(0.05, 2355.0, 2355.0, None), Leg(0.03, 2360.0, 2360.0, None)])
    assert net_open_risk(locked) == -1.0
    assert net_open_risk(buy(legs=[Leg(0.05, 2355.0, None, None)])) is None
    assert net_open_risk(buy(legs=[], lot=None)) is None
    assert net_open_risk(buy(legs=[], lot=None, sl_now=2350.0)) == 0.0
    sell = buy(direction="Sell", entry=2350.0, sl=2355.0, tp=2330.0, sl_now=2350.0,
               legs=[Leg(0.05, 2345.0, 2350.0, None)])
    assert net_open_risk(sell) == 0.5


def test_pyramid_ok():
    assert pyramid_ok(buy()) is True
    assert pyramid_ok(buy(legs=[Leg(0.10, 2355.0, None, None)])) is False
    assert pyramid_ok(buy(legs=[Leg(0.05, 2355.0, None, None), Leg(0.06, 2360.0, None, None)])) is False
    assert pyramid_ok(buy(legs=[])) is None


def test_validate_leg_errors():
    errors, _ = validate(buy(legs=[Leg(0.05, None, None, None)]))
    assert any("ไม้ที่ 2" in e for e in errors)
    errors, _ = validate(buy(lot=None))
    assert any("Lot" in e for e in errors)
    assert validate(buy())[0] == []


def test_validate_pyramid_and_be_warnings():
    _, w = validate(buy(legs=[Leg(0.2, 2355.0, None, None)]))
    assert any("Lot" in x for x in w)
    _, w = validate(buy(be_moved=True, be_pts=600.0))
    assert any("BE" in x for x in w)
    _, w = validate(buy(be_moved=True, be_pts=600.0), be_trigger=500)
    assert not any("BE" in x for x in w)
    assert validate(buy(be_moved=True, be_pts=1000.0))[1] == []


def test_missed_rules_include_new_options():
    assert "Lot ลดหลั่น" in MISSED_RULES and "ขยับ BE ตามกฎ" in MISSED_RULES


def test_edge_breakdown_scale_in_and_be_groups():
    from journal import stats

    trades = [recompute(buy()), recompute(buy(legs=[], lot=None, be_moved=True, be_pts=1200.0))]
    df = stats.edge_breakdown(trades)
    assert ((df["กลุ่ม"] == "เติมไม้") & (df["ค่า"] == "เติม")).any()
    assert ((df["กลุ่ม"] == "เติมไม้") & (df["ค่า"] == "ไม่เติม")).any()
    assert ((df["กลุ่ม"] == "ขยับ BE") & (df["ค่า"] == "ขยับ")).any()
    assert ((df["กลุ่ม"] == "ขยับ BE") & (df["ค่า"] == "ไม่ขยับ")).any()


def _scaled_form(at):
    at.radio(key="f_direction").set_value("Buy")
    at.radio(key="f_session").set_value("London Open")
    at.number_input(key="f_entry").set_value(2350.0)
    at.number_input(key="f_sl").set_value(2345.0)
    at.number_input(key="f_tp").set_value(2380.0)
    at.number_input(key="f_lot").set_value(0.10).run()
    at.toggle(key="f_scale_in").set_value(True).run()
    at.number_input(key="f_leg2_lot").set_value(0.05)
    at.number_input(key="f_leg2_entry").set_value(2355.0)
    at.number_input(key="f_leg2_sl").set_value(2350.0).run()
    at.number_input(key="f_leg3_lot").set_value(0.03)
    at.number_input(key="f_leg3_entry").set_value(2360.0)
    at.number_input(key="f_leg3_sl").set_value(2355.0)
    at.number_input(key="f_sl_now").set_value(2350.0)
    at.checkbox(key="f_be_moved").check().run()
    at.number_input(key="f_be_pts").set_value(1200.0).run()
    return at


def test_form_saves_scaled_trade():
    from streamlit.testing.v1 import AppTest

    from journal.store import MemoryStore
    from tests.fakes import STORES, run_page

    store = MemoryStore()
    STORES["scaled"] = store
    at = AppTest.from_function(run_page, args=("journal.ui_form", "scaled"), default_timeout=20).run()
    _scaled_form(at)
    at.radio(key="f_status").set_value("Closed").run()
    at.number_input(key="f_exit").set_value(2370.0).run()
    at.button(key="f_save").click().run()
    assert not at.exception
    [t] = store.list_trades()
    assert t.lot == 0.10 and len(t.legs) == 2 and t.legs[1].entry == 2360.0
    assert t.r_multiple == 6.1 and t.net_risk_r == 0.8
    assert t.be_moved and t.be_pts == 1200.0


def test_form_keeps_leg_values_across_page_switch():
    from streamlit.testing.v1 import AppTest

    from journal.store import MemoryStore
    from tests.fakes import STORES, run_switch

    STORES["scaled_switch"] = MemoryStore()
    at = AppTest.from_function(run_switch, args=("scaled_switch",), default_timeout=20).run()
    _scaled_form(at)
    at.session_state["which"] = "list"
    at.run()
    at.session_state["which"] = "form"
    at.run()
    assert at.number_input(key="f_leg3_entry").value == 2360.0
    assert at.toggle(key="f_scale_in").value is True
    assert at.checkbox(key="f_be_moved").value is True


def test_leg_values_survive_toggle_and_clearing_previous_lot():
    from streamlit.testing.v1 import AppTest

    from journal.store import MemoryStore
    from tests.fakes import STORES, run_page

    STORES["legs_keep"] = MemoryStore()
    at = AppTest.from_function(run_page, args=("journal.ui_form", "legs_keep"), default_timeout=20).run()
    _scaled_form(at)
    at.number_input(key="f_leg2_lot").set_value(None).run()
    assert at.number_input(key="f_leg3_entry").value == 2360.0
    at.number_input(key="f_leg2_lot").set_value(0.05).run()
    at.toggle(key="f_scale_in").set_value(False).run()
    at.toggle(key="f_scale_in").set_value(True).run()
    assert at.number_input(key="f_leg3_entry").value == 2360.0
    assert at.number_input(key="f_leg2_lot").value == 0.05


def test_scale_in_off_saves_no_legs_and_gap_keeps_position():
    from journal.ui_form import trade_from_state

    s = {"f_scale_in": False, "f_leg2_lot": 0.05, "f_leg2_entry": 2355.0}
    assert trade_from_state(s).legs == []
    s = {"f_scale_in": True, "f_leg3_lot": 0.03, "f_leg3_entry": 2360.0}
    legs = trade_from_state(s).legs
    assert len(legs) == 2 and legs[0] == Leg() and legs[1].entry == 2360.0


def test_gap_in_sheet_keeps_leg_positions():
    rec = {"leg3_lot": "0.03", "leg3_entry": "2360"}
    t, _ = Trade.from_record(rec)
    assert len(t.legs) == 2 and t.legs[0] == Leg()
    row = dict(zip(TRADE_COLUMNS, t.to_row()))
    assert row["leg2_lot"] == "" and row["leg3_lot"] == "0.03"
    assert any("ไม้ที่ 2" in e for e in validate(buy(legs=t.legs))[0])


def test_zero_lot_leg_is_an_error():
    errors, _ = validate(buy(legs=[Leg(0.0, 2355.0, None, None)]))
    assert any("ไม้ที่ 2" in e for e in errors)


def test_be_moved_without_points_warns():
    _, w = validate(buy(be_moved=True, be_pts=None))
    assert any("ระยะ" in x for x in w)


def test_closed_leg_carries_no_open_risk():
    t = buy(sl_now=2350.0, legs=[Leg(0.05, 2355.0, None, 2365.0), Leg(0.03, 2360.0, 2355.0, None)])
    assert net_open_risk(t) == 0.3  # leg 2 closed (no SL needed); leg 3: 0.03*5/0.5
