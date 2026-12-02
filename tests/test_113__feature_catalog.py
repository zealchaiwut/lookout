"""Feature catalog parse + lint (issue #113)."""
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

import feature_catalog as fc

FIX = Path(__file__).parent / "fixtures" / "feature_catalog"
INDEX = {"python": {"routes": [{"method": "POST", "path": "/login", "handler": "login",
                                "file": "app/main.py"}],
                    "modules": {"app/main.py": {"path": "app/main.py",
                                                "functions": [{"name": "helper"}]}}},
         "jobs": [{"name": "nightly"}]}


def _feats(tmp_path, entries):
    p = tmp_path / "features.yaml"
    p.write_text(yaml.safe_dump({"features": entries}))
    return fc.parse_catalog(p)


def test_113__fixture_parses_and_lints_clean():
    feats = fc.parse_catalog(FIX / "valid.yaml")
    assert [f["id"] for f in feats] == ["login", "signin"]
    assert feats[0]["created"] == "2026-01-01"
    assert fc.schema_errors(feats) == []
    assert fc.lint_catalog(feats, INDEX) == []


def test_113__unknown_status(tmp_path):
    r = fc.lint_catalog(_feats(tmp_path, [{"id": "a", "label": "A", "status": "bogus"}]))
    assert [(x["rule"], x["id"]) for x in r] == [("unknown-status", "a")]
    assert "a" in r[0]["message"] and "bogus" in r[0]["message"]


def test_113__duplicate_id(tmp_path):
    e = {"id": "a", "label": "A", "status": "confirmed"}
    r = fc.lint_catalog(_feats(tmp_path, [e, dict(e)]))
    assert [(x["rule"], x["id"]) for x in r] == [("duplicate-id", "a")]


def test_113__missing_merged_into(tmp_path):
    r = fc.lint_catalog(_feats(tmp_path, [
        {"id": "a", "label": "A", "status": "dismissed", "merged_into": "ghost"}]))
    assert [(x["rule"], x["id"]) for x in r] == [("missing-merged-into", "a")]
    assert "ghost" in r[0]["message"]


def test_113__missing_entry_point(tmp_path):
    r = fc.lint_catalog(_feats(tmp_path, [
        {"id": "a", "label": "A", "status": "confirmed",
         "entry_points": ["GET /nope", "nightly"]}]), INDEX)
    assert [(x["rule"], x["id"]) for x in r] == [("missing-entry-point", "a")]
    assert "GET /nope" in r[0]["message"]


def test_113__lint_target_uses_latest_index(tmp_path):
    import json
    proj = tmp_path / "projects" / "t"
    (proj / "raw" / "2026-01-01T00:00:00Z").mkdir(parents=True)
    (proj / "raw" / "2026-02-01T00:00:00Z").mkdir(parents=True)
    (proj / "raw" / "2026-01-01T00:00:00Z" / "code_index.json").write_text(json.dumps(INDEX))
    (proj / "raw" / "2026-02-01T00:00:00Z" / "code_index.json").write_text(json.dumps({}))
    (proj / "features.yaml").write_text(FIX.joinpath("valid.yaml").read_text())
    rules = {x["rule"] for x in fc.lint_target(tmp_path, "t")}
    assert rules == {"missing-entry-point"}


def test_113__agents_md_lists_features_yaml_human_owned():
    text = (ROOT / "vault" / "agents.md").read_text()
    human = text.split("## Human-Owned File Types")[1].split("\n## ")[0]
    assert "features.yaml" in human
    assert "features.yaml" not in text.split("## Human-Owned File Types")[0]
