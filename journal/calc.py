"""Per-trade calculations and validation (pure functions)."""

from __future__ import annotations

from dataclasses import replace

from .models import Trade

BE_THRESHOLD = 0.1


def _risk(direction: str, entry, sl) -> float | None:
    if entry is None or sl is None or entry == sl or direction not in ("Buy", "Sell"):
        return None
    return entry - sl if direction == "Buy" else sl - entry


def planned_rr(direction: str, entry: float | None, sl: float | None, tp: float | None) -> float | None:
    if tp is None or _risk(direction, entry, sl) is None:
        return None
    return round(abs(tp - entry) / abs(entry - sl), 2)


def r_multiple(direction: str, entry: float | None, sl: float | None,
               exit_price: float | None) -> float | None:
    risk = _risk(direction, entry, sl)
    if risk is None or exit_price is None:
        return None
    move = exit_price - entry if direction == "Buy" else entry - exit_price
    return round(move / abs(risk), 2)


def auto_result(r: float | None) -> str:
    if r is None:
        return ""
    if abs(r) <= BE_THRESHOLD:
        return "BE"
    return "Win" if r > 0 else "Loss"


def recompute(t: Trade) -> Trade:
    rr = planned_rr(t.direction, t.entry, t.sl, t.tp)
    if t.status != "Closed":
        return replace(t, planned_rr=rr, r_multiple=None, result="")
    r = t.r_manual if t.r_manual is not None else r_multiple(t.direction, t.entry, t.sl, t.exit_price)
    return replace(t, planned_rr=rr, r_multiple=r, result=t.result_override or auto_result(r))


def label(t: Trade) -> str:
    if t.status != "Closed":
        return ""
    if t.result == "Loss" and t.followed_plan == "ครบ 100%":
        return "Good Loss"
    if t.result == "Win" and t.followed_plan == "ข้ามขั้นตอน":
        return "Bad Win"
    return ""


def validate(t: Trade) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    if t.trade_time is None:
        errors.append("กรุณาใส่วันที่และเวลาเข้าเทรด")
    if t.direction not in ("Buy", "Sell"):
        errors.append("กรุณาเลือกทิศทาง Buy หรือ Sell")
    if t.entry is None or t.sl is None or t.tp is None:
        errors.append("กรุณาใส่ราคา Entry, SL และ TP ให้ครบ")
    elif t.entry == t.sl:
        errors.append("Entry กับ SL ต้องไม่เท่ากัน (ความเสี่ยงเป็นศูนย์)")
    elif t.direction == "Buy" and not (t.sl < t.entry < t.tp):
        errors.append("ไม้ Buy ต้องมี SL ต่ำกว่า Entry และ TP สูงกว่า Entry")
    elif t.direction == "Sell" and not (t.tp < t.entry < t.sl):
        errors.append("ไม้ Sell ต้องมี SL สูงกว่า Entry และ TP ต่ำกว่า Entry")
    if t.status == "Closed" and t.exit_price is None and t.r_manual is None:
        errors.append("ไม้ที่ปิดแล้วต้องใส่ราคาออก หรือกำหนด R เอง")

    if not errors:
        rr = planned_rr(t.direction, t.entry, t.sl, t.tp)
        if rr is not None and rr < 1:
            warnings.append(f"R:R ตามแผนต่ำกว่า 1 (1 : {rr:g})")
    if t.direction == "Buy" and t.zone == ["ขายในโซน Premium"]:
        warnings.append("ไม้ Buy แต่ติ๊กโซน Premium (ขาย) — ตรวจอีกครั้ง")
    if t.direction == "Sell" and t.zone == ["ซื้อในโซน Discount"]:
        warnings.append("ไม้ Sell แต่ติ๊กโซน Discount (ซื้อ) — ตรวจอีกครั้ง")
    if not t.rule_set.strip():
        warnings.append("ยังไม่ได้ระบุชุดกฎ — ไม้นี้จะไม่ถูกนับใน 30 ไม้ของชุดกฎใด")
    if t.followed_plan == "ข้ามขั้นตอน" and not t.missed_rules and not t.missed_note.strip():
        warnings.append("ข้ามขั้นตอน แต่ยังไม่ได้ระบุข้อที่พลาด")
    return errors, warnings
