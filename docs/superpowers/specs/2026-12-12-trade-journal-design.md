# Trade Journal micro-app — design

Date: 2026-12-12 · Status: draft for owner approval

## 1. Intent and why

The owner trades XAUUSD by hand (SMC structure + Gold Futures (GC) volume + VWAP)
and is preparing for a prop-firm challenge. Their Google Doc "Trading Journal
Template - XAUUSD (SMC + Volume + VWAP)" defines what to record per trade and a
weekly summary table. The point is to measure the edge of one fixed rule set over
a sample (the doc's "first 30 trades" rule), in R-multiples rather than money, and
to separate a *Good Loss* (followed the plan, lost) from a *Bad Win* (broke the
plan, won).

The app replaces filling the doc by hand. It is **the owner's personal journal,
entirely separate from the EA / AI trading project** (no shared code, data or repo).

The owner's key requirement: **record from any device (phone or computer) and see
the same data on every other device.**

## 2. Goals

- A form that follows the doc's trade template section by section, usable on a phone.
- Data stored in a private Google Sheet, so it syncs across devices and stays readable
  in the Google Sheets app even if the web app is down.
- Automatic numbers: day of week, planned R:R, R-multiple from the exit price, the
  Win/Loss/BE result, the Good Loss / Bad Win label, and the weekly summary table.
- Progress toward the 30-trade sample, counted per rule set.
- A monthly calendar showing net R per day (added by owner request).
- Review views for the weekend routine: losing trades, off-plan trades, and which
  sessions and checklist items go with better R.

## 3. Non-goals

- No connection to MT5, a broker, TradingView or the EA project. Everything is
  entered by hand.
- No money P/L, lot sizes or account balance; results are in R (the doc says so).
- No image uploads. Screenshots are TradingView Snapshot links, as the doc recommends.
- No multi-user support. There is one owner.
- No AI features.

## 4. Anti-goals (would be a failure even if it works)

- Trade data that is readable by anyone who has the link, or that lives in a public repo.
- Journal entries lost after the app restarts or redeploys.
- A form so long or fiddly on a phone that the owner stops journalling.
- Any secret (the Google credential or the app password) committed to git or
  shown on screen.

## 5. Constraints

- **Hosting:** Streamlit Community Cloud (streamlit.app), deployed from the
  **private** GitHub repo `66050275-pun/trade-journal` (branch `main`, entry file
  `streamlit_app.py`). The app's sharing is set to "only specific people", with the
  owner's email.
  - The owner's other app (the EA demo) is public, so the account's private-app
    slot should be free.
  - If Community Cloud still refuses a private app, deploy it as public. The repo
    stays private, and the `app_password` secret becomes required. `SETUP.md`
    documents both paths.
- **No import:** the Google Doc is an empty template (its weekly table has no
  rows), so there is no history to bring over and the 30-trade count starts at 0.
- **Storage:** one Google Sheet owned by the owner, accessed through a Google
  Cloud **service account**. The owner shares the sheet with the service account's
  email as Editor.
- **Secrets:** pasted by the owner into the app's Streamlit "Secrets" box, never by
  Claude and never in git:
  ```toml
  app_password = "..."
  sheet_url = "https://docs.google.com/spreadsheets/d/..."
  [gcp_service_account]
  # the fields of the service-account JSON key
  ```
- **Language:** Thai UI, keeping the doc's English trading terms (BOS, CHoCH, OB,
  FVG, VWAP, R:R…).
- **Time zone:** Asia/Bangkok for dates and weeks. Weeks are Monday–Sunday
  (ISO weeks).
- Python 3.12, `streamlit`, `gspread`, `google-auth`, `pandas`, `altair`.

## 6. Approaches considered (storage)

| Option | Trade-off | Decision |
|---|---|---|
| **Google Sheet via service account** | One ~10-minute Google Cloud setup; data visible and editable in Sheets on any device; free; easy backup | **Chosen by owner** |
| Free cloud Postgres (e.g. Neon) | Simple connection string, real DB; data hard to see outside the app; a new vendor | Rejected |
| CSV/JSON file in a private GitHub repo | Uses existing GitHub; conflicts when two devices write; token handling clumsy | Rejected |

All three needed a storage credential in Streamlit Secrets. The owner pastes it themselves.

## 7. What the owner sees

Access: the Streamlit sharing allow-list is the main lock. streamlit.app keeps
the owner signed in on each device, so there is no re-typing on a phone after
the app reconnects. `app_password` is **optional**: if that secret is set, a
password screen appears once per browser session. It exists as the fallback for
the case where the account cannot host a private app and the app must be public
(see §5). If the other secrets are missing, the app shows a setup page in Thai
(pointing to `SETUP.md`) instead of an error.

Losing typed data: a Streamlit session resets on a full page reload. The form is
split into sections, and a failed save keeps the values in session state. A
reload mid-entry loses the draft; this is accepted for v1.

Navigation: four pages in the sidebar (or the top on phones).

### 7.1 "จดไม้ใหม่ / แก้ไข" (new or edit a trade)

One form, sections in the doc's order. Each section is a collapsible group
(`st.expander`); the first is open.

1. **ข้อมูลทั่วไป**
   - Date and time of entry (defaults to now, Bangkok). The day of week is shown automatically.
   - Symbol: XAUUSD by default, editable. The note "อ้างอิง GC" is shown.
   - Session: one of Asia / London Open / NY Open / London-NY Overlap (radio).
   - High-impact news: free text, with a "ไม่มี" checkbox.
   - Direction: Buy / Sell.
   - Rule set: text, defaults to the last one used, e.g. `v1`.
2. **Pre-Trade Checklist**
   - HTF Bias (H4/H1): Bullish / Bearish / Range (radio).
   - POI: multi-select BOS/CHoCH, Order Block, FVG, Liquidity Sweep.
   - Premium/Discount: Buy in Discount / Sell in Premium (multi-select of the two
     doc options). The app warns if the zone doesn't match the direction.
   - VWAP: multi-select, Above VWAP (look for Buy) / Below VWAP (look for Sell) /
     Retest of VWAP or SD band.
   - Volume (GC): multi-select, Stopping volume/Absorption at sweep / Breakout
     volume / Low-volume pullback.
3. **Execution & Risk**
   - Risk % (default from last trade, e.g. 0.5 or 1).
   - Entry, SL with SL reason, TP with TP reason.
   - The app computes the planned R:R live as `|TP−Entry| / |Entry−SL|`. It
     validates that SL and TP sit on the correct sides of entry for the direction.
4. **Outcome** (can be left empty while the trade is open)
   - Status: Open / Closed.
   - Exit price. The app computes R = `(Exit−Entry)/(Entry−SL)` for Buy and the
     mirror for Sell, rounded to 2 dp.
   - A "กำหนด R เอง" override for partial closes / scaling. Manual R wins when set.
   - Result: auto from R (|R| ≤ 0.1 → BE, > 0 → Win, < 0 → Loss), with an override.
   - Before / After TradingView links (validated as URLs, shown as clickable links).
5. **Post-Trade Reflection**
   - Followed plan: "ครบ 100%" / "ข้ามขั้นตอน". If skipped, a multi-select of
     missed rules plus free text.
   - Emotions: multi-select of nิ่ง/มั่นใจ, ลังเล, FOMO, ขยับ SL หนี, กลัว, โลภ, plus a free note.
   - Key takeaway: text area.

Buttons: **บันทึก** (save). On success the app shows a confirmation with the
computed R:R/R and clears the form. When editing, the buttons are **บันทึกการแก้ไข**
and **ลบ** (delete, with a confirmation).

Missed-rule list (my call, editable later in one constant): HTF Bias, POI/โครงสร้าง,
Premium/Discount, VWAP, Volume ยืนยัน, Risk % ตามแผน, SL/TP ตามแผน, เลี่ยงข่าว,
เข้าก่อนสัญญาณ, ถือเกินแผน.

### 7.2 "รายการไม้" (trade list)

- A compact table, newest first: date, session, direction, planned R:R, R, result,
  label (Good Loss / Bad Win / —), followed plan.
- Filters: date range, rule set, session, result, "only Open", "only off-plan",
  "only losses". The last two match the doc's weekend review.
- Selecting a row shows its full details and an **แก้ไข** (edit) button that opens it in the form.
- Open trades are highlighted so the owner remembers to close them.
- **ดาวน์โหลด CSV** of the filtered rows.

### 7.3 "สรุปผล" (summary)

- **30-trade progress** for the selected rule set: "x / 30 ไม้ที่ปิดแล้ว".
- **Weekly table**, exactly the doc's columns: สัปดาห์ (ISO week with its date
  range), จำนวนไม้, Win Rate %, Avg Win (R), Avg Loss (R), Net R, กฎที่ทำพลาดบ่อยที่สุด
  (the most frequent missed rule that week), แนวทางปรับปรุงสัปดาห์หน้า.
  - The last column is editable in place and saved to the sheet.
  - Counts use closed trades only. BE counts as a trade but not as a win;
    Win Rate = wins / closed.
- **Overall cards:** closed trades, win rate, average R, expectancy (= mean R),
  net R, max drawdown in R, Good Loss count, Bad Win count, % on-plan.
- **Equity curve:** cumulative R over closed trades (Altair line).
- **Edge breakdown:** average R and count grouped by session, by each checklist item
  present, by HTF bias, and on-plan vs off-plan. Groups with fewer than 5 trades are
  marked "ข้อมูลน้อย" (low data).
- Filters: rule set, date range.

### 7.4 "ปฏิทิน" (monthly calendar, added by owner request)

- A month grid, Monday to Sunday, with ◀ / ▶ buttons and a month picker.
  It opens on the current month (Bangkok time).
- Each day cell shows:
  - the day number;
  - the day's **net R** (closed trades, grouped by entry date). The cell is
    green when net R > 0, red when < 0, and grey for BE;
  - the number of trades;
  - a small marker if the day has open trades.
  - Days with no trades stay blank.
- An 8th column shows **each week's net R and trade count**, matching the weekly
  table.
- Above the grid: the month's totals (trades, win rate, net R, best day, worst day).
- Tapping or selecting a day lists that day's trades underneath (same rows as
  "รายการไม้", with the edit button).
- Filter: rule set ("ทั้งหมด" = all, by default).
- Phone: the grid stays 7+1 columns, with small text (day number + R only, the
  count goes under it). No horizontal scroll at 360 px width. The builder renders
  it as an HTML/CSS grid, and the day list is chosen with a select box below the grid.

## 8. Rules the app applies

- **Good Loss:** closed, Result = Loss, followed plan = 100%.
- **Bad Win:** closed, Result = Win, followed plan = skipped.
- A trade with Status = Closed needs an R (from the exit price or manual).
- Validation blocks saving if entry, SL or TP is missing or on the wrong side. It
  warns, but does not block, when planned R:R < 1.

## 9. Data layout in the Google Sheet

The app creates the worksheets and the header row on first run if they are missing.

**`trades`**: one row per trade.
- id (uuid4), created_at, updated_at
- trade_time (ISO, Bangkok), symbol, session, news, direction, rule_set
- htf_bias, poi (`;`-joined), zone, vwap, volume
- risk_pct, entry, sl, sl_reason, tp, tp_reason, planned_rr
- status, exit_price, r_manual, r_multiple, result
- link_before, link_after
- followed_plan, missed_rules, missed_note, emotions, emotion_note, takeaway

Multi-selects are stored as `;`-joined text so the sheet stays readable by a person.

**`weekly_notes`**: iso_week (e.g. `2026-W50`), improvement, updated_at.

**Hand edits in Google Sheets** (tolerated, not the main path):
- The store finds columns by header name, not position.
- On every read it recomputes planned_rr, r_multiple (when there is no manual R)
  and result from the raw prices, so edited prices never leave stale numbers.
- A row typed in by hand without an `id` gets one, plus `updated_at`, on the next load.
- Unparseable cells are shown as blank with a warning, and never crash the app.

**Writes:**
- A new trade is an append.
- An edit finds the row by `id`, then updates that row's range.
- A delete removes the row.
- Reads are cached for 30 s, and the cache is cleared after every write.
- Before an edit, the app re-reads the row's `updated_at`. If it changed since the
  form was opened (edited on another device), the app refuses and asks the owner to reload.

## 10. Code shape

- `streamlit_app.py` holds the entry point and the auth gate.
- `journal/models.py` holds the trade record, field lists and option lists.
- `journal/calc.py` holds the pure functions: R:R, R, result, labels, weekly table,
  stats, drawdown and edge breakdown. Fully unit-tested.
- `journal/store.py` holds a `Store` protocol, `SheetStore` (gspread) and
  `MemoryStore` (tests / local demo without secrets via `--demo`).
- `journal/ui_*.py` holds the four pages.
- Tests run with `pytest`. A GitHub Actions workflow runs the tests on every push.
- `SETUP.md` (Thai) is a click-by-click guide:
  1. Create a Google Cloud project.
  2. Enable the Sheets + Drive APIs.
  3. Create a service account and its JSON key.
  4. Create the sheet and share it with the service-account email.
  5. Deploy on streamlit.app from the private repo.
  6. Paste the secrets.
  7. Set the sharing to only the owner's email.
- `README.md` gives a short overview.

## 11. Left to the builder

- Exact widget choices and layout polish within the sections above. Phone use is
  the priority: single column, no wide tables without horizontal scroll.
- Chart styling.
- How gspread errors are surfaced. The minimum is a clear Thai message plus a retry
  button, and a form never loses typed data on a failed save: keep it in session state.

## 12. Calls made by Claude (owner may change)

- Rule-set field + 30-trade counter per rule set.
- BE threshold |R| ≤ 0.1.
- Missed-rule option list (§7.1).
- Emotion option list.
- ISO weeks, Monday start, Bangkok time.
- Streamlit allow-list as the main lock; app password optional, required only if
  the app has to be public.
- Edit-conflict check via `updated_at`.
- Weeks, drawdown order and the equity curve go by entry time, since no close time
  is recorded.
- A manual Result override wins over the auto result. Ties for "most-missed rule"
  show both rules.
- Hand edits in the sheet are tolerated: recompute on read, assign missing ids.
- The calendar groups trades by entry date (no close time is recorded). BE days are grey.

---

## Addendum 2026-12-13 — Pyramiding & SL/BE management

**Why:** The owner added a section to the Google Doc called "การบริหารออเดอร์และการเติมไม้
(Pyramiding & SL/BE Management)". It covers four things:
- the decreasing-lot pyramid;
- a scale-in log of legs and lots;
- a breakeven trigger: move SL to BE once price has run ≥ 1,000 points;
- net open risk after adding legs and moving to BE.

The reflection section also gains "ประสิทธิภาพการเติมไม้และขยับ BE". The owner wants to see
whether pyramiding and early BE help their edge. Approved design ("ใช้ดีไซน์ของผม"). This
replaces the earlier non-goal "no lot sizes": lots are now recorded. Money P/L is still not.

**Approaches considered:**
- **(a) Log only.** Free text and checkboxes exactly as in the Doc, with R entered by hand.
- **(b) Structured legs plus computed R, checks and net risk.** **Chosen by owner.**

**Data:**
- `lot`: the base leg's lot.
- Up to 3 added legs (legs 2–4), each with `lot`, `entry`, an optional current `sl` and an
  optional own `exit`.
  - A leg with no exit uses the trade's exit price. *(My call: this supports both closing
    all legs together and closing them separately.)*
- `sl_now`: the base leg's current SL, e.g. moved to BE. Blank means the original SL.
- `be_moved` (yes/blank) and `be_pts`: the actual distance in points when SL was moved.
  1 point = 0.01 for XAUUSD.
- `scale_review`: free text.
- `net_risk_r`: computed.

**Sheet columns:** appended at the end of `trades`: `lot`, `leg{2,3,4}_{lot,entry,sl,exit}`, `sl_now`,
`be_moved`, `be_pts`, `net_risk_r`, `scale_review`. Existing rows read as "no scale-in".

**Rules:**
- **Position R** = Σ lotᵢ·dir·(exitᵢ − entryᵢ) ÷ (lot₁·|entry₁ − sl₁|). It falls back to the
  single-leg formula when there are no legs. A manual R still wins. Legs need a base `lot`.
- **Net open risk (R)** = Σ lotᵢ·dir·(entryᵢ − slᵢ) ÷ base risk.
  - The base leg uses `sl_now`, or `sl` if `sl_now` is blank.
  - A value below 0 means profit is locked in.
  - It is blank when there are no legs and no `sl_now`, or when any leg lacks an SL.
- **Decreasing lots:** each leg's lot must be smaller than the previous leg's. Otherwise
  there is a warning. "Lot ลดหลั่น" is added to the missed-rule options.
- **BE trigger:** if `be_moved` is set and `be_pts` < 1,000, the app warns "ขยับ BE ก่อนครบระยะ".
  - The threshold comes from the optional secret `be_trigger_points` (default 1000).
  - "ขยับ BE ตามกฎ" is added to the missed-rule options.
- **Validation:** a leg with any value needs both lot and entry.

**UI:**
- The form gets a new expander "การบริหารออเดอร์ (เติมไม้ / BE)" after Execution & Risk. It holds:
  - the base lot;
  - a "เติมไม้" toggle that reveals rows for legs 2–4;
  - SL now, the BE checkbox and BE points;
  - a live pyramid status and a Net Open Risk metric.
- Reflection gets "ประสิทธิภาพการเติมไม้และขยับ BE".
- The trade details show the legs and BE.
- The summary's edge table gets two groups: "เติมไม้" (เติม / ไม่เติม) and "ขยับ BE" (ขยับ / ไม่ขยับ).
