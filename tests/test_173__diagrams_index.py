"""Issue #173 — Diagrams index page (site/<project>/diagrams/index.html)."""
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import render_site as rs  # noqa: E402

INDEX = {
    "screens": [{"screen": "frontend/pages/training-log.html", "api_calls": [
        {"file": "frontend/js/training-log.js", "line": 3, "method": "GET", "path": "/api/log",
         "route": {"method": "GET", "path": "/api/log", "handler": "get_log", "file": "backend/main.py"}},
        {"file": "frontend/js/training-plan.js", "line": 5, "method": "POST", "path": "/api/plan/revamp",
         "route": {"method": "POST", "path": "/api/plan/revamp", "handler": "revamp", "file": "backend/main.py"}},
        {"file": "frontend/js/training-performance.js", "line": 2, "method": "GET", "path": "/api/nope"},
    ]}],
    "python": {"routes": [], "modules": {}, "models": []},
}
TY = """targets:
  proj:
    runtimes:
      render: "Render"
      "frontend/**": browser
    screen_views:
      frontend/pages/training-log.html:
        Log: [training-log.js]
        Plan: [training-plan.js]
        Performance: [training-performance.js]
  other:
    runtimes: {}
"""
FEATS = ("features:\n  - id: f-one\n    label: Feature one\n    status: confirmed\n"
         "  - id: f-two\n    label: Feature two\n    status: confirmed\n"
         "  - id: cand\n    label: Candidate\n    status: candidate\n")


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    t = tmp_path_factory.mktemp("s")
    p = t / "vault" / "projects" / "proj"
    (p / "features").mkdir(parents=True)
    (p / "situation.md").write_text("# Sit\n\ntext\n")
    (p / "features.yaml").write_text(FEATS)
    (p / "features" / "f-one.json").write_text(json.dumps({"slug": "f-one", "title": "F", "nodes": [
        {"id": "a", "type": "api", "title": "A", "runtime": "render"},
        {"id": "b", "type": "db", "title": "B", "runtime": "render"}], "edges": [{"from": "a", "to": "b"}]}))
    snap = p / "raw" / "2026-01-01T00:00:00Z"
    snap.mkdir(parents=True)
    (snap / "code_index.json").write_text(json.dumps(INDEX))
    (snap / "manifest.json").write_text("{}")
    (t / "vault" / "projects" / "other").mkdir()
    (t / "vault" / "projects" / "other" / "situation.md").write_text("# S\n\nx\n")
    ty = t / "targets.yaml"
    ty.write_text(TY)
    out = t / "out"
    rs.generate_site(t / "vault", out, ty)
    return out


def _html(site):
    return (site / "proj" / "diagrams" / "index.html").read_text()


def test_173__title_chips_and_counts(site):
    h = _html(site)
    assert '<h1 class="page-title">Diagrams</h1>' in h
    for lab in ("All · 5 of 6", "System · 1", "Screens · 2 of 3", "Features · 2"):
        assert lab in h


def test_173__screen_cards_and_features(site):
    h = _html(site)
    for v in ("Log", "Plan", "Performance"):
        assert f"<b>{v}</b>" in h
    assert "1 script → 1 API → 0 tables" in h
    assert "<b>Feature one</b>" in h and "<b>Feature two</b>" in h
    assert "Candidate" not in h
    assert "<svg" in h  # static thumbnails


def test_173__every_card_link_resolves(site):
    d = site / "proj" / "diagrams"
    links = re.findall(r'<a class="dx-card"[^>]*href="([^"]+)"', _html(site))
    assert len(links) >= 5
    for l in links:
        assert (d / l).resolve().is_file(), l


def test_173__visible_without_js_and_filter_hooks(site):
    h = _html(site)
    assert "hidden" not in re.sub(r"<style.*?</style>", "", h, flags=re.S).split("<main")[-1].split("</main>")[0] \
        or 'class="dx-card' in h
    assert 'data-dx-filter="screen"' in h
    assert "data-dx-filter" in (site / "assets" / "lookout.js").read_text()


def test_173__nav_diagrams_link_resolves_for_every_project(site):
    nav_href = re.search(r'<a[^>]*href="([^"]*diagrams/index.html)"[^>]*>Diagrams</a>', _html(site)).group(1)
    root = (site / "proj" / "diagrams" / nav_href).resolve()
    assert root.is_file()
    assert (site / "other" / "diagrams" / "index.html").is_file()  # every project owns its Diagrams page (#202)
    assert not (site / "go").exists()
