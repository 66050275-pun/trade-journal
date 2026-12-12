# Trade Journal Micro-app Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A Streamlit app for journalling XAUUSD trades by hand. It stores trades in a
private Google Sheet and adds automatic R maths, a weekly summary, edge stats and a
monthly calendar.

**Architecture:**
- Pure domain logic sits in `journal/` and is fully unit-tested:
  - `models.py`: records and option lists.
  - `calc.py`: per-trade maths and validation.
  - `stats.py`: aggregates and the calendar month.
- Storage sits behind a small `Store` protocol, with two implementations:
  - `SheetStore`: gspread, with header-name column mapping and a 30 s read cache.
  - `MemoryStore`: tests and demo.
- The Streamlit UI is four page functions wired through `st.navigation`, behind an
  auth/setup gate.

**Tech Stack:** Python ≥3.12, streamlit 1.67, gspread 6.2, google-auth 2.x, pandas,
altair, pytest.

**Spec:** `docs/superpowers/specs/2026-12-12-trade-journal-design.md`

## Global Constraints

- Repo `66050275-pun/trade-journal` (private). The entry file is `streamlit_app.py`.
  Deploy from `main`.
- No secret in git or on screen. Secrets come only from `st.secrets`:
  - `sheet_url`;
  - `[gcp_service_account]`;
  - optional `app_password`.
- UI text is Thai, keeping the doc's English trading terms.
- Time zone is `Asia/Bangkok`. `trade_time` is stored as `"YYYY-MM-DD HH:MM"`
  local time. Weeks are ISO (Monday start), labelled `"YYYY-Www"`.
- BE threshold: `abs(R) <= 0.1` gives `"BE"`.
- Multi-select values are stored `;`-joined. Floats are written with `.` as the
  decimal separator.
- The worksheets are `trades` and `weekly_notes`. The app creates them, with their
  header rows, if missing.
- Read cache 30 s, cleared after every write.
- The edit is refused if the row's `updated_at` changed since the form was opened.
- Groups with fewer than 5 trades are flagged `"ข้อมูลน้อย"`.
- Phone first: one column, and the calendar has no horizontal scroll at 360 px.
- Commit trailer lines:
  `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>` and
  `Claude-Session: https://claude.ai/code/session_01TSFC2B5pDJgzHMKoNZsrvt`.

## Review Focus

1. **Entry equal to SL (zero risk), or a missing price.** R:R and R are `None`, the
   form shows a validation error, and nothing raises ZeroDivisionError. Owned by Task 2.
2. **A hand-edited sheet cell** such as `"2,350.5"`, `"abc"`, a blank id or a
   reordered column. The row still loads: the number is parsed or blanked with a
   warning, the id is assigned, and nothing crashes. Owned by Tasks 1 and 4.
3. **An empty sheet, or a month or week with no trades.** Every page renders an
   empty state; no KeyError or empty-DataFrame crash. Owned by Tasks 3 and 6–8.
4. **Week and month boundaries in Bangkok time.**
   - A trade on Sunday 23:30 belongs to that ISO week.
   - A trade on 31 Dec belongs to Dec, even when its ISO week is the next year's W01.
   - Owned by Task 3.
5. **A Google API failure on save.** The form keeps the typed values in session
   state, a Thai error appears, and a retry is possible. Owned by Tasks 4 and 6.

---

## File Structure

```
streamlit_app.py            entry: from journal.app import main; main()
journal/__init__.py
journal/models.py           option lists, column lists, Trade dataclass, row (de)serialise
journal/calc.py             planned_rr, r_multiple, auto_result, recompute, label, validate
journal/stats.py            frame, iso_week, weekly_table, overall, equity, drawdown, edge, month_view, progress
journal/store.py            Store protocol, MemoryStore, SheetStore, open_sheet_store, errors
journal/demo.py             sample_trades() for demo mode
journal/app.py              main(): gate, store selection, st.navigation
journal/ui_form.py          page "จดไม้ใหม่ / แก้ไข"
journal/ui_list.py          page "รายการไม้" (+ trade_table helper reused by calendar)
journal/ui_summary.py       page "สรุปผล"
journal/ui_calendar.py      page "ปฏิทิน" + render_month_html()
tests/...                   one test module per journal module, plus test_app_smoke.py
requirements.txt, pyproject.toml (pytest config), .github/workflows/tests.yml
.streamlit/config.toml, .gitignore (ignores .streamlit/secrets.toml)
SETUP.md (Thai), README.md
```

---

### Task 1: Project scaffold + models

**Files:**
- Create: `requirements.txt`, `pyproject.toml`, `.gitignore`, `.streamlit/config.toml`,
  `.github/workflows/tests.yml`, `journal/__init__.py`, `journal/models.py`
- Test: `tests/test_models.py`

**Interfaces:**
- Produces, in `journal.models`:
  - Option tuples:
    - `SESSIONS = ("Asia","London Open","NY Open","London/NY Overlap")`
    - `DIRECTIONS = ("Buy","Sell")`
    - `HTF_BIAS = ("Bullish","Bearish","Range")`
    - `POI_OPTIONS = ("BOS / CHoCH","Order Block (OB)","Fair Value Gap (FVG)","Liquidity Sweep")`
    - `ZONE_OPTIONS = ("ซื้อในโซน Discount","ขายในโซน Premium")`
    - `VWAP_OPTIONS = ("เหนือ VWAP (มอง Buy)","ใต้ VWAP (มอง Sell)","รีเทสต์ VWAP / SD Band")`
    - `VOLUME_OPTIONS = ("Stopping Volume / Absorption","Breakout Volume","Low Volume Pullback")`
    - `STATUSES = ("Open","Closed")`
    - `RESULTS = ("Win","Loss","BE")`
    - `FOLLOWED = ("ครบ 100%","ข้ามขั้นตอน")`
    - `MISSED_RULES = ("HTF Bias","POI/โครงสร้าง","Premium/Discount","VWAP","Volume ยืนยัน","Risk % ตามแผน","SL/TP ตามแผน","เลี่ยงข่าว","เข้าก่อนสัญญาณ","ถือเกินแผน")`
    - `EMOTIONS = ("นิ่ง/มั่นใจ","ลังเล","FOMO","ขยับ SL หนี","กลัว","โลภ")`
    - `TZ = ZoneInfo("Asia/Bangkok")`
  - `TRADE_COLUMNS`: the tuple from the spec §9, in that order, plus
    `result_override` right after `result`. It holds an empty string for auto, or
    one of RESULTS for a manual override.
  - `WEEKLY_NOTE_COLUMNS = ("iso_week","improvement","updated_at")`.
  - `@dataclass class Trade` with one field per column:
    - str fields default `""`;
    - `entry, sl, tp, exit_price, r_manual, risk_pct, planned_rr, r_multiple` are
      `float | None`;
    - `poi, zone, vwap, volume, missed_rules, emotions` are `list[str]`;
    - `trade_time: datetime` (naive, Bangkok).
  - `Trade.to_row(self) -> list[str]`: values in `TRADE_COLUMNS` order.
  - `Trade.from_record(rec: dict[str, str]) -> tuple[Trade, list[str]]`: builds a Trade
    from a header→cell dict and returns warnings in Thai.
  - `parse_float(s: str) -> float | None`: raises nothing; strips spaces and `,`
    thousands separators.
  - `parse_time(s: str) -> datetime | None`.

- [ ] **Step 1: Scaffold.**
  - `requirements.txt`: `streamlit==1.67.0`, `gspread>=6.2,<7`, `google-auth>=2.30`,
    `pandas>=2.2`, `altair>=5.4`.
  - `pyproject.toml`: `[tool.pytest.ini_options] testpaths=["tests"]` and `pythonpath=["."]`.
  - `.gitignore`: `.streamlit/secrets.toml`, `__pycache__/`, `.venv/`.
  - `.streamlit/config.toml`: `[theme] base="dark"`, `primaryColor="#d4a017"`.
  - The workflow runs `pip install -r requirements.txt pytest` then `pytest -q` on
    ubuntu-latest with Python 3.12.
- [ ] **Step 2: Write failing tests** in `tests/test_models.py`:
  - `test_roundtrip`: a fully filled Trade, then `to_row()`, zip with
    `TRADE_COLUMNS`, then `from_record`, gives an equal Trade and `[]` warnings.
    Lists join as `"BOS / CHoCH;Liquidity Sweep"`. A float is written as `"2350.5"`.
  - `test_parse_float_variants`:
    - `"2,350.5"` gives `2350.5`;
    - `" 1.5 "` gives `1.5`;
    - `""` gives `None`;
    - `"abc"` gives `None`.
  - `test_from_record_bad_cells`:
    - `entry="abc"` and `trade_time="??"` yield `entry is None`, `trade_time is None`,
      and 2 warnings that mention the column names;
    - a missing key (column absent) gives the default value, with no exception.
  - `test_columns_unique_and_contain_result_override`.
- [ ] **Step 3: Run** `pytest tests/test_models.py -v`. Expected: FAIL, ImportError.
- [ ] **Step 4: Implement `journal/models.py`** per the Interfaces block. Formats:
  - `trade_time` is serialised as `%Y-%m-%d %H:%M`.
  - Floats use `repr`-free formatting: `f"{x:g}"` if abs < 1e15, else `str`.
- [ ] **Step 5: Run** `pytest -q`. Expected: all pass.
- [ ] **Step 6: Commit** with the message "Scaffold project and trade model".

### Task 2: Per-trade calculations and validation

**Files:**
- Create: `journal/calc.py`
- Test: `tests/test_calc.py`

**Interfaces:**
- Consumes `Trade`, `RESULTS`.
- Produces:
  - `BE_THRESHOLD = 0.1`.
  - `planned_rr(direction: str, entry: float|None, sl: float|None, tp: float|None) -> float|None`.
    Gives `abs(tp-entry)/abs(entry-sl)`, rounded to 2 dp. Gives `None` if any value
    is None or `entry == sl`.
  - `r_multiple(direction, entry, sl, exit_price) -> float|None`:
    - Buy: `(exit-entry)/(entry-sl)`;
    - Sell: `(entry-exit)/(sl-entry)`;
    - rounded to 2 dp; `None` on missing values or zero risk.
  - `auto_result(r: float|None) -> str`: `""` if None; `"BE"` if `abs(r) <= BE_THRESHOLD`;
    otherwise `"Win"` or `"Loss"`.
  - `recompute(t: Trade) -> Trade` returns a new Trade with:
    - `planned_rr` set;
    - `r_multiple = t.r_manual if not None else r_multiple(...)`;
    - `result = t.result_override or auto_result(r_multiple)`;
    - for an Open trade: r_multiple and result blank.
  - `label(t: Trade) -> str`:
    - `"Good Loss"` if Closed, result Loss and followed_plan `"ครบ 100%"`;
    - `"Bad Win"` if Closed, Win and `"ข้ามขั้นตอน"`;
    - else `""`.
  - `validate(t: Trade) -> tuple[list[str], list[str]]` returns (errors, warnings),
    in Thai.
    - Errors:
      - entry, SL or TP missing;
      - `entry == sl`;
      - Buy needs `sl < entry < tp`;
      - Sell needs `tp < entry < sl`;
      - Closed with no exit_price and no r_manual;
      - trade_time missing.
    - Warnings:
      - planned R:R < 1;
      - zone contradicts the direction (Buy with only "ขายในโซน Premium", or the mirror);
      - followed_plan `"ข้ามขั้นตอน"` with no missed_rules and no missed_note.

- [ ] **Step 1: Write failing tests:**
  - `test_planned_rr_buy_sell`:
    - Buy 2350 / 2345 / 2365 gives 3.0;
    - Sell 2350 / 2355 / 2340 gives 2.0.
  - `test_r_multiple`:
    - Buy 2350 / 2345, exit 2360, gives 2.0;
    - exit 2345 gives -1.0;
    - Sell 2350 / 2355, exit 2340, gives 2.0.
  - `test_zero_risk_and_missing_give_none`: entry == sl gives None for both
    functions; any None input gives None.
  - `test_auto_result_threshold`:
    - 0.1 gives BE, -0.1 gives BE;
    - 0.11 gives Win;
    - -0.5 gives Loss;
    - None gives "".
  - `test_recompute_manual_r_and_override_win`:
    - r_manual 1.5 with an exit implying 2.0 gives r 1.5;
    - result_override "Loss" gives result "Loss".
  - `test_recompute_open_blanks_outcome`.
  - `test_labels`: all four combinations.
  - `test_validate_wrong_side_buy_sell`.
  - `test_validate_closed_needs_exit`.
  - `test_validate_warnings_rr_and_zone`.
- [ ] **Step 2: Run** `pytest tests/test_calc.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement `journal/calc.py`.**
- [ ] **Step 4: Run** `pytest -q`. Expected: all pass.
- [ ] **Step 5: Commit** with the message "Add trade calculations and validation".

### Task 3: Statistics and calendar month model

**Files:**
- Create: `journal/stats.py`
- Test: `tests/test_stats.py`

**Interfaces:**
- Consumes `Trade`, `label`, `TZ`.
- Every function takes `list[Trade]` and uses only Closed trades with a non-None
  `r_multiple` unless stated.
- Produces:
  - `iso_week(dt: datetime) -> str`, e.g. `"2026-W50"`.
  - `week_range(iso: str) -> str`: `"7–13 ธ.ค. 2026"`, using Thai short month names.
  - `closed(trades) -> list[Trade]`, sorted by trade_time.
  - `weekly_table(trades, notes: dict[str,str]) -> pandas.DataFrame`.
    - Columns: `["สัปดาห์","ช่วงวันที่","จำนวนไม้","Win Rate (%)","Avg. Win (R)","Avg. Loss (R)","Net R-Multiple","กฎที่ทำพลาดบ่อยที่สุด","แนวทางปรับปรุงสัปดาห์หน้า"]`.
    - One row per week with ≥1 closed trade, newest first.
    - Win rate is wins/closed × 100, 1 dp.
    - Avg Win/Loss is None when there are none.
    - The most-missed rule counts `missed_rules` over all trades that week; ties are
      joined with `", "`; `"–"` if none.
    - An empty input gives an empty DataFrame with those columns.
  - `overall(trades) -> dict` with keys:
    `n, win_rate, avg_r, expectancy, net_r, max_dd_r, good_loss, bad_win, on_plan_pct`.
    Zeros or None on empty input.
  - `max_drawdown_r(rs: list[float]) -> float`: the largest peak-to-trough drop of
    cumulative R starting at 0, as a positive number.
  - `equity_curve(trades) -> DataFrame` with columns `n, trade_time, r, cum_r`.
  - `edge_breakdown(trades) -> DataFrame` with columns
    `กลุ่ม, ค่า, จำนวน, Avg R, หมายเหตุ`.
    - Groups:
      - Session;
      - HTF Bias;
      - each item of POI, VWAP, Volume and Zone, counted when present;
      - ทำตามแผน (ครบ / ข้าม).
    - `หมายเหตุ="ข้อมูลน้อย"` when count < 5.
  - `progress(trades, rule_set: str|None) -> int`: closed count for that rule set,
    or all when None.
  - Calendar types:
    - `@dataclass DayCell(day: date, net_r: float|None, n_closed: int, n_open: int)`;
    - `@dataclass MonthView(year, month, weeks: list[list[DayCell|None]], week_totals: list[tuple[float|None,int]], totals: dict)`.
  - `month_view(trades, year, month) -> MonthView`:
    - A week row is 7 slots Monday to Sunday; `None` marks days outside the month.
    - Days are grouped by `trade_time.date()`.
    - `n_open` counts Open trades that day.
    - `totals` keys: `n, win_rate, net_r, best_day: tuple[date,float]|None, worst_day`.

- [ ] **Step 1: Write failing tests**, using a `mk(time, r, status="Closed", **kw)`
  helper that builds Trades:
  - `test_iso_week_sunday_late_bangkok`: `2026-12-13 23:30` gives `"2026-W50"`.
  - `test_month_view_dec31_in_december`: a trade on 2026-12-31 appears in
    `month_view(…, 2026, 12)`, in a cell whose day is the 31st. Dec 2026 starts on
    Tuesday, so `weeks[0][0] is None` and `weeks[0][1].day == date(2026,12,1)`.
  - `test_weekly_table_values`: in one week, R = +2, -1, 0.05 (BE) and +1.
    - จำนวนไม้ = 4, Win Rate = 50.0;
    - Avg Win = 1.5, Avg Loss = -1.0, Net = 2.05;
    - the note from the dict appears.
  - `test_weekly_table_most_missed_tie`: "VWAP" ×2 and "เลี่ยงข่าว" ×2 give
    `"VWAP, เลี่ยงข่าว"` (order of first appearance).
  - `test_empty_inputs`: weekly_table, edge_breakdown and equity_curve give empty
    frames with their columns; `overall` has `n == 0`; `month_view` has `totals["n"] == 0`.
  - `test_max_drawdown`: `[1, -2, 1, -1, 3]` gives 2.0; `[]` gives 0.0.
  - `test_edge_breakdown_low_data_flag`.
  - `test_progress_by_rule_set`.
  - `test_month_view_open_marker_and_week_totals`.
- [ ] **Step 2: Run** `pytest tests/test_stats.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement `journal/stats.py`.** Use `calendar.Calendar(firstweekday=0).monthdatescalendar`
  and map dates outside the month to `None`.
- [ ] **Step 4: Run** `pytest -q`. Expected: all pass.
- [ ] **Step 5: Commit** with the message "Add statistics and calendar month model".

### Task 4: Storage (MemoryStore, SheetStore)

**Files:**
- Create: `journal/store.py`
- Test: `tests/test_store.py`, which includes a `FakeSpreadsheet` / `FakeWorksheet`
  holding a list of rows.

**Interfaces:**
- Consumes `Trade`, `TRADE_COLUMNS`, `WEEKLY_NOTE_COLUMNS`, `recompute`.
- Produces:
  - `class ConflictError(Exception)`, `class NotFoundError(Exception)`,
    `class StoreError(Exception)` (wraps API failures; Thai message).
  - `class Store(Protocol)`:
    - `list_trades() -> list[Trade]`
    - `get(trade_id: str) -> Trade`
    - `add(t: Trade) -> Trade`: assigns `id` (uuid4 hex) and `created_at` / `updated_at`
      (`now` in Bangkok, ISO to the second).
    - `update(t: Trade, expected_updated_at: str) -> Trade`
    - `delete(trade_id: str) -> None`
    - `weekly_notes() -> dict[str,str]`
    - `set_weekly_note(iso_week: str, text: str) -> None`
    - property `warnings: list[str]`, filled by the last `list_trades`.
  - `MemoryStore(trades: list[Trade] | None = None)`.
  - `SheetStore(spreadsheet, clock=time.monotonic, now=<bangkok-now fn>)`.
    - `spreadsheet` needs only these gspread methods:
      - `worksheet(title)` (raises `gspread.WorksheetNotFound`);
      - `add_worksheet(title, rows, cols)`;
      - on a worksheet: `get_all_values()`, `append_row(values, value_input_option="RAW")`,
        `update(range_name, values, value_input_option="RAW")`, `delete_rows(index)`.
    - On first use it ensures both worksheets exist. If the header row is empty it
      writes the header. If columns are missing it appends them at the right end of
      the header.
  - `open_sheet_store(secrets: Mapping) -> SheetStore`: uses
    `gspread.service_account_from_dict(dict(secrets["gcp_service_account"]))` and
    `.open_by_url(secrets["sheet_url"])`.
- Behaviour:
  - Columns are mapped by header name. Each record goes through `Trade.from_record`
    and then `recompute`.
  - A row with a blank id gets a uuid and `updated_at`, written back during
    `list_trades`.
  - Completely blank rows are skipped.
  - The cache holds the parsed rows for 30 s, by `clock`. Every write invalidates it.
  - `update` and `delete` re-read the sheet uncached and locate the row by id. A
    missing id raises NotFoundError. `update` raises ConflictError when the sheet's
    `updated_at` differs from `expected_updated_at`. The row is written with
    `update(f"A{row}", [values])` in sheet column order.
  - Every gspread `APIError` or `requests` exception is re-raised as `StoreError`,
    with the Thai text `"บันทึกไม่สำเร็จ: เชื่อมต่อ Google Sheet ไม่ได้ ลองใหม่อีกครั้ง"`
    plus the original text.

- [ ] **Step 1: Write failing tests:**
  - `test_memory_store_crud_and_conflict`.
  - `test_sheet_creates_worksheets_and_header`: an empty fake spreadsheet gets both
    worksheets with headers after `list_trades()`.
  - `test_sheet_add_then_list_roundtrip`: R is recomputed on read.
  - `test_sheet_reordered_and_missing_columns`:
    - the header is in a shuffled order and lacks `takeaway`;
    - it loads, and `takeaway` is appended to the header;
    - `update` writes values under the right headers.
  - `test_sheet_hand_typed_row_gets_id`: a row with a blank id comes back with an id,
    and the fake sheet now contains it.
  - `test_sheet_bad_cell_warns_not_crash`: `entry="abc"` puts one entry in `warnings`.
  - `test_sheet_cache_30s`:
    - two `list_trades` calls within 29 s of a fake clock give one `get_all_values` call;
    - at 31 s there are two calls;
    - after `add` the next list re-reads.
  - `test_sheet_update_conflict`.
  - `test_sheet_delete_not_found`.
  - `test_sheet_api_error_wrapped`: the fake raises `gspread.exceptions.APIError` or
    `ConnectionError` on `append_row`, which surfaces as `StoreError`.
  - `test_weekly_notes_upsert`.
- [ ] **Step 2: Run** `pytest tests/test_store.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement `journal/store.py`.**
- [ ] **Step 4: Run** `pytest -q`. Expected: all pass.
- [ ] **Step 5: Commit** with the message "Add Google Sheet and memory stores".

### Task 5: App shell, gate, demo mode

**Files:**
- Create: `streamlit_app.py`, `journal/app.py`, `journal/demo.py`, and four
  placeholder page modules, each holding a `def page(store): st.title(...)` stub
  that Tasks 6–8 fill in.
- Test: `tests/test_app_smoke.py`

**Interfaces:**
- Consumes `Store`, `MemoryStore`, `open_sheet_store`.
- Produces:
  - `journal.demo.sample_trades(n: int = 40, seed: int = 7) -> list[Trade]`:
    deterministic sample trades spread over the last 8 weeks, with mixed sessions
    and results, 2 Open, a few off-plan.
  - `journal.app.get_store() -> Store | None` picks, in order:
    1. env `JOURNAL_DEMO=1` gives a session-scoped `MemoryStore(sample_trades())`;
    2. secrets that contain both `sheet_url` and `gcp_service_account` give
       `st.cache_resource`-cached `open_sheet_store(st.secrets)`;
    3. otherwise `None`.
  - `journal.app.password_ok() -> bool`:
    - True if `app_password` is not in secrets.
    - Otherwise it shows a password input and compares it with `hmac.compare_digest`.
      On success it sets `st.session_state["auth"]=True`.
  - `journal.app.main()`:
    - `st.set_page_config(page_title="Trade Journal", page_icon="📒", layout="centered")`;
    - then the gate;
    - with no store, it shows the Thai setup page (`st.error` plus steps pointing to
      SETUP.md, with no secret values);
    - otherwise
      `st.navigation([st.Page(form_page,title="จดไม้ใหม่",icon="✍️",default=True), st.Page(list_page,title="รายการไม้",icon="📋"), st.Page(summary_page,title="สรุปผล",icon="📊"), st.Page(calendar_page,title="ปฏิทิน",icon="📅")]).run()`,
      where each `*_page` is a zero-argument wrapper calling `module.page(store)`
      (`url_path` set explicitly).
    - Demo mode shows `st.info("โหมดตัวอย่าง: ข้อมูลสมมุติ ไม่ได้บันทึกจริง")`.
- Shared session keys, used by later tasks:
  - `st.session_state["edit_id"]`: the id being edited, or absent.
  - `st.session_state["form_draft"]`: the dict of field values.

- [ ] **Step 1: Write failing smoke tests** with `streamlit.testing.v1.AppTest`:
  - `test_setup_page_without_secrets`: `AppTest.from_file("streamlit_app.py")` with
    no secrets and no env var. After `.run()` there is no exception, and the text
    contains "SETUP.md".
  - `test_password_gate`:
    - `at.secrets["app_password"]="x"`, with the demo env set via monkeypatch.
    - First a password input renders.
    - After entering a wrong value there is an error and no page.
    - After entering `"x"` the form page renders.
  - `test_demo_each_page_renders`: for each page module, use
    `AppTest.from_function` with a wrapper that builds
    `MemoryStore(sample_trades())` and calls `page(store)`. There must be no exception.
    In this task the pages are stubs; Tasks 6–8 strengthen these tests.
- [ ] **Step 2: Run** `pytest tests/test_app_smoke.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement** the shell, the gate, `demo.py` and the stubs.
- [ ] **Step 4: Run** `pytest -q`. Expected: all pass. Then run
  `JOURNAL_DEMO=1 streamlit run streamlit_app.py --server.headless true` and check
  that `curl -s localhost:8501/_stcore/health` returns `ok`. Stop the server afterwards.
- [ ] **Step 5: Commit** with the message "Add app shell, password gate and demo mode".

### Task 6: Page "จดไม้ใหม่ / แก้ไข"

**Files:**
- Modify: `journal/ui_form.py`
- Test: `tests/test_ui_form.py`

**Interfaces:**
- Consumes `Store`, `validate`, `recompute`, `planned_rr`, `r_multiple`, the option
  lists, `StoreError`, `ConflictError`, and the session keys from Task 5.
- Produces:
  - `page(store: Store) -> None`.
  - `defaults_from_last(trades: list[Trade]) -> dict`: gives `rule_set` and
    `risk_pct` from the newest trade, falling back to `"v1"` and `1.0`.
- Behaviour:
  - Sections are `st.expander`s in the order of spec §7.1; the first is expanded.
  - Live R:R and R are shown with `st.metric` outside `st.form`, so they update as
    the owner types. For that reason, use plain widgets with keys prefixed `f_`,
    not `st.form`.
  - The "ไม่มี" news checkbox disables the news text input.
  - The missed-rules widgets appear only when "ข้ามขั้นตอน" is selected.
  - The outcome widgets are disabled while the status is Open.
  - Result override is a select of `["อัตโนมัติ", *RESULTS]`.
  - Links are validated: they must start with `http`; otherwise there is a warning.
  - On save:
    - `validate`; errors are shown with `st.error` and nothing is saved;
    - warnings are shown with `st.warning` and the save goes ahead;
    - then `store.add`, or `store.update(t, expected_updated_at=<updated_at captured at load>)`.
  - On StoreError or ConflictError, a Thai error is shown and the `f_` widget
    values stay in session state.
  - On success: `st.success` with the R:R / R, the `f_` keys are cleared, `edit_id`
    is cleared, and `st.rerun()`.
  - Edit mode (`edit_id` set) shows the title "แก้ไขไม้", a banner with the trade
    date, buttons บันทึกการแก้ไข and ยกเลิก, and ลบ behind a confirm checkbox.

- [ ] **Step 1: Write failing AppTest tests**, using `from_function` with a
  `MemoryStore`:
  - `test_new_trade_saves_and_computes`:
    - set Buy, entry 2350, SL 2345, TP 2365, Closed, exit 2360;
    - click บันทึก;
    - the store has 1 trade with planned_rr 3.0, r 2.0 and result Win.
  - `test_invalid_sides_blocks_save`: a Buy with SL above the entry gives an error
    shown and 0 trades.
  - `test_store_error_keeps_values`: a store whose `add` raises StoreError gives an
    error shown, and the entry widget still reads 2350.
  - `test_edit_conflict_message`: preload a trade and set `edit_id`. Change the
    store's updated_at behind the form's back, then save. A conflict error is shown.
  - `test_defaults_from_last`.
- [ ] **Step 2: Run** `pytest tests/test_ui_form.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** `pytest -q`. Expected: all pass.
- [ ] **Step 5: Commit** with the message "Add trade entry and edit page".

### Task 7: Pages "รายการไม้" and "สรุปผล"

**Files:**
- Modify: `journal/ui_list.py`, `journal/ui_summary.py`
- Test: `tests/test_ui_list_summary.py`

**Interfaces:**
- Consumes the store, `label`, and the `stats.*` functions.
- Produces:
  - `ui_list.trade_table(trades: list[Trade]) -> pandas.DataFrame`.
    - Columns: `["วันที่","Session","ทิศทาง","R:R แผน","R","ผล","ป้าย","ตามแผน"]`.
    - The index is the trade id. Open trades have `ผล="Open"`.
  - `ui_list.show_trades(trades, key: str) -> None`: renders the table with
    `st.dataframe(on_select="rerun", selection_mode="single-row")`, plus details of
    the selected row and an แก้ไข button. The button sets `edit_id` and calls
    `st.switch_page` to the form page. The calendar reuses this.
  - `ui_list.page(store)`:
    - Filters: date range, rule set, session, result, and toggles เฉพาะ Open,
      เฉพาะผิดแผน, เฉพาะไม้แพ้.
    - A caption shows the number of open trades.
    - `st.download_button` exports the filtered `to_row` data as UTF-8-BOM CSV.
    - Shows `store.warnings` in an expander.
  - `ui_summary.page(store)`:
    - Filters: rule set and date range.
    - Progress: `st.progress(min(n/30,1))` plus the text `"{n} / 30 ไม้ที่ปิดแล้ว"`.
    - Overall metrics: an `st.metric` row of 4 plus a second row.
    - An Altair line of `cum_r` over `n`.
    - The weekly table is shown with `st.data_editor`, where only the
      `แนวทางปรับปรุงสัปดาห์หน้า` column is editable. A change calls
      `store.set_weekly_note`.
    - The edge breakdown is shown with `st.dataframe`.
    - Every section has a Thai empty state ("ยังไม่มีไม้ที่ปิด").

- [ ] **Step 1: Write failing tests:**
  - `test_trade_table_columns_and_labels`.
  - `test_list_filters_only_losses`: AppTest with demo trades. Toggle เฉพาะไม้แพ้;
    the dataframe value then has only `ผล == "Loss"` rows.
  - `test_summary_renders_progress_text`.
  - `test_summary_empty_store_shows_empty_state`.
  - `test_weekly_note_edit_saves`: call the helper `save_note_changes(store, before_df, after_df)`
    directly, then check `store.weekly_notes()`.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement.** Expose `save_note_changes(store, before: DataFrame, after: DataFrame) -> int`
  in ui_summary; it returns the number of notes saved.
- [ ] **Step 4: Run** `pytest -q`. Expected: all pass.
- [ ] **Step 5: Commit** with the message "Add trade list and summary pages".

### Task 8: Page "ปฏิทิน"

**Files:**
- Modify: `journal/ui_calendar.py`
- Test: `tests/test_ui_calendar.py`

**Interfaces:**
- Consumes `stats.month_view`, `MonthView`, `ui_list.show_trades`.
- Produces:
  - `render_month_html(view: MonthView) -> str`: a self-contained `<div class="cal">`
    with inline `<style>`.
    - The CSS grid is `grid-template-columns: repeat(7, 1fr) 1.2fr`.
    - The header row is `จ อ พ พฤ ศ ส อา สัปดาห์`.
    - Cells carry `class="pos|neg|be|empty"`. R is formatted `+2R` / `−1R`
      (Unicode minus) / `0R`. The trade count is shown as `2ไม้`, and a `●` appears
      when `n_open > 0`.
    - Font is ≤ 12 px under `@media (max-width: 420px)`, with no fixed widths.
  - `page(store)`:
    - Month state lives in `st.session_state["cal_ym"]`, defaulting to the current
      Bangkok month.
    - ◀ and ▶ buttons sit in columns, with a month `st.selectbox` (the last 24 months).
    - A rule-set filter defaults to "ทั้งหมด".
    - The totals line: `"เดือนนี้: {n} ไม้ · Win {wr}% · {net:+g}R · วันดีสุด … · วันแย่สุด …"`.
    - The grid is rendered with `st.html(render_month_html(view))`.
    - A `st.selectbox` lists the days with trades, and `show_trades` shows that day's trades.

- [ ] **Step 1: Write failing tests:**
  - `test_render_has_header_and_week_column`.
  - `test_render_classes_and_formats`:
    - a +2 day has `class="pos"` and contains `+2R`;
    - a -1 day has `neg` and contains `−1R`;
    - a day with an open trade contains `●`.
  - `test_render_empty_month`: there are no `pos`/`neg` cells, and leading `empty`
    cells for Dec 2026 (it starts on Tuesday).
  - `test_calendar_page_prev_next`: AppTest. Click ◀; the session `cal_ym` moves
    back one month across a year boundary (Jan 2027 to Dec 2026).
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** `pytest -q`. Expected: all pass. Then take a Playwright
  screenshot of the demo calendar at a 360×800 viewport and check that the page has
  no horizontal scroll (`document.documentElement.scrollWidth <= 360`).
- [ ] **Step 5: Commit** with the message "Add monthly calendar page".

### Task 9: Docs, final check, push

**Files:**
- Create: `SETUP.md`, `.streamlit/secrets.toml.example`
- Modify: `README.md`

- [ ] **Step 1: Write `SETUP.md`** in Thai. Number the steps:
  1. Create the Google Sheet.
  2. In Google Cloud: create a project, enable the Google Sheets API and the Google
     Drive API, create a service account, then Keys → JSON.
  3. Share the sheet with the service account's `client_email` as Editor.
  4. On share.streamlit.io: Create app from `66050275-pun/trade-journal`, `main`,
     `streamlit_app.py`, Python 3.12.
  5. Advanced settings → Secrets: paste the template from
     `.streamlit/secrets.toml.example`, filled with the JSON fields.
  6. Settings → Sharing → only specific people → the owner's email.
  7. Fallback: if a private app isn't allowed, make it public and set `app_password`.
  8. Phone tip: Add to Home Screen.

  Never include real values.
- [ ] **Step 2: Write `secrets.toml.example`** with placeholder values only (`"..."`)
  for `sheet_url`, `app_password` and every service-account field
  (`type`, `project_id`, `private_key_id`, `private_key`, `client_email`,
  `client_id`, `token_uri`, ...).
- [ ] **Step 3: Update `README.md`:** what the app is, its 4 pages, demo mode
  (`JOURNAL_DEMO=1 streamlit run streamlit_app.py`) and `pytest`.
- [ ] **Step 4: Verify.**
  - `pytest -q` passes.
  - `git grep -nE "BEGIN PRIVATE KEY|ccsk-|AIza"` finds nothing.
  - Take demo screenshots of all 4 pages at 360 px and 1280 px and look them over.
- [ ] **Step 5: Commit** with the message "Add setup guide and README".
- [ ] **Step 6: Final branch review** with a fresh reviewer. Fix anything it finds,
  then push `claude/trade-journal-app`, and push or merge to `main` only when the
  owner says so.
