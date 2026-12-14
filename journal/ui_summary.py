"""Page: summary (30-trade progress, weekly table, stats, equity, edge)."""

from __future__ import annotations

import hashlib

import altair as alt
import pandas as pd
import streamlit as st

from . import stats, theme
from .store import Store, StoreError
from .ui_form import defaults_from_last
from .ui_list import filter_trades, period_filter

ALL = "ทั้งหมด"
NOTE_COL = "แนวทางปรับปรุงสัปดาห์หน้า"
SAMPLE = 30


def weekly_editor_key(weekly: pd.DataFrame) -> str:
    """Editor identity = the weeks shown and their saved notes.

    A keyed data_editor stores edits by row position; tying the key to the content means
    an edit can never be replayed onto a different week or over a newer note.
    """
    content = "\x1f".join(f"{w}\x1e{n}" for w, n in zip(weekly["สัปดาห์"], weekly[NOTE_COL].fillna("")))
    return "s_weekly_" + hashlib.md5(content.encode()).hexdigest()[:12]


def save_note_changes(store: Store, before: pd.DataFrame, after: pd.DataFrame) -> int:
    old = dict(zip(before["สัปดาห์"], before[NOTE_COL].fillna("")))
    saved = 0
    for week, text in zip(after["สัปดาห์"], after[NOTE_COL].fillna("")):
        if str(text) != str(old.get(week, "")):
            store.set_weekly_note(week, str(text))
            saved += 1
    return saved


def _fmt(x, suffix: str = "", signed: bool = False) -> str:
    if x is None:
        return "–"
    return f"{x:+g}{suffix}" if signed else f"{x:g}{suffix}"


def _tone(x) -> str:
    if x is None or x == 0:
        return ""
    return "pos" if x > 0 else "neg"


def page(store: Store) -> None:
    st.title("สรุปผล")
    try:
        trades = store.list_trades()
        notes = store.weekly_notes()
    except StoreError as exc:
        st.error(str(exc))
        st.button("ลองใหม่", key="s_retry")
        return

    rule_sets = sorted({t.rule_set for t in trades if t.rule_set})
    c1, c2 = st.columns(2)
    latest = defaults_from_last(trades)["rule_set"] if trades else None
    default_rs = rule_sets.index(latest) + 1 if latest in rule_sets else 0
    rs = c1.selectbox("ชุดกฎ", [ALL, *rule_sets], index=default_rs, key="s_rule_set")
    with c2:
        start, end = period_filter("s")
    shown = filter_trades(trades, start=start, end=end, rule_set=None if rs == ALL else rs)

    n = stats.progress(shown, None)
    label = rs if rs != ALL else "ทุกชุดกฎ"
    st.markdown(f"**ความคืบหน้า ({label}): {n} / {SAMPLE} ไม้ที่ปิดแล้ว**")
    st.progress(min(n / SAMPLE, 1.0))
    if n >= SAMPLE:
        st.caption("ครบ 30 ไม้แล้ว — พอประเมิน Edge ของชุดกฎนี้ได้")

    if n == 0:
        st.info("ยังไม่มีไม้ที่ปิด — สถิติจะแสดงเมื่อมีไม้ที่ปิดแล้ว")
        return

    o = stats.overall(shown)
    st.html(theme.stat_cards([
        ("ไม้ที่ปิด", str(o["n"]), ""),
        ("Win Rate", f"{o['win_rate']:g}%", ""),
        ("Expectancy", _fmt(o["expectancy"], "R", signed=True), _tone(o["expectancy"])),
        ("Net R", _fmt(o["net_r"], "R", signed=True), _tone(o["net_r"])),
        ("Max DD", _fmt(o["max_dd_r"], "R"), "neg" if o["max_dd_r"] else ""),
        ("ทำตามแผน", _fmt(o["on_plan_pct"], "%"), ""),
        ("Good Loss", str(o["good_loss"]), ""),
        ("Bad Win", str(o["bad_win"]), "neg" if o["bad_win"] else ""),
    ]))

    st.subheader("R สะสม")
    eq = stats.equity_curve(shown)
    line = alt.Chart(eq).mark_line(point=True, color="#d4a017").encode(
        x=alt.X("n:Q", title="ไม้ที่"), y=alt.Y("cum_r:Q", title="R สะสม"),
        tooltip=[alt.Tooltip("trade_time:T", title="วันที่", format="%Y-%m-%d %H:%M"),
                 alt.Tooltip("r:Q", title="R", format="+.2f"),
                 alt.Tooltip("cum_r:Q", title="R สะสม", format="+.2f")])
    zero = alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(color="#888", strokeDash=[4, 4]).encode(y="y:Q")
    gold = theme.PALETTES[theme.current_mode()]["gold"]
    st.altair_chart((zero + line.mark_line(point=alt.OverlayMarkDef(color=gold, filled=True), color=gold)).properties(background="transparent")
                    .configure_view(strokeWidth=0), width="stretch")

    st.subheader("สรุปรายสัปดาห์")
    weekly = stats.weekly_table(shown, notes)
    disabled = [col for col in weekly.columns if col != NOTE_COL]
    edited = st.data_editor(weekly, hide_index=True, width="stretch", disabled=disabled, placeholder="–",
                            key=weekly_editor_key(weekly))
    if edited is not None and not weekly.empty:
        try:
            if save_note_changes(store, weekly, edited):
                st.toast("บันทึกแนวทางปรับปรุงแล้ว")
        except StoreError as exc:
            st.error(str(exc))
    st.caption("แก้ได้เฉพาะช่อง 'แนวทางปรับปรุงสัปดาห์หน้า'")

    st.subheader("ไม้แบบไหนได้ผลดี")
    edge = stats.edge_breakdown(shown).sort_values(["กลุ่ม", "Avg R"], ascending=[True, False])
    st.dataframe(edge, hide_index=True, width="stretch", placeholder="–",
                 column_config={"Avg R": st.column_config.NumberColumn(format="%+.2f")})
    st.caption("'ข้อมูลน้อย' = น้อยกว่า 5 ไม้ ยังสรุปไม่ได้")
