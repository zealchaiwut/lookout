"""#203: header, switcher and sidebar take the project from the page (in-process, no HTTP)."""
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import render_site  # noqa: E402

VAULT = ROOT / "vault"
TABS = ["index.html", "features/index.html", "screens/index.html", "wiki/index.html",
        "diagrams/index.html", "map/index.html", "trace/index.html", "findings/index.html"]


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    out = tmp_path_factory.mktemp("site203")
    render_site.generate_site(VAULT, out)
    return out


def _targets():
    return render_site.load_targets_config(None)["targets"]


def _switcher(h):
    return re.search(r'<span class="dot"></span><span>([^<]*)</span>', h).group(1)


def _nav(h):
    nav = re.search(r'<nav class="shell-nav".*?</nav>', h, re.S).group(0)
    return re.findall(r'href="([^"]*)"', nav)


def _resolve(page_rel, href):
    parts = page_rel.split("/")[:-1]
    for seg in href.split("/"):
        if seg == "..":
            parts.pop()
        elif seg:
            parts.append(seg)
    return "/".join(parts)


def test_203__every_project_page_nav_and_switcher(site):
    n = 0
    for proj in _targets():
        for f in (site / proj).rglob("*.html"):
            rel = f.relative_to(site).as_posix()
            h = f.read_text(errors="ignore")
            if 'class="shell"' not in h:
                continue
            n += 1
            assert _switcher(h) == proj, rel
            for href in _nav(h):
                assert _resolve(rel, href).startswith(proj + "/"), (rel, href)
    assert n > 50


def test_203__switch_to_other_project_same_tab_or_overview(site):
    h = (site / "perf-coach/map/index.html").read_text()
    menu = re.search(r'<ul>(.*?)</ul>', re.search(r'<details class="shell-projects">.*?</details>', h, re.S).group(0), re.S).group(1)
    links = dict((t, _resolve("perf-coach/map/index.html", href))
                 for href, t in re.findall(r'href="([^"]*)"[^>]*>([^<]+)</a>', menu))
    assert links["commander"] in ("commander/map/index.html", "commander/index.html")
    assert (site / links["commander"]).is_file()


def test_203__sidebar_on_all_eight_tabs(site):
    for proj in _targets():
        for t in TABS:
            assert "feature-tree" in (site / proj / t).read_text(), f"{proj}/{t}"


def test_203__landing_shows_choose_a_project(site):
    h = (site / "index.html").read_text()
    assert _switcher(h) == "Choose a project"
    assert _nav(h) == ["index.html"]


def test_203__header_stays_on_one_line_css():
    css = render_site.SHELL_CSS
    m = re.search(r"@media \(min-width: 1100px\) \{(.*?)\n\}", css, re.S)
    assert m and "flex-wrap: nowrap" in m.group(1)
    assert "white-space: nowrap" in m.group(1)
