"""Minimal in-memory stand-ins for gspread Spreadsheet/Worksheet."""

import re

import gspread


class FakeWorksheet:
    def __init__(self, title, rows=1000, cols=26):
        self.title = title
        self.rows: list[list[str]] = []
        self.col_count = cols
        self.get_calls = 0
        self.fail_on: set[str] = set()

    def _maybe_fail(self, op):
        if op in self.fail_on:
            raise ConnectionError("network down")

    def get_all_values(self):
        self._maybe_fail("get")
        self.get_calls += 1
        width = max((len(r) for r in self.rows), default=0)
        return [list(r) + [""] * (width - len(r)) for r in self.rows]

    def append_row(self, values, value_input_option="RAW"):
        self._maybe_fail("append")
        self.rows.append([str(v) for v in values])

    def update(self, values=None, range_name=None, value_input_option="RAW", **_):
        self._maybe_fail("update")
        m = re.fullmatch(r"A(\d+)", range_name)
        row = int(m.group(1)) - 1
        while len(self.rows) <= row:
            self.rows.append([])
        new = [str(v) for v in values[0]]
        if len(new) > self.col_count:
            raise ValueError("exceeds grid limits")
        self.rows[row] = new + self.rows[row][len(new):]

    def delete_rows(self, start_index, end_index=None):
        self._maybe_fail("delete")
        del self.rows[start_index - 1]

    def add_cols(self, n):
        self.col_count += n


class FakeSpreadsheet:
    def __init__(self):
        self.sheets: dict[str, FakeWorksheet] = {}

    def worksheet(self, title):
        if title not in self.sheets:
            raise gspread.exceptions.WorksheetNotFound(title)
        return self.sheets[title]

    def add_worksheet(self, title, rows, cols):
        ws = FakeWorksheet(title, rows, cols)
        self.sheets[title] = ws
        return ws


# Stores shared with AppTest scripts (they run in-process and import this module).
STORES: dict = {}


def run_page(module_name: str, store_key: str):
    import importlib

    from tests.fakes import STORES

    importlib.import_module(module_name).page(STORES[store_key])


def run_switch(store_key: str):
    """Render the form or the list depending on session_state['which'] (simulates page switching)."""
    import streamlit as st

    from journal import ui_form, ui_list
    from tests.fakes import STORES

    if st.session_state.get("which") == "list":
        ui_list.page(STORES[store_key])
    else:
        ui_form.page(STORES[store_key])
