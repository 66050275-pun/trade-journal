"""Streamlit entry point (streamlit.app: main file path = streamlit_app.py)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from journal.app import main  # noqa: E402

main()
