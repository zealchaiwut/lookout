"""#263 F2: shapes per kind, tinted layer bands, legend."""
import copy
import xml.etree.ElementTree as ET

import pytest

from diagram_model import build_diagram_model
from diagram_render import render_layers_svg

NS = {"s": "http://www.w3.org/2000/svg"}
RUNTIMES = {"render": "Render.com web service", "neon": "Neon serverless Postgres"}


def _n(id, title, file, line, type="python", reads=(), writes=(), runtime="render"):
    return {"id": id, "type": type, "title": title, "runtime": runtime, "file": file,
            "symbol": id, "line_start": line, "reads": list(reads), "writes": list(writes), "summary": "s"}


@pytest.fixture
def graph():
    f = "backend/services/reconcile.py"
    nodes = [
        _n("scr", "Week board", "web/week.js", 1, "ui", runtime="browser"),
        _n("post_sync", "POST /api/strava/sync", "backend/main.py", 10, "api", ["StravaToken"], ["SyncJob"]),
        _n("reconcile_workouts", "reconcile_workouts", f, 10, "db", ["StrydActivity"], ["Workout"]),
        _n("_apply_best", "_apply_best", f, 20),
        _n("_make_proxy", "_make_proxy", f, 30),
        _n("nightly", "nightly rollup", "worker/jobs.py", 3, "job", runtime="worker"),
    ]
    edges = [{"from": "scr", "to": "post_sync", "kind": "calls"},
             {"from": "post_sync", "to": "reconcile_workouts", "kind": "triggers"},
             {"from": "reconcile_workouts", "to": "_apply_best", "kind": "calls"},
             {"from": "reconcile_workouts", "to": "_make_proxy", "kind": "calls"}]
    return {"slug": "x", "title": "X", "nodes": nodes, "edges": edges, "entry_points": ["post_sync"]}


def _svg(graph):
    return render_layers_svg(build_diagram_model(graph, RUNTIMES))


def _root(svg):
    return ET.fromstring(svg)


def _cls(root, c):
    return [e for e in root.iter() if c in (e.get("class") or "").split()]


def test_263__one_shape_per_kind(graph):
    r = _root(_svg(graph))
    assert len(_cls(r, "shape-screen")) == 1
    route = _cls(r, "shape-route")[0]
    rect = route.find("s:rect", NS)
    assert float(rect.get("rx")) == float(rect.get("height")) / 2
    svc = _cls(r, "shape-service")
    assert len(svc) == 1 and "entry" in svc[0].get("class").split()
    assert any(t.text == "entry" for t in svc[0].iter("{%s}text" % NS["s"]))
    assert len(_cls(r, "shape-function")) == 2
    assert any(t.text == "ƒ" for t in _cls(r, "shape-function")[0].iter("{%s}text" % NS["s"]))
    tbl = _cls(r, "shape-table")
    assert len(tbl) == 2 and tbl[0].find("s:path", NS) is not None and tbl[0].find("s:ellipse", NS) is not None
    job = _cls(r, "shape-job")[0]
    assert job.find("s:polygon", NS) is not None
    # service shadow, screen top bar
    assert _cls(r, "shape-service")[0].find("s:rect", NS).get("class") == "shadow"
    assert _cls(r, "shape-screen")[0].find("s:path", NS).get("fill") == "#2d3142"


def test_263__bands_numbered_with_runtime_and_tints(graph):
    r = _root(_svg(graph))
    titles = [t.text for t in _cls(r, "band-title")]
    # #321: routes and jobs share one first band after Screen, so there is no last Worker band
    assert titles == ["1. Screen · Browser", "2. What starts it", "3. Backend · Python", "4. Database · Neon"]
    fills = {b.get("data-layer"): b.find("s:rect", NS).get("fill") for b in _cls(r, "band")}
    assert len(set(fills.values())) == len(fills)


def test_263__numbering_follows_drawn_bands(graph):
    g = copy.deepcopy(graph)
    g["nodes"] = [n for n in g["nodes"] if n["type"] not in ("ui", "job")]
    g["edges"] = [e for e in g["edges"] if e["from"] != "scr"]
    r = _root(_svg(g))
    assert [t.text for t in _cls(r, "band-title")] == ["1. API · Render", "2. Backend · Python", "3. Database · Neon"]
    fills = {b.get("data-layer"): b.find("s:rect", NS).get("fill") for b in _cls(r, "band")}
    assert fills == {"api": "#e8f0fd", "backend": "#e4f3ec", "database": "#efe9f8"}


def test_263__table_is_database_purple(graph):
    r = _root(_svg(graph))
    assert _cls(r, "shape-table")[0].find("s:path", NS).get("stroke") == "#6a3fa0"


def test_263__legend_matches_kinds_on_screen(graph):
    r = _root(_svg(graph))
    keys = [i.get("data-kind") for i in _cls(r, "legend-item")]
    assert keys == ["screen", "route", "service", "function", "table", "job", "calls", "writes", "reads"]
    g = copy.deepcopy(graph)
    g["nodes"] = [n for n in g["nodes"] if n["type"] != "job"]
    keys2 = [i.get("data-kind") for i in _cls(_root(_svg(g)), "legend-item")]
    assert "job" not in keys2 and "table" in keys2


def test_263__labels_at_least_12px_and_geist_fonts(graph):
    svg = _svg(graph)
    r = _root(svg)
    sizes = [float(t.get("font-size")) for t in r.iter("{%s}text" % NS["s"])]
    assert sizes and min(sizes) >= 12
    assert "Geist" in svg and "Geist Mono" in svg
