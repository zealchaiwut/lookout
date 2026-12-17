"""#262 F1: diagram model (layers, modules, relations)."""
import copy
import json
from pathlib import Path

import pytest

from diagram_model import build_diagram_model, LAYER_ORDER

RUNTIMES = {"render": "Render.com web service", "neon": "Neon serverless Postgres"}


def _n(id, title, file, line, type="python", reads=(), writes=(), runtime="render"):
    return {"id": id, "type": type, "title": title, "runtime": runtime, "file": file,
            "symbol": id, "line_start": line, "reads": list(reads), "writes": list(writes), "summary": "s"}


@pytest.fixture
def graph():
    r = "backend/services/reconcile.py"
    fns = ["reconcile_workouts", "compute_run_metrics", "_ingest_streams", "_make_proxy",
           "_apply_best", "_apply_stryd_metrics", "_sync_splits", "_update_duration_curves"]
    nodes = [
        _n("post_sync", "POST /api/strava/sync", "backend/main.py", 10, "api", ["StravaToken"], ["SyncJob"]),
        _n("recon_route", "POST /api/strava/reconcile", "backend/main.py", 50, "api"),
        _n("reconcile_strava_to_workouts", "reconcile_strava_to_workouts",
           "backend/services/workout_reconcile.py", 45, "db", ["StravaActivity"], ["Workout"]),
    ]
    for i, f in enumerate(fns):
        w = ["Workout", "WorkoutSplit", "ActivityStream"] if f == "reconcile_workouts" else []
        rd = ["StrydActivity", "UserPreferences"] if f == "reconcile_workouts" else []
        nodes.append(_n(f, f, r, 100 - i * 5, "db" if w else "python", rd, w))
    edges = [{"from": "post_sync", "to": "reconcile_workouts", "kind": "triggers"},
             {"from": "recon_route", "to": "reconcile_strava_to_workouts", "kind": "calls"}]
    edges += [{"from": "reconcile_workouts", "to": f, "kind": "calls"} for f in fns[1:]]
    return {"slug": "x", "title": "X", "nodes": nodes, "edges": edges, "entry_points": ["post_sync"]}


def test_262__layers_fixed_order_with_runtime_names(graph):
    m = build_diagram_model(graph, RUNTIMES)
    names = [l["name"] for l in m["layers"]]
    assert names == [n for n in LAYER_ORDER if n in names] == ["API", "Backend", "Database"]
    rt = {l["name"]: l["runtime"] for l in m["layers"]}
    assert rt == {"API": "Render", "Backend": "Python", "Database": "Neon"}


def test_262__routes_and_modules(graph):
    m = build_diagram_model(graph, RUNTIMES)
    api = next(l for l in m["layers"] if l["name"] == "API")
    assert [(i["method"], i["path"]) for i in api["items"]] == [
        ("POST", "/api/strava/sync"), ("POST", "/api/strava/reconcile")]
    mods = {x["name"]: x for x in m["modules"]}
    assert set(mods) == {"reconcile.py", "workout_reconcile.py"}
    assert len(mods["reconcile.py"]["functions"]) == 8
    assert mods["reconcile.py"]["entry"] == "reconcile_workouts"
    assert mods["workout_reconcile.py"]["entry"] == "reconcile_strava_to_workouts"
    f = mods["reconcile.py"]["functions"][0]
    assert set(f) >= {"name", "file", "line"}


def test_262__relations_record_the_causing_function(graph):
    m = build_diagram_model(graph, RUNTIMES)
    rel = {(r["kind"], r["from"], r["to"], r["by"]) for r in m["relations"]}
    assert ("writes", "reconcile_workouts", "table:WorkoutSplit", "reconcile_workouts") in rel
    assert ("reads", "post_sync", "table:StravaToken", "post_sync") in rel
    assert ("writes", "post_sync", "table:SyncJob", "post_sync") in rel
    assert ("calls", "reconcile_workouts", "_sync_splits", "reconcile_workouts") in rel
    assert ("calls", "post_sync", "mod:backend/services/reconcile.py", "post_sync") in rel
    assert all(r["by"] for r in m["relations"])
    db = next(l for l in m["layers"] if l["name"] == "Database")
    titles = {i["title"] for i in db["items"]}
    assert {"Workout", "WorkoutSplit", "ActivityStream", "SyncJob", "StravaToken",
            "StravaActivity", "StrydActivity", "UserPreferences"} <= titles


def test_262__deterministic_and_input_not_mutated(graph):
    before = copy.deepcopy(graph)
    a = build_diagram_model(graph, RUNTIMES)
    rev = copy.deepcopy(graph)
    rev["edges"].reverse()
    assert json.dumps(a) == json.dumps(build_diagram_model(graph, RUNTIMES))
    assert graph == before
    assert build_diagram_model(rev, RUNTIMES)["modules"] == a["modules"]


def test_262__empty_layers_dropped_and_job_screen_layers():
    g = {"nodes": [_n("ui1", "Page", "f/p.html", 1, "ui", runtime="browser"),
                   _n("j", "nightly", "scripts/j.py", 3, "job", runtime="mac-mini")], "edges": []}
    m = build_diagram_model(g, {})
    assert [l["name"] for l in m["layers"]] == ["Screen", "Worker"]
    assert build_diagram_model({}, None)["layers"] == []


REAL = Path(__file__).parent.parent / "vault/projects/perf-coach/features/activity-sync-and-reconcile.json"


@pytest.mark.skipif(not REAL.exists(), reason="perf-coach index not in vault")
def test_262__perf_coach_activity_sync_and_reconcile():
    m = build_diagram_model(json.loads(REAL.read_text()), RUNTIMES)
    api = next(l for l in m["layers"] if l["name"] == "API")
    assert [i["title"] for i in api["items"]] == ["POST /api/strava/sync", "POST /api/strava/reconcile"]
    mods = {x["name"]: x for x in m["modules"]}
    assert len(mods["reconcile.py"]["functions"]) == 8
    assert mods["reconcile.py"]["entry"] == "reconcile_workouts"
    assert mods["workout_reconcile.py"]["entry"] == "reconcile_strava_to_workouts"
    rel = {(r["kind"], r["to"]) for r in m["relations"]}
    for t in ("Workout", "WorkoutSplit", "ActivityStream"):
        assert ("writes", "table:" + t) in rel
    for t in ("StravaActivity", "StrydActivity", "UserPreferences", "StravaToken", "RemovedActivity"):
        assert ("reads", "table:" + t) in rel
    assert ("writes", "table:SyncJob") in rel
