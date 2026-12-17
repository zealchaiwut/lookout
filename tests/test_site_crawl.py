"""#206: the site crawler (scripts/uat_crawl.py) on a site built from a fixture vault (in-process, no HTTP)."""
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import render_site  # noqa: E402
import uat_crawl  # noqa: E402

TARGETS = "snapshot_branch: develop\ntargets:\n  alpha:\n    github: x/alpha\n  beta:\n    github: x/beta\n"


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    base = tmp_path_factory.mktemp("crawl206")
    vault = base / "vault"
    (vault / "projects").mkdir(parents=True)
    (base / "targets.yaml").write_text(TARGETS)
    out = base / "site"
    render_site.generate_site(vault, out, base / "targets.yaml")
    return out


@pytest.fixture
def site(built, tmp_path):
    import shutil
    dst = tmp_path / "site"
    shutil.copytree(built, dst)
    return dst


def _fails(site):
    return {k: v for k, v in uat_crawl.static_checks(site).items() if v}


def test_206__fixture_site_passes_static_checks(built):
    assert _fails(built) == {}


def test_206__script_runs_on_a_site_dir(built):
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "uat_crawl.py"), str(built),
                        "--no-report", "--no-browser"], capture_output=True, text=True, stdin=subprocess.DEVNULL)
    assert r.returncode == 0, r.stdout + r.stderr


def test_206__broken_link_and_missing_fragment_fail(site):
    p = site / "alpha" / "index.html"
    p.write_text(p.read_text().replace("</body>", '<a href="nope.html">x</a><a href="features/index.html#ghost">y</a></body>'))
    f = _fails(site)
    assert any("nope.html" in x for x in f["links"])
    assert any("#ghost" in x for x in f["fragments"])


def test_206__shared_tab_page_fails(site):
    (site / "features" / "index.html").write_text("<html><body><h1>All features</h1></body></html>")
    assert _fails(site)["shared_tabs"]


def test_206__wrong_project_nav_fails(site):
    p = site / "alpha" / "map" / "index.html"
    p.write_text(p.read_text().replace('href="../../alpha/trace/index.html"', 'href="../../beta/trace/index.html"', 1))
    f = _fails(site)
    assert f.get("header")


def test_206__cross_project_link_outside_switcher_fails(site):
    p = site / "alpha" / "index.html"
    p.write_text(p.read_text().replace("</body>", '<a href="../beta/index.html">b</a></body>'))
    assert _fails(site)["cross_project"]


def test_206__missing_tab_oversize_and_placeholder_fail(site):
    (site / "beta" / "trace" / "index.html").unlink()
    (site / "alpha" / "big.html").write_text("<html><body>" + "x" * 410_000 + "</body></html>")
    p = site / "alpha" / "wiki" / "index.html"
    p.write_text(p.read_text().replace("</body>", "<p>[UAT url] [YOUR NAME]</p></body>"))
    f = _fails(site)
    assert any("beta/trace" in x for x in f["tabs"])
    assert any("big.html" in x for x in f["size"])
    assert f["placeholders"]


def test_206__report_lists_counts_and_expected_browser_failures(built, monkeypatch):
    monkeypatch.setitem(uat_crawl.EXPECTED_BROWSER, "nav_keeps_project", "Fix C")
    fake = {k: [] for k in uat_crawl.BROWSER_CHECKS}
    fake["nav_keeps_project"] = ["alpha/index.html @390: x"]
    md = uat_crawl.build_report(built, uat_crawl.static_checks(built), fake, "2026-01-01")
    assert "Counts per check" in md and "nav_keeps_project" in md
    assert "expected" in md and uat_crawl.EXPECTED_BROWSER["nav_keeps_project"] in md
    assert "skipped" in uat_crawl.build_report(built, uat_crawl.static_checks(built), None, "2026-01-01")


def test_206__browser_checks_when_playwright_installed(built):
    pytest.importorskip("playwright.sync_api")
    res = uat_crawl.browser_checks(built)
    if res is None:
        pytest.skip("no browser binary")
    assert not res["console_errors"] and not res["no_hscroll"]


def test_211__no_browser_check_is_expected_to_fail():
    assert uat_crawl.EXPECTED_BROWSER == {}
    assert {"right_gap", "resync_panel"} <= set(uat_crawl.BROWSER_CHECKS)
