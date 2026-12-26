"""Issue #212 — project home: description, last change and panels."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import gather  # noqa: E402
import project_home as ph  # noqa: E402
import render_site as rs  # noqa: E402


def _vault(tmp_path, gitlog, ts="2026-01-02T00:00:00Z"):
    v = tmp_path / "vault"
    d = v / "projects" / "alpha"
    d.mkdir(parents=True)
    (d / "situation.md").write_text("# Sit\n")
    snap = d / "raw" / "2026-01-02T00:00:00Z"
    snap.mkdir(parents=True)
    (snap / "manifest.json").write_text('{"timestamp": "%s"}' % ts)
    (snap / "gitlog.txt").write_text(gitlog)
    (d / "history.json").write_text('{"project": [%s]}' % ",".join(
        '{"title": "Change %d", "date": "2026-11-%02d", "timestamp": "2026-11-%02dT00:00:00Z"}' % (i, i + 1, i + 1)
        for i in range(7)))
    local = tmp_path / "local"
    local.mkdir()
    (local / "PRODUCT.md").write_text("# P\n\nAlpha coaches runners.\n")
    ty = tmp_path / "targets.yaml"
    ty.write_text(f"snapshot_branch: develop\ntargets:\n  alpha:\n    github: me/alpha\n    local: {local}\n")
    return v, ty


def test_212__last_change_uses_newest_commit_date_not_snapshot(tmp_path):
    log = "=== branch ===\nmain\n\n=== log ===\nabc1234 feat\n\n=== head ===\nabc1234 2026-11-30\n"
    v, ty = _vault(tmp_path, log)
    assert ph.last_change(v, "alpha", ty) == ("2026-11-30", "abc1234", "https://github.com/me/alpha/commit/abc1234")


def test_212__last_change_falls_back_for_old_gitlog(tmp_path):
    v, ty = _vault(tmp_path, "=== log ===\n37dc766aa fix: x\n")
    assert ph.last_change(v, "alpha", ty)[:2] == ("2026-01-02", "37dc766")


def test_212__gather_writes_head_commit_date(tmp_path):
    repo = tmp_path / "r"
    repo.mkdir()
    env = {"GIT_AUTHOR_NAME": "a", "GIT_AUTHOR_EMAIL": "a@b", "GIT_COMMITTER_NAME": "a",
           "GIT_COMMITTER_EMAIL": "a@b", "GIT_COMMITTER_DATE": "2026-11-30T10:00:00", "PATH": "/usr/bin:/bin:/usr/local/bin"}
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True, env=env)
    subprocess.run(["git", "commit", "-q", "--allow-empty", "-m", "x"], cwd=repo, check=True, env=env)
    out = tmp_path / "o"
    out.mkdir()
    assert gather._collect_git(repo, out)["status"] == "ok"
    text = (out / "gitlog.txt").read_text()
    assert "=== head ===\n" in text and "2026-11-30" in text


def test_212__home_has_no_situation_link_and_right_column_panels(tmp_path):
    log = "=== log ===\nabc1234 feat\n\n=== head ===\nabc1234 2026-11-30\n"
    v, ty = _vault(tmp_path, log)
    out = tmp_path / "site"
    rs.generate_site(v, out, ty)
    h = (out / "alpha" / "index.html").read_text()
    assert "Alpha coaches runners." in h and "From PRODUCT.md" in h
    assert 'class="ph-note"' not in h and "the latest state of this project" not in h
    assert '<aside class="ph-side"' not in h  # #330: one column; changes stay as a link, data sources are a Help row
    assert "Recent changes" in h and "Help Lookout know more" in h
    assert "2026-11-30" in h and "abc1234" in h
