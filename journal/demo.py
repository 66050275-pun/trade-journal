"""Deterministic sample trades for demo mode."""

from __future__ import annotations

import random
from datetime import datetime, timedelta

from .calc import recompute
from .models import (EMOTIONS, Leg, HTF_BIAS, MISSED_RULES, POI_OPTIONS, SESSIONS, TZ,
                     VOLUME_OPTIONS, Trade)


def sample_trades(n: int = 40, seed: int = 7) -> list[Trade]:
    rng = random.Random(seed)
    today = datetime.now(TZ).replace(tzinfo=None, hour=0, minute=0, second=0, microsecond=0)
    start = today - timedelta(weeks=8)
    trades = []
    for i in range(n):
        when = start + timedelta(days=rng.randrange(0, 56), hours=rng.choice([8, 14, 19, 21]),
                                 minutes=rng.choice([0, 15, 30, 45]))
        direction = rng.choice(["Buy", "Sell"])
        entry = round(2300 + rng.uniform(-60, 60), 1)
        risk = round(rng.uniform(3, 8), 1)
        rr = rng.choice([1.5, 2, 2.5, 3])
        sign = 1 if direction == "Buy" else -1
        sl, tp = entry - sign * risk, entry + sign * risk * rr
        is_open = i >= n - 2
        outcome = rng.random()
        r_hit = rr if outcome < 0.45 else (-1.0 if outcome < 0.9 else 0.0)
        off_plan = rng.random() < 0.2
        scaled = not is_open and rng.random() < 0.3
        legs = []
        if scaled:
            step = risk * 0.6
            stopped = r_hit < 0  # base stopped at BE, each added leg at its own SL
            sl2, sl3 = round(entry, 1), round(entry + sign * step, 1)
            legs = [Leg(0.05, round(entry + sign * step, 1), sl2, sl2 if stopped else None),
                    Leg(0.03 if rng.random() < 0.8 else 0.06, round(entry + sign * 2 * step, 1),
                        sl3, sl3 if stopped else None)]
            if stopped:
                r_hit = 0.0
        trades.append(recompute(Trade(
            id=f"demo{i:03d}", created_at="", updated_at=f"demo-{i}",
            trade_time=(today - timedelta(hours=2 - i + n)) if is_open else when,
            session=rng.choice(SESSIONS), direction=direction, rule_set="v1",
            htf_bias=rng.choice(HTF_BIAS), poi=rng.sample(POI_OPTIONS, rng.randint(1, 2)),
            zone=["ซื้อในโซน Discount" if direction == "Buy" else "ขายในโซน Premium"],
            vwap=[], volume=[rng.choice(VOLUME_OPTIONS)], risk_pct=1.0,
            entry=entry, sl=round(sl, 1), tp=round(tp, 1),
            status="Open" if is_open else "Closed",
            exit_price=None if is_open else round(entry + sign * risk * r_hit, 1),
            followed_plan="ข้ามขั้นตอน" if off_plan else "ครบ 100%",
            missed_rules=[rng.choice(MISSED_RULES)] if off_plan else [],
            emotions=[rng.choice(EMOTIONS)], takeaway="ตัวอย่าง",
            lot=0.10, legs=legs, sl_now=round(entry, 1) if scaled else None,
            be_moved=scaled, be_pts=float(rng.choice([800, 1000, 1200, 1500])) if scaled else None,
        )))
    return trades
