"""Issue #282: paged graphql facts, incremental, crash-safe, counted. No network."""
import json

import gather
from tests.gql_fake import FakeGql


def _pr(n, upd, body=None):
    return {"number": n, "title": f"PR {n}", "body": body or f"Closes #{n + 1000}",
            "mergedAt": upd, "updatedAt": upd, "files": [{"path": f"f{n}.py"}],
            "labels": [{"name": "x"}], "baseRefName": "main", "headRefName": f"b{n}",
            "mergeCommit": {"oid": f"sha{n}"}, "closingIssuesReferences": []}


def _old_method(prs, issues):
    """Reference: the per-item gh pr view / issue view logic this ticket replaces."""
    out_prs = []
    for d in sorted(prs, key=lambda p: p["number"]):
        linked = set(gather.parse_linked_issues(d["body"])) | set(gather.parse_linked_issues(d["title"]))
        for r in d["closingIssuesReferences"]:
            linked.add(r["number"])
        out_prs.append({
            "number": d["number"], "title": d["title"], "body": d["body"],
            "mergedAt": d["mergedAt"], "updatedAt": d["updatedAt"],
            "files": [f["path"] for f in d["files"]],
            "labels": [l["name"] for l in d["labels"]],
            "baseRefName": d["baseRefName"], "headRefName": d["headRefName"],
            "mergeCommit": d["mergeCommit"]["oid"], "linked_issues": sorted(linked)})
    linked_all = {n for p in out_prs for n in p["linked_issues"]}
    return out_prs, {str(n): {"labels": issues[n]} for n in sorted(linked_all) if n in issues}


def _run(tmp_path, gh, name="out"):
    out = tmp_path / name; out.mkdir(exist_ok=True)
    res = gather.collect_facts("o/r", None, out, tmp_path / "proj", gh=gh)
    return res, json.loads((out / "facts.json").read_text()) if (out / "facts.json").exists() else None


def test_facts_match_old_method_on_recorded_data(tmp_path):
    prs = [_pr(n, f"2026-11-{n % 28 + 1:02d}T00:00:00Z") for n in range(1, 8)]
    prs[2]["closingIssuesReferences"] = [{"number": 55}]
    issues = {n + 1000: [f"sprint-{n}"] for n in range(1, 8)}
    issues[55] = ["bug"]
    res, facts = _run(tmp_path, FakeGql(prs, issues, page=3))
    exp_prs, exp_issues = _old_method(prs, issues)
    assert facts["prs"] == exp_prs
    assert facts["issues"] == exp_issues


def test_uses_graphql_only_and_pages(tmp_path):
    prs = [_pr(n, f"2026-01-{n % 28 + 1:02d}T00:00:00Z") for n in range(1, 251)]
    gh = FakeGql(prs, {}, page=100)
    _run(tmp_path, gh)
    assert all(c[:2] == ["api", "graphql"] for c in gh.calls)
    assert sum("pullRequests(" in c[3] for c in gh.calls) == 3


def test_call_budget_first_run_and_noop_run_at_perf_coach_scale(tmp_path):
    prs = [_pr(n, f"2026-{n % 12 + 1:02d}-{n % 28 + 1:02d}T00:00:00Z") for n in range(1, 647)]
    issues = {n + 1000: [] for n in range(1, 647)}
    first, _ = _run(tmp_path, FakeGql(prs, issues))
    assert first["calls"] < 100, first["calls"]
    second, _ = _run(tmp_path, FakeGql(prs, issues))
    assert second["calls"] < 10, second["calls"]
    assert "seconds" in second and second["status"] == "ok"
    print("first-run calls:", first["calls"], "no-change calls:", second["calls"])


def test_later_run_picks_up_only_changed_items(tmp_path):
    prs = [_pr(n, f"2026-11-{n:02d}T00:00:00Z") for n in range(1, 6)]
    _run(tmp_path, FakeGql(prs, {}, page=2))
    prs[1] = _pr(2, "2026-12-20T00:00:00Z", body="Closes #9")
    gh = FakeGql(prs, {9: ["sprint-9"]}, page=2)
    res, facts = _run(tmp_path, gh)
    assert next(p for p in facts["prs"] if p["number"] == 2)["linked_issues"] == [9]
    assert facts["issues"]["9"]["labels"] == ["sprint-9"]
    assert res["calls"] <= 4


def test_cache_survives_killed_run(tmp_path):
    prs = [_pr(n, f"2026-11-{n:02d}T00:00:00Z") for n in range(1, 6)]
    good = FakeGql(prs, {}, page=2)

    class Killed(BaseException):
        pass

    n = {"c": 0}

    def killer(args):
        n["c"] += 1
        if n["c"] == 3:
            raise Killed()
        return good(args)

    try:
        _run(tmp_path, killer)
    except Killed:
        pass
    cache = json.loads((tmp_path / "proj" / "facts_cache.json").read_text())  # valid JSON
    assert len(cache["prs"]) == 4 and "synced" not in cache or not cache["synced"].get("prs")
    res, facts = _run(tmp_path, FakeGql(prs, {}, page=2))
    assert res["status"] == "ok" and len(facts["prs"]) == 5
    assert not list((tmp_path / "proj").glob("*.tmp"))


def test_manifest_records_calls_and_seconds_per_source(monkeypatch):
    monkeypatch.setattr(gather, "_gh_list", lambda *a, **k: [])
    res = gather._collect_gh("o/r", __import__("pathlib").Path("/nonexistent-dir-282"))
    assert "calls" in res and "seconds" in res
