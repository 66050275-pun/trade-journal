from datetime import date, datetime

from journal.calc import recompute
from journal.models import Trade
from journal import stats


def mk(time: str, r: float | None, status: str = "Closed", **kw) -> Trade:
    base = dict(trade_time=datetime.strptime(time, "%Y-%m-%d %H:%M"), direction="Buy",
                entry=2350.0, sl=2345.0, tp=2365.0, status=status, r_manual=r,
                rule_set="v1", session="NY Open", followed_plan="ครบ 100%")
    base.update(kw)
    return recompute(Trade(**base))


def test_iso_week_sunday_late_bangkok():
    assert stats.iso_week(datetime(2026, 12, 13, 23, 30)) == "2026-W50"
    assert stats.iso_week(datetime(2026, 12, 14, 0, 5)) == "2026-W51"


def test_week_range_thai():
    assert stats.week_range("2026-W50") == "7–13 ธ.ค. 2026"


def test_month_view_dec31_in_december():
    v = stats.month_view([mk("2026-12-31 10:00", 1.0)], 2026, 12)
    assert v.weeks[0][0] is None
    assert v.weeks[0][1].day == date(2026, 12, 1)
    cells = [c for w in v.weeks for c in w if c is not None]
    dec31 = [c for c in cells if c.day == date(2026, 12, 31)][0]
    assert dec31.net_r == 1.0 and dec31.n_closed == 1
    v_jan = stats.month_view([mk("2027-01-01 10:00", 2.0)], 2027, 1)
    assert v_jan.totals["n"] == 1
    assert stats.iso_week(datetime(2027, 1, 1, 10)) == "2026-W53"


def test_weekly_table_values():
    trades = [mk("2026-12-07 10:00", 2.0), mk("2026-12-08 10:00", -1.0),
              mk("2026-12-09 10:00", 0.05), mk("2026-12-10 10:00", 1.0)]
    df = stats.weekly_table(trades, {"2026-W50": "รอ Volume"})
    assert list(df.columns) == stats.WEEKLY_TABLE_COLUMNS
    row = df.iloc[0]
    assert row["สัปดาห์"] == "2026-W50"
    assert row["จำนวนไม้"] == 4
    assert row["Win Rate (%)"] == 50.0
    assert row["Avg. Win (R)"] == 1.5
    assert row["Avg. Loss (R)"] == -1.0
    assert round(row["Net R-Multiple"], 2) == 2.05
    assert row["แนวทางปรับปรุงสัปดาห์หน้า"] == "รอ Volume"
    assert row["กฎที่ทำพลาดบ่อยที่สุด"] == "–"


def test_weekly_table_newest_first():
    df = stats.weekly_table([mk("2026-12-01 10:00", 1.0), mk("2026-12-08 10:00", 1.0)], {})
    assert list(df["สัปดาห์"]) == ["2026-W50", "2026-W49"]


def test_weekly_table_most_missed_tie():
    trades = [
        mk("2026-12-07 10:00", 1.0, followed_plan="ข้ามขั้นตอน", missed_rules=["VWAP"]),
        mk("2026-12-08 10:00", 1.0, followed_plan="ข้ามขั้นตอน", missed_rules=["เลี่ยงข่าว", "VWAP"]),
        mk("2026-12-09 10:00", 1.0, followed_plan="ข้ามขั้นตอน", missed_rules=["เลี่ยงข่าว"]),
    ]
    df = stats.weekly_table(trades, {})
    assert df.iloc[0]["กฎที่ทำพลาดบ่อยที่สุด"] == "VWAP, เลี่ยงข่าว"


def test_empty_inputs():
    assert stats.weekly_table([], {}).empty
    assert list(stats.weekly_table([], {}).columns) == stats.WEEKLY_TABLE_COLUMNS
    assert stats.edge_breakdown([]).empty
    assert list(stats.edge_breakdown([]).columns) == stats.EDGE_COLUMNS
    assert stats.equity_curve([]).empty
    assert stats.overall([])["n"] == 0
    assert stats.month_view([], 2026, 12).totals["n"] == 0
    assert stats.month_view([], 2026, 12).totals["best_day"] is None


def test_open_trades_excluded_from_stats():
    trades = [mk("2026-12-07 10:00", 1.0), mk("2026-12-07 11:00", None, status="Open")]
    assert stats.overall(trades)["n"] == 1
    assert stats.weekly_table(trades, {}).iloc[0]["จำนวนไม้"] == 1


def test_overall_values():
    trades = [mk("2026-12-07 10:00", 2.0, followed_plan="ข้ามขั้นตอน"),
              mk("2026-12-08 10:00", -1.0), mk("2026-12-09 10:00", -1.0)]
    o = stats.overall(trades)
    assert o["n"] == 3 and o["win_rate"] == round(100 / 3, 1)
    assert o["net_r"] == 0.0 and o["expectancy"] == 0.0
    assert o["max_dd_r"] == 2.0
    assert o["good_loss"] == 2 and o["bad_win"] == 1
    assert o["on_plan_pct"] == round(200 / 3, 1)


def test_max_drawdown():
    assert stats.max_drawdown_r([1, -2, 1, -1, 3]) == 2.0
    assert stats.max_drawdown_r([]) == 0.0
    assert stats.max_drawdown_r([-1, -1]) == 2.0


def test_equity_curve_sorted_cumulative():
    df = stats.equity_curve([mk("2026-12-08 10:00", -1.0), mk("2026-12-07 10:00", 2.0)])
    assert list(df["cum_r"]) == [2.0, 1.0]
    assert list(df["n"]) == [1, 2]


def test_edge_breakdown_low_data_flag():
    trades = [mk(f"2026-12-0{d} 10:00", 1.0, poi=["Order Block (OB)"]) for d in range(1, 7)]
    trades.append(mk("2026-12-08 10:00", -1.0, session="Asia"))
    df = stats.edge_breakdown(trades)
    ny = df[(df["กลุ่ม"] == "Session") & (df["ค่า"] == "NY Open")].iloc[0]
    assert ny["จำนวน"] == 6 and ny["Avg R"] == 1.0 and ny["หมายเหตุ"] == ""
    asia = df[(df["กลุ่ม"] == "Session") & (df["ค่า"] == "Asia")].iloc[0]
    assert asia["หมายเหตุ"] == "ข้อมูลน้อย"
    ob = df[(df["กลุ่ม"] == "POI") & (df["ค่า"] == "Order Block (OB)")].iloc[0]
    assert ob["จำนวน"] == 6
    assert ((df["กลุ่ม"] == "ทำตามแผน") & (df["ค่า"] == "ครบ")).any()


def test_progress_by_rule_set():
    trades = [mk("2026-12-07 10:00", 1.0), mk("2026-12-08 10:00", 1.0, rule_set="v2"),
              mk("2026-12-09 10:00", None, status="Open")]
    assert stats.progress(trades, "v1") == 1
    assert stats.progress(trades, None) == 2


def test_month_view_open_marker_and_week_totals():
    trades = [mk("2026-12-08 10:00", 3.0), mk("2026-12-10 10:00", -2.0),
              mk("2026-12-10 12:00", None, status="Open"), mk("2026-12-01 10:00", 0.0)]
    v = stats.month_view(trades, 2026, 12)
    cells = {c.day: c for w in v.weeks for c in w if c is not None}
    assert cells[date(2026, 12, 10)].n_open == 1
    assert cells[date(2026, 12, 10)].net_r == -2.0
    assert cells[date(2026, 12, 11)].net_r is None and cells[date(2026, 12, 11)].n_closed == 0
    assert v.week_totals[1] == (1.0, 2)
    assert v.week_totals[0] == (0.0, 1)
    assert v.totals["best_day"] == (date(2026, 12, 8), 3.0)
    assert v.totals["worst_day"] == (date(2026, 12, 10), -2.0)
    assert v.totals["net_r"] == 1.0 and v.totals["n"] == 3
