"""Per-trade calculations and validation (pure functions)."""

from __future__ import annotations

from dataclasses import replace

from .models import BE_TRIGGER_POINTS, LEG_NUMBERS, Trade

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


def _dir(direction: str) -> int | None:
    return {"Buy": 1, "Sell": -1}.get(direction)


def _base_risk(t: Trade) -> float | None:
    """Money-equivalent risk of the base leg (lot x price distance)."""
    if _risk(t.direction, t.entry, t.sl) is None or t.lot is None or t.lot <= 0:
        return None
    return t.lot * abs(t.entry - t.sl)


def position_r(t: Trade) -> float | None:
    """R of the whole position: P/L of every leg over the base leg's risk."""
    if not t.legs:
        return r_multiple(t.direction, t.entry, t.sl, t.exit_price)
    d, base = _dir(t.direction), _base_risk(t)
    if d is None or base is None or t.exit_price is None:  # the base leg closes at exit_price
        return None
    total = t.lot * d * (t.exit_price - t.entry)
    for leg in t.legs:
        if leg.lot is None or leg.entry is None:
            return None
        exit_ = leg.exit if leg.exit is not None else t.exit_price
        total += leg.lot * d * (exit_ - leg.entry)
    return round(total / base, 2)


def net_open_risk(t: Trade) -> float | None:
    """Risk left if every stop is hit, in R of the base leg. Negative = profit locked."""
    if not t.legs and t.sl_now is None:
        return None
    d = _dir(t.direction)
    if d is None or _risk(t.direction, t.entry, t.sl) is None:
        return None
    base_sl = t.sl_now if t.sl_now is not None else t.sl
    if not t.legs:
        return round(d * (t.entry - base_sl) / abs(t.entry - t.sl), 2)
    base = _base_risk(t)
    if base is None:
        return None
    total = t.lot * d * (t.entry - base_sl)
    for leg in t.legs:
        if leg.exit is not None:
            continue  # already closed: no open risk left on this leg
        if leg.lot is None or leg.entry is None or leg.sl is None:
            return None
        total += leg.lot * d * (leg.entry - leg.sl)
    return round(total / base, 2)


def pyramid_ok(t: Trade) -> bool | None:
    """Each added leg must be smaller than the one before (decreasing-lot pyramid)."""
    if not t.legs:
        return None
    lots = [t.lot, *(l.lot for l in t.legs)]
    if any(x is None for x in lots):
        return None
    return all(b < a for a, b in zip(lots, lots[1:]))


def auto_result(r: float | None) -> str:
    if r is None:
        return ""
    if abs(r) <= BE_THRESHOLD:
        return "BE"
    return "Win" if r > 0 else "Loss"


def recompute(t: Trade) -> Trade:
    rr = planned_rr(t.direction, t.entry, t.sl, t.tp)
    net = net_open_risk(t)
    if t.status != "Closed":
        return replace(t, planned_rr=rr, r_multiple=None, result="", net_risk_r=net)
    r = t.r_manual if t.r_manual is not None else position_r(t)
    return replace(t, planned_rr=rr, r_multiple=r, result=t.result_override or auto_result(r),
                   net_risk_r=net)


def label(t: Trade) -> str:
    if t.status != "Closed":
        return ""
    if t.result == "Loss" and t.followed_plan == "ครบ 100%":
        return "Good Loss"
    if t.result == "Win" and t.followed_plan == "ข้ามขั้นตอน":
        return "Bad Win"
    return ""


def validate(t: Trade, be_trigger: float = BE_TRIGGER_POINTS) -> tuple[list[str], list[str]]:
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

    for n, leg in zip(LEG_NUMBERS, t.legs):
        if leg.lot is None or leg.lot <= 0 or leg.entry is None:
            errors.append(f"ไม้ที่ {n}: ต้องใส่ทั้ง Lot (มากกว่า 0) และราคาเข้า")
    if t.legs and (t.lot is None or t.lot <= 0):
        errors.append("เติมไม้แล้วต้องใส่ Lot ของไม้ตั้งต้น (ไม้ที่ 1)")
    if pyramid_ok(t) is False:
        warnings.append("Lot ไม่ลดหลั่น — ไม้ที่เติมควรเล็กกว่าไม้ก่อนหน้า")
    if t.be_moved and t.be_pts is None:
        warnings.append("ขยับ BE แล้ว แต่ยังไม่ได้ใส่ระยะ (จุด) — ตรวจกฎ BE ไม่ได้")
    if t.be_moved and t.be_pts is not None and t.be_pts < be_trigger:
        warnings.append(f"ขยับ BE ก่อนครบระยะ ({t.be_pts:g} จาก {be_trigger:g} จุด)")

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
