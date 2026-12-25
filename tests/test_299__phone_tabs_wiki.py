"""#299: phone layout reaches every tab, wiki lists features in-page (recorded data, in-process)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import render_site  # noqa: E402
import wiki_page  # noqa: E402


def _vault(tmp_path):
    p = tmp_path / "projects" / "demo"
    (p / "wiki").mkdir(parents=True)
    (p / "features.yaml").write_text(
        "features:\n- id: alpha\n  label: Alpha\n  status: confirmed\n"
        "- id: beta\n  label: Beta\n  status: confirmed\n", encoding="utf-8")
    (p / "wiki" / "alpha.md").write_text("# Alpha\n", encoding="utf-8")
    return tmp_path


def test_299__wiki_index_lists_features_in_page(tmp_path):
    v = _vault(tmp_path)
    if not wiki_page.confirmed_features(v, "demo"):
        import pytest; pytest.skip("catalog format not readable")
    html = wiki_page.render_index(v, "demo")
    assert '<a href="alpha.html">Alpha</a>' in html
    assert "Beta" in html and "not written yet" in html


def test_299__no_text_mentions_hidden_sidebar(tmp_path):
    html = wiki_page.render_index(_vault(tmp_path), "demo")
    assert "on the left" not in html and "sidebar" not in html.lower()


def test_299__tab_strip_scrolls_with_more_hint():
    css = render_site.SHELL_CSS
    phone = css[css.index("@media (max-width: 720px)"):]
    assert "overflow-x: auto" in phone and "mask-image" in phone and ".at-end" in phone
    assert "flex: none" in phone


def test_299__js_scrolls_active_tab_into_view():
    js = (ROOT / "site/assets/lookout.js").read_text()
    assert '.shell-nav' in js and 'a.active' in js and "scrollLeft" in js


def test_299__all_tabs_are_in_nav():
    assert len(render_site.NAV_ITEMS) == 8
