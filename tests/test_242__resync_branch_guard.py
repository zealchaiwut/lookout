import subprocess
import pytest
import resync


def g(cwd, *a):
    return subprocess.run(["git", *a], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


@pytest.fixture
def env(tmp_path):
    origin = tmp_path / "origin"; origin.mkdir()
    g(origin, "init", "-q", "-b", "develop")
    g(origin, "config", "user.email", "a@b"); g(origin, "config", "user.name", "t")
    (origin / "f.txt").write_text("1"); g(origin, "add", "."); g(origin, "commit", "-qm", "1")
    clone = tmp_path / "clone"
    g(tmp_path, "clone", "-q", str(origin), "clone")
    g(clone, "config", "user.email", "a@b"); g(clone, "config", "user.name", "t")
    (origin / "f.txt").write_text("2"); g(origin, "commit", "-qam", "2")
    ty = tmp_path / "targets.yaml"
    ty.write_text(f"snapshot_branch: develop\ntargets:\n  p:\n    local: {clone}\n")
    return clone, {"project": "p", "targets_yaml": str(ty)}


def test_242__develop_pulls(env):
    clone, ctx = env
    state, _ = resync._pull(ctx)
    assert state == resync.DONE and (clone / "f.txt").read_text() == "2"


def test_242__other_branch_skipped(env):
    clone, ctx = env
    g(clone, "checkout", "-q", "-b", "feat")
    state, note = resync._pull(ctx)
    assert state == resync.SKIPPED and "warning" in note and "feat" in note
    assert (clone / "f.txt").read_text() == "1" and g(clone, "branch", "--show-current") == "feat"


def test_242__dirty_tree_skipped(env):
    clone, ctx = env
    (clone / "f.txt").write_text("local")
    state, note = resync._pull(ctx)
    assert state == resync.SKIPPED and "uncommitted" in note
    assert (clone / "f.txt").read_text() == "local" and g(clone, "branch", "--show-current") == "develop"
