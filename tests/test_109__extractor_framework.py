import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

import gather as g
from extractors import registry
from extractors.base import Adapter
from extractors.profile import ProfileAdapter


class Ok(Adapter):
    name = "ok"
    def detect(self, p): return True
    def extract(self, p): return {"ok": 1}

class Skip(Adapter):
    name = "skip"
    def detect(self, p): return False
    def extract(self, p): raise AssertionError("must not run")

class Boom(Adapter):
    name = "boom"
    def detect(self, p): return True
    def extract(self, p): raise RuntimeError("kaput")


def test_detect_filters_and_merge():
    idx = registry.run_adapters(Path("."), [Ok(), Skip()])
    assert idx["ok"] == 1 and idx["adapters_used"] == ["ok"]


def test_raising_adapter_recorded():
    idx = registry.run_adapters(Path("."), [Boom(), Ok()])
    assert idx["adapters_used"] == ["ok"]
    assert idx["adapter_errors"] == [{"adapter": "boom", "error": "kaput"}]


def test_profile_detects_everywhere_and_no_manifests(tmp_path):
    (tmp_path / "a.py").write_text("x=1")
    assert ProfileAdapter().detect(tmp_path)
    p = ProfileAdapter().extract(tmp_path)["profile"]
    assert p["languages"] == {"Python": 1}
    assert p["manifests"] == [] and p["frameworks"] == []


def test_profile_manifests_and_frameworks(tmp_path):
    (tmp_path / "requirements.txt").write_text("fastapi==0.1\npytest\n")
    (tmp_path / "package.json").write_text(json.dumps({"dependencies": {"react": "1"}}))
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "node_modules" / "x.js").write_text("")
    p = ProfileAdapter().extract(tmp_path)["profile"]
    assert p["manifests"] == ["package.json", "requirements.txt"]
    assert {"FastAPI", "React", "pytest"} <= set(p["frameworks"])
    assert "JavaScript" not in p["languages"]


def _run_gather(monkeypatch, tmp_path, adapters=None):
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "m.py").write_text("")
    cfg = {"targets": {"t": {"local": str(repo)}}, "sources": {}}
    monkeypatch.setattr(g, "_load_targets", lambda: cfg)
    monkeypatch.setattr(g, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(g, "_safe_get", lambda url: (None, "offline"))
    monkeypatch.setattr(g, "_collect_git", lambda *a, **k: {})
    monkeypatch.setattr(g, "_collect_docs_manifest", lambda *a, **k: {})
    monkeypatch.setattr(g, "_collect_endpoints", lambda *a, **k: {"status": "absent", "error": "", "count": 0})
    monkeypatch.setattr(g, "_collect_spec", lambda *a, **k: {"status": "absent"})
    if adapters is not None:
        monkeypatch.setattr(registry, "ADAPTERS", adapters)
    g.gather("t")
    out = next((tmp_path / "vault/projects/t/raw").iterdir())
    return out


def test_gather_writes_profile(monkeypatch, tmp_path):
    out = _run_gather(monkeypatch, tmp_path)
    idx = json.loads((out / "code_index.json").read_text())
    assert idx["profile"]["languages"] == {"Python": 1}
    assert "profile" in idx["adapters_used"]
    m = json.loads((out / "manifest.json").read_text())
    assert m["sources"]["code_index"]["status"] == "ok"


def test_gather_survives_raising_adapter(monkeypatch, tmp_path):
    out = _run_gather(monkeypatch, tmp_path, [Boom(), ProfileAdapter()])
    idx = json.loads((out / "code_index.json").read_text())
    assert idx["adapter_errors"][0]["adapter"] == "boom"
    assert "profile" in idx


def test_gather_collector_failure_absent(monkeypatch, tmp_path):
    def bad(*a, **k): raise OSError("disk")
    monkeypatch.setattr(registry, "write_code_index", bad)
    out = _run_gather(monkeypatch, tmp_path)
    m = json.loads((out / "manifest.json").read_text())
    assert m["sources"]["code_index"]["status"] == "absent"
