"""Issue #124: history.py timelines + supersedes links. Local git only, no network."""
import json
import subprocess
from pathlib import Path

import history

ENV = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
       "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t",
       "PATH": "/usr/bin:/bin:/usr/local/bin:/opt/homebrew/bin"}


def git(r, *a, date=None):
    env = dict(ENV)
    if date:
        env["GIT_AUTHOR_DATE"] = env["GIT_COMMITTER_DATE"] = date
    subprocess.run(["git", "-C", str(r), *a], check=True, capture_output=True, env=env)


def commit(r, msg, date):
    git(r, "add", "-A")
    git(r, "commit", "-qm", msg, date=date)
    return subprocess.run(["git", "-C", str(r), "rev-parse", "--short=8", "HEAD"],
                          capture_output=True, text=True).stdout.strip()


def make_repo(tmp_path, with_graph=True):
    r = tmp_path / "repo"
    (r / "svc").mkdir(parents=True)
    subprocess.run(["git", "init", "-q", "-b", "main", str(r)], check=True)
    (r / "svc" / "est.py").write_text(
        "def est():\n    record()\n    return 1\n\n\ndef other():\n    return 2\n")
    c1 = commit(r, "feat: persist prediction on GET (#1879)", "2026-11-22T10:00:00+07:00")
    (r / "svc" / "est.py").write_text(
        "def est():\n    return 1\n\n\ndef other():\n    return 2\n")
    c2 = commit(r, "fix: stop writing predictions on GET (#1937)", "2026-11-23T10:00:00+07:00")
    (r / "svc" / "est.py").write_text(
        "def est():\n    return 1\n\n\ndef other():\n    return 3\n")
    c3 = commit(r, "chore: tweak other", "2026-11-24T10:00:00+07:00")
    (r / "svc" / "est.py").write_text(
        "def est():\n    return 1\n\n\ndef other():\n    return 4\n")
    c4 = commit(r, "fix: revert #1879 behaviour (#2000)", "2026-11-25T10:00:00+07:00")
    proj = tmp_path / "proj"
    if with_graph:
        (proj / "features").mkdir(parents=True)
        g = {"slug": "est-feature", "nodes": [
            {"id": "est", "file": "svc/est.py", "line_start": 1, "line_end": 3},
            {"id": "other", "file": "svc/est.py", "line_start": 6, "line_end": 7}]}
        (proj / "features" / "est-feature.json").write_text(json.dumps(g))
    return r, proj, (c1, c2, c3, c4)


def by_commit(events, c):
    return next(e for e in events if e["commit"] == c)


def test_project_timeline_fields_and_sorted(tmp_path):
    r, proj, (c1, c2, c3, c4) = make_repo(tmp_path)
    h = history.build_history(r, proj)
    ts = [e["timestamp"] for e in h["project"]]
    assert ts == sorted(ts) and len(ts) == 4
    e = by_commit(h["project"], c2)
    assert e["date"] == "2026-11-23" and e["issues"] == [1937]
    assert e["title"].startswith("fix: stop") and e["files"] == ["svc/est.py"]
    assert e["features"] == ["est-feature"]
    for k in ("sprint", "pr", "commit", "supersedes"):
        assert k in e


def test_supersedes_via_blame_of_deleted_lines(tmp_path):
    r, proj, (c1, c2, *_r) = make_repo(tmp_path)
    h = history.build_history(r, proj)
    links = by_commit(h["project"], c2)["supersedes"]
    assert [(l["issue"], l["commit"]) for l in links] == [(1879, c1)]


def test_supersedes_via_explicit_issue_mention(tmp_path):
    r, proj, (c1, _c2, _c3, c4) = make_repo(tmp_path)
    links = by_commit(history.build_history(r, proj)["project"], c4)["supersedes"]
    assert any(l["issue"] == 1879 and l["via"] == "explicit" for l in links)


def test_no_link_without_revert_wording(tmp_path):
    r, proj, (_c1, _c2, c3, _c4) = make_repo(tmp_path)
    assert by_commit(history.build_history(r, proj)["project"], c3)["supersedes"] == []


def test_feature_and_node_attribution_by_line_range(tmp_path):
    r, proj, (c1, c2, c3, c4) = make_repo(tmp_path)
    h = history.build_history(r, proj)
    assert [e["commit"] for e in h["features"]["est-feature"]] == [c1, c2, c3, c4]
    est = [e["commit"] for e in h["nodes"]["est-feature"]["est"]]
    other = [e["commit"] for e in h["nodes"]["est-feature"]["other"]]
    assert est == [c1, c2]
    assert other == [c1, c3, c4]


def test_deterministic(tmp_path):
    r, proj, _ = make_repo(tmp_path)
    a = json.dumps(history.build_history(r, proj), sort_keys=True)
    b = json.dumps(history.build_history(r, proj), sort_keys=True)
    assert a == b


def test_target_without_graphs_still_gets_project_timeline(tmp_path):
    r, proj, _ = make_repo(tmp_path, with_graph=False)
    h = history.build_history(r, proj)
    assert len(h["project"]) == 4 and h["features"] == {} and h["nodes"] == {}
    out = history.generate_history("t", tmp_path / "vault", local_path=r)
    assert json.loads(out.read_text())["project"]


def test_no_local_repo_gives_empty_history(tmp_path):
    out = history.generate_history("t", tmp_path / "vault", local_path=None)
    assert json.loads(out.read_text()) == {"features": {}, "nodes": {}, "project": []}


def test_pr_and_sprint_from_facts(tmp_path):
    r, proj, (_c1, c2, *_r) = make_repo(tmp_path)
    raw = proj / "raw" / "2026-11-30T00:00:00Z"
    raw.mkdir(parents=True)
    (raw / "facts.json").write_text(json.dumps({
        "prs": [{"number": 1947, "linked_issues": [1937], "mergeCommit": ""}],
        "issues": {"1937": {"labels": ["sprint-147"]}}, "changes": []}))
    e = by_commit(history.build_history(r, proj)["project"], c2)
    assert e["pr"] == 1947 and e["sprint"] == "sprint-147"


def test_derive_runs_history_stage(tmp_path, monkeypatch):
    import derive
    real = derive._run_stage
    r, proj, _ = make_repo(tmp_path)
    vault = tmp_path / "vault"
    (vault / "projects" / "t" / "raw" / "x").mkdir(parents=True)
    monkeypatch.setattr(derive, "_target_local_path", lambda *a, **k: r)
    monkeypatch.setattr(derive, "_run_stage", lambda n, fn: (
        real(n, fn) if n == "history"
        else {"stage": n, "status": "skipped", "detail": ""}))
    res = derive.derive_target("t", vault)
    assert [x["status"] for x in res if x["stage"] == "history"] == ["ok"]
    assert (vault / "projects" / "t" / "history.json").is_file()
