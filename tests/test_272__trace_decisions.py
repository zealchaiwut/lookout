import json

import pytest
import yaml

import lookout_query as q


def _n(i, sym, f, a, b, title=None, typ="python", reads=(), writes=(), summary="s"):
    return {"id": i, "type": typ, "title": title or i, "symbol": sym, "file": f, "line_start": a,
            "line_end": b, "runtime": "render", "reads": list(reads), "writes": list(writes),
            "summary": summary}


LOG = """# Decisions

## PCD1 — Show projection from stored splits

> projection used the live estimate

issue: #1879
date: 2026-03-01

## PCD2 — Projection comes from the model snapshot

> the snapshot is stable between syncs
date: 2026-05-02
source: #1937
supersedes: #1879

## PCD3 — Unrelated colour choice

> teal
date: 2026-05-03
"""


@pytest.fixture
def vault(tmp_path):
    p = tmp_path / "projects" / "demo"
    (p / "features").mkdir(parents=True)
    feats = [{"id": "sync", "label": "Activity sync", "status": "confirmed", "entry_points": []},
             {"id": "load", "label": "Training load", "status": "confirmed", "entry_points": []}]
    (p / "features.yaml").write_text(yaml.safe_dump({"features": feats}))
    (p / "features" / "sync.json").write_text(json.dumps({
        "commit_sha": "abc123", "title": "Activity sync", "summary": "Pulls activities",
        "entry_points": ["post"],
        "nodes": [
            _n("post", "post_sync", "main.py", 10, 40, "POST /api/sync", "db", ["Token"], ["Job"]),
            _n("svc", "run_sync", "svc/sync.py", 5, 90, "run sync", summary="dedupe duplicate activity"),
            _n("rec", "reconcile_workouts", "svc/reconcile.py", 244, 519, "reconcile",
               reads=["Workout"], writes=["Workout"], summary="removes duplicate activity rows")],
        "edges": [{"from": "post", "to": "svc", "kind": "calls"},
                  {"from": "svc", "to": "rec", "kind": "calls"}]}))
    (p / "features" / "load.json").write_text(json.dumps({
        "commit_sha": "def456", "title": "Training load",
        "nodes": [_n("ld", "compute_load", "svc/load.py", 1, 30, "load", reads=["Workout"])],
        "edges": []}))
    (p / "decisions.md").write_text(LOG)
    return tmp_path


def test_272__duplicate_activity_returns_sync_path(vault):
    r = q.trace("demo", "duplicate activity after sync", vault=vault)
    assert r["feature"] == "sync"
    md = r["markdown"]
    assert "POST /api/sync" in md and "main.py:10-40" in md
    assert "svc/reconcile.py:244-519" in md and "Workout" in md and "Job" in md
    assert md.index("main.py:10-40") < md.index("svc/reconcile.py:244-519")
    assert "abc123" in md


def test_272__trace_no_match_and_budget(vault):
    assert q.trace("demo", "zzzzqq", vault=vault)["feature"] is None
    r = q.trace("demo", "duplicate activity after sync", budget=60, vault=vault)
    assert r["tokens"] <= 60 or all(len(s["steps"]) == 1 for s in r["stages"])


def test_272__projection_returns_1937_replacing_1879(vault):
    r = q.decisions("demo", "projection", vault=vault)
    top = r["matches"][0]
    assert top["id"] == "PCD2" and top["date"] == "2026-05-02"
    assert "#1937" in top["source"] and top["replaces"] == ["#1879"]
    assert "stable between syncs" in top["reason"]
    old = next(m for m in r["matches"] if m["id"] == "PCD1")
    assert old["replaced_by"] == ["PCD2"]
    assert all(m["id"] != "PCD3" for m in r["matches"])


def test_272__decisions_missing_file(tmp_path):
    assert q.decisions("nope", "x", vault=tmp_path)["matches"] == []
