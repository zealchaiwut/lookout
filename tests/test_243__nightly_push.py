import subprocess
import pytest
import all_runner


def g(cwd, *a):
    return subprocess.run(["git", *a], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


@pytest.fixture
def env(tmp_path):
    origin = tmp_path / "origin.git"
    g(tmp_path, "init", "-q", "--bare", "-b", "develop", str(origin))
    clone = tmp_path / "clone"
    g(tmp_path, "clone", "-q", str(origin), "clone")
    g(clone, "checkout", "-q", "-B", "develop")
    g(clone, "config", "user.email", "a@b"); g(clone, "config", "user.name", "t")
    (clone / "f").write_text("1"); g(clone, "add", "."); g(clone, "commit", "-qm", "1")
    g(clone, "push", "-q", "-u", "origin", "develop")
    (clone / "f").write_text("2"); g(clone, "commit", "-qam", "local snapshot")
    return origin, clone


def test_243__default_reports_ahead_and_does_not_push(env, monkeypatch, capsys):
    origin, clone = env
    monkeypatch.delenv("LOOKOUT_NIGHTLY_PUSH", raising=False)
    assert all_runner._nightly_push_or_report(clone, "develop") == "reported"
    assert "1 commit(s) ahead of origin/develop" in capsys.readouterr().out
    assert g(origin, "rev-list", "--count", "develop") == "1"


def test_243__push_flag_fast_forwards(env, monkeypatch, capsys):
    origin, clone = env
    monkeypatch.setenv("LOOKOUT_NIGHTLY_PUSH", "1")
    assert all_runner._nightly_push_or_report(clone, "develop") == "pushed"
    assert g(origin, "rev-parse", "develop") == g(clone, "rev-parse", "HEAD")


def test_243__rejected_push_reported_not_forced(env, monkeypatch, capsys, tmp_path):
    origin, clone = env
    other = tmp_path / "other"
    g(tmp_path, "clone", "-q", str(origin), "other")
    g(other, "config", "user.email", "a@b"); g(other, "config", "user.name", "t")
    (other / "g").write_text("x"); g(other, "add", "."); g(other, "commit", "-qm", "remote")
    g(other, "push", "-q", "origin", "develop")
    remote_head = g(origin, "rev-parse", "develop")
    monkeypatch.setenv("LOOKOUT_NIGHTLY_PUSH", "1")
    assert all_runner._nightly_push_or_report(clone, "develop") == "rejected"
    assert "REJECTED" in capsys.readouterr().out
    assert g(origin, "rev-parse", "develop") == remote_head


def test_243__off_snapshot_branch_skipped(env, monkeypatch):
    _, clone = env
    g(clone, "checkout", "-q", "-b", "feat")
    monkeypatch.setenv("LOOKOUT_NIGHTLY_PUSH", "1")
    assert all_runner._nightly_push_or_report(clone, "develop") == "skipped"
