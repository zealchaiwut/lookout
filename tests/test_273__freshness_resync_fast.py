import json
import subprocess

import pytest
import yaml

import lookout_query as q
import resync


def git(repo, *a):
    return subprocess.run(["git", "-C", str(repo), *a], capture_output=True, text=True, check=True).stdout.strip()


@pytest.fixture
def env(tmp_path):
    repo = tmp_path / "clone"
    repo.mkdir()
    git(repo, "init", "-q")
    git(repo, "config", "user.email", "t@t")
    git(repo, "config", "user.name", "t")
    (repo / "svc.py").write_text("def run_sync():\n    return 1\n\n\ndef other():\n    return 2\n")
    (repo / "u.py").write_text("def unrelated():\n    pass\n")
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "one")
    sha = git(repo, "rev-parse", "HEAD")
    vault = tmp_path / "vault"
    p = vault / "projects" / "demo"
    (p / "features").mkdir(parents=True)
    (p / "features.yaml").write_text(yaml.safe_dump({"features": [
        {"id": "sync", "label": "Sync", "status": "confirmed", "entry_points": []}]}))
    (p / "features" / "sync.json").write_text(json.dumps({
        "commit_sha": sha, "title": "Sync", "summary": "s", "entry_points": ["a"],
        "nodes": [{"id": "a", "type": "python", "title": "run", "symbol": "run_sync", "file": "svc.py",
                   "line_start": 1, "line_end": 2, "runtime": "render", "summary": "x"}],
        "edges": []}))
    ty = tmp_path / "targets.yaml"
    ty.write_text(yaml.safe_dump({"targets": {"demo": {"local": str(repo)}}}))
    return {"repo": repo, "vault": vault, "ty": ty, "sha": sha}


def ctx(e):
    return q.feature_context("demo", "sync", vault=e["vault"], targets_yaml=e["ty"])


def test_fresh_answer_has_commit_and_head_and_no_stale(env):
    r = ctx(env)
    assert r["stale"] == []
    assert r["head"] == env["sha"]
    assert not r["markdown"].startswith("**Stale")
    assert env["sha"][:12] in r["markdown"]


def test_editing_cited_file_reports_stale_first(env):
    (env["repo"] / "svc.py").write_text("def run_sync():\n    return 99\n")
    r = ctx(env)
    assert r["stale"] == ["svc.py"]
    assert r["markdown"].startswith(f"**Stale: 1 cited file changed since {env['sha'][:12]}")
    assert "- svc.py" in r["markdown"].split("\n\n")[0]


def test_committed_change_and_uncited_change(env):
    (env["repo"] / "u.py").write_text("x = 1\n")
    git(env["repo"], "commit", "-qam", "two")
    r = ctx(env)
    assert r["stale"] == []          # uncited file changed: not stale
    assert r["head"] != env["sha"]
    (env["repo"] / "svc.py").write_text("def run_sync():\n    return 5\n")
    git(env["repo"], "commit", "-qam", "three")
    assert ctx(env)["stale"] == ["svc.py"]


def test_stale_header_survives_small_budget(env):
    (env["repo"] / "svc.py").write_text("def run_sync():\n    return 99\n")
    r = q.feature_context("demo", "sync", budget=120, vault=env["vault"], targets_yaml=env["ty"])
    assert r["markdown"].startswith("**Stale")
    assert r["tokens"] <= 120


def test_impact_and_trace_carry_freshness(env):
    (env["repo"] / "svc.py").write_text("def run_sync():\n    return 99\n")
    i = q.impact("demo", "svc.py", vault=env["vault"], targets_yaml=env["ty"])
    assert i["stale"] == ["svc.py"] and i["markdown"].startswith("**Stale")
    t = q.trace("demo", "run", vault=env["vault"], targets_yaml=env["ty"])
    assert t["head"] == git(env["repo"], "rev-parse", "HEAD")


def test_no_clone_degrades_gracefully(env):
    env["ty"].write_text(yaml.safe_dump({"targets": {"demo": {}}}))
    r = ctx(env)
    assert r["stale"] == [] and r["head"] is None
    assert "repo HEAD unknown" in r["markdown"]


def test_resync_fast_clears_stale_without_llm(env, monkeypatch):
    import llm

    def boom(*a, **k):
        raise AssertionError("LLM called")
    monkeypatch.setattr(llm, "ask", boom)
    monkeypatch.setattr(llm, "enabled", lambda: (_ for _ in ()).throw(AssertionError("LLM touched")), raising=False)
    (env["repo"] / "svc.py").write_text("def run_sync():\n    return 99\n\n\ndef extra():\n    pass\n")
    assert ctx(env)["stale"] == ["svc.py"]
    out = resync.run_fast("demo", env["vault"], env["ty"])
    assert not any(st == resync.FAILED for st, _ in out.values()), out
    r = ctx(env)
    assert r["stale"] == []
    assert r["commit"] == git(env["repo"], "rev-parse", "HEAD")
    assert (env["vault"] / "projects" / "demo" / "impact.json").is_file()


def test_resync_fast_keeps_stale_when_cited_code_broke(env):
    (env["repo"] / "svc.py").write_text("def renamed():\n    return 1\n")
    resync.run_fast("demo", env["vault"], env["ty"])
    assert ctx(env)["stale"] == ["svc.py"]   # needs a re-trace; not silently cleared
