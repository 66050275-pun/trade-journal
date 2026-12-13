# Pyramiding & BE Management Implementation Plan

> Executed inline (native). Spec: `docs/superpowers/specs/2026-12-12-trade-journal-design.md`, Addendum 2026-12-13.

**Goal:** Add the Doc's new section to the app:
- scale-in legs, with position R and net open risk computed;
- decreasing-lot and BE-trigger checks;
- the new reflection field;
- edge groups for scale-in and BE.

## Global Constraints
- All existing constraints still apply.
- New sheet columns are appended at the end. Old rows must load unchanged as "no scale-in".
- A leg's exit defaults to the trade's exit. A manual R always wins.
- 1 point = 0.01. The BE threshold defaults to 1000 and can be overridden with the optional
  secret `be_trigger_points`.

## Review Focus
1. **Old sheet rows without the new columns.** They load, R is unchanged, and they count as "ไม่เติม".
2. **A leg with a lot but no entry, or legs without a base lot.** Validation shows an error,
   with no crash and no wrong R.
3. **A Sell position with legs.** The R and net-risk signs are correct.
4. **A leg with no SL.** Net risk is blank, not a wrong number.
5. **The form keeps leg values across a page switch.** The draft covers the new keys.

### Task 1: Model and calculations
- `models.py`:
  - `Leg(lot, entry, sl, exit)` dataclass.
  - New `Trade` fields:
    - `lot`, `legs: list[Leg]` (max 3), `sl_now`, `be_moved: bool`, `be_pts`, `net_risk_r`, `scale_review`.
  - New columns appended to `TRADE_COLUMNS`.
  - `to_row` / `from_record` map the leg columns. `be_moved` is truthy for ใช่/yes/true/1/y.
  - `MISSED_RULES` gets "Lot ลดหลั่น" and "ขยับ BE ตามกฎ".
  - `POINT = 0.01`, `BE_TRIGGER_POINTS = 1000`.
- `calc.py`:
  - `position_r(t) -> float|None`
  - `net_open_risk(t) -> float|None`
  - `pyramid_ok(t) -> bool|None` (None when there are no legs)
  - `recompute` sets `r_multiple` via `position_r` and sets `net_risk_r`.
  - `validate(t, be_trigger=BE_TRIGGER_POINTS)` adds the leg errors and the pyramid/BE warnings.
- Tests:
  - round trip with legs;
  - an old record without the new columns;
  - Buy and Sell position R with mixed exits;
  - net risk: BE base gives 0 for the base leg, a leg without SL gives None, locked profit is negative;
  - pyramid_ok;
  - validate errors and warnings.

### Task 2: Stats
- `edge_breakdown` adds the groups "เติมไม้" (เติม/ไม่เติม) and "ขยับ BE" (ขยับ/ไม่ขยับ).
- Test it.

### Task 3: UI and demo
- Form:
  - a new expander with keys `f_lot`, `f_scale_in`, `f_leg{n}_{lot,entry,sl,exit}`, `f_sl_now`,
    `f_be_moved`, `f_be_pts`, `f_scale_review`;
  - a live pyramid status and a Net Open Risk metric.
- `WIDGET_KEYS` picks up the new keys automatically through `_state_from_trade`.
- List details show the legs and BE.
- The demo includes some scale-in trades.
- Tests:
  - AppTest: enter a scaled trade, save it, check R and net risk;
  - the page-switch draft keeps leg values.
