"""Issue #177 — trace as a diagram."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import diagram_render as dr  # noqa: E402
import trace_view as tv  # noqa: E402

VAULT = ROOT / "vault"
SLUG = "activity-sync-and-reconcile"


def _g():
    return tv.map_view.load_graphs(VAULT, "perf-coach")


def test_177__sync_trace_is_one_diagram_with_one_fan_out():
    svg = tv.render_trace_svg(_g()[SLUG], "duplicate workouts")
    fan = re.findall(r'data-from="reconcile_workouts" data-to="([^"]+)" data-fan="([^"]+)"', svg)
    assert len(fan) == 8 and len({f for _, f in fan}) == 1


def test_177__second_entry_point_for_reconcile():
    tg = tv.build_trace_graph(_g()[SLUG])
    ids = {n["id"] for n in tg["nodes"]}
    assert {"post_sync_strava", "strava_reconcile"} <= ids
    assert {"post_sync_strava", "strava_reconcile"} <= set(tg["entry_points"])


def test_177__geometry_lint_passes():
    for g in _g().values():
        assert dr.lint_svg(tv.render_trace_svg(g)) == []


def test_177__runtime_label_on_every_box_and_one_focal():
    tg = tv.build_trace_graph(_g()[SLUG], "duplicate workouts")
    assert all(n["badge"] for n in tg["nodes"])
    assert sum(1 for n in tg["nodes"] if n.get("focal")) == 1
    svg = tv.render_trace_svg(_g()[SLUG])
    assert svg.count('class="badge"') == len(tg["nodes"])
    assert svg.count('class="node accent"') == 1


def test_177__focal_follows_symptom():
    g = _g()[SLUG]
    focal = lambda q: [n["id"] for n in tv.build_trace_graph(g, q)["nodes"] if n.get("focal")]
    assert focal("reconcile_workouts") == ["reconcile_workouts"]


def test_177__text_list_still_reachable():
    html = tv.render_trace_feature("perf-coach", SLUG, _g())
    # #255: the From X list is gone; the old text stays reachable through Copy as text
    assert 'Copy as text' in html and f'id="trace-copy-{SLUG}"' in html and 'class="trace-paths"' not in html
    assert '<svg' in html


def test_177__feature_without_ui_or_edges_does_not_break():
    g = {"title": "x", "nodes": [{"id": "a", "type": "python", "title": "a", "runtime": "r", "summary": ""}],
         "edges": [], "entry_points": ["a"]}
    assert dr.lint_svg(tv.render_trace_svg(g)) == []
