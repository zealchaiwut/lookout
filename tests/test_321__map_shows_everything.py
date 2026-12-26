"""#321: the Map draws every file of a feature; the first band is What starts it (routes and jobs)."""
import json
import re
from pathlib import Path

import diagram_model
import diagram_render as dr
import feature_catalog
import route_trace

ROOT = Path(__file__).resolve().parent.parent
VAULT = ROOT / "vault"
TL = VAULT / "projects/perf-coach/features/training-load.json"


def _n(id, title, file, line, type="python", symbol=None):
    return {"id": id, "type": type, "title": title, "runtime": "render", "file": file,
            "symbol": symbol or id, "line_start": line, "reads": [], "writes": [], "summary": "s"}


def _graph(extra_nodes=(), extra_edges=()):
    return {"slug": "s", "title": "T", "entry_points": ["a"], "nodes": [
        _n("a", "a", "svc/one.py", 1), _n("b", "b", "svc/one.py", 9), _n("lone", "lone", "svc/lonely.py", 1),
        _n("job", "Backfill job", "scripts/bf.py", 1, "job"), *extra_nodes],
        "edges": [{"from": "job", "to": "a", "kind": "calls"}, *extra_edges]}


def _svg(g, cols=2):
    return dr.render_layers_svg(diagram_model.build_diagram_model(g, {}), cols=cols)


def test_321__file_without_a_traced_relation_is_drawn_and_says_so():
    svg = _svg(_graph())
    assert 'data-id="mod:svc/lonely.py"' in svg
    assert "lonely.py · 1 function · no caller traced yet" in svg
    assert "one.py · 2 functions · no caller" not in svg


def test_321__job_sits_in_the_first_band_with_a_line():
    svg = _svg(_graph())
    assert 'band-worker' not in svg
    band = re.search(r'<g class="band band-api".*?</g></g>', svg, re.S).group(0)
    assert "What starts it" in band and "Backfill job" in band
    assert re.search(r'class="line line-calls" data-from="job" data-to="mod:svc/one.py"', svg)


def test_321__routes_show_four_then_more():
    routes = [_n(f"r{i}", f"GET /api/x{i}", "main.py", i, "api") for i in range(7)]
    edges = [{"from": f"r{i}", "to": "a", "kind": "calls"} for i in range(7)]
    svg = _svg(_graph(routes, edges))
    band = re.search(r'<g class="band band-api".*?</g></g>', svg, re.S).group(0)
    assert len(re.findall(r'data-kind="route"', band)) == 4
    assert "+ 3 more" in svg


def test_321__routes_found_by_following_calls_in_the_code_index():
    g = _graph()
    idx = {"python": {"modules": {"main.py": {"functions": [{"name": "h", "line": 5, "end_line": 20}],
                                              "calls": [{"name": "a", "line": 8, "resolved": "svc/one.py::a"},
                                                        {"name": "z", "line": 30, "resolved": "svc/lonely.py::lone"}]}},
                      "routes": [{"method": "GET", "path": "/api/h", "handler": "h", "file": "main.py", "line": 5}]}}
    out = route_trace.with_routes(g, idx)
    assert [e["to"] for e in out["edges"] if e["from"].startswith("route:")] == ["a"]
    assert any(n["title"] == "GET /api/h" for n in out["nodes"])


def test_321__training_load_six_files_seventeen_functions_job_and_routes_linked():
    g = json.loads(TL.read_text())
    g["slug"] = "training-load"
    g = route_trace.with_routes(g, feature_catalog.latest_code_index(VAULT, "perf-coach"))
    model = diagram_model.build_diagram_model(g, {})
    files = [m for m in model["modules"] if m["file"]]
    assert len(files) == 6 and sum(len(m["functions"]) for m in files) == 17
    svg = dr.render_layers_svg(model)
    assert len(re.findall(r'class="module[^"]*" data-id="mod:', svg)) == 6
    tl = "mod:backend/services/training_load.py"
    froms = re.findall(rf'class="line line-calls" data-from="([^"]+)" data-to="{tl}"', svg)
    assert "backfill_tl_script" in froms
    assert any(f.startswith("route:") for f in froms)
    assert "+ " in svg and " more" in svg
    assert "load_mix.py" in svg
