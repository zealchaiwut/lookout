"""Issue #163 — top bar, project switcher and footer stamp."""
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import render_site as rs  # noqa: E402

LABELS = ["Overview", "Features", "Screens", "Wiki", "Diagrams", "Map", "Trace", "Findings"]


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    vault = tmp_path_factory.mktemp("v")
    for proj in ("alpha", "beta"):
        p = vault / "projects" / proj
        (p / "atlas").mkdir(parents=True)
        (p / "situation.md").write_text("# Sit\n\ntext\n")
        (p / "atlas" / "flow.md").write_text("# Flow\n\ntext\n")
        snap = p / "raw" / "2026-05-01T10:00:00Z"
        snap.mkdir(parents=True)
        (snap / "manifest.json").write_text(json.dumps(
            {"timestamp": "2026-05-01T10:00:00Z", "sha": "abc123def456", "branch": "trunk"}))
    ty = tmp_path_factory.mktemp("t") / "targets.yaml"
    ty.write_text("snapshot_branch: trunk\ntargets:\n  alpha: {}\n  beta: {}\n  gamma: {}\n")
    out = tmp_path_factory.mktemp("o")
    rs.generate_site(vault, out, targets_yaml=ty)
    return out


def _hrefs(text, cls):
    blk = re.search(rf'<(nav|ul)[^>]*{cls}.*?</\1>|<details class="{cls}">.*?</details>', text, re.S).group(0)
    return re.findall(r'href="([^"]+)"', blk)


def test_163__nav_order(built):
    t = (built / "alpha/index.html").read_text()  # the landing shows only Overview (#203)
    nav = re.search(r'<nav class="shell-nav".*?</nav>', t, re.S).group(0)
    assert re.findall(r">(\w+)</a>", nav) == LABELS


def test_163__header_layout_and_no_resync_bar(built):
    t = (built / "index.html").read_text()
    order = [t.index(x) for x in ('class="shell-brand"', 'class="shell-projects"',
                                  'class="shell-nav"', 'class="shell-search"', 'class="shell-resync"')]
    assert order == sorted(order)
    assert "resync-bar" not in t


def test_163__footer_on_every_page(built):
    pages = [p for p in built.rglob("*.html") if 'http-equiv="refresh"' not in p.read_text()]  # redirects: no shell
    assert len(pages) > 5
    for p in pages:
        t = p.read_text()
        assert '<header class="shell">' in t, p
        foot = re.search(r'<footer class="shell-footer">.*?</footer>', t, re.S)
        assert foot and "trunk · " in foot.group(0), p
        assert t.count('class="version-stamp"') == 1
        assert t.index("</footer>") > t.index("</main>")


def test_163__switcher_lists_all_targets_same_page_type(built):
    t = (built / "notes/projects/alpha/situation.html").read_text()
    sw = re.search(r'<details class="shell-projects">.*?</details>', t, re.S).group(0)
    for name in ("alpha", "beta", "gamma"):
        assert f">{name}</a>" in sw
    # on a Wiki page, switching lands on the other project's Wiki page
    assert 'href="../../../beta/wiki/index.html"' in sw
    # every project owns every tab, so a project with no wiki still has the page (#202)
    assert 'href="../../../gamma/wiki/index.html"' in sw


def test_163__nav_links_never_404(built):
    for p in built.rglob("*.html"):
        t = p.read_text()
        for blk in re.findall(r'<header class="shell">.*?</header>', t, re.S):
            for href in re.findall(r'href="([^"#]+)"', blk):
                assert (p.parent / href).resolve().is_file(), (p, href)


def test_163__missing_section_index_explains(built):
    t = (built / "alpha/screens/index.html").read_text()
    assert "No Screens data" in t and "empty-state" in t


def test_163__missing_page_explains_and_links_index(built):
    assert not (built / "go").exists()
    t = (built / "gamma/map/index.html").read_text()
    assert "No map for" in t and "gamma" in t
    assert 'href="../index.html"' in t or 'href="../../index.html"' in t


def test_163__no_js_resync_is_link_and_panel_has_actions(built):
    t = (built / "alpha/index.html").read_text()
    assert re.search(r'<a class="shell-resync" href="(?:\.\./)*resync\.html"', t)
    assert (built / "resync.html").is_file()
    panel = re.search(r'<div class="resync-panel".*?</div>', t, re.S).group(0)
    assert 'action="/resync"' in panel and 'action="/resync/alpha"' in panel
    assert "<details" in t  # switcher works without JS


def test_163__js_toggles_panel():
    js = (ROOT / "site/assets/lookout.js").read_text()
    assert "data-resync-toggle" in js and "resync-panel" in js


def test_163__narrow_viewport_wraps(built):
    css = (built / "style.css").read_text()
    assert re.search(r"\.shell \{[^}]*flex-wrap: wrap", css)
    assert re.search(r"\.shell-nav \{[^}]*flex-wrap: wrap", css)
    assert re.search(r"@media \(max-width: 720px\)[^@]*\.shell-nav \{[^}]*overflow-x: auto", css)


def test_163__serve_site_has_no_toolbar():
    import serve_site
    assert not hasattr(serve_site, "_toolbar")
