"""#176: Map page — feature picker, runtime columns, selection panel (in-process, no HTTP)."""
import re
from pathlib import Path

import map_view as mv

ROOT = Path(__file__).parent.parent
VAULT = ROOT / "vault"

TARGETS = """targets:
  demo:
    github: acme/demo
    runtimes:
      render: "Render.com web service"
      neon: "Neon serverless Postgres"
      mac-mini: "Local Mac Mini (launchd jobs)"
      "frontend/**": browser
"""


def _n(i, typ, title, runtime, file="", summary="Does a thing. More text.", **kw):
    return dict({"id": i, "type": typ, "title": title, "runtime": runtime, "file": file,
                 "symbol": i if typ == "python" else "", "summary": summary,
                 "reads": [], "writes": []}, **kw)


def _graphs():
    race = {"title": "Race finish estimate", "summary": "s", "entry_points": ["est"], "nodes": [
        _n("perf", "ui", "Performance", "browser", "frontend/perf.html"),
        _n("api", "api", "GET /api/performance", "render", "backend/api.py"),
        _n("est", "python", "estimate_race_finish", "render", "backend/est.py", reads=["workouts"]),
        _n("m1", "python", "riegel.py", "render", "backend/riegel.py", symbol=""),
        _n("m2", "python", "race_calibration.py", "render", "backend/cal.py", symbol=""),
        _n("m3", "python", "race_finish_estimator.py", "render", "backend/rfe.py", symbol=""),
    ], "edges": [{"from": "perf", "to": "api", "kind": "calls"}, {"from": "api", "to": "est", "kind": "calls"},
                 {"from": "est", "to": "m1", "kind": "calls"}, {"from": "est", "to": "m2", "kind": "calls"},
                 {"from": "est", "to": "m3", "kind": "calls"}]}
    sync = {"title": "Sync and reconcile", "summary": "s", "entry_points": ["sy"], "nodes": [
        _n("sy", "python", "sync", "render", "backend/sync.py", writes=["workouts"])], "edges": []}
    return {"race-finish-estimate": race, "sync": sync}


def _html(tmp_path, only=None):
    t = tmp_path / "targets.yaml"
    t.write_text(TARGETS)
    v = tmp_path / "vault" / "projects" / "demo"
    v.mkdir(parents=True, exist_ok=True)
    (v / "features.yaml").write_text(
        "features:\n- {id: race-finish-estimate, label: R, area: racing}\n- {id: sync, label: S, area: integrations}\n")
    return mv.render_map_page("demo", _graphs(), tmp_path / "vault", t, only=only)


def _section(html, slug):
    return re.search(rf'<section class="mp-feature" id="feature-{slug}".*?</aside></div></section>', html, re.S).group(0)


def _one(tmp_path, slug):
    """A feature's own page (one feature per page, #202)."""
    return _section(_html(tmp_path, only=slug), slug)


def test_176__picker_has_filter_and_areas(tmp_path):
    h = _html(tmp_path)
    assert 'placeholder="Filter features"' in h
    assert "Racing" in h and "Integrations" in h
    assert h.index('href="race-finish-estimate.html"') > h.index("Racing")


def test_176__boxes_in_layer_bands_left_to_right(tmp_path):
    sec = _one(tmp_path, "race-finish-estimate")
    ids = re.findall(r'<g class="band band-(\w+)" data-layer="\w+"><rect class="band-bg" x="([\d.]+)"', sec)
    assert [b for b, _ in ids] == ["screen", "api", "backend", "database"]
    xs = [float(x) for _, x in ids]
    assert xs == sorted(xs)
    for title in ("Performance", "GET /api/performance", "est.py", "riegel.py", "workouts"):
        assert title in sec, title


def test_176__panel_without_js_has_a_prompt(tmp_path):
    sec = _one(tmp_path, "race-finish-estimate")
    assert 'aria-label="Selected box"' in sec and "Click a box" in sec


def test_176__also_part_of_names_features_sharing_workouts(tmp_path):
    race = _one(tmp_path, "race-finish-estimate")
    # #322: the card under the map is gone; each box's panel carries "Shared with"
    assert "Also part of" not in race
    assert 'href="sync.html">Sync and reconcile</a>' in race
    sync = _one(tmp_path, "sync")
    assert 'href="race-finish-estimate.html">Race finish estimate</a>' in sync


def test_176__page_has_no_script_and_one_diagram(tmp_path):
    h = _html(tmp_path, only="race-finish-estimate")
    assert "<script" not in h and h.count("<svg") == 1
    assert 'class="mp-canvas"' not in h


def test_176__real_vault_race_finish_estimate():
    g = mv.load_graphs(VAULT, "perf-coach")
    h = mv.render_map_page("perf-coach", g, VAULT, only="race-finish-estimate")
    sec = _section(h, "race-finish-estimate")
    assert "estimate_race_finish" in sec or "Race finish estimate API" in sec
    assert 'class="shape shape-' in sec


def test_176__site_writes_map_page(tmp_path):
    import render_site
    render_site.generate_site(VAULT, tmp_path)
    page = (tmp_path / "perf-coach" / "map" / "index.html").read_text()
    assert "Filter features" in page and 'href="race-finish-estimate.html"' in page
    one = (tmp_path / "perf-coach" / "map" / "race-finish-estimate.html").read_text()
    assert one.count('class="mp-feature"') == 1
