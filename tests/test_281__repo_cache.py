"""#281: per-target read-only clone cache, doctor, optional local. No network."""
import subprocess
from pathlib import Path

import yaml

import doctor
import repo_cache


class R:
    def __init__(self, rc=0, out="", err=""):
        self.returncode, self.stdout, self.stderr = rc, out, err


def fake_runner(calls, script=None):
    def run(cmd, **kw):
        calls.append(cmd)
        if script:
            return script(cmd)
        return R(0, "abc123def4567890\n")
    return run


def test_cache_is_outside_repo(monkeypatch, tmp_path):
    monkeypatch.setenv("LOOKOUT_REPO_CACHE", str(tmp_path / "c"))
    assert repo_cache.cache_path("x") == tmp_path / "c" / "x"
    assert Path(__file__).parent.parent not in repo_cache.cache_path("x").parents


def test_first_sync_clones_develop(monkeypatch, tmp_path):
    monkeypatch.setenv("LOOKOUT_REPO_CACHE", str(tmp_path / "c"))
    monkeypatch.delenv("LOOKOUT_NO_FETCH")
    calls = []
    res = repo_cache.sync("x", {"github": "o/x"}, runner=fake_runner(calls))
    assert calls[0][:2] == ["git", "clone"] and "develop" in calls[0]
    assert res["status"] == "ok" and res["sha"] == "abc123def4567890"


def test_second_sync_fetches_develop_only(monkeypatch, tmp_path):
    monkeypatch.setenv("LOOKOUT_REPO_CACHE", str(tmp_path / "c"))
    monkeypatch.delenv("LOOKOUT_NO_FETCH")
    (tmp_path / "c" / "x" / ".git").mkdir(parents=True)
    calls = []
    repo_cache.sync("x", {"github": "o/x"}, runner=fake_runner(calls))
    assert any("fetch" in c and "develop" in c for c in calls)
    assert not any("push" in c for c in calls)
    assert all(str(tmp_path / "c") in " ".join(c) or c[1] == "ls-remote" for c in calls)


def test_sync_failure_is_reported(monkeypatch, tmp_path):
    monkeypatch.setenv("LOOKOUT_REPO_CACHE", str(tmp_path / "c"))
    monkeypatch.delenv("LOOKOUT_NO_FETCH")
    res = repo_cache.sync("x", {"github": "o/x"}, runner=fake_runner([], lambda c: R(128, "", "nope")))
    assert res["status"] == "error" and "nope" in res["error"]


def test_read_path_prefers_cache_and_local_optional(monkeypatch, tmp_path):
    monkeypatch.setenv("LOOKOUT_REPO_CACHE", str(tmp_path / "c"))
    assert repo_cache.read_path("x", {}) is None
    assert repo_cache.read_path("x", {"local": str(tmp_path)}) == tmp_path
    (tmp_path / "c" / "x" / ".git").mkdir(parents=True)
    assert repo_cache.read_path("x", {"local": str(tmp_path)}) == tmp_path / "c" / "x"


def test_viral_radar_entry_points_at_uat_not_flat():
    data = yaml.safe_load((Path(__file__).parent.parent / "targets.yaml").read_text())
    assert data["targets"]["viral-radar"]["local"].endswith("/viral-radar/uat")
    assert "Flat layout" not in (Path(__file__).parent.parent / "targets.yaml").read_text()
    assert "flat-layout projects" not in (Path(__file__).parent.parent / "docs" / "pipeline.md").read_text()


def _doctor_setup(tmp_path, monkeypatch, files):
    monkeypatch.setenv("LOOKOUT_REPO_CACHE", str(tmp_path / "c"))
    root = tmp_path / "c" / "t"
    (root / ".git").mkdir(parents=True)
    for f in files:
        (root / f).write_text("x")
    y = tmp_path / "t.yaml"
    y.write_text("snapshot_branch: develop\ntargets:\n  t:\n    github: o/t\n    uat:\n      base_url: http://uat.test\n")
    return y


class Resp:
    status_code = 200


def test_doctor_all_good(tmp_path, monkeypatch, capsys):
    y = _doctor_setup(tmp_path, monkeypatch, ["PRODUCT.md", "DESIGN.md", "SCHEMA.md"])
    rc = doctor.run(y, runner=fake_runner([], lambda c: R(0, "sha\trefs/heads/develop\n")),
                    http_get=lambda *a, **k: Resp())
    out = capsys.readouterr().out
    assert rc == 0 and "0 problem(s)" in out and "fix:" not in out


def test_doctor_one_fix_per_problem(tmp_path, monkeypatch, capsys):
    y = _doctor_setup(tmp_path, monkeypatch, ["PRODUCT.md"])

    def boom(*a, **k):
        raise OSError("refused")
    rc = doctor.run(y, runner=fake_runner([], lambda c: R(0, "")), http_get=boom)
    out = capsys.readouterr().out
    assert rc == 1
    # branch missing, DESIGN.md, SCHEMA.md, uat url
    assert out.count("fix:") == 4 and "3 problem" not in out and "4 problem(s)" in out


def test_doctor_unreachable_repo(tmp_path, monkeypatch, capsys):
    y = _doctor_setup(tmp_path, monkeypatch, ["PRODUCT.md", "DESIGN.md", "SCHEMA.md"])
    rc = doctor.run(y, runner=fake_runner([], lambda c: R(128, "", "no access")), http_get=lambda *a, **k: Resp())
    assert rc == 1 and "no access" in capsys.readouterr().out


def test_gather_records_read_commit(tmp_path, monkeypatch):
    import gather
    repo = tmp_path / "c" / "t"
    subprocess.run(["git", "init", "-q", "-b", "develop", str(repo)], check=True)
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=a", "-c", "user.email=a@a", "commit",
                    "-q", "--allow-empty", "-m", "i"], check=True)
    (repo / "PRODUCT.md").write_text("# P\n")
    y = tmp_path / "targets.yaml"
    y.write_text("snapshot_branch: develop\ntargets:\n  t:\n    commander_slug: t\n")
    monkeypatch.setenv("LOOKOUT_REPO_CACHE", str(tmp_path / "c"))
    monkeypatch.setattr(gather, "TARGETS_YAML", y)
    monkeypatch.setattr(gather, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(gather, "_safe_get", lambda url: (None, "offline"))
    gather.gather("t")
    import json
    m = json.loads(next((tmp_path / "vault/projects/t/raw").iterdir()).joinpath("manifest.json").read_text())
    assert len(m["read_commit"]) == 40 and m["read_from"] == "cache" and m["read_branch"] == "develop"
    assert m["sources"]["spec"]["present"] >= 1
