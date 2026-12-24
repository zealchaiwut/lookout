"""Issue #285 — refresh by itself. Recorded data only: no HTTP, GitHub or model calls."""
import datetime
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import refresh_check as rc  # noqa: E402
import render_site as rs  # noqa: E402

REC = json.loads((ROOT / "tests/fixtures/refresh_recorded.json").read_text())


@pytest.fixture
def env(tmp_path):
    vault = tmp_path / "vault"
    for p, read in REC["read"].items():
        snap = vault / "projects" / p / "raw" / "2026-05-01T10:00:00Z"
        snap.mkdir(parents=True)
        (snap / "manifest.json").write_text(json.dumps(
            {"timestamp": "2026-05-01T10:00:00Z", "sha": read[:7], "read_commit": read, "branch": "develop"}))
    ty = tmp_path / "targets.yaml"
    ty.write_text("snapshot_branch: develop\ntargets:\n  alpha: {github: o/a}\n  beta: {github: o/b}\n")
    return vault, ty


def head_fn(cfg, branch):
    return REC["heads"]["alpha" if cfg["github"] == "o/a" else "beta"]


def test_only_changed_projects_refresh(env, tmp_path):
    vault, ty = env
    ran = []
    out = rc.check(ty, vault, head_fn, run_fn=ran.append, build_fn=lambda v: None, lock_path=tmp_path / "lock")
    assert out["changed"] == ["beta"] and ran == [["beta"]] and out["ran"]
    assert rc.load_state(vault)["remote_heads"]["alpha"] == REC["heads"]["alpha"]


def test_nothing_changed_runs_nothing(env, tmp_path):
    vault, ty = env
    ran = []
    out = rc.check(ty, vault, lambda c, b: REC["read"]["alpha"] if c["github"] == "o/a" else REC["read"]["beta"],
                   run_fn=ran.append, lock_path=tmp_path / "lock")
    assert not ran and not out["ran"]


def test_unreachable_remote_does_not_refresh(env, tmp_path):
    vault, ty = env
    ran = []
    rc.check(ty, vault, lambda c, b: "", run_fn=ran.append, lock_path=tmp_path / "lock")
    assert not ran


def test_single_run_lock(env, tmp_path):
    vault, ty = env
    lock = tmp_path / "lock"
    lock.mkdir()
    ran = []
    out = rc.check(ty, vault, head_fn, run_fn=ran.append, lock_path=lock)
    assert out["locked"] and not ran


def test_run_all_only_filters(tmp_path, monkeypatch):
    import all_runner
    ty = tmp_path / "t.yaml"
    ty.write_text("targets:\n  alpha: {}\n  beta: {}\n")
    seen = []
    monkeypatch.setattr(all_runner, "run_one", lambda t, *a, **k: (seen.append(t) or (True, "ok")))
    monkeypatch.setattr(all_runner.derive_module, "derive_vault", lambda v: [])
    monkeypatch.setattr(all_runner, "_commit_sweep_status", lambda *a, **k: None)
    monkeypatch.setattr(all_runner, "_nightly_push_or_report", lambda *a, **k: None)
    monkeypatch.setattr(all_runner, "_write_sweep_status", lambda *a, **k: None)
    all_runner.run_all(ty, tmp_path / "l.py", tmp_path / "lock", tmp_path, only=["beta"])
    assert seen == ["beta"]


def test_nightly_covers_all_projects_and_graphs(env):
    vault, ty = env
    calls = {"graphs": [], "build": 0}
    r = rc.nightly(ty, vault, run_fn=lambda: ([], False), graphs_fn=calls["graphs"].append,
                   build_fn=lambda v: calls.__setitem__("build", 1))
    assert calls["graphs"] == ["alpha", "beta"] and calls["build"] == 1 and not r["failed"]


def test_no_model_calls():
    src = (ROOT / "refresh_check.py").read_text()
    assert "llm_budget=0" in src and "import llm" not in src


def _fresh(vault, project, now):
    import freshness
    mf = rs.latest_manifest(vault, project)
    return rs.version_stamp_parts(vault, project, {}), freshness.compute(vault, project, mf, now)


def test_banner_fresh_old_and_behind(env):
    vault, _ = env
    t0 = datetime.datetime(2026, 5, 1, 12, tzinfo=datetime.timezone.utc)
    stamp, f = _fresh(vault, "alpha", t0)
    assert f["age_hours"] == 2 and not f["stale"] and not f["behind"]
    html = rs.render_shell_footer(stamp, f)
    assert "Data 2 h old" in html and "commit aaaaaaa" in html and "freshness--warn" not in html
    stamp, old = _fresh(vault, "alpha", t0 + datetime.timedelta(hours=60))
    assert old["stale"] and "freshness--warn" in rs.render_shell_footer(stamp, old)
    rc.save_state(vault, {"remote_heads": {"beta": REC["heads"]["beta"]}})
    stamp, b = _fresh(vault, "beta", t0)
    assert b["behind"] and "Behind develop" in rs.render_shell_footer(stamp, b)


def test_pull_release_sets_aside_vault_notes():
    calls = []

    def runner(cmd, **k):
        calls.append(cmd[1:3])
        out = " M vault/x.md\n" if cmd[1] == "status" else ""
        return subprocess.CompletedProcess(cmd, 0, out, "")
    assert rc.pull_release("/r", runner)
    assert ["stash", "push"] in calls and ["pull", "--ff-only"] in calls and ["stash", "drop"] in calls


def test_ops_files():
    for n in ("refresh", "nightly"):
        assert (ROOT / f"ops/com.lookout.{n}.plist").exists()
    assert "900" in (ROOT / "ops/com.lookout.refresh.plist").read_text()
    assert "ops/README.md" in (ROOT / "README.md").read_text()
