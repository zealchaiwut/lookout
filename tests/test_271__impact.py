import json

import pytest
import yaml

import lookout_query as q


def _n(i, sym, f, a, b, title=None, reads=(), writes=()):
    return {"id": i, "symbol": sym, "title": title or i, "file": f, "line_start": a, "line_end": b,
            "reads": list(reads), "writes": list(writes), "summary": "s"}


@pytest.fixture
def vault(tmp_path):
    p = tmp_path / "projects" / "demo"
    (p / "features").mkdir(parents=True)
    (p / "wiki").mkdir()
    raw = p / "raw" / "2026-01-01T00:00:00Z"
    raw.mkdir(parents=True)
    feats = [
        {"id": "sync", "label": "Activity sync", "status": "confirmed",
         "entry_points": ["POST /api/sync", "svc/reconcile.py::reconcile_workouts"]},
        {"id": "load", "label": "Training load", "status": "confirmed", "entry_points": []},
        {"id": "dark-mode", "label": "Dark mode", "status": "candidate",
         "entry_points": ["ui/theme.py::toggle"], "evidence": ["theme switcher in ui"]},
    ]
    (p / "features.yaml").write_text(yaml.safe_dump({"features": feats}))
    (p / "features" / "sync.json").write_text(json.dumps({
        "commit_sha": "abc123", "nodes": [
            _n("post", "post_sync", "main.py", 10, 40, "POST /api/sync", ["Token"], ["Job"]),
            _n("rec", "reconcile_workouts", "svc/reconcile.py", 244, 519, None, ["Workout"], ["Workout"])]}))
    (p / "features" / "sync.files.json").write_text(json.dumps({"svc/helper.py": "h"}))
    (p / "features" / "load.json").write_text(json.dumps({
        "commit_sha": "def456", "nodes": [_n("ld", "compute_load", "svc/load.py", 1, 30, None, ["Workout"])]}))
    (p / "wiki" / "sync.md").write_text("# Sync\n\nSyncs.\n")
    (raw / "code_index.json").write_text(json.dumps({"screens": [
        {"screen": "log.html", "api_routes": ["/api/sync"], "handlers": ["main.py::post_sync"]}]}))
    (p / "features" / "dark-mode.json").write_text(json.dumps({"nodes": []}))
    return tmp_path


def test_file_maps_to_feature_and_screen(vault):
    r = q.impact("demo", "svc/reconcile.py", vault=vault)
    assert r["covered"] and [f["id"] for f in r["features"]] == ["sync"]
    assert r["screens"] == ["log.html"] and r["wiki"] == ["sync"]
    assert "svc/reconcile.py:244-519" in r["features"][0]["cites"]
    assert "abc123" in r["markdown"]


def test_table_lists_every_reader_and_writer(vault):
    r = q.impact("demo", "Workout", vault=vault)
    by = {f["id"]: f for f in r["features"]}
    assert set(by) == {"sync", "load"}
    assert by["sync"]["access"] == ["reads", "writes"] and by["load"]["access"] == ["reads"]
    assert r["kind"] == "table"


def test_route_and_symbol_resolve(vault):
    assert [f["id"] for f in q.impact("demo", "POST /api/sync", vault=vault)["features"]] == ["sync"]
    assert q.impact("demo", "/api/sync", vault=vault)["covered"]
    assert q.impact("demo", "reconcile_workouts", vault=vault)["kind"] == "symbol"
    assert q.impact("demo", "svc/reconcile.py::reconcile_workouts", vault=vault)["covered"]


def test_helper_file_from_files_json_is_covered(vault):
    assert q.impact("demo", "svc/helper.py", vault=vault)["covered"]


def test_uncovered_code_says_so_with_nearest_not_confirmed(vault):
    r = q.impact("demo", "ui/other.py", vault=vault)
    assert not r["covered"] and "not covered by a confirmed feature" in r["markdown"]
    assert r["features"] == []
    near = {n["id"]: n for n in r["nearest"]}
    assert near["dark-mode"]["note"] == "not confirmed"
    assert "not confirmed" in r["markdown"]


def test_suggested_only_use_is_not_covered(vault):
    r = q.impact("demo", "ui/theme.py", vault=vault)
    assert not r["covered"] and r["features"][0]["note"] == "not confirmed"


def test_write_impact_stores_json_and_is_used(vault):
    path = q.write_impact("demo", vault)
    assert path == vault / "projects" / "demo" / "impact.json"
    data = json.loads(path.read_text())
    assert "Workout" in data["index"]["tables"] and "svc/reconcile.py" in data["index"]["files"]
    assert q.impact("demo", "Workout", vault=vault)["covered"]


def test_budget_respected(vault):
    r = q.impact("demo", "Workout", budget=30, vault=vault)
    assert r["tokens"] <= 60 and len(r["features"]) >= 1 and r.get("truncated")


def test_resync_features_step_writes_impact(vault, monkeypatch):
    import resync
    import nightly_stages as ns
    monkeypatch.setitem(ns._FUNCS, "catalog_seed", lambda c: (ns.SKIPPED, "x"))
    monkeypatch.setitem(ns._FUNCS, "map", lambda c: (ns.SKIPPED, "x"))
    resync._features({"project": "demo", "vault": vault, "options": {}, "targets_yaml": None})
    assert (vault / "projects" / "demo" / "impact.json").is_file()
