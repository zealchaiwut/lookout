"""#202: one folder per project for every tab; old shared URLs redirect (in-process, no HTTP)."""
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
OLD = ["features", "screens", "map", "trace", "findings", "diagrams"]


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    out = tmp_path_factory.mktemp("site202")
    render_site.generate_site(VAULT, out)
    return out


def _projects(site):
    cfg = render_site.load_targets_config(None)
    return list(cfg.get("targets", []))


def test_202__every_target_has_all_eight_tabs(site):
    projects = _projects(site)
    assert projects
    for p in projects:
        for t in TABS:
            assert (site / p / t).is_file(), f"{p}/{t}"


def test_202__features_page_is_project_only_and_small(site):
    page = site / "perf-coach" / "features" / "sort.html"
    html = page.read_text()
    assert page.stat().st_size < 640 * 1024  # #324: sort page keeps the whole queue (590KB on today's vault); #250 adds doc paragraph + code matches + merge select per detail
    assert html.count('<li class="fp-row') == 156
    assert 'id="p-perf-coach"' in html
    for other in ("asset-studio", "viral-radar", "crux"):
        assert f'id="p-{other}"' not in html


def test_202__map_feature_page_shows_only_that_feature(site):
    html = (site / "perf-coach" / "map" / "race-finish-estimate.html").read_text()
    assert html.count('class="mp-feature"') == 1
    assert 'id="feature-race-finish-estimate"' in html
    assert (site / "perf-coach" / "trace" / "race-finish-estimate.html").is_file()


def test_202__wiki_pages_in_project_folder_with_redirect(site):
    assert (site / "perf-coach" / "wiki" / "race-finish-estimate.html").is_file()
    old = (site / "notes/projects/perf-coach/wiki/race-finish-estimate.html").read_text()
    assert "refresh" in old and "perf-coach/wiki/race-finish-estimate.html" in old.replace("../", "")


def test_202__old_shared_urls_redirect_to_landing(site):
    for t in OLD:
        h = (site / t / "index.html").read_text()
        assert 'http-equiv="refresh"' in h and "../index.html" in h and len(h) < 600, t
    assert not (site / "go").exists()


def test_202__no_cross_project_links(site):
    projects = _projects(site)
    for p in projects:
        others = [q for q in projects if q != p]
        for f in (site / p).rglob("*.html"):
            if f.relative_to(site / p).parts[0] == "diagrams":
                continue
            h = re.sub(r'<details class="shell-projects".*?</details>', "", f.read_text(), flags=re.S)
            for href in re.findall(r'href="([^"#]+)"', h):
                tgt = (f.parent / href).resolve()
                try:
                    rel = tgt.relative_to(site.resolve()).parts
                except ValueError:
                    continue
                assert not (rel and rel[0] in others), f"{f} -> {href}"


def test_202__project_without_data_gets_empty_state(site):
    for p in _projects(site):
        for t in ("map", "trace", "screens"):
            assert (site / p / t / "index.html").read_text()
