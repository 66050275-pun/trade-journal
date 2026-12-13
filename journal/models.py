"""Trade record, option lists and sheet (de)serialisation."""

from __future__ import annotations

from dataclasses import dataclass, field, fields
from datetime import datetime
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Asia/Bangkok")
TIME_FMT = "%Y-%m-%d %H:%M"

SESSIONS = ("Asia", "London Open", "NY Open", "London/NY Overlap")
DIRECTIONS = ("Buy", "Sell")
HTF_BIAS = ("Bullish", "Bearish", "Range")
POI_OPTIONS = ("BOS / CHoCH", "Order Block (OB)", "Fair Value Gap (FVG)", "Liquidity Sweep")
ZONE_OPTIONS = ("ซื้อในโซน Discount", "ขายในโซน Premium")
VWAP_OPTIONS = ("เหนือ VWAP (มอง Buy)", "ใต้ VWAP (มอง Sell)", "รีเทสต์ VWAP / SD Band")
VOLUME_OPTIONS = ("Stopping Volume / Absorption", "Breakout Volume", "Low Volume Pullback")
STATUSES = ("Open", "Closed")
RESULTS = ("Win", "Loss", "BE")
FOLLOWED = ("ครบ 100%", "ข้ามขั้นตอน")
MISSED_RULES = (
    "HTF Bias", "POI/โครงสร้าง", "Premium/Discount", "VWAP", "Volume ยืนยัน",
    "Risk % ตามแผน", "SL/TP ตามแผน", "เลี่ยงข่าว", "เข้าก่อนสัญญาณ", "ถือเกินแผน",
    "Lot ลดหลั่น", "ขยับ BE ตามกฎ",
)
POINT = 0.01  # XAUUSD: 1 point = 0.01 in price
BE_TRIGGER_POINTS = 1000
LEG_NUMBERS = (2, 3, 4)
LEG_PARTS = ("lot", "entry", "sl", "exit")
LEG_COLUMNS = tuple(f"leg{n}_{p}" for n in LEG_NUMBERS for p in LEG_PARTS)
TRUTHY = frozenset({"ใช่", "yes", "true", "1", "y"})
EMOTIONS = ("นิ่ง/มั่นใจ", "ลังเล", "FOMO", "ขยับ SL หนี", "กลัว", "โลภ")

TRADE_COLUMNS = (
    "id", "created_at", "updated_at",
    "trade_time", "symbol", "session", "news", "direction", "rule_set",
    "htf_bias", "poi", "zone", "vwap", "volume",
    "risk_pct", "entry", "sl", "sl_reason", "tp", "tp_reason", "planned_rr",
    "status", "exit_price", "r_manual", "r_multiple", "result", "result_override",
    "link_before", "link_after",
    "followed_plan", "missed_rules", "missed_note", "emotions", "emotion_note", "takeaway",
    # Pyramiding & BE management (addendum 2026-12-13) — appended so old sheets keep working
    "lot", *LEG_COLUMNS, "sl_now", "be_moved", "be_pts", "net_risk_r", "scale_review",
)
WEEKLY_NOTE_COLUMNS = ("iso_week", "improvement", "updated_at")

STATUS_ALIASES = {"open": "Open", "เปิด": "Open", "ยังเปิดอยู่": "Open",
                  "closed": "Closed", "close": "Closed", "ปิด": "Closed", "ปิดแล้ว": "Closed"}
DIRECTION_ALIASES = {"buy": "Buy", "long": "Buy", "sell": "Sell", "short": "Sell"}
RESULT_ALIASES = {"win": "Win", "loss": "Loss", "be": "BE", "breakeven": "BE"}

FLOAT_FIELDS = frozenset(
    {"risk_pct", "entry", "sl", "tp", "planned_rr", "exit_price", "r_manual", "r_multiple",
     "lot", "sl_now", "be_pts", "net_risk_r", *LEG_COLUMNS}
)
LIST_FIELDS = frozenset({"poi", "zone", "vwap", "volume", "missed_rules", "emotions"})


def parse_float(s: str | None) -> float | None:
    """Parse a sheet cell into a float; tolerate spaces and thousands commas."""
    if s is None:
        return None
    text = str(s).strip().replace(",", "").replace(" ", "")
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def parse_time(s: str | None) -> datetime | None:
    text = (s or "").strip()
    if not text:
        return None
    for fmt in (TIME_FMT, "%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d",
                "%d/%m/%Y %H:%M", "%d/%m/%Y %H:%M:%S", "%d/%m/%Y"):
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    return None


def format_float(x: float | None) -> str:
    if x is None:
        return ""
    return f"{x:g}" if abs(x) < 1e15 else str(x)


def _split(s: str) -> list[str]:
    return [p.strip() for p in (s or "").split(";") if p.strip()]


@dataclass
class Leg:
    """An added (scale-in) leg. sl/exit are optional; exit None = closed at the trade's exit."""

    lot: float | None = None
    entry: float | None = None
    sl: float | None = None
    exit: float | None = None


def trim_legs(legs: list[Leg]) -> list[Leg]:
    """Drop trailing empty legs; keep an empty leg inside a gap so leg numbers stay put."""
    legs = list(legs)
    while legs and legs[-1] == Leg():
        legs.pop()
    return legs


@dataclass
class Trade:
    id: str = ""
    created_at: str = ""
    updated_at: str = ""
    trade_time: datetime | None = None
    symbol: str = "XAUUSD"
    session: str = ""
    news: str = ""
    direction: str = ""
    rule_set: str = ""
    htf_bias: str = ""
    poi: list[str] = field(default_factory=list)
    zone: list[str] = field(default_factory=list)
    vwap: list[str] = field(default_factory=list)
    volume: list[str] = field(default_factory=list)
    risk_pct: float | None = None
    entry: float | None = None
    sl: float | None = None
    sl_reason: str = ""
    tp: float | None = None
    tp_reason: str = ""
    planned_rr: float | None = None
    status: str = "Open"
    exit_price: float | None = None
    r_manual: float | None = None
    r_multiple: float | None = None
    result: str = ""
    result_override: str = ""
    link_before: str = ""
    link_after: str = ""
    followed_plan: str = ""
    missed_rules: list[str] = field(default_factory=list)
    missed_note: str = ""
    emotions: list[str] = field(default_factory=list)
    emotion_note: str = ""
    takeaway: str = ""
    lot: float | None = None
    legs: list[Leg] = field(default_factory=list)
    sl_now: float | None = None
    be_moved: bool = False
    be_pts: float | None = None
    net_risk_r: float | None = None
    scale_review: str = ""

    def _cell(self, name: str):
        if name in LEG_COLUMNS:
            n, part = name[3:].split("_")
            i = LEG_NUMBERS.index(int(n))
            return getattr(self.legs[i], part) if i < len(self.legs) else None
        return getattr(self, name)

    def to_row(self) -> list[str]:
        out: list[str] = []
        for name in TRADE_COLUMNS:
            value = self._cell(name)
            if name == "be_moved":
                out.append("ใช่" if value else "")
            elif name == "trade_time":
                out.append(value.strftime(TIME_FMT) if value else "")
            elif name in FLOAT_FIELDS:
                out.append(format_float(value))
            elif name in LIST_FIELDS:
                out.append(";".join(value))
            else:
                out.append(str(value or ""))
        return out

    @classmethod
    def from_record(cls, rec: dict[str, str]) -> tuple["Trade", list[str]]:
        """Build a Trade from a header->cell mapping. Never raises on bad cells."""
        kwargs: dict = {}
        warnings: list[str] = []
        known = {f.name for f in fields(cls)} | set(LEG_COLUMNS)
        for name in TRADE_COLUMNS:
            if name not in rec or name not in known:
                continue
            raw = "" if rec[name] is None else str(rec[name])
            if name == "be_moved":
                kwargs[name] = raw.strip().lower() in TRUTHY
            elif name == "trade_time":
                value = parse_time(raw)
                if value is None and raw.strip():
                    warnings.append(f"อ่านค่า trade_time ไม่ได้: '{raw}'")
                kwargs[name] = value
            elif name in FLOAT_FIELDS:
                value = parse_float(raw)
                if value is None and raw.strip():
                    warnings.append(f"อ่านค่า {name} ไม่ได้: '{raw}'")
                kwargs[name] = value
            elif name in LIST_FIELDS:
                kwargs[name] = _split(raw)
            else:
                kwargs[name] = raw.strip()
        kwargs["legs"] = trim_legs(
            [Leg(**{p: kwargs.pop(f"leg{n}_{p}", None) for p in LEG_PARTS}) for n in LEG_NUMBERS])
        if "symbol" in kwargs and not kwargs["symbol"]:
            kwargs["symbol"] = "XAUUSD"
        for name, aliases, fallback in (("status", STATUS_ALIASES, "Open"),
                                        ("direction", DIRECTION_ALIASES, ""),
                                        ("result_override", RESULT_ALIASES, "")):
            if name not in kwargs or not kwargs[name]:
                continue
            value = aliases.get(kwargs[name].strip().lower())
            if value is None:
                warnings.append(f"ไม่รู้จักค่า {name}: '{kwargs[name]}'")
                value = fallback
            kwargs[name] = value
        return cls(**kwargs), warnings
