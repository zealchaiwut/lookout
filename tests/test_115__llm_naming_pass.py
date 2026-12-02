import json

import catalog_naming as cn
import feature_catalog as fc
import llm


def _vault(tmp_path, n_clusters=1):
    v = tmp_path / "vault"
    raw = v / "projects" / "t" / "raw" / "2026-01-01T00:00:00Z"
    raw.mkdir(parents=True)
    mods = {}
    for i in range(n_clusters):
        for n in ("a", "b"):
            p = f"pkg{i}/mod_{n}.py"
            mods[p] = {"path": p, "functions": []}
    mods["seeded/x.py"] = {"path": "seeded/x.py", "functions": []}
    mods["seeded/y.py"] = {"path": "seeded/y.py", "functions": []}
    (raw / "code_index.json").write_text(json.dumps(
        {"python": {"routes": [], "modules": mods, "fan_in": {}}}))
    f = v / "projects" / "t" / "features.yaml"
    f.write_text("features:\n- id: s\n  label: S\n  status: candidate\n"
                 "  files: [seeded/x.py, seeded/y.py]\n")
    return v, f


def _fake(monkeypatch, reply, calls):
    monkeypatch.setenv("LOOKOUT_LLM", "1")
    def ask(prompt, **kw):
        calls.append(prompt)
        return reply(len(calls)) if callable(reply) else reply
    monkeypatch.setattr(llm, "ask", ask)


def test_115__two_unnamed_modules_yield_one_candidate(tmp_path, monkeypatch):
    v, f = _vault(tmp_path)
    calls = []
    _fake(monkeypatch, json.dumps({"name": "Widget sync", "area": "sync",
          "description": "Syncs widgets", "merges": ["s"],
          "files": ["pkg0/mod_a.py", "pkg0/mod_b.py"]}), calls)
    r = cn.name_target(v, "t", cap=5, today="2026-02-01")
    assert len(calls) == 1 and len(r["candidates"]) == 1
    feats = fc.parse_catalog(f)
    new = [x for x in feats if x["id"] == "widget-sync"][0]
    assert new["status"] == "candidate"
    assert new["files"] == ["pkg0/mod_a.py", "pkg0/mod_b.py"]
    assert all(e.startswith("llm:") for e in new["evidence"])
    assert fc.schema_errors(feats) == []
    assert any(x["id"] == "s" for x in feats)


def test_115__missing_file_proposal_dropped_and_logged(tmp_path, monkeypatch):
    v, f = _vault(tmp_path)
    calls, logs = [], []
    _fake(monkeypatch, json.dumps({"name": "Ghost", "area": "x", "description": "d",
          "merges": [], "files": ["pkg0/mod_a.py", "nope/missing.py"]}), calls)
    r = cn.name_target(v, "t", log=logs.append)
    assert r["candidates"] == [] and len(r["dropped"]) == 1
    assert any("nope/missing.py" in m for m in logs)
    assert "ghost" not in f.read_text()


def test_115__cap_respected(tmp_path, monkeypatch):
    v, f = _vault(tmp_path, n_clusters=4)
    calls = []
    _fake(monkeypatch, lambda i: json.dumps({"name": f"Feat {i}", "area": "a",
          "description": "d", "merges": [], "files": [f"pkg{i-1}/mod_a.py"]}), calls)
    r = cn.name_target(v, "t", cap=2)
    assert len(calls) == 2 and r["calls"] == 2 and len(r["candidates"]) == 2


def test_115__skipped_without_env(tmp_path, monkeypatch):
    v, f = _vault(tmp_path)
    monkeypatch.delenv("LOOKOUT_LLM", raising=False)
    before = f.read_text()
    r = cn.name_target(v, "t", log=lambda m: None)
    assert r["skipped"] and "LOOKOUT_LLM" in r["reason"] and r["calls"] == 0
    assert f.read_text() == before
