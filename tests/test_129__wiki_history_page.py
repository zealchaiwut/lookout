"""#129 — wiki page: history and decisions, step anchors, On this page, no-JS completeness."""
import json
import re
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

import render_site as rs

WIKI = """---
title: Est — logic wiki
owner: machine
feature: est
---

# Est

Summary text.

## Where you see it

No screen.

## API reference

none

## Tunables

none

## How it is calculated

_LLM-written, verified._

1. **Load data** — `x = load()` (svc/a.py:3) — reads workouts
2. **Blend** — `y = a * b` (svc/a.py:9)

## Open questions

- none

## Debug

### Stale docs

- none
"""

HIST = {"project": [], "nodes": {}, "features": {"est": [
    {"date": "2026-02-02", "timestamp": "2026-02-02T00:00:00", "sprint": "sprint-2", "issues": [8],
     "pr": 5, "commit": "bbbb2222", "title": "revert the old thing", "relation": "direct",
     "supersedes": [{"issue": 3, "commit": "aaaa1111", "via": "explicit"}]},
    {"date": "2026-01-01", "timestamp": "2026-01-01T00:00:00", "sprint": "sprint-1", "issues": [3],
     "pr": None, "commit": "aaaa1111", "title": "the old thing", "relation": "direct", "supersedes": []}]}}

LOG = ("# Decisions\n\n## TED1 — Use riegel floor\n\n> we floor with riegel\n\n"
       "feature: est\nconfirmed_from: pr 5\n")
CANDS = {"candidates": [{"id": "TED2", "quote": "q2", "title": "Cand two", "source": {"kind": "commit", "id": "bbbb2222"},
                         "feature": "est", "status": "pending"}], "scanned": []}


def build(tmp_path):
    v = tmp_path / "vault"
    p = v / "projects/t"
    (p / "wiki").mkdir(parents=True)
    (p / "wiki/est.md").write_text(WIKI)
    (p / "situation.md").write_text("# S\n")
    (p / "history.json").write_text(json.dumps(HIST))
    (p / "decisions.md").write_text(LOG)
    (p / "decisions_candidates.json").write_text(json.dumps(CANDS))
    (p / "features.yaml").write_text(
        "features:\n- id: est\n  label: Est\n  area: calc\n  status: confirmed\n"
        "  entry_points: ['svc/a.py::f']\n  evidence:\n  - 'svc/a.py: x'\n")
    out = tmp_path / "site"
    rs.generate_site(v, out)
    return out, (out / "notes/projects/t/wiki/est.html").read_text()


def test_on_this_page_anchors_resolve(tmp_path):
    _, page = build(tmp_path)
    nav = re.search(r'<nav class="on-this-page".*?</nav>', page, re.S).group(0)
    targets = re.findall(r'href="#([^"]+)"', nav)
    assert len(targets) >= 5
    for t in targets:
        assert f'id="{t}"' in page, t
    assert "History and decisions" in nav and "How it is calculated" in nav


def test_shared_feature_tree_present(tmp_path):
    _, page = build(tmp_path)
    assert 'class="feature-tree"' in page


def test_step_links_are_anchors_to_details(tmp_path):
    _, page = build(tmp_path)
    for n in (1, 2):
        assert f'href="#step-{n}"' in page and f'id="step-{n}"' in page
    assert "x = load()" in page and "svc/a.py:3" in page


def test_nojs_every_history_entry_and_section_visible(tmp_path):
    _, page = build(tmp_path)
    assert " hidden" not in page.split('data-history')[1]
    for needle in ("the old thing", "revert the old thing", "Use riegel floor", "Cand two",
                   "sprint-1", "sprint-2", "#8", "PR #5"):
        assert needle in page, needle
    # #182 replaced the generated-section headings with the Wiki.dc.html layout.
    for h in ("How it is calculated", "Settings", "API and data", "History and decisions",
              "Open questions", "Known issues"):
        assert f">{h}</h2>" in page, h
    assert 'href="#history"' in page and 'id="history"' in page


def test_supersedes_link_targets_earlier_entry(tmp_path):
    _, page = build(tmp_path)
    assert 'href="#ev-aaaa1111"' in page and 'id="ev-aaaa1111"' in page


def test_confirm_buttons_disabled_in_static_site(tmp_path):
    _, page = build(tmp_path)
    assert 'action="/decisions/t/confirm"' in page
    btn = re.search(r'<button[^>]*>Confirm</button>', page).group(0)
    assert "disabled" in btn
    assert 'name="id" value="TED2"' in page


def test_served_through_serve_site_buttons_enabled(tmp_path):
    import urllib.request
    import serve_site
    out, _ = build(tmp_path)

    class H(serve_site.Handler):
        pass
    H.out_dir, H.valid_targets = out, ["t"]
    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        port = srv.server_address[1]
        html_ = urllib.request.urlopen(f"http://127.0.0.1:{port}/notes/projects/t/wiki/est.html").read().decode()
    finally:
        srv.shutdown()
    btn = re.search(r'<button[^>]*>Confirm</button>', html_).group(0)
    assert "disabled" not in btn


def test_js_enhancement_hooks(tmp_path):
    js = (Path(rs.__file__).parent / "site/assets/lookout.js").read_text()
    assert ".calc-steps" in js and "data-hist-filter" in js and "step-detail" in js
    out, page = build(tmp_path)
    assert "assets/lookout.js" in page
    assert "data-history" in page  # #182 dropped the All/Decisions filter links from the layout
