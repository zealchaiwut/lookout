"""#254: Map draws each feature as one diagram; big services collapse to one box with a count."""
import re
from pathlib import Path

import map_view as mv
from test_213__map_layers_lanes_labels import _n, _render

VAULT = Path(__file__).parent.parent / "vault"


def _big(files=1):
    nodes = [_n("e", "python", "entry", file="a/entry.py")]
    nodes += [_n(f"n{i}", "python", f"fn_{i}", file=f"b/svc{i % files}.py") for i in range(14)]
    edges = [{"from": "e", "to": f"n{i}", "kind": "calls"} for i in range(14)]
    return {"title": "Big", "summary": "s", "entry_points": ["e"], "nodes": nodes, "edges": edges}


def test_254__one_diagram_no_split_markers(tmp_path):
    h = _render(tmp_path, _big())
    assert not re.search(r"\b\d/\d\b", h) and "Overview" not in h and "edges</" not in h
    assert "mp-part" not in h.replace(".mp-part", "")
    assert h.count('class="mp-canvas"') == 2  # collapsed + one expanded alternate
    assert 'data-runtime="render"' in h


def test_254__many_functions_collapse_with_count_and_expand(tmp_path):
    h = _render(tmp_path, _big())
    assert "svc0.py (14 functions)" in h and 'data-group="svc:b/svc0.py"' in h
    assert 'data-expand="svc:b/svc0.py" hidden' in h
    assert h.count("fn_3") >= 1  # full member labels exist in the expanded variant


def test_254__small_services_not_collapsed(tmp_path):
    h = _render(tmp_path, _big(files=14))
    assert h.count('class="mp-canvas"') == 1 and "functions)" not in h


def test_254__training_load_and_week_board_single_diagram():
    g = mv.load_graphs(VAULT, "perf-coach")
    for s in g:
        h = mv.render_map_page("perf-coach", g, VAULT, only=s)
        assert not re.search(r"\b\d/\d\b</h3>|edges? \(|— overview", h), s
