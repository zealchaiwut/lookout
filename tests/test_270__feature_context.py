import json

import pytest
import yaml

import lookout_query as q


def _node(i, sym, a, b, reads=(), writes=()):
    return {"id": i, "symbol": sym, "title": i, "file": "svc/rec.py", "line_start": a,
            "line_end": b, "reads": list(reads), "writes": list(writes),
            "summary": f"{sym} does a thing " + "x" * 90}


@pytest.fixture
def vault(tmp_path):
    p = tmp_path / "projects" / "demo"
    (p / "features").mkdir(parents=True)
    (p / "wiki").mkdir()
    feats = [
        {"id": "sync", "label": "Activity sync", "status": "confirmed",
         "entry_points": ["POST /api/sync"]},
        {"id": "dark-mode", "label": "Dark mode", "status": "candidate",
         "entry_points": ["ui.py::toggle"], "evidence": ["README: theme switcher"]},
    ]
    (p / "features.yaml").write_text(yaml.safe_dump({"features": feats}))
    nodes = [_node("post_sync", "post_sync", 10, 40, ["Token"], ["Job"]),
             _node("reconcile_workouts", "reconcile_workouts", 244, 519, ["Workout"], ["Workout", "Split"])]
    nodes += [_node(f"h{i}", f"helper_{i}", 600 + i * 10, 605 + i * 10) for i in range(40)]
    (p / "features" / "sync.json").write_text(json.dumps({
        "summary": "Reconciles activities.", "commit_sha": "abc123", "traced_at": "2026-01-01",
        "entry_points": ["post_sync"], "nodes": nodes,
        "open_questions": ["Does it dedupe? " + "q" * 400] * 10}))
    (p / "wiki" / "sync.md").write_text(
        "# T\n\nIntro.\n\n## Tunables\n\n| Constant | Value | Location |\n|---|---|---|\n"
        "| `WINDOW` | `42` | svc/rec.py:7 |\n\n## Other\n")
    (p / "history.json").write_text(json.dumps({"features": {"sync": [
        {"date": f"2026-01-0{i}", "timestamp": f"2026-01-0{i}T00:00:00", "commit": f"c{i}",
         "title": f"change {i}", "pr": i} for i in range(1, 8)]}}))
    return tmp_path


def test_pack_within_budget_with_boxes_and_tables(vault):
    r = q.feature_context("demo", "sync", budget=3000, vault=vault)
    assert r["tokens"] <= 3000 and r["status"] == "confirmed" and r["commit"] == "abc123"
    md = r["markdown"]
    assert "reconcile_workouts" in md and "svc/rec.py:244-519" in md
    assert r["sections"]["tables"] == ["- reads: Token, Workout", "- writes: Job, Split, Workout"]
    assert "`WINDOW` = 42" in md and "abc123" in md


def test_sections_in_order_and_last_five_changes(vault):
    r = q.feature_context("demo", "sync", budget=100000, vault=vault)
    heads = [l.split(". ", 1)[1] for l in r["markdown"].splitlines() if l.startswith("## ")]
    assert heads[:3] == ["What it does", "Entry points", "Boxes"] and heads[-1] == "Traced commit"
    assert len(r["sections"]["changes"]) == 5 and "change 7" in r["sections"]["changes"][0]
    assert r["cut"] == []


def test_small_budget_trims_from_bottom_and_keeps_core(vault):
    r = q.feature_context("demo", "sync", budget=800, vault=vault)
    assert r["tokens"] <= 800
    assert r["cut"] and r["cut"][-1].startswith(("Traced commit", "boxes")) or "Traced commit" in r["cut"]
    assert "Cut to fit the budget" in r["markdown"]
    for k in ("summary", "entry_points", "boxes"):
        assert r["sections"][k]
    assert "reconcile_workouts" in r["markdown"]
    assert "Last 5 changes" in r["cut"] and "Boxes" not in r["cut"]


def test_tiny_budget_still_keeps_summary_entry_boxes(vault):
    r = q.feature_context("demo", "sync", budget=50, vault=vault)
    assert {"summary", "entry_points", "boxes"} <= set(r["sections"])


def test_suggested_feature_is_small_and_not_confirmed(vault):
    r = q.feature_context("demo", "dark-mode", vault=vault)
    assert r["status"] == "suggested" and r["note"] == "not confirmed"
    assert "not confirmed" in r["markdown"].splitlines()[1]
    assert "theme switcher" in r["markdown"] and "Decisions" not in r["markdown"]


def test_unknown_feature_and_project(vault):
    assert "error" in q.feature_context("demo", "nope", vault=vault)
    assert "error" in q.feature_context("missing", "sync", vault=vault)


def test_real_vault_activity_sync_pack():
    if not (q.vault_root() / "projects" / "perf-coach" / "features" / "activity-sync-and-reconcile.json").is_file():
        pytest.skip("perf-coach vault not present")
    r = q.feature_context("perf-coach", "activity-sync-and-reconcile")
    assert r["tokens"] < 3000
    assert "reconcile_workouts" in r["markdown"] and "backend/services/reconcile.py:244-519" in r["markdown"]
    assert "Workout" in r["sections"]["tables"][1]
    small = q.feature_context("perf-coach", "activity-sync-and-reconcile", budget=800)
    assert small["tokens"] <= 800 and "reconcile_workouts" in small["markdown"]
