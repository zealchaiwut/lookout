import json
from pathlib import Path

import yaml

import catalog_seed as cs
import feature_catalog as fc

TOPICS = ["projection", "tss", "fuel"]


def _repo(tmp_path):
    r = tmp_path / "repo"
    (r / "docs" / "calculations").mkdir(parents=True)
    (r / "docs" / "calculations" / "README.md").write_text("# index\n")
    (r / "docs" / "calculations" / "projection.md").write_text(
        "# Projection\n\nUses `race_finish_estimate.estimate_race_finish`.\n")
    (r / "docs" / "calculations" / "tss.md").write_text("# TSS\n")
    (r / "docs" / "calculations" / "fuel.md").write_text("# Fuel\n")
    (r / "PRODUCT.md").write_text("# P\n\n## Race planning\n\n## Overview\n")
    return r


def _vault(tmp_path):
    v = tmp_path / "vault"
    raw = v / "projects" / "t" / "raw" / "2026-01-01T00:00:00Z"
    raw.mkdir(parents=True)
    idx = {"python": {
        "routes": [{"method": "GET", "path": "/api/race/a", "handler": "a",
                    "file": "backend/routes/race.py", "line": 1},
                   {"method": "POST", "path": "/api/race/b", "handler": "b",
                    "file": "backend/routes/race.py", "line": 2}],
        "modules": {},
        "fan_in": {"backend/services/race_finish_estimate.py::estimate_race_finish": 2,
                   "backend/services/race_finish_estimator.py::score": 4,
                   "backend/util.py::helper": 5, "backend/util.py::rare": 1},
    }}
    idx["python"]["modules"] = {
        p: {"path": p, "functions": []}
        for p in ("backend/services/race_finish_estimate.py",
                  "backend/services/race_finish_estimator.py", "backend/util.py")}
    (raw / "code_index.json").write_text(json.dumps(idx))
    return v


def _run(tmp_path):
    v, r = _vault(tmp_path), _repo(tmp_path)
    return v, r, v / "projects" / "t" / "features.yaml"


def test_114__covers_all_calculation_topics_and_race_finish(tmp_path):
    v, r, f = _run(tmp_path)
    assert cs.seed_target(v, "t", r, today="2026-02-01")
    feats = fc.parse_catalog(f)
    assert all(x["status"] == "candidate" for x in feats)
    ev = "\n".join(e for x in feats for e in x.get("evidence", []))
    for t in TOPICS:
        assert f"docs/calculations/{t}.md" in ev
    race = [x for x in feats if "race_finish_estimate.py" in " ".join(x.get("files", []))]
    assert race
    e = "\n".join(race[0]["evidence"])
    assert "docs/calculations/projection.md" in e
    assert "race_finish_estimate.py::estimate_race_finish: fan-in 2" in e
    assert fc.schema_errors(feats) == []
    ids = [x["id"] for x in feats]
    assert len(ids) == len(set(ids))
    assert any(x["entry_points"] == ["GET /api/race/a", "POST /api/race/b"] for x in feats
               if x.get("entry_points"))
    assert any(x["entry_points"] == ["backend/util.py::helper"] for x in feats
               if x.get("entry_points"))
    assert not any("rare" in x["id"] for x in feats)


def test_114__second_run_changes_nothing(tmp_path):
    v, r, f = _run(tmp_path)
    cs.seed_target(v, "t", r, today="2026-02-01")
    before = f.read_bytes()
    assert cs.seed_target(v, "t", r, today="2027-01-01") is False
    assert f.read_bytes() == before


def test_114__confirmed_and_dismissed_survive_byte_for_byte(tmp_path):
    v, r, f = _run(tmp_path)
    cs.seed_target(v, "t", r, today="2026-02-01")
    data = yaml.safe_load(f.read_text())
    tss = [x for x in data["features"] if x["id"] == "tss"][0]
    fuel = [x for x in data["features"] if x["id"] == "fuel"][0]
    hand = ("features:\n"
            "  - id: tss   # hand-written\n    label:   'My TSS'\n    status: confirmed\n"
            "    notes: keep me\n"
            "  - id: fuel\n    label: Fuel\n    status: dismissed\n")
    f.write_text(hand)
    (r / "docs" / "calculations" / "tss.md").write_text("# TSS changed\n")
    cs.seed_target(v, "t", r, today="2026-03-01")
    new = f.read_text()
    assert new.startswith(hand)
    ids = [x["id"] for x in yaml.safe_load(new)["features"]]
    assert ids.count("tss") == 1 and ids.count("fuel") == 1
    assert "projection" in ids
    assert tss and fuel
    before = f.read_bytes()
    assert cs.seed_target(v, "t", r, today="2027-01-01") is False
    assert f.read_bytes() == before


def test_114__stale_candidate_dropped_changed_candidate_updated(tmp_path):
    v, r, f = _run(tmp_path)
    cs.seed_target(v, "t", r, today="2026-02-01")
    (r / "docs" / "calculations" / "fuel.md").unlink()
    (r / "docs" / "calculations" / "tss.md").write_text("# Training stress\n")
    cs.seed_target(v, "t", r, today="2026-03-01")
    feats = {x["id"]: x for x in fc.parse_catalog(f)}
    assert "fuel" not in feats
    assert feats["tss"]["label"] == "Training stress"
    assert feats["tss"]["created"] == "2026-02-01" and feats["tss"]["updated"] == "2026-03-01"
