"""Page: Trade Strategy — candle-by-candle replay of six Smart Money setups, for review.

The simulator is one self-contained HTML file (static/strategy_sim.html) with random,
seeded candle data; it reads nothing from the journal store.
"""

from __future__ import annotations

from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

SIM_HTML = Path(__file__).resolve().parent / "static" / "strategy_sim.html"
HEIGHT = 1750

STRATEGIES = ["Smart Money Concept", "Liquidity", "Order Block",
              "Sweep Entry", "Power of 3", "Smart Money Trap"]


def page(store=None) -> None:  # noqa: ARG001 - same signature as the other pages
    st.title("Trade Strategy")
    st.caption("ทบทวน 6 กลยุทธ์ Smart Money: กดเล่นแล้วดูกราฟเกิดทีละแท่ง "
               "ป้าย BOS, OB, $$$, ENTRY, SL, TP จะขึ้นตอนที่รูปแบบเกิด "
               "ข้อมูลสุ่มเพื่อการศึกษา ไม่ใช่ราคาจริง")
    components.html(SIM_HTML.read_text(encoding="utf-8"), height=HEIGHT, scrolling=True)
