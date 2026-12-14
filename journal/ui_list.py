"""Page: trade list (+ show_trades, reused by the calendar)."""

from __future__ import annotations

import csv
import hashlib
import io
from datetime import date, datetime, timedelta

import pandas as pd
import streamlit as st

from . import nav
from .calc import label
from .models import LEG_NUMBERS, RESULTS, SESSIONS, TRADE_COLUMNS, TZ, Trade
from .store import Store, StoreError

TABLE_COLUMNS = ["วันที่", "Session", "ทิศทาง", "R:R แผน", "R", "ผล", "ป้าย", "ตามแผน"]
ALL = "ทั้งหมด"
PERIODS = (ALL, "สัปดาห์นี้", "เดือนนี้", "30 วันล่าสุด", "90 วันล่าสุด", "กำหนดเอง")


def period_range(choice: str, today: date) -> tuple[date | None, date | None]:
    """Open-ended (start, None) ranges, so trades added later are never cut off."""
    if choice == "สัปดาห์นี้":
        return today - timedelta(days=today.weekday()), None
    if choice == "เดือนนี้":
        return today.replace(day=1), None
    if choice == "30 วันล่าสุด":
        return today - timedelta(days=29), None
    if choice == "90 วันล่าสุด":
        return today - timedelta(days=89), None
    return None, None


def period_filter(key: str, container=st) -> tuple[date | None, date | None]:
    choice = container.selectbox("ช่วงเวลา", PERIODS, key=f"{key}_period")
    if choice != "กำหนดเอง":
        return period_range(choice, datetime.now(TZ).date())
    rng = container.date_input("ช่วงวันที่", value=(), key=f"{key}_range")
    if isinstance(rng, (tuple, list)) and len(rng) == 2:
        return rng[0], rng[1]
    return None, None


def _newest_first(trades: list[Trade]) -> list[Trade]:
    return sorted(trades, key=lambda t: (t.trade_time is not None, t.trade_time or 0), reverse=True)


def trade_table(trades: list[Trade]) -> pd.DataFrame:
    rows, index = [], []
    for t in _newest_first(trades):
        index.append(t.id)
        rows.append([
            f"{t.trade_time:%Y-%m-%d %H:%M}" if t.trade_time else "?",
            t.session, t.direction, t.planned_rr, t.r_multiple,
            "Open" if t.status == "Open" else (t.result or "–"), label(t),
            {"ครบ 100%": "ครบ", "ข้ามขั้นตอน": "ข้าม"}.get(t.followed_plan, "–"),
        ])
    return pd.DataFrame(rows, columns=TABLE_COLUMNS, index=pd.Index(index, dtype=object))


def filter_trades(trades: list[Trade], start: date | None = None, end: date | None = None,
                  rule_set: str | None = None, session: str | None = None,
                  result: str | None = None, only_open: bool = False,
                  only_off_plan: bool = False, only_loss: bool = False) -> list[Trade]:
    out = []
    for t in trades:
        d = t.trade_time.date() if t.trade_time else None
        if start and (d is None or d < start):
            continue
        if end and (d is None or d > end):
            continue
        if rule_set and t.rule_set != rule_set:
            continue
        if session and t.session != session:
            continue
        if result and not (t.status == "Closed" and t.result == result):
            continue
        if only_open and t.status != "Open":
            continue
        if only_off_plan and t.followed_plan != "ข้ามขั้นตอน":
            continue
        if only_loss and not (t.status == "Closed" and t.result == "Loss"):
            continue
        out.append(t)
    return out


def _details(t: Trade) -> None:
    lines = [
        f"**{t.trade_time:%Y-%m-%d %H:%M}** · {t.symbol} · {t.direction} · {t.session} · ชุดกฎ {t.rule_set}"
        if t.trade_time else f"{t.symbol} · {t.direction}",
        f"ข่าว: {t.news or '–'} · HTF: {t.htf_bias or '–'}",
        f"POI: {', '.join(t.poi) or '–'} · Zone: {', '.join(t.zone) or '–'}",
        f"VWAP: {', '.join(t.vwap) or '–'} · Volume: {', '.join(t.volume) or '–'}",
        f"Entry {t.entry} · SL {t.sl} ({t.sl_reason or '–'}) · TP {t.tp} ({t.tp_reason or '–'}) · Risk {t.risk_pct}%",
    ]
    if t.lot is not None or t.legs:
        legs = " · ".join(
            f"ไม้ {n}: {l.lot:g} lot @ {l.entry:g}"
            + (f" SL {l.sl:g}" if l.sl is not None else "") + (f" ออก {l.exit:g}" if l.exit is not None else "")
            for n, l in zip(LEG_NUMBERS, t.legs) if l.lot is not None and l.entry is not None)
        lines.append(f"Lot ไม้ตั้งต้น {t.lot if t.lot is not None else '–'}" + (f" · {legs}" if legs else " · ไม่เติมไม้"))
    if t.be_moved or t.sl_now is not None or t.net_risk_r is not None:
        be = f"ขยับ BE แล้ว ({t.be_pts:g} จุด)" if t.be_moved and t.be_pts is not None else (
            "ขยับ BE แล้ว" if t.be_moved else "ยังไม่ขยับ BE")
        net = (f" · SL ปัจจุบัน {t.sl_now:g}" if t.sl_now is not None else "") + (
            f" · Net Open Risk {t.net_risk_r:+g}R" if t.net_risk_r is not None else "")
        lines.append(be + net)
    if t.scale_review:
        lines.append(f"การเติมไม้/BE: {t.scale_review}")
    if t.status == "Closed":
        lines.append(f"ออก {t.exit_price if t.exit_price is not None else '–'} · "
                     f"R {t.r_multiple:+g} · {t.result} {label(t)}" if t.r_multiple is not None
                     else f"ออก {t.exit_price} · ผล {t.result}")
    lines.append(f"ทำตามแผน: {t.followed_plan or '–'}"
                 + (f" · พลาด: {', '.join(t.missed_rules)} {t.missed_note}" if t.missed_rules or t.missed_note else ""))
    lines.append(f"อารมณ์: {', '.join(t.emotions) or '–'} {t.emotion_note}")
    if t.takeaway:
        lines.append(f"บทเรียน: {t.takeaway}")
    links = [f"[ก่อนเข้า]({t.link_before})" if t.link_before.startswith("http") else "",
             f"[หลังจบ]({t.link_after})" if t.link_after.startswith("http") else ""]
    if any(links):
        lines.append(" · ".join(x for x in links if x))
    st.markdown("  \n".join(lines))


def table_key(key: str, ids) -> str:
    """Widget key tied to the rows shown, so a selection never outlives its rows."""
    digest = hashlib.md5("\x1f".join(map(str, ids)).encode()).hexdigest()[:12]
    return f"{key}_{digest}"


def selected_id(ids, rows: list[int]) -> str | None:
    if not rows or not 0 <= rows[0] < len(ids):
        return None
    return ids[rows[0]]


def show_trades(trades: list[Trade], key: str) -> None:
    df = trade_table(trades)
    event = st.dataframe(df, hide_index=True, width="stretch", placeholder="–", on_select="rerun",
                         selection_mode="single-row", key=table_key(key, df.index),
                         column_config={"R": st.column_config.NumberColumn(format="%+.2f"),
                                        "R:R แผน": st.column_config.NumberColumn(format="%.2f")})
    rows = getattr(getattr(event, "selection", None), "rows", []) if event else []
    trade_id = selected_id(df.index, list(rows))
    t = next((x for x in trades if x.id == trade_id), None) if trade_id else None
    if t is not None:
        with st.container(key=f"glass_{key}_detail"):
            _details(t)
            if st.button("แก้ไขไม้นี้", key=f"{key}_edit"):
                nav.open_in_form(t.id)
    else:
        st.caption("แตะแถวเพื่อดูรายละเอียดและแก้ไข")


def _csv(trades: list[Trade]) -> bytes:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(TRADE_COLUMNS)
    for t in _newest_first(trades):
        w.writerow(t.to_row())
    return buf.getvalue().encode("utf-8-sig")


def page(store: Store) -> None:
    st.title("รายการไม้")
    try:
        trades = store.list_trades()
    except StoreError as exc:
        st.error(str(exc))
        st.button("ลองใหม่", key="l_retry")
        return
    if store.warnings:
        with st.expander(f"⚠️ ข้อมูลในชีตที่อ่านไม่ได้ {len(store.warnings)} จุด"):
            for w in store.warnings:
                st.write(w)
    if not trades:
        st.info("ยังไม่มีไม้ที่จดไว้ — เริ่มที่หน้า 'จดไม้ใหม่'")
        return

    with st.expander("ตัวกรอง", expanded=False):
        start, end = period_filter("l")
        c1, c2, c3 = st.columns(3)
        rule_sets = sorted({t.rule_set for t in trades if t.rule_set})
        rs = c1.selectbox("ชุดกฎ", [ALL, *rule_sets], key="l_rule_set")
        ses = c2.selectbox("Session", [ALL, *SESSIONS], key="l_session")
        res = c3.selectbox("ผล", [ALL, *RESULTS], key="l_result")
    c1, c2, c3 = st.columns(3)
    only_open = c1.toggle("เฉพาะ Open", key="l_only_open")
    only_off = c2.toggle("เฉพาะผิดแผน", key="l_only_off")
    only_loss = c3.toggle("เฉพาะไม้แพ้", key="l_only_loss")

    shown = filter_trades(trades, start=start, end=end,
                          rule_set=None if rs == ALL else rs, session=None if ses == ALL else ses,
                          result=None if res == ALL else res, only_open=only_open,
                          only_off_plan=only_off, only_loss=only_loss)
    n_open = sum(t.status == "Open" for t in trades)
    st.caption(f"แสดง {len(shown)} จาก {len(trades)} ไม้"
               + (f" · 🟡 มี {n_open} ไม้ที่ยังไม่ปิด อย่าลืมกลับมาปิด" if n_open else ""))
    if not shown:
        st.info("ไม่มีไม้ที่ตรงกับตัวกรอง")
        return
    show_trades(shown, key="l_table")
    st.download_button("ดาวน์โหลด CSV", _csv(shown), file_name="trade-journal.csv",
                       mime="text/csv", key="l_csv")
