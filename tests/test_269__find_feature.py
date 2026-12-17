import json
import os
import time

import pytest
import yaml

import lookout_query as q


@pytest.fixture
def vault(tmp_path):
    p = tmp_path / "projects" / "demo"
    (p / "features").mkdir(parents=True)
    (p / "wiki").mkdir()
    feats = [
        {"id": "activity-sync-and-reconcile", "label": "Activity sync and reconcile",
         "status": "confirmed", "entry_points": ["POST /api/sync/strava/reconcile"],
         "evidence": ["backend/reconcile.py: dedupe duplicate workouts"]},
        {"id": "race-finish-estimate", "label": "Race finish estimate",
         "status": "confirmed", "entry_points": ["x.py::estimate_race_finish"]},
        {"id": "dark-mode", "label": "Dark mode toggle", "status": "candidate",
         "evidence": ["README: theme switcher"]},
        {"id": "old", "label": "Gone thing", "status": "dismissed"},
    ]
    (p / "features.yaml").write_text(yaml.safe_dump({"features": feats}))
    (p / "features" / "race-finish-estimate.json").write_text(json.dumps({
        "summary": "Computes race-day finish time", "commit_sha": "abc123",
        "nodes": [{"symbol": "estimate_race_finish", "file": "x.py"}]}))
    (p / "wiki" / "activity-sync-and-reconcile.md").write_text(
        "---\ntitle: t\n---\n\n# T\n\nRemoves duplicate activity rows after sync.\n")
    return tmp_path


def ids(r):
    return [m["id"] for m in r["matches"]]


def test_duplicate_activity_first(vault):
    assert ids(q.find_feature("demo", "duplicate activity", vault=vault))[0] == "activity-sync-and-reconcile"


def test_race_time(vault):
    r = q.find_feature("demo", "race time", vault=vault)
    m = r["matches"][0]
    assert m["id"] == "race-finish-estimate" and m["status"] == "confirmed"
    assert m["why"] and m["score"] > 0 and m["commit"] == "abc123"


def test_suggestion_only_match_is_marked(vault):
    m = q.find_feature("demo", "dark mode", vault=vault)["matches"][0]
    assert m["id"] == "dark-mode" and m["status"] == "suggested" and m["note"] == "not confirmed"


def test_dismissed_excluded_and_limit(vault):
    assert "old" not in ids(q.find_feature("demo", "gone thing", vault=vault))
    assert len(q.find_feature("demo", "activity race dark", limit=2, vault=vault)["matches"]) == 2


def test_symbol_and_no_match(vault):
    assert ids(q.find_feature("demo", "estimate_race_finish", vault=vault))[0] == "race-finish-estimate"
    assert q.find_feature("demo", "zzzz", vault=vault)["matches"] == []
    assert q.find_feature("missing", "x", vault=vault)["matches"] == []


def test_cache_reloads_on_mtime_change(vault):
    q.find_feature("demo", "race", vault=vault)
    state = q._load("demo", vault)
    assert q._load("demo", vault) is state
    f = vault / "projects" / "demo" / "features.yaml"
    f.write_text(f.read_text().replace("Dark mode toggle", "Sepia screen"))
    os.utime(f, ns=(time.time_ns() + 10**9,) * 2)
    assert ids(q.find_feature("demo", "sepia", vault=vault)) == ["dark-mode"]
