"""Liquid Glass look for light and dark mode.

Streamlit draws its own widgets from `.streamlit/config.toml` ([theme.light] / [theme.dark]);
this module adds the frosted-glass layer on top, picking the palette that matches the
viewer's current Streamlit theme (system setting by default, or ⋮ → Settings → Theme).
"""

from __future__ import annotations

from html import escape

import streamlit as st

PALETTES: dict[str, dict[str, str]] = {
    "dark": {
        "bg": "#0b1020",
        "blob1": "rgba(224, 180, 58, 0.20)",   # gold
        "blob2": "rgba(88, 104, 230, 0.26)",   # indigo
        "blob3": "rgba(40, 170, 160, 0.16)",   # teal
        "card": "rgba(255, 255, 255, 0.06)",
        "card_solid": "rgba(22, 28, 48, 0.92)",
        "input": "rgba(255, 255, 255, 0.07)",
        "border": "rgba(255, 255, 255, 0.14)",
        "hi": "rgba(255, 255, 255, 0.22)",
        "shadow": "rgba(0, 0, 0, 0.35)",
        "muted": "rgba(232, 234, 240, 0.62)",
        "pos": "#3ddc97", "pos_bg": "rgba(61, 220, 151, 0.20)",
        "neg": "#ff6b6b", "neg_bg": "rgba(255, 107, 107, 0.20)",
        "be_bg": "rgba(160, 170, 190, 0.20)",
        "gold": "#e0b43a", "gold2": "#f6d77a", "on_gold": "#1b1405",
    },
    "light": {
        "bg": "#f4f1ea",
        "blob1": "rgba(242, 190, 70, 0.30)",
        "blob2": "rgba(110, 160, 255, 0.28)",
        "blob3": "rgba(120, 210, 190, 0.22)",
        "card": "rgba(255, 255, 255, 0.55)",
        "card_solid": "rgba(255, 255, 255, 0.94)",
        "input": "rgba(255, 255, 255, 0.70)",
        "border": "rgba(255, 255, 255, 0.85)",
        "hi": "rgba(255, 255, 255, 0.95)",
        "shadow": "rgba(30, 40, 80, 0.10)",
        "muted": "rgba(29, 36, 51, 0.62)",
        "pos": "#12925f", "pos_bg": "rgba(18, 146, 95, 0.16)",
        "neg": "#d63c3c", "neg_bg": "rgba(214, 60, 60, 0.14)",
        "be_bg": "rgba(120, 130, 150, 0.16)",
        "gold": "#b8860b", "gold2": "#e6b94a", "on_gold": "#ffffff",
    },
}

_GLASS = """
  box-sizing: border-box;
  background: var(--g-card);
  -webkit-backdrop-filter: blur(var(--g-blur)) saturate(170%);
  backdrop-filter: blur(var(--g-blur)) saturate(170%);
  border: 1px solid var(--g-border);
  border-radius: 20px;
  box-shadow: 0 10px 30px var(--g-shadow), inset 0 1px 0 var(--g-hi);
"""

_CSS = """
:root {{ {vars} --g-blur: 22px; }}
@media (max-width: 640px) {{ :root {{ --g-blur: 14px; }} }}

.stApp {{
  background:
    radial-gradient(900px 520px at 0% -10%, var(--g-blob1), transparent 62%),
    radial-gradient(800px 560px at 105% 15%, var(--g-blob2), transparent 60%),
    radial-gradient(760px 520px at 40% 115%, var(--g-blob3), transparent 60%),
    var(--g-bg) !important;
  background-attachment: fixed !important;
}}
[data-testid="stHeader"] {{ background: transparent !important; }}
[data-testid="stSidebar"] {{
  background: var(--g-card) !important;
  -webkit-backdrop-filter: blur(28px) saturate(160%); backdrop-filter: blur(28px) saturate(160%);
  border-right: 1px solid var(--g-border);
}}
[data-testid="stSidebarNavLink"] {{ border-radius: 12px; }}

h1 {{ font-weight: 750 !important; letter-spacing: -0.02em; }}

/* glass surfaces */
[data-testid="stExpander"] details,
[data-testid="stMetric"],
[data-testid="stDataFrame"],
[data-testid="stVegaLiteChart"],
[class*="st-key-glass"] {{ {glass} }}
[data-testid="stExpander"] details {{ overflow: hidden; }}
[data-testid="stExpander"] summary {{ font-weight: 600; background: transparent !important; }}
[data-testid="stExpanderDetails"] {{ background: transparent !important; }}
[data-testid="stExpander"] summary:hover {{ background: var(--g-input); }}
[data-testid="stMetric"] {{ padding: 12px 14px; }}
[data-testid="stMetricLabel"] {{ color: var(--g-muted); }}
[data-testid="stDataFrame"] {{ padding: 6px; }}
[data-testid="stVegaLiteChart"] {{ padding: 10px 6px 4px; }}
[class*="st-key-glass"] {{ padding: 14px 16px; }}

/* inputs */
[data-baseweb="input"], [data-baseweb="base-input"], [data-baseweb="textarea"],
[data-baseweb="select"] > div, [data-testid="stDateInputField"] {{
  background: var(--g-input) !important;
  border-radius: 12px !important;
  border-color: var(--g-border) !important;
}}
[data-baseweb="input"] input, [data-baseweb="textarea"] textarea {{ background: transparent !important; }}
[data-testid="stNumberInputStepDown"], [data-testid="stNumberInputStepUp"] {{ background: transparent !important; }}
[data-baseweb="tag"] {{ border-radius: 999px !important; }}

/* buttons: capsules; primary = liquid gold */
.stButton button, .stDownloadButton button {{
  border-radius: 999px !important;
  border: 1px solid var(--g-border) !important;
  background: var(--g-card) !important;
  -webkit-backdrop-filter: blur(12px); backdrop-filter: blur(12px);
  box-shadow: 0 4px 14px var(--g-shadow), inset 0 1px 0 var(--g-hi);
  transition: transform .12s ease, box-shadow .12s ease;
}}
.stButton button:hover, .stDownloadButton button:hover {{ transform: translateY(-1px); }}
.stButton button[kind="primary"], [data-testid="stBaseButton-primary"] {{
  background: linear-gradient(135deg, var(--g-gold2), var(--g-gold)) !important;
  color: var(--g-on-gold) !important;
  border: 1px solid rgba(255, 255, 255, 0.45) !important;
  box-shadow: 0 8px 22px rgba(224, 180, 58, 0.35), inset 0 1px 0 rgba(255, 255, 255, 0.6);
  font-weight: 650;
}}

[data-testid="stAlert"] > div {{ border-radius: 16px; -webkit-backdrop-filter: blur(12px); backdrop-filter: blur(12px); }}
[data-testid="stProgressBarTrack"], [data-testid="stProgress"] div[role="progressbar"] > div {{ border-radius: 999px; }}

/* stat cards (stat_cards()) */
.g-stats {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap: 10px; margin: 4px 0 12px; }}
.g-stat {{ {glass} padding: 12px 14px; border-radius: 18px; min-width: 0; }}
.g-stat .l {{ font-size: 12.5px; color: var(--g-muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
.g-stat .v {{ font-size: 24px; font-weight: 700; letter-spacing: -0.01em; margin-top: 2px; white-space: nowrap; }}
.g-stat.pos .v {{ color: var(--g-pos); }}
.g-stat.neg .v {{ color: var(--g-neg); }}
@media (max-width: 420px) {{ .g-stats {{ grid-template-columns: repeat(2, 1fr); }} .g-stat .v {{ font-size: 20px; }} }}

/* ---- motion: hover lift + light sweep (mouse devices), press feedback (touch) ---- */
.g-stat, [data-testid="stMetric"], [class*="st-key-glass"], [data-testid="stExpander"] details,
[data-testid="stDataFrame"], [data-testid="stVegaLiteChart"], [data-testid="stSidebarNavLink"] {{
  transition: transform .22s cubic-bezier(.2,.8,.2,1), box-shadow .22s ease, border-color .22s ease,
              background-color .22s ease;
}}
.g-stat {{ position: relative; overflow: hidden; }}
.g-stat::after {{
  content: ""; position: absolute; inset: 0; pointer-events: none;
  background: linear-gradient(115deg, transparent 30%, var(--g-hi) 48%, transparent 66%);
  transform: translateX(-120%); opacity: .55;
}}
@media (hover: hover) {{
  .g-stat:hover, [data-testid="stMetric"]:hover, [class*="st-key-glass"]:hover {{
    transform: translateY(-4px) scale(1.015);
    box-shadow: 0 18px 40px var(--g-shadow), 0 0 0 1px var(--g-hi), inset 0 1px 0 var(--g-hi);
  }}
  .g-stat:hover::after {{ transform: translateX(120%); transition: transform .9s ease; }}
  .g-stat.pos:hover {{ box-shadow: 0 18px 40px var(--g-shadow), 0 0 22px var(--g-pos-bg), inset 0 1px 0 var(--g-hi); }}
  .g-stat.neg:hover {{ box-shadow: 0 18px 40px var(--g-shadow), 0 0 22px var(--g-neg-bg), inset 0 1px 0 var(--g-hi); }}
  [data-testid="stExpander"] details:hover, [data-testid="stDataFrame"]:hover,
  [data-testid="stVegaLiteChart"]:hover {{
    border-color: var(--g-hi);
    box-shadow: 0 14px 36px var(--g-shadow), 0 0 0 1px var(--g-hi), inset 0 1px 0 var(--g-hi);
  }}
  [data-testid="stSidebarNavLink"]:hover {{ transform: translateX(4px); }}
  .stButton button:hover, .stDownloadButton button:hover {{
    transform: translateY(-2px) scale(1.03);
    box-shadow: 0 10px 24px var(--g-shadow), inset 0 1px 0 var(--g-hi);
  }}
  [data-testid="stBaseButton-primary"]:hover {{ filter: brightness(1.06) saturate(1.1); }}
}}
.stButton button:active, .stDownloadButton button:active, .g-stat:active,
[class*="st-key-glass"]:active {{ transform: scale(.97); transition-duration: .08s; }}
@media (prefers-reduced-motion: reduce) {{
  *, *::before, *::after {{ transition: none !important; animation: none !important; }}
  .g-stat:hover, .stButton button:hover {{ transform: none !important; }}
}}

/* devices without backdrop-filter: a more opaque card instead of glass */
@supports not ((backdrop-filter: blur(1px)) or (-webkit-backdrop-filter: blur(1px))) {{
  [data-testid="stExpander"] details, [data-testid="stMetric"], [data-testid="stDataFrame"],
  [data-testid="stVegaLiteChart"], [class*="st-key-glass"], .g-stat, [data-testid="stSidebar"] {{
    background: var(--g-card-solid) !important;
  }}
}}
"""


def current_mode() -> str:
    """'light' or 'dark' from the viewer's Streamlit theme; dark when unknown (tests, bare mode)."""
    try:
        mode = getattr(st.context.theme, "type", None)
    except Exception:  # noqa: BLE001 - no script context
        mode = None
    return mode if mode in PALETTES else "dark"


def css_for(mode: str) -> str:
    pal = PALETTES.get(mode, PALETTES["dark"])
    css_vars = " ".join(f"--g-{k.replace('_', '-')}: {v};" for k, v in pal.items())
    return "<style>" + _CSS.format(vars=css_vars, glass=_GLASS) + "</style>"


def inject() -> None:
    st.html(css_for(current_mode()))


def stat_cards(items: list[tuple[str, str, str]]) -> str:
    """Glass stat tiles. items = (label, value, tone) with tone 'pos' | 'neg' | ''."""
    cells = "".join(
        f'<div class="g-stat {escape(tone)}"><div class="l">{escape(label)}</div>'
        f'<div class="v">{escape(value)}</div></div>'
        for label, value, tone in items)
    return f'<div class="g-stats">{cells}</div>'
