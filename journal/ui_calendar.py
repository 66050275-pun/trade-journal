"""Page: monthly calendar of net R per day."""

from __future__ import annotations

from datetime import datetime
from html import escape

import streamlit as st

from . import stats
from .calc import BE_THRESHOLD
from .models import TZ
from .store import Store, StoreError
from .ui_list import show_trades

ALL = "ทั้งหมด"
HEAD = ("จ", "อ", "พ", "พฤ", "ศ", "ส", "อา", "สัปดาห์")
THAI_MONTHS_FULL = ("มกราคม", "กุมภาพันธ์", "มีนาคม", "เมษายน", "พฤษภาคม", "มิถุนายน",
                    "กรกฎาคม", "สิงหาคม", "กันยายน", "ตุลาคม", "พฤศจิกายน", "ธันวาคม")

CSS = """
<style>
.cal{display:grid;grid-template-columns:repeat(7, 1fr) 1.2fr;gap:4px;width:100%;
     font-family:inherit;font-size:13px;box-sizing:border-box;padding:10px;border-radius:20px;
     background:var(--g-card, rgba(128,128,128,.06));border:1px solid var(--g-border, rgba(128,128,128,.2));
     -webkit-backdrop-filter:blur(var(--g-blur, 18px)) saturate(170%);backdrop-filter:blur(var(--g-blur, 18px)) saturate(170%);
     box-shadow:0 10px 30px var(--g-shadow, rgba(0,0,0,.2)), inset 0 1px 0 var(--g-hi, rgba(255,255,255,.2))}
.cal *{box-sizing:border-box}
.cal .h{text-align:center;font-weight:600;color:var(--g-muted, inherit);padding:2px 0}
.cal .day,.cal .wk{min-height:58px;border-radius:12px;padding:4px 5px;overflow:hidden;
     display:flex;flex-direction:column;gap:1px;min-width:0;border:1px solid transparent}
.cal .d{font-size:11px;color:var(--g-muted, inherit)}
.cal .r{font-weight:700;white-space:nowrap}
.cal .n{font-size:11px;color:var(--g-muted, inherit);white-space:nowrap}
.cal .day.none{background:var(--g-input, rgba(128,128,128,.08));border-color:var(--g-border, transparent)}
.cal .day.out{background:transparent}
.cal .day.pos{background:var(--g-pos-bg, rgba(34,160,90,.28));border-color:var(--g-pos-bg, transparent)}
.cal .day.pos .r{color:var(--g-pos, inherit)}
.cal .day.neg{background:var(--g-neg-bg, rgba(220,60,60,.28));border-color:var(--g-neg-bg, transparent)}
.cal .day.neg .r{color:var(--g-neg, inherit)}
.cal .day.be{background:var(--g-be-bg, rgba(150,150,150,.28))}
.cal .wk{background:linear-gradient(160deg, rgba(224,180,58,.20), rgba(224,180,58,.06));
     border:1px solid rgba(224,180,58,.45);box-shadow:inset 0 1px 0 var(--g-hi, rgba(255,255,255,.2))}
.cal .dot{color:var(--g-gold, #d4a017)}
.cal .day,.cal .wk{transition:transform .2s cubic-bezier(.2,.8,.2,1),box-shadow .2s ease,border-color .2s ease}
@media (hover: hover){
  .cal .day:not(.out):hover,.cal .wk:hover{transform:translateY(-3px) scale(1.06);position:relative;z-index:1;
     border-color:var(--g-hi, rgba(255,255,255,.4));
     box-shadow:0 12px 26px var(--g-shadow, rgba(0,0,0,.25)), inset 0 1px 0 var(--g-hi, rgba(255,255,255,.3))}
  .cal .day.pos:hover{box-shadow:0 12px 26px var(--g-shadow, rgba(0,0,0,.25)), 0 0 18px var(--g-pos-bg, rgba(34,160,90,.3))}
  .cal .day.neg:hover{box-shadow:0 12px 26px var(--g-shadow, rgba(0,0,0,.25)), 0 0 18px var(--g-neg-bg, rgba(220,60,60,.3))}
}
.cal .day:not(.out):active{transform:scale(.95)}
@media (prefers-reduced-motion: reduce){.cal .day,.cal .wk{transition:none}.cal .day:hover,.cal .wk:hover{transform:none}}
@media (max-width:420px){
  .cal{font-size:11px;gap:2px;padding:6px}
  .cal .day,.cal .wk{min-height:48px;padding:2px 3px;border-radius:9px}
  .cal .d,.cal .n{font-size:9px}
}
</style>
"""


def fmt_r(x: float | None) -> str:
    if x is None:
        return ""
    if abs(x) < 0.005:
        return "0R"
    return f"{'+' if x > 0 else '−'}{abs(x):g}R"


def _cell_class(cell: stats.DayCell | None) -> str:
    if cell is None:
        return "out"
    if cell.net_r is None:
        return "none"
    if abs(cell.net_r) <= BE_THRESHOLD:
        return "be"
    return "pos" if cell.net_r > 0 else "neg"


def render_month_html(view: stats.MonthView) -> str:
    parts = [CSS, '<div class="cal">']
    parts += [f'<div class="h">{h}</div>' for h in HEAD]
    for week, (w_net, w_n) in zip(view.weeks, view.week_totals):
        for cell in week:
            cls = _cell_class(cell)
            if cell is None:
                parts.append(f'<div class="day {cls}"></div>')
                continue
            dot = ' <span class="dot">●</span>' if cell.n_open else ""
            inner = f'<span class="d">{cell.day.day}{dot}</span>'
            if cell.net_r is not None:
                inner += f'<span class="r">{fmt_r(cell.net_r)}</span><span class="n">{cell.n_closed}ไม้</span>'
            parts.append(f'<div class="day {cls}">{inner}</div>')
        wk = (f'<span class="r">{fmt_r(w_net)}</span><span class="n">{w_n}ไม้</span>'
              if w_n else '<span class="n">–</span>')
        parts.append(f'<div class="wk">{wk}</div>')
    parts.append("</div>")
    return "".join(parts)


def _shift(ym: tuple[int, int], delta: int) -> tuple[int, int]:
    y, m = ym
    idx = y * 12 + (m - 1) + delta
    return idx // 12, idx % 12 + 1


def _label(ym: tuple[int, int]) -> str:
    return f"{THAI_MONTHS_FULL[ym[1] - 1]} {ym[0]}"


def _go(delta: int) -> None:
    ym = _shift(st.session_state["cal_ym"], delta)
    st.session_state["cal_ym"] = ym
    st.session_state["c_month"] = ym


def _picked() -> None:
    st.session_state["cal_ym"] = st.session_state["c_month"]


def page(store: Store) -> None:
    st.title("ปฏิทิน")
    s = st.session_state
    now = datetime.now(TZ)
    current = (now.year, now.month)
    s.setdefault("cal_ym", current)
    options = [_shift(current, -i) for i in range(24)]
    if s["cal_ym"] not in options:
        options.append(s["cal_ym"])
    options.sort(reverse=True)
    if s.get("c_month") not in options:
        s["c_month"] = s["cal_ym"]

    try:
        trades = store.list_trades()
    except StoreError as exc:
        st.error(str(exc))
        st.button("ลองใหม่", key="c_retry")
        return

    row = st.container(horizontal=True, wrap=False, vertical_alignment="center")
    row.button("◀", key="c_prev", on_click=_go, args=(-1,), width="content")
    row.selectbox("เดือน", options, key="c_month", format_func=_label, on_change=_picked,
                  label_visibility="collapsed", width="stretch")
    row.button("▶", key="c_next", on_click=_go, args=(1,), width="content")

    rule_sets = sorted({t.rule_set for t in trades if t.rule_set})
    rs = st.selectbox("ชุดกฎ", [ALL, *rule_sets], key="c_rule_set")
    if rs != ALL:
        trades = [t for t in trades if t.rule_set == rs]

    year, month = s["cal_ym"]
    view = stats.month_view(trades, year, month)
    tot = view.totals
    if tot["n"]:
        best, worst = tot["best_day"], tot["worst_day"]
        st.markdown(
            f"**เดือนนี้: {tot['n']} ไม้ · Win {tot['win_rate']:g}% · {fmt_r(tot['net_r'])}**  \n"
            f"วันดีสุด {best[0].day} ({fmt_r(best[1])}) · วันแย่สุด {worst[0].day} ({fmt_r(worst[1])})")
    else:
        st.markdown(f"**{escape(_label((year, month)))}: ยังไม่มีไม้ที่ปิด**")
    st.html(render_month_html(view))
    st.caption("เขียว = กำไร · แดง = ขาดทุน · เทา = เสมอตัว · ● = มีไม้ที่ยังไม่ปิด · นับตามวันที่เข้าไม้")

    month_trades = [t for t in trades if t.trade_time and (t.trade_time.year, t.trade_time.month) == (year, month)]
    days = sorted({t.trade_time.date() for t in month_trades})
    if not days:
        return
    day = st.selectbox("ดูไม้ของวันที่", days, index=len(days) - 1, key="c_day",
                       format_func=lambda d: f"{d.day} {THAI_MONTHS_FULL[d.month - 1]}")
    show_trades([t for t in month_trades if t.trade_time.date() == day], key="c_table")
