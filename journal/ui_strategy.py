"""Page: Trade Strategy — candle-by-candle replay of six Smart Money setups, for review.

The simulator is one self-contained HTML file (static/strategy_sim.html) with random,
seeded candle data; it reads nothing from the journal store. It is drawn in the app's
Liquid Glass palette (theme.PALETTES) for the viewer's current light/dark mode.
"""

from __future__ import annotations

import json
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

from . import theme

SIM_HTML = Path(__file__).resolve().parent / "static" / "strategy_sim.html"
MARKER = "<!--SIM_THEME-->"
HEIGHT = 1750

STRATEGIES = ["Smart Money Concept", "Liquidity", "Order Block",
              "Sweep Entry", "Power of 3", "Smart Money Trap"]

# Text colours match .streamlit/config.toml; chart label colours are tuned per mode.
CHART: dict[str, dict[str, str]] = {
    "dark": {
        "ink": "#e8eaf0", "pill": "rgba(22, 28, 48, 0.94)", "grid": "rgba(255, 255, 255, 0.07)",
        "bos": "#8c9bff", "choch": "#d29bff", "idm": "#ffb86b", "dem": "#6f7dff",
        "acc": "#a0aabe", "man": "#ff9f43", "mark": "#ffffff", "accent": "#8c9bff",
    },
    "light": {
        "ink": "#1d2433", "pill": "rgba(255, 255, 255, 0.94)", "grid": "rgba(29, 36, 51, 0.08)",
        "bos": "#3f51d6", "choch": "#8b3fd1", "idm": "#c46a12", "dem": "#4a6cf0",
        "acc": "#6b7487", "man": "#d9771a", "mark": "#1d2433", "accent": "#3f51d6",
    },
}


def theme_block(mode: str) -> str:
    """<style> + <script> that put the simulator in the app's palette for `mode`."""
    mode = mode if mode in theme.PALETTES else "dark"
    pal, chart = theme.PALETTES[mode], CHART[mode]
    css_vars = {
        "--page": "transparent", "--card": pal["card"], "--cards": pal["card_solid"],
        "--input": pal["input"], "--line": pal["border"], "--hi": pal["hi"],
        "--shadow": pal["shadow"], "--ink": chart["ink"], "--mut": pal["muted"],
        "--gold": pal["gold"], "--gold2": pal["gold2"], "--ongold": pal["on_gold"],
        "--accent": chart["accent"],
    }
    js = {**chart, "muted": pal["muted"], "pos": pal["pos"], "neg": pal["neg"],
          "gold": pal["gold"], "embed": True}
    decl = ";".join(f"{k}:{v}" for k, v in css_vars.items())
    payload = json.dumps(js).replace("</", "<\\/")
    # color-scheme stays "normal" like Streamlit's own page: an iframe whose scheme differs
    # from its parent gets an opaque backdrop, which hid the app background in dark mode.
    return (f"<style>:root{{color-scheme:normal;{decl}}}html{{background:transparent}}</style>"
            f"<script>window.SIM_THEME={payload};</script>")


def render_html(mode: str) -> str:
    return SIM_HTML.read_text(encoding="utf-8").replace(MARKER, theme_block(mode), 1)


def page(store=None) -> None:  # noqa: ARG001 - same signature as the other pages
    st.title("Trade Strategy")
    st.caption("ทบทวน 6 กลยุทธ์ Smart Money: กดเล่นแล้วดูกราฟเกิดทีละแท่ง "
               "ป้าย BOS, OB, $$$, ENTRY, SL, TP จะขึ้นตอนที่รูปแบบเกิด "
               "ข้อมูลสุ่มเพื่อการศึกษา ไม่ใช่ราคาจริง")
    components.html(render_html(theme.current_mode()), height=HEIGHT, scrolling=True)
