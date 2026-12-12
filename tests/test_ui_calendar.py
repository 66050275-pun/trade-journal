from datetime import datetime

from streamlit.testing.v1 import AppTest

from journal import stats
from journal.calc import recompute
from journal.models import Trade
from journal.store import MemoryStore
from journal.ui_calendar import render_month_html
from tests.fakes import STORES, run_page


def mk(day: int, r, status="Closed", month=12):
    return recompute(Trade(trade_time=datetime(2026, month, day, 10, 0), direction="Buy",
                           entry=2350.0, sl=2345.0, tp=2365.0, status=status, r_manual=r))


def test_render_has_header_and_week_column():
    html = render_month_html(stats.month_view([], 2026, 12))
    for label in ["จ", "อ", "พ", "พฤ", "ศ", "ส", "อา", "สัปดาห์"]:
        assert f">{label}<" in html
    assert "repeat(7, 1fr) 1.2fr" in html


def test_render_classes_and_formats():
    view = stats.month_view([mk(8, 2.0), mk(9, -1.0), mk(10, None, status="Open"),
                             mk(11, 0.05)], 2026, 12)
    html = render_month_html(view)
    assert 'class="day pos"' in html and "+2R" in html
    assert 'class="day neg"' in html and "−1R" in html
    assert 'class="day be"' in html
    assert "●" in html
    assert "2ไม้" not in html and "1ไม้" in html


def test_render_empty_month():
    html = render_month_html(stats.month_view([], 2026, 12))
    assert 'class="day pos"' not in html and 'class="day neg"' not in html
    assert html.index('class="day out"') < html.index(">1<")  # Dec 2026 starts on Tuesday


def test_calendar_page_prev_next():
    STORES["cal"] = MemoryStore([mk(8, 2.0)])
    at = AppTest.from_function(run_page, args=("journal.ui_calendar", "cal"), default_timeout=20)
    at.session_state["cal_ym"] = (2027, 1)
    at.run()
    assert not at.exception
    at.button(key="c_prev").click().run()
    assert at.session_state["cal_ym"] == (2026, 12)
    assert any("+2R" in h.value for h in at.html) or any("+2R" in m.value for m in at.markdown)
    at.button(key="c_next").click().run()
    assert at.session_state["cal_ym"] == (2027, 1)
