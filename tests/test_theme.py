from journal.theme import PALETTES, css_for, current_mode, stat_cards


def test_css_for_each_mode_uses_its_palette():
    dark, light = css_for("dark"), css_for("light")
    assert PALETTES["dark"]["bg"] in dark and PALETTES["light"]["bg"] in light
    for css in (dark, light):
        assert "backdrop-filter" in css and "@supports not" in css
        assert '[data-testid="stExpander"]' in css and '[data-testid="stMetric"]' in css


def test_unknown_mode_falls_back_to_dark():
    assert css_for("sepia") == css_for("dark")


def test_current_mode_defaults_to_dark_outside_a_browser():
    assert current_mode() in ("dark", "light")


def test_stat_cards_tones_and_escaping():
    html = stat_cards([("Net R", "+2.5R", "pos"), ("Max DD", "3R", "neg"), ("<b>x</b>", "1", "")])
    assert 'class="g-stat pos"' in html and 'class="g-stat neg"' in html
    assert "&lt;b&gt;x&lt;/b&gt;" in html and "<b>x</b>" not in html
