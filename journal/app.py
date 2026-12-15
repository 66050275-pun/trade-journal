"""App shell: password gate, store selection and navigation."""

from __future__ import annotations

import hmac
import os

import streamlit as st

from . import nav, theme, ui_calendar, ui_form, ui_list, ui_strategy, ui_summary
from .store import MemoryStore, Store, open_sheet_store

SETUP_TEXT = """
ยังไม่ได้ตั้งค่าการเชื่อมต่อ Google Sheet

1. เปิดไฟล์ **SETUP.md** ใน repo แล้วทำตามทีละขั้น
2. ไปที่หน้าแอปบน streamlit.app → **Settings → Secrets** แล้ววาง `sheet_url` และ `[gcp_service_account]`
3. กด Save แล้วรีเฟรชหน้านี้

อยากลองดูหน้าตาก่อน: รันในเครื่องด้วย `JOURNAL_DEMO=1 streamlit run streamlit_app.py`
"""


def _secrets() -> dict:
    try:
        return dict(st.secrets)
    except Exception:  # noqa: BLE001 - no secrets file at all
        return {}


def demo_mode() -> bool:
    return os.environ.get("JOURNAL_DEMO") == "1"


@st.cache_resource(show_spinner=False)
def _sheet_store():
    return open_sheet_store(st.secrets)


def get_store() -> Store | None:
    if demo_mode():
        if "demo_store" not in st.session_state:
            from .demo import sample_trades

            st.session_state["demo_store"] = MemoryStore(sample_trades())
        return st.session_state["demo_store"]
    secrets = _secrets()
    if "sheet_url" in secrets and "gcp_service_account" in secrets:
        return _sheet_store()
    return None


def password_ok() -> bool:
    expected = _secrets().get("app_password")
    if not expected or st.session_state.get("auth"):
        return True
    st.markdown("### 🔒 Trade Journal")
    typed = st.text_input("รหัสผ่าน", type="password")
    if typed:
        if hmac.compare_digest(typed.encode(), str(expected).encode()):
            st.session_state["auth"] = True
            st.rerun()
        st.error("รหัสผ่านไม่ถูกต้อง")
    return False


def main() -> None:
    st.set_page_config(page_title="Trade Journal", page_icon="📒", layout="centered")
    theme.inject()
    if not password_ok():
        return
    try:
        store = get_store()
    except Exception as exc:  # noqa: BLE001 - bad credentials / sheet URL
        st.error(f"เชื่อมต่อ Google Sheet ไม่ได้ ตรวจ Secrets และการแชร์ชีตให้ service account ({type(exc).__name__})")
        return
    if store is None:
        st.error("ยังไม่พร้อมใช้งาน")
        st.markdown(SETUP_TEXT)
        return
    if demo_mode():
        st.info("โหมดตัวอย่าง: ข้อมูลสมมุติ ไม่ได้บันทึกจริง")

    def form_page():
        ui_form.page(store)

    def list_page():
        ui_list.page(store)

    def summary_page():
        ui_summary.page(store)

    def calendar_page():
        ui_calendar.page(store)

    def strategy_page():
        ui_strategy.page(store)

    nav.PAGES.update({
        "form": st.Page(form_page, title="จดไม้ใหม่", icon="✍️", url_path="new", default=True),
        "list": st.Page(list_page, title="รายการไม้", icon="📋", url_path="trades"),
        "summary": st.Page(summary_page, title="สรุปผล", icon="📊", url_path="summary"),
        "calendar": st.Page(calendar_page, title="ปฏิทิน", icon="📅", url_path="calendar"),
        "strategy": st.Page(strategy_page, title="Trade Strategy", icon="🎯", url_path="strategy"),
    })
    st.navigation(list(nav.PAGES.values())).run()
