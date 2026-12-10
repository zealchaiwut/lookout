"""Issue #210 — Trace: symptom first, readable diagram, text list collapsed, one page per feature."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import trace_view as tv  # noqa: E402

VAULT = ROOT / "vault"
SLUG = "activity-sync-and-reconcile"


def _g():
    return tv.map_view.load_graphs(VAULT, "perf-coach")


def test_210__index_shows_symptom_field_before_other_content():
    html = tv.render_trace_html("perf-coach", _g(), VAULT)
    assert html.index("data-trace-search") < html.index("trace-top5") < html.index("trace-features")


def test_210__index_lists_five_most_traced_features():
    html = tv.render_trace_html("perf-coach", _g(), VAULT)
    top = re.search(r'<ol class="trace-top">(.*?)</ol>', html, re.S).group(1)
    assert top.count("<li>") == min(5, len(_g()))


def test_210__symptom_matches_render_feature_chips():
    html = tv.render_trace_html("perf-coach", _g(), VAULT, query="duplicate activity after sync")
    assert 'class="chip best"' in html and f'href="{SLUG}.html"' in html


def test_210__every_feature_has_its_own_page(tmp_path):
    import render_site
    render_site.generate_site(VAULT, tmp_path)
    for slug in _g():
        assert (tmp_path / "perf-coach" / "trace" / f"{slug}.html").is_file()


def test_210__diagram_labels_at_least_13px_and_not_shrunk():
    svg = tv.render_trace_svg(_g()[SLUG])
    sizes = [int(x) for x in re.findall(r"font:(\d+)px", svg)]
    assert sizes and min(sizes) >= 13
    root = re.search(r"<svg [^>]*>", svg).group(0)
    assert 'width="100%"' not in root and re.search(r'width="\d+"', root)


def test_210__text_list_collapsed_by_default():
    html = tv.render_trace_feature("perf-coach", SLUG, _g())
    m = re.search(r'<details class="trace-text"[^>]*>', html)
    assert m and " open" not in m.group(0)
    assert "Open as text list" in html and 'class="trace-paths"' in html


def test_210__side_panel_beside_diagram_scrolls_inside_panel():
    html = tv.render_trace_feature("perf-coach", SLUG, _g())
    assert html.index('class="trace-diagram"') < html.index('class="tp"')
    css = (ROOT / "site/assets/lookout.css").read_text()
    assert re.search(r"\.trace-diagram \{[^}]*overflow-x: auto", css)
    assert ".trace-layout" in css


def test_210__no_tinted_background_on_trace_section():
    css = (ROOT / "site/assets/lookout.css").read_text()
    for sel in re.findall(r"(\.trace-[\w-]+)[^{]*\{([^}]*)\}", css):
        assert "accent-tint" not in sel[1]
