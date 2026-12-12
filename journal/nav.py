"""Cross-page navigation. app.main registers the st.Page objects here each run."""

from __future__ import annotations

import streamlit as st

PAGES: dict = {}


def open_in_form(trade_id: str) -> None:
    st.session_state["edit_id"] = trade_id
    page = PAGES.get("form")
    if page is not None:
        st.switch_page(page)
    else:  # pages rendered standalone (tests)
        st.info("ไปที่หน้า 'จดไม้ใหม่' เพื่อแก้ไขไม้นี้")
