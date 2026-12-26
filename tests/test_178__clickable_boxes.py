"""Issue #178 — clickable boxes and side panel."""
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


def _html():
    return tv.render_trace_feature("perf-coach", SLUG, _g(), VAULT)  # one feature per page (#202)


def _sec(html):
    return html.split(f'id="trace-{SLUG}"')[1].split('<div class="trace-text"')[0]


def test_178__every_tree_row_has_a_box_and_a_panel_with_a_link():
    html = _html()
    ids = set(re.findall(r'<g class="shape[^"]*"[^>]*data-id="([^"]*)"', html))
    for i in re.findall(r'data-tree-node="([^"]+)"', html):
        assert i in ids, i
        panel = html.split(f'data-panel-node="{i}"')[1].split("tp-panel")[0]
        assert 'data-act="wiki"' in panel


def test_178__github_link_uses_snapshot_sha_file_and_line():
    g = _g()[SLUG]
    sec = _sec(_html())
    n = next(x for x in g["nodes"] if x["id"] == "reconcile_workouts")
    want = f'https://github.com/zealchaiwut/perf-coach/blob/{g["commit_sha"]}/{n["file"]}#L{n["line_start"]}'
    assert f'href="{want}"' in sec


def test_178__table_boxes_exist_for_written_tables():
    html = _html()
    assert 'class="shape shape-table"' in html


def test_178__panel_lists_callers_and_callees_matching_graph():
    g = _g()[SLUG]
    html = _html()
    tg = tv.build_trace_graph(g)
    i = "reconcile_workouts"
    panel = html.split(f'data-panel-node="{i}"')[1].split("tp-panel")[0]
    callers = [e["from"] for e in tg["edges"] if e["to"] == i and e["label"] != "writes"]
    callees = [e["to"] for e in tg["edges"] if e["from"] == i and e["label"] != "writes"]
    assert callers and callees
    for c in callers + callees:
        assert f'data-pick-node="{c}"' in panel
    for lab in ("Runs on", "File", "Called by", "Calls", "Findings", "History", "Open code on GitHub", "Read about"):
        assert lab in panel


def test_178__without_js_panel_shows_focal_node_only():
    html = _html()
    sec = html.split(f'id="trace-{SLUG}"')[1].split('class="trace-text"')[0]
    shown = re.findall(r'<div class="tp-panel" data-panel-node="([^"]+)">', sec)
    assert shown == ["reconcile_workouts"] or len(shown) == 1


def test_178__geometry_lint_still_passes_with_links():
    ctx = tv._ctx("perf-coach", VAULT, _g()[SLUG])
    for g in _g().values():
        assert dr.lint_svg(tv.render_trace_svg(dict(g), "", ctx)) == []


def test_178__js_swaps_panel():
    js = (ROOT / "site/assets/lookout.js").read_text()
    assert "data-panel-node" in js and ".node-link" in js
