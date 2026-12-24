"""#284: scoped commits, raw snapshots off git, retention/prune, atomic writes. No network."""
import subprocess
from pathlib import Path

import pytest

import commit_scope
import all_runner
import stage_progress

ROOT = Path(__file__).parent.parent


def _git(p, *a):
    return subprocess.run(["git", *a], cwd=p, capture_output=True, text=True).stdout


@pytest.fixture
def repo(tmp_path):
    for c in (["init", "-b", "develop"], ["config", "user.email", "t@t"], ["config", "user.name", "T"]):
        _git(tmp_path, *c)
    (tmp_path / ".gitignore").write_text("vault/projects/*/raw/\n")
    (tmp_path / "vault/projects/a").mkdir(parents=True)
    (tmp_path / "vault/projects/b").mkdir(parents=True)
    (tmp_path / "vault/map.md").write_text("m0")
    (tmp_path / "vault/projects/a/situation.md").write_text("s0")
    (tmp_path / "vault/projects/b/situation.md").write_text("s0")
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-m", "init")
    return tmp_path


def _changed(repo):
    return set(_git(repo, "show", "--name-only", "--format=", "HEAD").split())


def test_commit_only_target_and_shared(repo):
    (repo / "vault/projects/a/situation.md").write_text("s1")
    (repo / "vault/projects/b/situation.md").write_text("other project")
    (repo / "vault/stray.md").write_text("unrelated")
    (repo / "vault/map.md").write_text("m1")
    raw = repo / "vault/projects/a/raw/2026-01-01T00:00:00Z"
    raw.mkdir(parents=True)
    (raw / "manifest.json").write_text("{}")
    all_runner._commit_target("a", "ts", repo, snapshot_branch="develop")
    assert _changed(repo) == {"vault/projects/a/situation.md", "vault/map.md"}


def test_raw_never_committed_even_if_unignored_listing(repo):
    raw = repo / "vault/projects/a/raw/x"
    raw.mkdir(parents=True)
    (raw / "f.json").write_text("{}")
    (repo / "vault/projects/a/situation.md").write_text("s1")
    commit_scope.commit_scoped(repo, "a", "m")
    assert not any("/raw/" in f for f in _git(repo, "ls-files").split())


def test_prestaged_unrelated_not_committed(repo):
    (repo / "vault/stray.md").write_text("x")
    _git(repo, "add", "vault/stray.md")
    (repo / "vault/projects/a/situation.md").write_text("s1")
    commit_scope.commit_scoped(repo, "a", "m")
    assert _changed(repo) == {"vault/projects/a/situation.md"}


def _snaps(vault, project, n):
    for i in range(n):
        d = vault / "projects" / project / "raw" / f"2026-01-{i + 1:02d}T00:00:00Z"
        d.mkdir(parents=True)
        (d / "manifest.json").write_text("{}")


def test_prune_lists_first_and_keeps_newest_5(tmp_path):
    _snaps(tmp_path, "a", 8)
    lines = []
    commit_scope.prune(tmp_path, apply=False, out=lines.append)
    raw = tmp_path / "projects/a/raw"
    assert len(list(raw.iterdir())) == 8  # nothing removed without the option
    assert sum("would remove" in l for l in lines) == 3
    commit_scope.prune(tmp_path, apply=True, out=lines.append)
    left = sorted(d.name for d in raw.iterdir())
    assert len(left) == 5 and left[0] == "2026-01-04T00:00:00Z"


def test_prune_under_limit_is_noop(tmp_path):
    _snaps(tmp_path, "a", 5)
    assert commit_scope.prune(tmp_path, apply=True, out=lambda *_: None) == 0
    assert len(list((tmp_path / "projects/a/raw").iterdir())) == 5


def test_atomic_write_leaves_old_note_on_failure(tmp_path, monkeypatch):
    p = tmp_path / "n.md"
    p.write_text("old")
    monkeypatch.setattr(stage_progress.os, "replace", lambda *a: (_ for _ in ()).throw(OSError("kill")))
    with pytest.raises(OSError):
        stage_progress.atomic_write_text(p, "new")
    assert p.read_text() == "old"
    assert [f.name for f in tmp_path.iterdir()] == ["n.md"]


def test_shared_writers_use_atomic_write():
    for f in ("capability_map.py", "ideas_ledger.py", "journal_crosslink.py", "map_view.py"):
        assert "stage_progress.atomic_write_text" in (ROOT / f).read_text(), f


def test_situation_links_snapshot_and_source_commit():
    import synthesize
    out = synthesize._render_situation(
        target="a", run="r", sources_ok=True, one_liner="x", capacity="c", since_last_run=[],
        what_to_do_next=[], journal=[], open_questions=[], drift=[], missing_sources=[],
        snapshot_name="2026-01-01T00:00:00Z", source_commit="abc123")
    assert 'snapshot: "2026-01-01T00:00:00Z"' in out and 'source_commit: "abc123"' in out


def test_no_force_add_of_raw_anywhere():
    for f in ("all_runner.py", "bin/lookout"):
        t = (ROOT / f).read_text()
        assert "add -f" not in t and '"-f"' not in t and '"add", "vault"' not in t
