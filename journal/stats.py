"""Aggregate statistics and the calendar month model (pure functions)."""

from __future__ import annotations

import calendar
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime

import pandas as pd

from .calc import label
from .models import Trade

THAI_MONTHS = ("ม.ค.", "ก.พ.", "มี.ค.", "เม.ย.", "พ.ค.", "มิ.ย.",
               "ก.ค.", "ส.ค.", "ก.ย.", "ต.ค.", "พ.ย.", "ธ.ค.")
LOW_DATA = 5

WEEKLY_TABLE_COLUMNS = [
    "สัปดาห์", "ช่วงวันที่", "จำนวนไม้", "Win Rate (%)", "Avg. Win (R)", "Avg. Loss (R)",
    "Net R-Multiple", "กฎที่ทำพลาดบ่อยที่สุด", "แนวทางปรับปรุงสัปดาห์หน้า",
]
EDGE_COLUMNS = ["กลุ่ม", "ค่า", "จำนวน", "Avg R", "หมายเหตุ"]
EQUITY_COLUMNS = ["n", "trade_time", "r", "cum_r"]


def iso_week(dt: datetime | date) -> str:
    y, w, _ = dt.isocalendar()
    return f"{y}-W{w:02d}"


def week_range(iso: str) -> str:
    year, week = iso.split("-W")
    start = date.fromisocalendar(int(year), int(week), 1)
    end = date.fromisocalendar(int(year), int(week), 7)
    if start.month == end.month:
        return f"{start.day}–{end.day} {THAI_MONTHS[end.month - 1]} {end.year}"
    left = f"{start.day} {THAI_MONTHS[start.month - 1]}"
    if start.year != end.year:
        left += f" {start.year}"
    return f"{left} – {end.day} {THAI_MONTHS[end.month - 1]} {end.year}"


def closed(trades: list[Trade]) -> list[Trade]:
    out = [t for t in trades
           if t.status == "Closed" and t.r_multiple is not None and t.trade_time is not None]
    return sorted(out, key=lambda t: t.trade_time)


def _mean(xs: list[float]) -> float | None:
    return round(sum(xs) / len(xs), 2) if xs else None


def _win_rate(ts: list[Trade]) -> float:
    return round(100 * sum(t.result == "Win" for t in ts) / len(ts), 1) if ts else 0.0


def _most_missed(ts: list[Trade]) -> str:
    counts: Counter[str] = Counter()
    for t in ts:
        counts.update(t.missed_rules)
    if not counts:
        return "–"
    top = max(counts.values())
    return ", ".join(rule for rule, c in counts.items() if c == top)


def weekly_table(trades: list[Trade], notes: dict[str, str]) -> pd.DataFrame:
    by_week: dict[str, list[Trade]] = defaultdict(list)
    for t in closed(trades):
        by_week[iso_week(t.trade_time)].append(t)
    rows = []
    for week in sorted(by_week, reverse=True):
        ts = by_week[week]
        wins = [t.r_multiple for t in ts if t.result == "Win"]
        losses = [t.r_multiple for t in ts if t.result == "Loss"]
        rows.append([
            week, week_range(week), len(ts), _win_rate(ts), _mean(wins), _mean(losses),
            round(sum(t.r_multiple for t in ts), 2), _most_missed(ts), notes.get(week, ""),
        ])
    return pd.DataFrame(rows, columns=WEEKLY_TABLE_COLUMNS)


def max_drawdown_r(rs: list[float]) -> float:
    peak = cum = 0.0
    worst = 0.0
    for r in rs:
        cum += r
        peak = max(peak, cum)
        worst = max(worst, peak - cum)
    return round(worst, 2)


def overall(trades: list[Trade]) -> dict:
    ts = closed(trades)
    rs = [t.r_multiple for t in ts]
    if not ts:
        return {"n": 0, "win_rate": 0.0, "avg_r": None, "expectancy": None, "net_r": 0.0,
                "max_dd_r": 0.0, "good_loss": 0, "bad_win": 0, "on_plan_pct": None}
    on_plan = [t for t in ts if t.followed_plan == "ครบ 100%"]
    return {
        "n": len(ts),
        "win_rate": _win_rate(ts),
        "avg_r": _mean(rs),
        "expectancy": _mean(rs),
        "net_r": round(sum(rs), 2),
        "max_dd_r": max_drawdown_r(rs),
        "good_loss": sum(label(t) == "Good Loss" for t in ts),
        "bad_win": sum(label(t) == "Bad Win" for t in ts),
        "on_plan_pct": round(100 * len(on_plan) / len(ts), 1),
    }


def equity_curve(trades: list[Trade]) -> pd.DataFrame:
    rows, cum = [], 0.0
    for i, t in enumerate(closed(trades), start=1):
        cum = round(cum + t.r_multiple, 2)
        rows.append([i, t.trade_time, t.r_multiple, cum])
    return pd.DataFrame(rows, columns=EQUITY_COLUMNS)


def edge_breakdown(trades: list[Trade]) -> pd.DataFrame:
    groups: dict[tuple[str, str], list[float]] = defaultdict(list)
    for t in closed(trades):
        keys = []
        if t.session:
            keys.append(("Session", t.session))
        if t.htf_bias:
            keys.append(("HTF Bias", t.htf_bias))
        for name, values in (("POI", t.poi), ("VWAP", t.vwap), ("Volume", t.volume), ("Zone", t.zone)):
            keys.extend((name, v) for v in values)
        keys.append(("เติมไม้", "เติม" if t.legs else "ไม่เติม"))
        keys.append(("ขยับ BE", "ขยับ" if t.be_moved else "ไม่ขยับ"))
        if t.followed_plan:
            keys.append(("ทำตามแผน", "ครบ" if t.followed_plan == "ครบ 100%" else "ข้าม"))
        for k in keys:
            groups[k].append(t.r_multiple)
    rows = [[g, v, len(rs), _mean(rs), "ข้อมูลน้อย" if len(rs) < LOW_DATA else ""]
            for (g, v), rs in groups.items()]
    return pd.DataFrame(rows, columns=EDGE_COLUMNS)


def progress(trades: list[Trade], rule_set: str | None) -> int:
    return sum(1 for t in closed(trades) if rule_set is None or t.rule_set == rule_set)


@dataclass
class DayCell:
    day: date
    net_r: float | None
    n_closed: int
    n_open: int


@dataclass
class MonthView:
    year: int
    month: int
    weeks: list[list[DayCell | None]]
    week_totals: list[tuple[float | None, int]]
    totals: dict = field(default_factory=dict)


def month_view(trades: list[Trade], year: int, month: int) -> MonthView:
    day_r: dict[date, list[float]] = defaultdict(list)
    day_open: Counter[date] = Counter()
    for t in trades:
        if t.trade_time is None:
            continue
        d = t.trade_time.date()
        if t.status == "Closed" and t.r_multiple is not None:
            day_r[d].append(t.r_multiple)
        elif t.status == "Open":
            day_open[d] += 1

    weeks: list[list[DayCell | None]] = []
    week_totals: list[tuple[float | None, int]] = []
    month_rs: list[float] = []
    month_trades: list[Trade] = []
    day_nets: list[tuple[date, float]] = []
    for week in calendar.Calendar(firstweekday=0).monthdatescalendar(year, month):
        row: list[DayCell | None] = []
        w_rs: list[float] = []
        for d in week:
            if d.month != month:
                row.append(None)
                continue
            rs = day_r.get(d, [])
            net = round(sum(rs), 2) if rs else None
            row.append(DayCell(d, net, len(rs), day_open.get(d, 0)))
            w_rs.extend(rs)
            if net is not None:
                day_nets.append((d, net))
        weeks.append(row)
        week_totals.append((round(sum(w_rs), 2) if w_rs else None, len(w_rs)))
        month_rs.extend(w_rs)

    for t in closed(trades):
        if t.trade_time.year == year and t.trade_time.month == month:
            month_trades.append(t)
    totals = {
        "n": len(month_rs),
        "win_rate": _win_rate(month_trades),
        "net_r": round(sum(month_rs), 2),
        "best_day": max(day_nets, key=lambda x: x[1]) if day_nets else None,
        "worst_day": min(day_nets, key=lambda x: x[1]) if day_nets else None,
    }
    return MonthView(year, month, weeks, week_totals, totals)
