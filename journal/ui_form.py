"""Page: new trade / edit trade."""

from __future__ import annotations

from datetime import date, datetime, time

import streamlit as st

from .calc import net_open_risk, planned_rr, position_r, pyramid_ok, validate
from .models import (BE_TRIGGER_POINTS, DIRECTIONS, EMOTIONS, FOLLOWED, HTF_BIAS, LEG_NUMBERS,
                     LEG_PARTS, MISSED_RULES, POI_OPTIONS, RESULTS, SESSIONS, STATUSES, TZ,
                     VOLUME_OPTIONS, VWAP_OPTIONS, ZONE_OPTIONS, Leg, Trade)
from .store import ConflictError, NotFoundError, Store, StoreError

AUTO = "อัตโนมัติ"
PRICE = dict(min_value=0.0, step=0.1, format="%.2f")
THAI_DAYS = ("จันทร์", "อังคาร", "พุธ", "พฤหัสบดี", "ศุกร์", "เสาร์", "อาทิตย์")


def defaults_from_last(trades: list[Trade]) -> dict:
    dated = [t for t in trades if t.trade_time is not None]
    if not dated:
        return {"rule_set": "v1", "risk_pct": 1.0}
    last = max(dated, key=lambda t: t.trade_time)
    return {"rule_set": last.rule_set or "v1",
            "risk_pct": last.risk_pct if last.risk_pct is not None else 1.0}


def _state_from_trade(t: Trade) -> dict:
    tt = t.trade_time or datetime.now(TZ).replace(tzinfo=None)
    return {
        "f_date": tt.date(), "f_time": tt.time().replace(second=0, microsecond=0),
        "f_symbol": t.symbol or "XAUUSD", "f_session": t.session or None,
        "f_no_news": t.news == "ไม่มี", "f_news": "" if t.news == "ไม่มี" else t.news,
        "f_direction": t.direction or None, "f_rule_set": t.rule_set,
        "f_htf": t.htf_bias or None, "f_poi": list(t.poi), "f_zone": list(t.zone),
        "f_vwap": list(t.vwap), "f_volume": list(t.volume), "f_risk": t.risk_pct,
        "f_entry": t.entry, "f_sl": t.sl, "f_sl_reason": t.sl_reason,
        "f_tp": t.tp, "f_tp_reason": t.tp_reason, "f_status": t.status or "Open",
        "f_exit": t.exit_price, "f_r_manual_on": t.r_manual is not None,
        "f_r_manual": t.r_manual, "f_result_override": t.result_override or AUTO,
        "f_link_before": t.link_before, "f_link_after": t.link_after,
        "f_followed": t.followed_plan or None, "f_missed": list(t.missed_rules),
        "f_missed_note": t.missed_note, "f_emotions": list(t.emotions),
        "f_emotion_note": t.emotion_note, "f_takeaway": t.takeaway,
        "f_lot": t.lot, "f_scale_in": bool(t.legs), "f_sl_now": t.sl_now,
        "f_be_moved": t.be_moved, "f_be_pts": t.be_pts, "f_scale_review": t.scale_review,
        **{f"f_leg{n}_{p}": (getattr(t.legs[i], p) if i < len(t.legs) else None)
           for i, n in enumerate(LEG_NUMBERS) for p in LEG_PARTS},
    }


WIDGET_KEYS = tuple(_state_from_trade(Trade(trade_time=datetime(2000, 1, 1))).keys())


def trade_from_state(s) -> Trade:
    d: date = s.get("f_date")
    tm: time = s.get("f_time")
    closed = s.get("f_status") == "Closed"
    skipped = s.get("f_followed") == "ข้ามขั้นตอน"
    override = s.get("f_result_override", AUTO)
    return Trade(
        trade_time=datetime.combine(d, tm) if d and tm else None,
        symbol=(s.get("f_symbol") or "XAUUSD").strip(), session=s.get("f_session") or "",
        news="ไม่มี" if s.get("f_no_news") else (s.get("f_news") or "").strip(),
        direction=s.get("f_direction") or "", rule_set=(s.get("f_rule_set") or "").strip(),
        htf_bias=s.get("f_htf") or "", poi=list(s.get("f_poi") or []),
        zone=list(s.get("f_zone") or []), vwap=list(s.get("f_vwap") or []),
        volume=list(s.get("f_volume") or []), risk_pct=s.get("f_risk"),
        entry=s.get("f_entry"), sl=s.get("f_sl"), sl_reason=(s.get("f_sl_reason") or "").strip(),
        tp=s.get("f_tp"), tp_reason=(s.get("f_tp_reason") or "").strip(),
        status=s.get("f_status") or "Open",
        exit_price=s.get("f_exit") if closed else None,
        r_manual=s.get("f_r_manual") if closed and s.get("f_r_manual_on") else None,
        result_override="" if not closed or override == AUTO else override,
        link_before=(s.get("f_link_before") or "").strip(),
        link_after=(s.get("f_link_after") or "").strip(),
        followed_plan=s.get("f_followed") or "",
        missed_rules=list(s.get("f_missed") or []) if skipped else [],
        missed_note=(s.get("f_missed_note") or "").strip() if skipped else "",
        emotions=list(s.get("f_emotions") or []),
        emotion_note=(s.get("f_emotion_note") or "").strip(),
        takeaway=(s.get("f_takeaway") or "").strip(),
        lot=s.get("f_lot") or None,
        legs=_legs_from_state(s),
        sl_now=s.get("f_sl_now"),
        be_moved=bool(s.get("f_be_moved")),
        be_pts=s.get("f_be_pts") if s.get("f_be_moved") else None,
        scale_review=(s.get("f_scale_review") or "").strip(),
    )


def _legs_from_state(s) -> list[Leg]:
    if not s.get("f_scale_in"):
        return []
    legs = []
    for n in LEG_NUMBERS:
        if n > LEG_NUMBERS[0] and not s.get(f"f_leg{n - 1}_lot"):
            break  # hidden in the form (see page()), so never saved
        parts = {p: s.get(f"f_leg{n}_{p}") for p in LEG_PARTS}
        if any(v is not None for v in parts.values()):
            legs.append(Leg(**parts))
    return legs


def _be_trigger() -> float:
    try:
        return float(st.secrets.get("be_trigger_points", BE_TRIGGER_POINTS))
    except Exception:  # noqa: BLE001 - no secrets file / bad value
        return float(BE_TRIGGER_POINTS)


def _clear_form_state() -> None:
    for k in [k for k in st.session_state if str(k).startswith("f_")]:
        del st.session_state[k]
    st.session_state.pop("form_draft", None)
    st.session_state.pop("form_editing", None)


def _keep_flash(fn) -> None:
    flash = st.session_state.get("f_flash")
    fn()
    if flash:
        st.session_state["f_flash"] = flash


def _save_draft() -> None:
    """Copy widget values to a plain (non-widget) key.

    Streamlit drops the state of widgets that are not drawn in a run, which happens on
    every page switch; the draft lets the form come back exactly as it was left.
    """
    s = st.session_state
    s["form_draft"] = {k: s[k] for k in WIDGET_KEYS if k in s}


def _load(store: Store) -> Trade | None:
    """Fill the f_ widget state once per new form / edited trade. Returns the edited trade."""
    s = st.session_state
    if s.pop("f_reset", False):
        _keep_flash(_clear_form_state)
    edit_id = s.get("edit_id")
    editing = None
    if edit_id:
        try:
            editing = store.get(edit_id)
        except NotFoundError:
            st.warning("ไม่พบไม้ที่จะแก้ไข (อาจถูกลบจากเครื่องอื่น)")
            s.pop("edit_id", None)
        except StoreError as exc:
            st.error(str(exc))
            if s.get("f_loaded") == edit_id and "form_editing" in s:
                editing = s["form_editing"]  # keep the edit open with what was typed
            else:
                s.pop("edit_id", None)
    marker = editing.id if editing else "new"
    if s.get("f_loaded") == marker:
        # "f_date" is drawn on every form run; if it is gone, another page ran last and
        # Streamlit has dropped (or blanked) the form's widget state: restore the draft.
        if "f_date" not in s:
            s.update(s.get("form_draft", {}))
        return editing
    _keep_flash(_clear_form_state)
    if editing:
        s.update(_state_from_trade(editing))
        s["f_expected_updated_at"] = editing.updated_at
        s["form_editing"] = editing
    else:
        try:
            d = defaults_from_last(store.list_trades())
        except StoreError:
            d = defaults_from_last([])
        s.update(_state_from_trade(Trade(rule_set=d["rule_set"], risk_pct=d["risk_pct"])))
    s["f_loaded"] = marker
    _save_draft()
    return editing


def _metrics(t: Trade) -> None:
    rr = planned_rr(t.direction, t.entry, t.sl, t.tp)
    r = t.r_manual if t.r_manual is not None else position_r(t)
    net = net_open_risk(t)
    c1, c2, c3 = st.columns(3)
    c1.metric("R:R ตามแผน", f"1 : {rr:g}" if rr is not None else "–")
    c2.metric("R-Multiple", f"{r:+g}R" if r is not None and t.status == "Closed" else "–")
    c3.metric("Net Open Risk", f"{net:+g}R" if net is not None else "–",
              help="ความเสี่ยงที่เหลือถ้าโดน SL ทุกไม้ (ติดลบ = ล็อกกำไรแล้ว)")


def _done(message: str) -> None:
    s = st.session_state
    s["f_flash"] = message
    s.pop("edit_id", None)
    s["f_reset"] = True
    st.rerun()


def _save(store: Store, editing: Trade | None) -> None:
    s = st.session_state
    t = trade_from_state(s)
    errors, warnings = validate(t, be_trigger=_be_trigger())
    for link in (t.link_before, t.link_after):
        if link and not link.lower().startswith("http"):
            warnings.append(f"ลิงก์ควรขึ้นต้นด้วย http: {link}")
    for e in errors:
        st.error(e)
    if errors:
        return
    for w in warnings:
        st.warning(w)
    try:
        if editing:
            t.id = editing.id
            saved = store.update(t, expected_updated_at=s.get("f_expected_updated_at", ""))
        else:
            saved = store.add(t)
    except ConflictError:
        st.error("ไม้นี้ถูกแก้ไขจากเครื่องอื่นหลังจากที่คุณเปิดฟอร์ม — กด 'โหลดใหม่' แล้วแก้อีกครั้ง")
        s["f_conflict"] = True
        return
    except NotFoundError:
        st.error("ไม่พบไม้นี้แล้ว (อาจถูกลบจากเครื่องอื่น)")
        return
    except StoreError as exc:
        st.error(str(exc))
        return
    rr = f"R:R 1 : {saved.planned_rr:g}" if saved.planned_rr is not None else ""
    r = f" · {saved.r_multiple:+g}R ({saved.result})" if saved.r_multiple is not None else ""
    _done(f"บันทึกแล้ว ✅ {rr}{r}")


def page(store: Store) -> None:
    s = st.session_state
    editing = _load(store)
    st.title("แก้ไขไม้" if editing else "จดไม้ใหม่")
    if flash := s.pop("f_flash", None):
        st.success(flash)
    if editing and editing.trade_time:
        st.info(f"กำลังแก้ไขไม้วันที่ {editing.trade_time:%Y-%m-%d %H:%M}")

    with st.expander("1. ข้อมูลทั่วไป", expanded=True):
        c1, c2 = st.columns(2)
        c1.date_input("วันที่", key="f_date")
        c2.time_input("เวลาเข้า (เวลาไทย)", key="f_time", step=300)
        if s.get("f_date"):
            st.caption(f"วัน{THAI_DAYS[s['f_date'].weekday()]}")
        c1, c2 = st.columns(2)
        c1.text_input("คู่เทรด", key="f_symbol", help="อ้างอิงกราฟ Gold Futures (GC)")
        c2.text_input("ชุดกฎ (Rule set)", key="f_rule_set",
                      help="เปลี่ยนเมื่อปรับกฎ — ตัวนับ 30 ไม้จะเริ่มนับใหม่")
        st.radio("Session / Killzone", SESSIONS, key="f_session", horizontal=True, index=None)
        st.checkbox("ไม่มีข่าวสำคัญ", key="f_no_news")
        st.text_input("ข่าว High Impact (เวลาและชื่อข่าว)", key="f_news",
                      disabled=bool(s.get("f_no_news")), placeholder="เช่น 20:30 CPI")
        st.radio("ทิศทาง", DIRECTIONS, key="f_direction", horizontal=True, index=None)

    with st.expander("2. Pre-Trade Checklist"):
        st.radio("HTF Bias (H4/H1)", HTF_BIAS, key="f_htf", horizontal=True, index=None)
        st.multiselect("โครงสร้างและ POI", POI_OPTIONS, key="f_poi")
        st.multiselect("Premium / Discount", ZONE_OPTIONS, key="f_zone")
        st.multiselect("ตำแหน่งเทียบ VWAP", VWAP_OPTIONS, key="f_vwap")
        st.multiselect("พฤติกรรม Volume (GC)", VOLUME_OPTIONS, key="f_volume")

    with st.expander("3. Execution & Risk", expanded=True):
        st.number_input("ความเสี่ยงต่อไม้ (%)", key="f_risk", min_value=0.0, step=0.25, format="%.2f")
        c1, c2, c3 = st.columns(3)
        c1.number_input("Entry", key="f_entry", **PRICE)
        c2.number_input("Stop Loss", key="f_sl", **PRICE)
        c3.number_input("Take Profit", key="f_tp", **PRICE)
        st.text_input("เหตุผล SL", key="f_sl_reason", placeholder="เช่น ใต้ Swing Low / ใต้ OB")
        st.text_input("เหตุผล TP", key="f_tp_reason",
                      placeholder="เช่น Liquidity Pool ถัดไป / VWAP Band")

    with st.expander("การบริหารออเดอร์ (เติมไม้ / BE)",
                     expanded=bool(s.get("f_scale_in") or s.get("f_be_moved"))):
        st.number_input("Lot ไม้ตั้งต้น (ไม้ที่ 1)", key="f_lot", min_value=0.0, step=0.01, format="%.2f")
        st.toggle("เติมไม้ (Scale-in)", key="f_scale_in")
        if s.get("f_scale_in"):
            st.caption("ไม้ที่เติมควรใช้ Lot เล็กกว่าไม้ก่อนหน้า (Decreasing Lot Pyramid) · "
                       "ราคาออกเว้นว่าง = ปิดพร้อมไม้ตั้งต้น")
            for n in LEG_NUMBERS:
                if n > LEG_NUMBERS[0] and not s.get(f"f_leg{n - 1}_lot"):
                    break  # show the next leg only once the previous one has a lot
                st.markdown(f"**ไม้ที่ {n}**")
                c1, c2, c3, c4 = st.columns(4)
                c1.number_input("Lot", key=f"f_leg{n}_lot", min_value=0.0, step=0.01, format="%.2f")
                c2.number_input("ราคาเข้า", key=f"f_leg{n}_entry", **PRICE)
                c3.number_input("SL ปัจจุบัน", key=f"f_leg{n}_sl", **PRICE)
                c4.number_input("ราคาออก", key=f"f_leg{n}_exit", **PRICE)
            ok = pyramid_ok(trade_from_state(s))
            if ok is True:
                st.success("Lot ลดหลั่นตามกฎ ✅")
            elif ok is False:
                st.warning("Lot ไม่ลดหลั่น — ไม้ที่เติมใหญ่กว่าหรือเท่ากับไม้ก่อนหน้า")
        st.number_input("SL ปัจจุบันของไม้ตั้งต้น (เว้นว่าง = SL เดิม)", key="f_sl_now", **PRICE)
        trigger = _be_trigger()
        st.checkbox("ขยับ SL ไม้ตั้งต้นมาตั้ง BE แล้ว", key="f_be_moved")
        st.number_input("ระยะที่กราฟวิ่งถูกทางตอนขยับ BE (จุด)", key="f_be_pts", min_value=0.0,
                        step=50.0, format="%.0f", disabled=not s.get("f_be_moved"),
                        help=f"1 จุด = 0.01 · กฎ: ขยับ BE เมื่อวิ่ง ≥ {trigger:,.0f} จุด")

    with st.expander("4. ผลลัพธ์", expanded=bool(editing)):
        st.radio("สถานะ", STATUSES, key="f_status", horizontal=True,
                 format_func=lambda x: "ยังเปิดอยู่" if x == "Open" else "ปิดแล้ว")
        closed = s.get("f_status") == "Closed"
        st.number_input("ราคาออก (Exit)", key="f_exit", disabled=not closed, **PRICE)
        st.checkbox("กำหนด R เอง (ปิดบางส่วน / scale)", key="f_r_manual_on", disabled=not closed)
        st.number_input("R-Multiple (กำหนดเอง)", key="f_r_manual", step=0.1, format="%.2f",
                        disabled=not (closed and s.get("f_r_manual_on")))
        st.selectbox("ผลลัพธ์", [AUTO, *RESULTS], key="f_result_override", disabled=not closed)
        st.text_input("ลิงก์กราฟก่อนเข้า (TradingView)", key="f_link_before")
        st.text_input("ลิงก์กราฟหลังจบ (TradingView)", key="f_link_after")

    with st.expander("5. ทบทวนหลังจบไม้"):
        st.radio("ทำตามแผนครบทุกข้อไหม", FOLLOWED, key="f_followed", horizontal=True, index=None)
        if s.get("f_followed") == "ข้ามขั้นตอน":
            st.multiselect("ข้อที่พลาด", MISSED_RULES, key="f_missed")
            st.text_input("รายละเอียดข้อที่พลาด", key="f_missed_note")
        st.multiselect("อารมณ์ตอนเข้าและถือออเดอร์", EMOTIONS, key="f_emotions")
        st.text_input("โน้ตอารมณ์", key="f_emotion_note")
        st.text_area("บทเรียนสำคัญ (Key Takeaway)", key="f_takeaway", height=80)
        st.text_area("ประสิทธิภาพการเติมไม้และขยับ BE", key="f_scale_review", height=68,
                     placeholder="เช่น เติม Lot เล็กลงตามแผน ทนแรงย่อได้ / ขยับ BE เร็วเกินไป")

    _metrics(trade_from_state(s))
    _save_draft()

    if s.get("f_conflict"):
        if st.button("โหลดใหม่", key="f_reload"):
            s.pop("f_loaded", None)
            s.pop("f_conflict", None)
            st.rerun()

    if editing:
        c1, c2 = st.columns(2)
        if c1.button("บันทึกการแก้ไข", key="f_save", type="primary", width="stretch"):
            _save(store, editing)
        if c2.button("ยกเลิก", key="f_cancel", width="stretch"):
            _done("ยกเลิกการแก้ไขแล้ว")
        st.divider()
        st.checkbox("ยืนยันการลบไม้นี้", key="f_confirm_delete")
        if st.button("ลบ", key="f_delete", disabled=not s.get("f_confirm_delete")):
            try:
                store.delete(editing.id)
            except (StoreError, NotFoundError) as exc:
                st.error(str(exc) or "ลบไม่สำเร็จ")
            else:
                _done("ลบแล้ว 🗑️")
    elif st.button("บันทึก", key="f_save", type="primary", width="stretch"):
        _save(store, None)
