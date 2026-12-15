"""#256: the crawler's new checks catch the pre-sprint defects and pass on the current markup (in-process, no HTTP)."""
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import render_site  # noqa: E402
import uat_crawl  # noqa: E402

NEW = ("element_overflow", "diagram_label_size", "review_queue_moves", "wiki_sidebar_links")


def test_256__checks_registered():
    assert set(NEW) <= set(uat_crawl.BROWSER_CHECKS) and "diagram_links" in uat_crawl.STATIC_CHECKS
    assert not set(NEW) & set(uat_crawl.EXPECTED_BROWSER)
    assert uat_crawl.MIN_LABEL_PX == 12


# ---- static: /diagrams/ links while ui.show_diagrams is false ----

@pytest.fixture(scope="module")
def built(tmp_path_factory):
    base = tmp_path_factory.mktemp("crawl256")
    (base / "vault" / "projects").mkdir(parents=True)
    (base / "t.yaml").write_text("snapshot_branch: develop\ntargets:\n  alpha:\n    github: x/alpha\n")
    out = base / "site"
    render_site.generate_site(base / "vault", out, base / "t.yaml")
    return out


def test_256__show_diagrams_setting(tmp_path):
    f = tmp_path / "t.yaml"
    assert uat_crawl.show_diagrams_setting(f) is True
    f.write_text("ui:\n  show_diagrams: false\ntargets: {}\n")
    assert uat_crawl.show_diagrams_setting(f) is False
    f.write_text("ui:\n  show_diagrams: true\n")
    assert uat_crawl.show_diagrams_setting(f) is True


def test_256__diagram_links_fail_only_when_hidden(built, tmp_path):
    site = tmp_path / "site"
    shutil.copytree(built, site)
    page = site / "alpha" / "wiki" / "index.html"
    page.write_text(page.read_text().replace("</body>", '<a href="../diagrams/index.html">Diagrams</a></body>'))
    assert not uat_crawl.static_checks(site, show_diagrams=True)["diagram_links"]
    hit = uat_crawl.static_checks(site, show_diagrams=False)["diagram_links"]
    assert any(h.startswith("alpha/wiki/index.html -> ../diagrams/index.html") for h in hit)


# ---- browser: bad (pre-sprint shape) vs good markup ----

@pytest.fixture(scope="module")
def browser():
    sync = pytest.importorskip("playwright.sync_api")
    with sync.sync_playwright() as pw:
        try:
            b = pw.chromium.launch()
        except Exception:
            pytest.skip("no browser binary")
        yield b
        b.close()


def _run(browser, html):
    pg = browser.new_page(viewport={"width": 1440, "height": 900})
    pg.set_content(html)
    res = {k: [] for k in uat_crawl.BROWSER_CHECKS}
    uat_crawl.page_checks(pg, "t", res)
    pg.close()
    return {k: v for k, v in res.items() if v}


def test_256__element_overflow(browser):
    bad = '<main class="content"><div class="panel" style="width:400px"><svg width="900" height="50"><rect width="900" height="50"/></svg></div></main>'
    good = '<main class="content"><div class="panel" style="width:400px"><div style="overflow-x:auto"><svg width="900" height="50"><rect width="900" height="50"/></svg></div></div></main>'
    assert "element_overflow" in _run(browser, bad)
    assert "element_overflow" not in _run(browser, good)


def test_256__diagram_label_size(browser):
    bad = '<svg width="200" height="50"><text x="5" y="20" font-size="10">Tiny</text></svg>'
    good = '<svg width="200" height="50"><text x="5" y="20" font-size="12">Fine</text></svg>'
    assert "diagram_label_size" in _run(browser, bad)
    assert "diagram_label_size" not in _run(browser, good)


QUEUE = """<section class="fp"><ul>
<li class="fp-row" data-id="a"><a href="#">a</a></li><li class="fp-row" data-id="b"><a href="#">b</a></li></ul>
<div class="detail sel" data-id="a"></div><div class="detail" data-id="b"></div>
<button class="fp-prev">P</button><button class="fp-next">N</button>
<script>var s=document.querySelector('section.fp');function go(i){s.querySelectorAll('.detail').forEach(function(d){d.classList.toggle('sel',d.dataset.id===i)})}
%s</script></section>"""


def test_256__review_queue_moves_both_ways(browser):
    forward_only = QUEUE % "document.querySelector('.fp-next').onclick=function(){go('b')}"
    both = QUEUE % ("document.querySelector('.fp-next').onclick=function(){go('b')};"
                    "document.querySelector('.fp-prev').onclick=function(){go('a')}")
    assert "review_queue_moves" in _run(browser, forward_only)
    assert "review_queue_moves" not in _run(browser, both)


def test_256__wiki_sidebar_items_are_links(browser):
    bad = '<div class="feature-tree"><ul><li>Plain topic</li><li><a href="x.html">ok</a></li></ul></div>'
    good = '<div class="feature-tree"><ul><li><a href="y.html">Topic</a></li><li><a href="x.html">ok</a></li></ul></div>'
    assert "wiki_sidebar_links" in _run(browser, bad)
    assert "wiki_sidebar_links" not in _run(browser, good)


def test_256__real_site_passes_new_checks(built):
    pytest.importorskip("playwright.sync_api")
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(1) as ex:  # fresh thread: no event loop left over from the fixture above
        res = ex.submit(uat_crawl.browser_checks, built).result()
    if res is None:
        pytest.skip("no browser binary")
    assert not any(res[k] for k in NEW), {k: res[k] for k in NEW}
