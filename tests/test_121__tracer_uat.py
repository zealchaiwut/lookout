"""#121 — five perf-coach graphs exist and are well-formed; tracer fixes (focused slicing)."""
import json
from pathlib import Path

import trace_graph

REPO = Path(__file__).parent.parent
FEATS = ["race-finish-estimate", "activity-sync-and-reconcile", "plan-matching",
         "week-board", "coach-week-import"]
KNOWN_RUNTIMES = {"render", "neon", "mac-mini", "external", "browser"}


def _graph(fid):
    return json.loads((REPO / "vault/projects/perf-coach/features" / f"{fid}.json").read_text())


def test_121__five_graphs_exist_with_nodes_and_runtimes():
    for fid in FEATS:
        g = _graph(fid)
        assert g["nodes"], fid
        assert all(n["runtime"] in KNOWN_RUNTIMES for n in g["nodes"]), fid
        assert all(n["summary"] for n in g["nodes"]), fid
        assert not (REPO / "vault/projects/perf-coach/features" / f"{fid}.trace-failed.json").exists()


def test_121__graphs_pass_schema():
    import jsonschema
    schema = json.loads((REPO / "schemas/feature_graph.schema.json").read_text())
    for fid in FEATS:
        jsonschema.validate(_graph(fid), schema)


def test_121__no_unbacked_llm_nodes():
    # perf-coach's only slot-fill LLM call site is dead code; no graph may claim an LLM node
    for fid in FEATS:
        assert all(n["type"] != "llm" for n in _graph(fid)["nodes"]), fid


def _index():
    return {"python": {"modules": {"m.py": {
        "functions": [{"name": "a", "line": 1, "end_line": 3},
                      {"name": "b", "line": 5, "end_line": 7}],
        "calls": [{"name": "x", "line": 2, "resolved": "x.py::f"},
                  {"name": "y", "line": 6, "resolved": "y.py::g"}]},
        "x.py": {"functions": [], "calls": []}, "y.py": {"functions": [], "calls": []}}}}


def test_121__call_path_follows_only_focused_functions():
    files = trace_graph.call_path(_index(), ["m.py"], {"m.py": {"a"}})
    assert files == ["m.py", "x.py"]
    assert "y.py" in trace_graph.call_path(_index(), ["m.py"])


def test_121__oversized_seed_file_is_sliced_to_entry_point_functions(tmp_path):
    body = "\n".join(f"line{i}" for i in range(1, 8))
    (tmp_path / "m.py").write_text(body)
    out, skipped = trace_graph._sources(tmp_path, ["m.py"], 25, {"m.py": {"a"}}, _index())
    assert skipped == [] and "line2" in out["m.py"] and "line6" not in out["m.py"]
    out, skipped = trace_graph._sources(tmp_path, ["m.py"], 25)
    assert skipped == ["m.py"]


def test_121__seed_symbols_from_route_and_function_entry_points():
    idx = {"python": {"routes": [{"method": "POST", "path": "/p", "handler": "h", "file": "m.py"}]}}
    f = {"entry_points": ["POST /p", "n.py::fn"]}
    assert trace_graph.seed_symbols(f, idx) == {"m.py": {"h"}, "n.py": {"fn"}}
