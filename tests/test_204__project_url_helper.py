"""#204: every generated tab link goes through project_url (in-process, no HTTP)."""
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import render_site  # noqa: E402
from project_urls import project_url  # noqa: E402

VAULT = ROOT / "vault"
TAB_PATH = re.compile(r"""["'/{}](features|screens|wiki|diagrams|map|trace|findings)/(index\.html|\{[^}]*\}\.html|[a-z]+\.html)""")
BUILDERS = ["render_site.py", "project_home.py", "search_index.py", "serve_site.py", "screens_page.py",
            "map_view.py", "trace_view.py", "features_page.py", "findings.py", "feature_catalog.py"]


def test_204__helper_shapes():
    assert project_url("p", "overview") == "p/index.html"
    assert project_url("p", "features") == "p/features/index.html"
    assert project_url("p", "wiki", "x") == "p/wiki/x.html"
    assert project_url("p", "diagrams", frag="system") == "p/diagrams/index.html#system"
    assert project_url("p", "trace", "x", rel_to="p/map/x.html") == "../trace/x.html"
    assert project_url("p", "features", rel_to="p/index.html") == "features/index.html"
    assert project_url("p", "findings", frag="a1", absolute=True) == "/p/findings/index.html#a1"
    with pytest.raises(ValueError):
        project_url("p", "nope")


def test_204__no_hardcoded_tab_paths_outside_helper():
    tabs = "features|screens|wiki|diagrams|map|trace|findings"
    pats = [re.compile(rf"""/({tabs})/(index|\{{[^}}]*\}})\.html"""),      # .../<tab>/index.html, /<tab>/{id}.html
            re.compile(rf"""["'](\.\./)*({tabs})/(index|\{{[^}}]*\}})\.html"""),  # "../trace/{id}.html"
            re.compile(rf"""(href|url)\w*\s*=\s*f["'](\.\./)*({tabs})/\{{""")]               # f"wiki/{id}..."
    bad = []
    for fn in BUILDERS:
        for n, line in enumerate((ROOT / fn).read_text().splitlines(), 1):
            if line.lstrip().startswith(('"""', "#")) or "project_url(" in line:
                continue
            if any(p.search(line) for p in pats):
                bad.append(f"{fn}:{n}: {line.strip()}")
    assert not bad, "\n".join(bad)


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    out = tmp_path_factory.mktemp("site204")
    render_site.generate_site(VAULT, out)
    return out


def _hrefs(html):
    return re.findall(r'href="([^"#][^"]*?)(?:#[^"]*)?"', html)


def test_204__start_here_and_system_links_are_project_pages(site):
    html = (site / "perf-coach" / "index.html").read_text()
    assert 'href="features/index.html"' in html
    assert 'href="diagrams/index.html#system"' in html
    sysd = (site / "perf-coach" / "diagrams" / "index.html").read_text()
    assert 'id="system"' in sysd


def test_204__main_features_links_resolve_in_project(site):
    page = site / "perf-coach" / "index.html"
    html = page.read_text()
    block = html[html.index('class="ph-features"'):]
    block = block[:block.index("</section>")]
    links = _hrefs(block)
    assert links
    for h in links:
        assert not h.startswith(("http", "/")), h
        assert (page.parent / h).resolve().is_file(), h
        if "notes/" not in h:
            assert (page.parent / h).resolve().is_relative_to(site / "perf-coach")


def test_204__search_hits_are_project_scoped(site):
    import search_index
    assert search_index.project_url is project_url
