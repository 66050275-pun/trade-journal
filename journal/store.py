"""Trade storage: a Google Sheet (production) or memory (tests / demo)."""

from __future__ import annotations

import time
import uuid
from collections.abc import Callable, Mapping
from dataclasses import replace
from datetime import datetime
from typing import Protocol

from .calc import recompute
from .models import TRADE_COLUMNS, TZ, WEEKLY_NOTE_COLUMNS, Trade

CACHE_SECONDS = 30
TRADES_SHEET = "trades"
NOTES_SHEET = "weekly_notes"
WRITE_FAIL = "บันทึกไม่สำเร็จ: เชื่อมต่อ Google Sheet ไม่ได้ ลองใหม่อีกครั้ง"
READ_FAIL = "โหลดข้อมูลไม่สำเร็จ: เชื่อมต่อ Google Sheet ไม่ได้ ลองใหม่อีกครั้ง"


class StoreError(Exception):
    """A storage backend failure, with a Thai message safe to show the owner."""


class ConflictError(Exception):
    """The trade was changed on another device since the form was opened."""


class NotFoundError(Exception):
    """No trade with that id."""


def bangkok_now() -> str:
    return datetime.now(TZ).strftime("%Y-%m-%dT%H:%M:%S")


class Store(Protocol):
    warnings: list[str]

    def list_trades(self) -> list[Trade]: ...
    def get(self, trade_id: str) -> Trade: ...
    def add(self, t: Trade) -> Trade: ...
    def update(self, t: Trade, expected_updated_at: str) -> Trade: ...
    def delete(self, trade_id: str) -> None: ...
    def weekly_notes(self) -> dict[str, str]: ...
    def set_weekly_note(self, iso_week: str, text: str) -> None: ...


def _new_id() -> str:
    return uuid.uuid4().hex


class MemoryStore:
    def __init__(self, trades: list[Trade] | None = None, now: Callable[[], str] = bangkok_now):
        self._now = now
        self._trades: dict[str, Trade] = {}
        self._notes: dict[str, str] = {}
        self.warnings: list[str] = []
        for t in trades or []:
            t = recompute(t if t.id else replace(t, id=_new_id()))
            self._trades[t.id] = t

    def list_trades(self) -> list[Trade]:
        return [replace(t) for t in self._trades.values()]

    def get(self, trade_id: str) -> Trade:
        if trade_id not in self._trades:
            raise NotFoundError(trade_id)
        return replace(self._trades[trade_id])

    def add(self, t: Trade) -> Trade:
        stamp = self._now()
        new = recompute(replace(t, id=_new_id(), created_at=stamp, updated_at=stamp))
        self._trades[new.id] = new
        return replace(new)

    def update(self, t: Trade, expected_updated_at: str) -> Trade:
        current = self.get(t.id)
        if current.updated_at != expected_updated_at:
            raise ConflictError(t.id)
        new = recompute(replace(t, created_at=current.created_at, updated_at=self._now()))
        self._trades[t.id] = new
        return replace(new)

    def delete(self, trade_id: str) -> None:
        if trade_id not in self._trades:
            raise NotFoundError(trade_id)
        del self._trades[trade_id]

    def weekly_notes(self) -> dict[str, str]:
        return dict(self._notes)

    def set_weekly_note(self, iso_week: str, text: str) -> None:
        self._notes[iso_week] = text


def _is_backend_error(exc: Exception) -> bool:
    import gspread
    import requests

    import google.auth.exceptions

    return isinstance(exc, (gspread.exceptions.GSpreadException,
                            requests.exceptions.RequestException, OSError,
                            google.auth.exceptions.GoogleAuthError))


class SheetStore:
    """Trades in a Google Sheet. Columns are mapped by header name."""

    def __init__(self, spreadsheet, clock: Callable[[], float] = time.monotonic,
                 now: Callable[[], str] = bangkok_now):
        self._ss = spreadsheet
        self._clock = clock
        self._now = now
        self._ws: dict[str, object] = {}
        self._cache: tuple[float, list[Trade], list[str]] | None = None
        self._notes_cache: tuple[float, dict[str, str]] | None = None
        self.warnings: list[str] = []

    # ---- low level -------------------------------------------------------
    def _guard(self, fn, message: str):
        try:
            return fn()
        except (StoreError, ConflictError, NotFoundError):
            raise
        except Exception as exc:  # noqa: BLE001 - re-raised as StoreError when it is a backend error
            if _is_backend_error(exc):
                raise StoreError(f"{message} ({exc})") from exc
            raise

    def _invalidate(self) -> None:
        self._cache = None
        self._notes_cache = None

    def _sheet(self, title: str, columns: tuple[str, ...]):
        if title in self._ws:
            return self._ws[title]
        import gspread

        try:
            ws = self._ss.worksheet(title)
        except gspread.exceptions.WorksheetNotFound:
            ws = self._ss.add_worksheet(title=title, rows=1000, cols=len(columns) + 5)
        values = ws.get_all_values()
        if not values or not any(c.strip() for c in values[0]):
            self._write_row(ws, 1, list(columns))
        self._ws[title] = ws
        return ws

    @staticmethod
    def _write_row(ws, row_number: int, values: list[str]) -> None:
        col_count = getattr(ws, "col_count", None)
        if col_count is not None and len(values) > col_count:
            ws.add_cols(len(values) - col_count)
        ws.update(values=[values], range_name=f"A{row_number}", value_input_option="RAW")

    def _header(self, ws, values: list[list[str]], columns: tuple[str, ...]) -> list[str]:
        header = [c.strip() for c in values[0]] if values else []
        missing = [c for c in columns if c not in header]
        if missing:
            while header and header[-1] == "":
                header.pop()
            header = header + missing
            self._write_row(ws, 1, header)
        return header

    # ---- trades ----------------------------------------------------------
    def _read_trades(self) -> tuple[list[tuple[int, list[str], Trade]], list[str], list[str]]:
        self._sheet(NOTES_SHEET, WEEKLY_NOTE_COLUMNS)  # create both worksheets on first use
        ws = self._sheet(TRADES_SHEET, TRADE_COLUMNS)
        values = ws.get_all_values()
        header = self._header(ws, values, TRADE_COLUMNS)
        rows: list[tuple[int, list[str], Trade]] = []
        warnings: list[str] = []
        for i, raw in enumerate(values[1:], start=2):
            if not any(str(c).strip() for c in raw):
                continue
            cells = list(raw) + [""] * (len(header) - len(raw))
            rec = dict(zip(header, cells))
            t, w = Trade.from_record(rec)
            warnings.extend(f"แถว {i}: {msg}" for msg in w)
            t = recompute(t)
            if not t.id:
                stamp = self._now()
                t = replace(t, id=_new_id(), updated_at=stamp, created_at=t.created_at or stamp)
                # Touch only the bookkeeping cells: unparsed hand-typed cells must survive.
                cells = list(cells)
                for name in ("id", "created_at", "updated_at"):
                    cells[header.index(name)] = getattr(t, name)
                self._write_row(ws, i, cells)
            rows.append((i, cells, t))
        return rows, header, warnings

    @staticmethod
    def _row_values(header: list[str], t: Trade, existing: list[str] | None = None) -> list[str]:
        known = dict(zip(TRADE_COLUMNS, t.to_row()))
        old = dict(zip(header, existing or []))
        return [known[h] if h in known else old.get(h, "") for h in header]

    def list_trades(self) -> list[Trade]:
        if self._cache and self._clock() - self._cache[0] < CACHE_SECONDS:
            self.warnings = list(self._cache[2])
            return [replace(t) for t in self._cache[1]]

        def load():
            rows, _, warnings = self._read_trades()
            return [t for _, _, t in rows], warnings

        trades, warnings = self._guard(load, READ_FAIL)
        self._cache = (self._clock(), trades, warnings)
        self.warnings = list(warnings)
        return [replace(t) for t in trades]

    def get(self, trade_id: str) -> Trade:
        for t in self.list_trades():
            if t.id == trade_id:
                return t
        raise NotFoundError(trade_id)

    def add(self, t: Trade) -> Trade:
        def write():
            ws = self._sheet(TRADES_SHEET, TRADE_COLUMNS)
            header = self._header(ws, ws.get_all_values(), TRADE_COLUMNS)
            stamp = self._now()
            new = recompute(replace(t, id=_new_id(), created_at=stamp, updated_at=stamp))
            ws.append_row(self._row_values(header, new), value_input_option="RAW")
            return new

        try:
            return self._guard(write, WRITE_FAIL)
        finally:
            self._invalidate()

    def _find(self, trade_id: str):
        rows, header, _ = self._read_trades()
        for number, cells, t in rows:
            if t.id == trade_id:
                return number, cells, t, header
        raise NotFoundError(trade_id)

    def update(self, t: Trade, expected_updated_at: str) -> Trade:
        def write():
            number, cells, current, header = self._find(t.id)
            if current.updated_at != expected_updated_at:
                raise ConflictError(t.id)
            new = recompute(replace(t, created_at=current.created_at, updated_at=self._now()))
            self._write_row(self._ws[TRADES_SHEET], number, self._row_values(header, new, cells))
            return new

        try:
            return self._guard(write, WRITE_FAIL)
        finally:
            self._invalidate()

    def delete(self, trade_id: str) -> None:
        def write():
            number, _, _, _ = self._find(trade_id)
            self._ws[TRADES_SHEET].delete_rows(number)

        try:
            self._guard(write, WRITE_FAIL)
        finally:
            self._invalidate()

    # ---- weekly notes ----------------------------------------------------
    def _read_notes(self) -> tuple[object, list[str], list[list[str]]]:
        ws = self._sheet(NOTES_SHEET, WEEKLY_NOTE_COLUMNS)
        values = ws.get_all_values()
        header = self._header(ws, values, WEEKLY_NOTE_COLUMNS)
        return ws, header, values[1:]

    def weekly_notes(self) -> dict[str, str]:
        if self._notes_cache and self._clock() - self._notes_cache[0] < CACHE_SECONDS:
            return dict(self._notes_cache[1])

        def load():
            _, header, rows = self._read_notes()
            notes = {}
            for raw in rows:
                rec = dict(zip(header, raw))
                week = (rec.get("iso_week") or "").strip()
                if week:
                    notes[week] = rec.get("improvement", "")
            return notes

        notes = self._guard(load, READ_FAIL)
        self._notes_cache = (self._clock(), notes)
        return dict(notes)

    def set_weekly_note(self, iso_week: str, text: str) -> None:
        def write():
            ws, header, rows = self._read_notes()
            record = {"iso_week": iso_week, "improvement": text, "updated_at": self._now()}
            for i, raw in enumerate(rows, start=2):
                if dict(zip(header, raw)).get("iso_week", "").strip() == iso_week:
                    old = dict(zip(header, raw))
                    self._write_row(ws, i, [record.get(h, old.get(h, "")) for h in header])
                    return
            ws.append_row([record.get(h, "") for h in header], value_input_option="RAW")

        try:
            self._guard(write, WRITE_FAIL)
        finally:
            self._invalidate()


def open_sheet_store(secrets: Mapping) -> SheetStore:
    import gspread

    client = gspread.service_account_from_dict(dict(secrets["gcp_service_account"]))
    return SheetStore(client.open_by_url(secrets["sheet_url"]))
