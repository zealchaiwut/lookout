"""Issue #255 — Trace: call tree plus diagram, no From X list, Copy as text."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import trace_view as tv  # noqa: E402

VAULT = ROOT / "vault"
SLUG = "activity-sync-and-reconcile"


def _html():
    return tv.render_trace_feature("perf-coach", SLUG, tv.map_view.load_graphs(VAULT, "perf-coach"), VAULT)


def test_255__tree_left_of_diagram_and_panel_right():
    h = _html()
    assert h.index('class="trace-tree"') < h.index('class="trace-diagram"') < h.index('class="tp"')


def test_255__two_entry_points_and_eight_functions_under_reconcile_workouts():
    tree = re.search(r'<nav class="trace-tree".*?</nav>', _html(), re.S).group(0)
    assert tree.count('tt-chip tt-route') == 2
    sub = tree.split('data-tree-node="reconcile_workouts"')[1].split("</details>")[0]
    assert sub.count('tt-function') == 8
    assert "writes 3 tables" in sub


def test_255__chips_and_collapsible():
    tree = re.search(r'<nav class="trace-tree".*?</nav>', _html(), re.S).group(0)
    for c in (">API<", ">SVC<", ">FN<"):
        assert c in tree
    assert "<details" in tree


def test_255__rows_select_boxes_and_back():
    h = _html()
    assert 'data-tree-node="_sync_splits"' in h and 'class="shape shape-function" data-kind="function" data-id="_sync_splits"' in h
    js = (ROOT / "site/assets/lookout.js").read_text()
    assert "pzCenter" in js and "data-tree-node" in js


def test_255__from_x_list_removed_copy_button_kept():
    h = _html()
    assert "trace-paths" not in h and "<h3>From" not in h
    assert "Copy as text" in h and "data-copy-text" in h
    assert "From reconcile_strava_to_workouts" in h  # the old text lives in the copy source


def test_255__diagram_labels_readable():
    svg = tv.render_trace_svg(tv.map_view.load_graphs(VAULT, "perf-coach")[SLUG])
    assert min(float(x) for x in re.findall(r'font-size="([\d.]+)"', svg)) >= 12