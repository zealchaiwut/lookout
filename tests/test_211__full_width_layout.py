"""#211: full-width layout, phone layout, Resync panel behaviour."""
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import render_site  # noqa: E402
import uat_crawl  # noqa: E402

TARGETS = "snapshot_branch: develop\ntargets:\n  alpha:\n    github: x/alpha\n"


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    base = tmp_path_factory.mktemp("w211")
    (base / "vault" / "projects").mkdir(parents=True)
    (base / "t.yaml").write_text(TARGETS)
    render_site.generate_site(base / "vault", base / "site", base / "t.yaml")
    return base / "site"


def test_211__content_has_no_width_cap_only_prose_capped(built):  # #319 removed the 1280px cap
    css = (built / "style.css").read_text()
    assert "1280px" not in css and re.search(r"\.content \{ max-width: none", css)
    assert ":is(p, ul, ol" in css  # only prose is capped; cards and tables use the full width


def test_211__resync_panel_has_title_close_dialog_and_backdrop(built):
    t = (built / "alpha" / "index.html").read_text()
    assert 'role="dialog"' in t and 'aria-modal="true"' in t
    assert 'class="resync-title"' in t and "data-resync-close" in t
    assert 'class="resync-backdrop"' in t
    assert re.search(r'class="shell-resync"[^>]*aria-label="Resync"', t)


def test_211__phone_css_two_row_header_and_icon_button(built):
    css = (built / "style.css").read_text()
    assert ".shell-search { order: 4; flex: 1 1 100%" in css
    assert re.search(r"\.shell-resync-label[^{]*\{ display: none", css)


def test_211__sidebar_drawer_button_and_js(built):
    t = (built / "alpha" / "index.html").read_text()
    assert 'data-sidebar-toggle' in t
    js = (ROOT / "site/assets/lookout.js").read_text()
    assert "js-drawer" in js and "Escape" in js and '"Tab"' in js


def test_211__browser_checks_pass_when_playwright_installed(built):
    pytest.importorskip("playwright.sync_api")
    res = uat_crawl.browser_checks(built)
    if res is None:
        pytest.skip("no browser binary")
    assert not any(res.values()), res
