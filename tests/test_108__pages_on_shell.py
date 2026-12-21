"""Issue #108 — all page types on the shell + progressive-enhancement JS rule."""
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import render_site as site_mod  # noqa: E402

PAGES = {
    "situation": "# Situation\n\nSITUATION-BODY\n",
    "capability": "# Capability\n\nCAPABILITY-BODY\n",
    "drift": "# Drift\n\nDRIFT-BODY\n",
    "changelog": "# Changelog\n\nCHANGELOG-BODY\n",
    "spec": "# Spec\n\nSPEC-BODY\n",
    "discovery": "# Discovery\n\nDISCOVERY-BODY\n",
}


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    v = tmp_path_factory.mktemp("v")
    (v / "map.md").write_text("# Map\n\nMAP-BODY\n")
    p = v / "projects" / "a"
    (p / "atlas").mkdir(parents=True)
    for k, t in PAGES.items():
        (p / f"{k}.md").write_text(t)
    (p / "atlas" / "thing.md").write_text("# Thing\n\nATLAS-BODY\n")
    out = tmp_path_factory.mktemp("o")
    site_mod.generate_site(v, out)
    return out


def _pages(out):
    found = {"index": out / "index.html", "atlas": out / "notes/projects/a/atlas/thing.html"}
    for k in PAGES:
        found[k] = out / f"notes/projects/a/{k}.html"
    return found


@pytest.mark.parametrize("kind", ["index", "atlas", *PAGES])
def test_108__page_type_uses_shell(built, kind):
    h = _pages(built)[kind].read_text()
    assert 'assets/lookout.css' in h
    assert '<nav' in h and 'class="layout"' in h and 'class="sidebar"' in h
    assert h.count("<h1") == 1
    assert 'assets/lookout.js' in h and h.count("<script") == 1


@pytest.mark.parametrize("kind,marker", [(k, k.upper() + "-BODY") for k in PAGES] + [("atlas", "ATLAS-BODY")])
def test_108__content_visible_without_js(built, kind, marker):
    h = _pages(built)[kind].read_text()

    class P(HTMLParser):
        text = ""
        hidden_depth = 0

        def handle_starttag(self, tag, attrs):
            a = dict(attrs)
            assert "hidden" not in a and "display:none" not in (a.get("style") or "")

        def handle_data(self, d):
            self.text += d

    p = P()
    p.feed(h)  # parsing only: script never executes
    assert marker in p.text


def test_108__single_js_asset_and_no_inline_script(built):
    assert (built / "assets/lookout.js").exists()
    for f in built.rglob("*.html"):
        h = f.read_text()
        assert "onclick=" not in h
        assert not re.search(r"<script(?![^>]*\bsrc=)", h)


def test_108__js_only_enhances():
    js = (ROOT / "site/assets/lookout.js").read_text()
    # #165: same-origin search-index.json fetch; #171 adds the review POST helper;
    # #208 adds the wiki "Write it" POST (a different page scope, so it can't share the review helper).
    # #251 adds the draft-page Confirm/Dismiss POST (budget 3 -> 4).
    assert js.count("fetch(") <= 4 and "fetch(url)" in js or "fetch(" not in js
    assert "XMLHttpRequest" not in js
    assert "innerHTML" not in js


def test_108__docstring_states_js_rule():
    doc = site_mod.__doc__
    assert "lookout.js" in doc and "Why" in doc
    assert "and no JavaScript" not in doc


def test_108__no_legacy_colours_or_vars():
    src = (ROOT / "render_site.py").read_text()
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b", src.replace("&#", ""))
    assert "rgba(" not in src and "rgb(" not in src
    assert "<style" not in src


def test_108__render_time_smoke(tmp_path):
    import time
    t = time.perf_counter()
    site_mod.generate_site(ROOT / "vault", tmp_path)
    assert time.perf_counter() - t < 60
