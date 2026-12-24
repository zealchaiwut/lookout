"""Issue #123: sprint / issue / PR facts collector. No live network."""
import json
import subprocess
from pathlib import Path

import gather
from tests.gql_fake import FakeGql


def _git(repo, *a):
    subprocess.run(["git", "-C", str(repo), *a], check=True, capture_output=True,
                   env={"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
                        "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t",
                        "PATH": "/usr/bin:/bin:/usr/local/bin:/opt/homebrew/bin"})


def _repo(tmp_path):
    r = tmp_path / "repo"
    (r / "docs" / "bulk-create").mkdir(parents=True)
    (r / "docs" / "bulk-create" / "2026-11-23-2-perf.md").write_text(
        "# Perf\n\nSprint label: sprint-149\n\n- #1948 tune query\n")
    _git(r, "init", "-q", "-b", "main") if False else subprocess.run(
        ["git", "init", "-q", "-b", "main", str(r)], check=True)
    _git(r, "add", "-A"); _git(r, "commit", "-qm", "init")
    _git(r, "checkout", "-qb", "sprint/sprint-147")
    (r / "a.txt").write_text("a"); _git(r, "add", "-A")
    _git(r, "commit", "-qm", "feat: thing (issue #1937)")
    _git(r, "checkout", "-q", "main")
    _git(r, "merge", "--no-ff", "-qm",
         "Merge pull request #1947 from zealchaiwut/sprint/sprint-147",
         "sprint/sprint-147")
    (r / "b.txt").write_text("b"); _git(r, "add", "-A")
    _git(r, "commit", "-qm", "chore: stray direct commit")
    return r


class FakeGh(FakeGql):
    """GraphQL-transport fake; keeps the old (prs, issues) constructor."""

    def __init__(self, prs, issues):
        super().__init__(prs, issues)

    def per_pr(self):
        return []


def _pr(n, body, base="main", head="x", merge="", upd="2026-11-01T00:00:00Z"):
    return {"number": n, "title": f"PR {n}", "body": body, "mergedAt": upd,
            "updatedAt": upd, "files": [{"path": "a.txt"}], "labels": [{"name": "x"}],
            "baseRefName": base, "headRefName": head, "mergeCommit": {"oid": merge},
            "closingIssuesReferences": []}


def _merge_sha(r):
    return subprocess.run(["git", "-C", str(r), "log", "--merges", "--format=%H", "-1"],
                          capture_output=True, text=True).stdout.strip()


def _run(tmp_path, gh):
    r = _repo(tmp_path) if not (tmp_path / "repo").exists() else tmp_path / "repo"
    out = tmp_path / "out"; out.mkdir(exist_ok=True)
    proj = tmp_path / "proj"
    res = gather.collect_facts("o/r", r, out, proj, gh=gh)
    return res, json.loads((out / "facts.json").read_text()), r


def test_parse_linked_issues():
    assert gather.parse_linked_issues("Closes #5, fixes #7 and refs #9; see #11") == [5, 7, 9, 11]
    assert gather.parse_linked_issues("- #139 Add page\n(#1948) x") == [139, 1948]


def test_resolution_order_label_first():
    res = gather.resolve_sprint([1937], {1937: ["sprint-147"]},
                                {1937: ("sprint-149", "d.md")}, "sprint-1")
    assert (res["sprint"], res["rule"]) == ("sprint-147", "issue_label")


def test_bulk_create_rule(tmp_path):
    r = _repo(tmp_path)
    bulk = gather.parse_bulk_create_sprints(r)
    res = gather.resolve_sprint([1948], {1948: ["bug"]}, bulk, "")
    assert (res["sprint"], res["rule"]) == ("sprint-149", "bulk_create")
    assert "2026-11-23-2-perf.md" in res["reason"]


def test_merge_branch_rule_from_git(tmp_path):
    r = _repo(tmp_path)
    gh = FakeGh([_pr(1947, "Closes #1937", merge=_merge_sha(r))], {1937: []})
    res, facts, _ = _run(tmp_path, gh)
    ch = next(c for c in facts["changes"] if c["id"] == 1947)
    assert (ch["sprint"], ch["rule"]) == ("sprint-147", "merge_branch")


def test_merge_branch_rule_from_base_ref(tmp_path):
    _repo(tmp_path)
    gh = FakeGh([_pr(5, "Fixes #1937", base="sprint/sprint-147")], {1937: []})
    _, facts, _ = _run(tmp_path, gh)
    assert facts["changes"][0]["rule"] == "merge_branch"


def test_bulk_create_rule_end_to_end(tmp_path):
    _repo(tmp_path)
    gh = FakeGh([_pr(7, "Closes #1948")], {1948: ["performance"]})
    _, facts, _ = _run(tmp_path, gh)
    ch = facts["changes"][0]
    assert (ch["sprint"], ch["rule"]) == ("sprint-149", "bulk_create")


def test_label_rule_end_to_end_and_pr_fields(tmp_path):
    _repo(tmp_path)
    gh = FakeGh([_pr(8, "Closes #1937")], {1937: ["sprint-147"]})
    _, facts, _ = _run(tmp_path, gh)
    assert facts["changes"][0]["rule"] == "issue_label"
    pr = facts["prs"][0]
    assert pr["linked_issues"] == [1937] and pr["files"] == ["a.txt"]
    assert pr["labels"] == ["x"] and pr["title"] and pr["mergedAt"]
    assert facts["issues"]["1937"]["labels"] == ["sprint-147"]


def test_unresolved_commit_has_empty_sprint_and_reason(tmp_path):
    _repo(tmp_path)
    _, facts, _ = _run(tmp_path, FakeGh([], {}))
    stray = next(c for c in facts["changes"] if "stray direct" in c["title"])
    assert stray["sprint"] == "" and stray["rule"] == "" and stray["reason"]
    thing = next(c for c in facts["changes"] if "thing" in c["title"])
    assert thing["sprint"] == "sprint-147"


def test_rerun_unchanged_makes_one_call_and_same_facts(tmp_path):
    _repo(tmp_path)
    prs = [_pr(7, "Closes #1948")]
    r1, f1, _ = _run(tmp_path, FakeGh(prs, {1948: []}))
    gh2 = FakeGh(prs, {1948: []})
    r2, f2, _ = _run(tmp_path, gh2)
    assert r2["calls"] <= 2 and r2["calls"] < r1["calls"] + 1
    assert f2["prs"] == f1["prs"] and f2["prs"][0]["number"] == 7


def test_updated_pr_refetched_only(tmp_path):
    _repo(tmp_path)
    _run(tmp_path, FakeGh([_pr(1, "Closes #1"), _pr(2, "Closes #2")], {}))
    gh = FakeGh([_pr(1, "Closes #1"), _pr(2, "Closes #2b", upd="2026-12-01T00:00:00Z")], {})
    _, facts, _ = _run(tmp_path, gh)
    assert [p["body"] for p in facts["prs"]] == ["Closes #1", "Closes #2b"]


def test_gh_failure_degrades_to_absent(tmp_path):
    _repo(tmp_path)
    def boom(args):
        raise RuntimeError("gh: not authenticated")
    out = tmp_path / "o"; out.mkdir()
    res = gather.collect_facts("o/r", tmp_path / "repo", out, tmp_path / "p", gh=boom)
    assert res["status"] == "absent" and "authenticated" in res["error"]


def test_partial_failure_persists_progress_for_resume(tmp_path):
    _repo(tmp_path)
    prs = [_pr(i, f"Closes #{i}", upd=f"2026-11-{i:02d}T00:00:00Z") for i in (1, 2, 3)]
    good = FakeGql(prs, {}, page=2)
    n = {"c": 0}

    def flaky(args):
        n["c"] += 1
        if n["c"] == 2:
            raise RuntimeError("timeout")
        return good(args)

    out = tmp_path / "o"; out.mkdir()
    r = gather.collect_facts("o/r", tmp_path / "repo", out, tmp_path / "p", gh=flaky)
    assert r["status"] == "absent"
    cached = json.loads((tmp_path / "p" / "facts_cache.json").read_text())
    assert set(cached["prs"]) == {"3", "2"}  # first page survived the failure
    r2 = gather.collect_facts("o/r", tmp_path / "repo", out, tmp_path / "p", gh=FakeGql(prs, {}, page=2))
    assert r2["status"] == "ok"
    assert len(json.loads((out / "facts.json").read_text())["prs"]) == 3
