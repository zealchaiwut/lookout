"""#296: nightly stage keeps feature graphs current. Recorded replies; no live calls."""
import json
import subprocess
from pathlib import Path

import llm
import nightly_stages
import stale_graphs as sg
import trace_graph as tg

FIX = Path(__file__).parent / "fixtures" / "stale_graphs"
T = "2026-01-01T00:00:00Z"


def _git(repo, *a):
    subprocess.run(["git", "-C", str(repo), "-c", "user.email=t@t", "-c", "user.name=t", *a],
                   check=True, capture_output=True)


def _setup(tmp_path, extra_features=""):
    from extractors.python import PythonAdapter
    repo = tmp_path / "repo"
    (repo / "svc").mkdir(parents=True)
    (repo / "svc" / "__init__.py").write_text("")
    (repo / "svc" / "sync_runner.py").write_text(
        "from svc import reconcile\n\n\ndef run_sync(uid):\n    return reconcile.reconcile(uid)\n")
    (repo / "svc" / "reconcile.py").write_text("def reconcile(uid):\n    return uid\n")
    _git(repo, "init", "-q")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "one")
    v = tmp_path / "vault"
    raw = v / "projects" / "t" / "raw" / "2026-01-01T00:00:00Z"
    raw.mkdir(parents=True)
    (raw / "code_index.json").write_text(json.dumps(PythonAdapter().extract(repo)))
    (v / "projects" / "t" / "features.yaml").write_text(
        "features:\n- id: activity-sync\n  label: Activity sync\n  status: confirmed\n"
        "  entry_points: ['svc/sync_runner.py::run_sync']\n" + extra_features)
    fd = v / "projects" / "t" / "features"
    fd.mkdir()
    g = json.loads((FIX / "recorded_reply_full.json").read_text())
    g.update(schema_version="1", target="t", slug="activity-sync", traced_at=T,
             commit_sha="old")
    (fd / "activity-sync.json").write_text(json.dumps(g))
    tg._write_hashes(fd, "activity-sync", g, repo)
    return v, repo, fd


def _llm(monkeypatch, reply_file):
    monkeypatch.setenv("LOOKOUT_LLM", "1")
    calls = []
    monkeypatch.setattr(llm, "ask", lambda p, **k: calls.append(p) or (FIX / reply_file).read_text())
    return calls


def test_296__unchanged_graph_only_bumps_commit_no_model_call(tmp_path, monkeypatch):
    v, repo, fd = _setup(tmp_path)
    calls = _llm(monkeypatch, "recorded_reply_full.json")
    r = sg.refresh("t", v, repo)
    assert calls == [] and r["bumped"] == ["activity-sync"] and not r["retraced"]
    g = json.loads((fd / "activity-sync.json").read_text())
    assert g["commit_sha"] == tg._commit(repo) and g["traced_at"] == T


def test_296__only_the_graph_citing_a_changed_file_is_traced(tmp_path, monkeypatch):
    v, repo, fd = _setup(tmp_path, "- id: other\n  label: Other\n  status: confirmed\n"
                                   "  entry_points: ['svc/sync_runner.py::run_sync']\n")
    g = json.loads((fd / "activity-sync.json").read_text())
    g["slug"] = "other"
    g["nodes"] = g["nodes"][:1]
    g["edges"] = []
    (fd / "other.json").write_text(json.dumps(g))
    tg._write_hashes(fd, "other", g, repo)
    (repo / "svc" / "reconcile.py").write_text("def reconcile(uid):\n    return uid + 0\n")
    calls = _llm(monkeypatch, "recorded_reply_full.json")
    r = sg.refresh("t", v, repo, now="2026-02-01T00:00:00Z")
    assert len(calls) == 1 and r["retraced"] == ["activity-sync"] and r["bumped"] == ["other"]


def test_296__limit_applies_confirmed_first_and_waiting_marked_stale(tmp_path, monkeypatch):
    v, repo, fd = _setup(tmp_path, "- id: sug\n  label: Sug\n  status: candidate\n")
    (fd / "sug.json").write_text((fd / "activity-sync.json").read_text())
    (fd / "sug.files.json").write_text((fd / "activity-sync.files.json").read_text())
    (repo / "svc" / "reconcile.py").write_text("def reconcile(uid):\n    return 1\n")
    calls = _llm(monkeypatch, "recorded_reply_full.json")
    r = sg.refresh("t", v, repo, limit=0)
    assert calls == [] and r["stale"] == ["activity-sync"]
    m = json.loads((fd / "stale" / "activity-sync.json").read_text())
    assert m["stale"] and m["changed_files"] == ["svc/reconcile.py"]
    assert not (fd / "stale" / "sug.json").exists()
    r = sg.refresh("t", v, repo, limit=1)
    assert len(calls) == 1 and "sug" not in r["retraced"]
    assert not (fd / "stale" / "activity-sync.json").exists()


def test_296__trace_that_loses_links_is_held_old_graph_kept(tmp_path, monkeypatch):
    v, repo, fd = _setup(tmp_path)
    before = (fd / "activity-sync.json").read_text()
    side = (fd / "activity-sync.files.json").read_text()
    (repo / "svc" / "reconcile.py").write_text("def reconcile(uid):\n    return 2\n")
    _llm(monkeypatch, "recorded_reply_lossy.json")
    r = sg.refresh("t", v, repo, now="2026-02-01T00:00:00Z")
    assert r["held"] == ["activity-sync"] and not r["retraced"]
    assert (fd / "activity-sync.json").read_text() == before
    assert (fd / "activity-sync.files.json").read_text() == side
    held = json.loads((fd / "review" / "activity-sync.json").read_text())
    assert held["lost_links"] and held["new_graph"]["nodes"]
    assert (fd / "stale" / "activity-sync.json").exists()


def test_296__limit_read_from_config(tmp_path):
    p = tmp_path / "t.yaml"
    p.write_text("nightly:\n  retrace_limit: 5\n")
    assert sg.retrace_limit(p) == 5
    assert sg.retrace_limit(tmp_path / "missing.yaml") == sg.DEFAULT_LIMIT


def test_296__nightly_stage_registered_and_deterministic():
    assert "stale_graphs" in nightly_stages.DETERMINISTIC_STAGES
    assert "stale_graphs" in nightly_stages._FUNCS


def test_296__without_llm_changed_graphs_wait_as_stale(tmp_path, monkeypatch):
    v, repo, fd = _setup(tmp_path)
    monkeypatch.delenv("LOOKOUT_LLM", raising=False)
    (repo / "svc" / "reconcile.py").write_text("def reconcile(uid):\n    return 3\n")
    r = sg.refresh("t", v, repo)
    assert r["stale"] == ["activity-sync"]
