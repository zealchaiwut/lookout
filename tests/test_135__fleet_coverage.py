"""#135 code_coverage reports catalog and graph counts per target."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import code_coverage


def _setup(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "README.md").write_text("hi\n")
    vault = tmp_path / "vault"
    base = vault / "projects" / "t"
    (base / "features").mkdir(parents=True)
    (base / "features.yaml").write_text(
        "features:\n"
        "- {id: a, name: A, status: confirmed}\n"
        "- {id: b, name: B, status: confirmed}\n"
        "- {id: c, name: C, status: candidate}\n")
    (base / "features" / "a.json").write_text(json.dumps(
        {"nodes": [{"id": 1}, {"id": 2}], "edges": [{"from": 1, "to": 2}]}))
    (base / "features" / "a.files.json").write_text("{}")
    ty = tmp_path / "targets.yaml"
    ty.write_text(f"targets:\n  t:\n    local: {repo}\n")
    return vault, ty


def test_135__catalog_and_graph_counts(tmp_path):
    vault, ty = _setup(tmp_path)
    out = code_coverage.build_report(vault, ty)
    for row in ("| features | 3 |", "| confirmed | 2 |", "| candidate | 1 |",
                "| dismissed | 0 |", "| graphs | 1 |", "| graph nodes | 2 |",
                "| graph edges | 1 |"):
        assert row in out


def test_135__missing_catalog_is_zero(tmp_path):
    vault, _ = _setup(tmp_path)
    c = code_coverage.catalog_counts(vault, "nope")
    assert c["features"] == 0 and c["graphs"] == 0
