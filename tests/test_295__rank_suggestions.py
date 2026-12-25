"""#295: suggestions ranked by evidence, Not a feature group, Likely features on Overview, batch undo, kept choices."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import catalog_rank as cr  # noqa: E402
import catalog_review  # noqa: E402
import features_page as fp  # noqa: E402
import project_home  # noqa: E402

INDEX = {"python": {"routes": [{"method": "GET", "path": "/workouts", "file": "app/w.py", "handler": "h"}],
                    "modules": {"tests/test_w.py": {"path": "tests/test_w.py", "functions": []}}},
         "jobs": [{"name": "sync-nightly"}]}
PRODUCT = "perf-coach helps runners. Plan Workouts and review progress."
FEATS = [
    {"id": "code-state", "label": "Code State", "area": "architecture", "status": "candidate", "evidence": ["PRODUCT.md"]},
    {"id": "workouts", "label": "Workouts", "area": "/workouts", "status": "candidate",
     "entry_points": ["GET /workouts"], "files": ["app/w.py"], "screens": ["workouts"], "evidence": ["x"]},
    {"id": "helper", "label": "Helper utils", "area": "lib", "status": "candidate", "evidence": ["fan-in"]},
    {"id": "sync", "label": "Sync", "area": "jobs", "status": "candidate", "entry_points": ["sync-nightly"], "evidence": ["x"]},
    {"id": "old", "label": "Old", "area": "x", "status": "dismissed", "evidence": ["x"]},
    {"id": "kept", "label": "Kept", "area": "x", "status": "confirmed", "evidence": ["x"]},
]


def _ranks():
    return cr.rank(FEATS, INDEX, PRODUCT, {"app/w.py"}, {"tests/test_w.py"})


def test_295__ranked_by_evidence_with_reason():
    r = _ranks()
    assert r["workouts"]["score"] > r["sync"]["score"] > r["helper"]["score"]
    for k in ("live page", "route", "test", "recently", "PRODUCT.md"):
        assert k in r["workouts"]["reason"]
    assert r["workouts"]["group"] == "likely"


def test_295__headings_without_page_route_job_are_not_a_feature():
    r = _ranks()
    assert r["code-state"]["group"] == "not_feature" and r["helper"]["group"] == "not_feature"
    assert "old" not in r and "kept" not in r


def _vault(tmp_path):
    d = tmp_path / "projects" / "p"
    (d / "raw" / "2026-01-01").mkdir(parents=True)
    (d / "raw" / "2026-01-01" / "code_index.json").write_text(json.dumps(INDEX))
    import yaml
    (d / "features.yaml").write_text(yaml.safe_dump({"features": FEATS}, sort_keys=False))
    return tmp_path


def test_295__page_lists_best_first_and_groups_not_a_feature(tmp_path):
    v = _vault(tmp_path)
    h = fp._project_section("p", fp.load(v, "p"), {}, {}, v, None, "")
    assert 'data-area="Not a feature"' in h
    assert h.index('data-id="workouts"') < h.index('data-id="sync"')
    assert h.index('data-id="sync"') < h.index('data-id="code-state"')
    assert "has a live page" in h


def test_295__overview_shows_likely_marked_not_confirmed(tmp_path, monkeypatch):
    v = _vault(tmp_path)
    monkeypatch.setattr(fp, "_repo_info", lambda p, t=None: (None, ""))
    h = project_home.likely_features_block(v, "p")
    assert "Likely features" in h and "Workouts" in h and "Not confirmed" in h
    assert "Code State" not in h and "Kept" not in h


def test_295__batch_confirm_dismiss_undo_and_kept_choices(tmp_path):
    v = _vault(tmp_path)
    before = (v / "projects/p/features.yaml").read_text()
    tok = catalog_review.review_batch(v, "p", ["code-state", "helper"], "dismiss")
    after = fp.load(v, "p")
    st = {f["id"]: f["status"] for f in after}
    assert st["code-state"] == st["helper"] == "dismissed" and st["old"] == "dismissed" and st["kept"] == "confirmed"
    catalog_review.restore_batch(v, "p", tok)
    assert (v / "projects/p/features.yaml").read_text() == before
    catalog_review.review_batch(v, "p", ["workouts", "sync"], "confirm")
    assert {f["id"]: f["status"] for f in fp.load(v, "p")}["sync"] == "confirmed"
