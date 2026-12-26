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


def test_255__call_tree_removed_by_329_steps_left_of_diagram_panel_right():
    h = _html()
    assert "trace-tree" not in h and "data-tree-node" not in h and "Call tree" not in h
    assert h.index('data-ref="trace.steps"') < h.index('<figure class="trace-diagram"') < h.index('aria-label="Selected step"')


def test_255__rows_select_boxes_and_back():
    h = _html()
    assert 'class="ts-step"' in h and 'class="step-badge"' in h
    js = (ROOT / "site/assets/lookout.js").read_text()
    assert "pzCenter" in js and "data-step-go" in js


def test_255__copy_steps_as_text_kept():
    h = _html()
    assert "trace-paths" not in h and "<h3>From" not in h
    assert "Copy steps as text" in h and "data-copy-steps" in h


def test_255__diagram_labels_readable():
    svg = tv.render_trace_svg(tv.map_view.load_graphs(VAULT, "perf-coach")[SLUG])
    assert min(float(x) for x in re.findall(r'font-size="([\d.]+)"', svg)) >= 12