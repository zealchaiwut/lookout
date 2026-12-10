"""#133: map view on the real perf-coach feature graphs (read-only)."""
import re
from pathlib import Path

import map_view as mv

VAULT = Path(__file__).parent.parent / "vault"


def _graphs():
    g = mv.load_graphs(VAULT, "perf-coach")
    assert "activity-sync-and-reconcile" in g and "coach-week-import" in g
    return g


def _feats():
    return {s: mv.build_feature(s, g) for s, g in _graphs().items()}


def test_sync_feature_has_both_triggers_reconcile_and_three_tables():
    f = _feats()["activity-sync-and-reconcile"]
    titles = [n["title"] for n in f["nodes"].values()]
    assert any("/api/strava/sync" in t for t in titles)
    assert any("/api/strava/reconcile" in t for t in titles)
    assert any(n.get("file", "").endswith("reconcile.py") for n in f["nodes"].values())
    tables = {n["title"] for n in f["nodes"].values() if n["table"]}
    assert {"Workout", "WorkoutSplit", "ActivityStream"} <= tables


def test_tags_and_verbs():
    f = _feats()["activity-sync-and-reconcile"]
    assert {n["tag"] for n in f["nodes"].values()} <= {"FEATURE", "API", "PY", "DB", "EXT"}
    assert all(e["verb"] for e in f["edges"])
    assert {"calls", "writes"} <= {e["verb"] for e in f["edges"]}


def test_layout_left_to_right_ranks():
    f = _feats()["activity-sync-and-reconcile"]
    for e in f["edges"]:
        assert f["nodes"][e["to"]]["rank"] > f["nodes"][e["from"]]["rank"]


def test_crossings_minimised_on_simple_graph():
    g = {"title": "t", "entry_points": ["a", "b"],
         "nodes": [{"id": i, "type": "python", "title": i, "summary": ""} for i in "abcd"],
         "edges": [{"from": "a", "to": "d", "kind": "calls"}, {"from": "b", "to": "c", "kind": "calls"}]}
    assert mv.crossings(mv.build_feature("x", g)) == 0


def test_main_py_lists_every_feature_it_appears_in():
    html = mv.render_map_html("perf-coach", _graphs())
    m = re.search(r'<li class="map-item"[^>]*>(?:(?!</li>).)*backend/main\.py(?:(?!</li>).)*</li>',
                  html, re.S)
    assert m
    assert "appears in" in html and "#feature-coach-week-import" in html
    assert "#feature-activity-sync-and-reconcile" in html


def test_static_without_js_has_diagram_nodelist_and_neighbour_links():
    html = mv.render_map_html("perf-coach", _graphs())
    assert "<svg" in html and 'class="node-list"' in html and 'class="neighbours"' in html
    assert "<script" not in html


def test_site_writes_map_page_and_js_has_focus(tmp_path):
    import render_site
    render_site.generate_site(VAULT, tmp_path)
    page = (tmp_path / "perf-coach" / "map" / "activity-sync-and-reconcile.html").read_text()
    assert 'data-map="activity-sync-and-reconcile"' in page
    assert "map-node" in (Path(__file__).parent.parent / "site/assets/lookout.js").read_text()
