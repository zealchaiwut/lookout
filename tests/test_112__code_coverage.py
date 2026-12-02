"""code_coverage report."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import code_coverage


def _w(root, rel, text):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)


def _setup(tmp_path):
    py = tmp_path / "pyrepo"
    _w(py, "app/main.py", "from fastapi import FastAPI\napp = FastAPI()\n"
       "@app.get('/a')\ndef a():\n    return helper()\n\ndef helper():\n    return 1\n")
    _w(py, "app/other.py", "from app.main import helper\ndef f():\n    return helper()\n")
    docs = tmp_path / "docsrepo"
    _w(docs, "README.md", "hello\n")
    vault = tmp_path / "vault"
    _w(vault, "projects/py/atlas/some-feature.md", "feature: Some Feature\n")
    ty = tmp_path / "targets.yaml"
    ty.write_text(f"targets:\n  py:\n    local: {py}\n  docs:\n    local: {docs}\n"
                  f"  gone:\n    local: {tmp_path / 'missing'}\n")
    return vault, ty


def test_112__one_table_per_target(tmp_path):
    vault, ty = _setup(tmp_path)
    out = code_coverage.build_report(vault, ty)
    for t in ("py", "docs", "gone"):
        assert f"## {t}\n" in out
    assert out.count("| metric | count |") == 2
    for k in ("routes", "models", "constants", "jobs", "LLM call sites",
              "screens", "frontend links"):
        assert f"| {k} |" in out
    assert "| routes | 1 |" in out
    assert "| app/main.py::helper | 1 |" in out
    assert "- some-feature" in out


def test_112__profile_only_note(tmp_path):
    vault, ty = _setup(tmp_path)
    out = code_coverage.build_report(vault, ty)
    docs = out.split("## docs")[1].split("## ")[0]
    assert "profile only" in docs
    assert "profile only" not in out.split("## py")[1].split("## docs")[0]


def test_112__deterministic(tmp_path):
    vault, ty = _setup(tmp_path)
    assert code_coverage.build_report(vault, ty) == code_coverage.build_report(vault, ty)


def test_112__top_15_cap():
    idx = {"adapters_used": ["profile", "python"], "adapter_errors": [],
           "python": {"fan_in": {f"m::f{i:02d}": i for i in range(30)}}}
    assert len(code_coverage.summarise(idx)["top_fan_in"]) == 15
