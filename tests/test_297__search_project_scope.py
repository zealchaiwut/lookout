"""Issue #297 — project-scoped, ranked, grouped search; recorded data only (no HTTP/GitHub/model)."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import search_index as si  # noqa: E402
import render_site as rs  # noqa: E402

REC = json.loads((ROOT / "tests/fixtures/search_recorded_queries.json").read_text())

# 20 queries used to compare Pagefind 1.6.0 (project filter) with search_index.py; see the ticket comment.
QUERIES = [("perf-coach", q) for q in (
    "race finish", "race", "sync", "reconcile", "week board", "ACWR", "banister", "body weight",
    "coach export", "guardrail", "calibration", "strava", "threshold", "hermes api", "streams",
    "estimate race", "glossary")] + [("asset-studio", q) for q in ("asset", "features", "overview")]


def test_297__twenty_recorded_queries():
    assert len(QUERIES) == 20
    for proj, q in QUERIES:
        groups = si.search(REC[proj], q)
        assert groups, q
        for g in groups:
            assert g["count"] >= len(g["hits"]) > 0
            assert all(si.score(h, q) > 0 for h in g["hits"])


def test_297__race_finish_estimate_is_first_in_project():
    groups = si.search(REC["perf-coach"], "race finish")
    assert groups[0]["kind"] == "features"
    assert groups[0]["hits"][0]["t"] == "Race finish estimate"


def test_297__non_matches_not_listed_and_ordered_by_quality():
    for e in [h for g in si.search(REC["perf-coach"], "banister") for h in g["hits"]]:
        assert "banister" in (e["t"] + e["s"]).lower()
    assert si.search(REC["perf-coach"], "zzzqqq") == []
    hits = si.search(REC["perf-coach"], "race")[0]["hits"]
    scores = [si.score(h, "race") for h in hits]
    assert scores == sorted(scores, reverse=True)


def test_297__groups_with_counts():
    kinds = [k for k, _ in si.KINDS]
    assert kinds == ["features", "pages", "glossary", "wiki", "findings", "apis", "files"]
    g = si.search(REC["perf-coach"], "sync")
    assert all(x["label"] and isinstance(x["count"], int) for x in g)


def test_297__project_scope_excludes_other_projects():
    assert not [h for g in si.search(REC["asset-studio"], "race finish") for h in g["hits"]
                if h["t"] == "Race finish estimate"]


def test_297__multiword_matches_across_words():
    titles = [h["t"] for g in si.search(REC["perf-coach"], "body weight") for h in g["hits"]]
    assert titles == [] or all("weight" in t.lower() for t in titles)


def test_297__index_has_pages_group(tmp_path):
    v = tmp_path / "v"
    (v / "projects" / "alpha").mkdir(parents=True)
    idx = si.build_index(v, "alpha")
    pages = [e for e in idx if e["k"] == "pages"]
    assert {"Overview", "Features", "Glossary"} <= {e["t"] for e in pages}
    assert all(e["h"] for e in pages)


def test_297__shell_has_scope_switch_and_project_default():
    h = rs._shell("overview", "../", {"targets": ["alpha", "beta"]}, Path("/nonexistent"), "alpha", None)
    s = "".join(h) if isinstance(h, (list, tuple)) else h
    assert 'data-search-project="alpha"' in s
    assert 'name="scope"' in s and "All projects" in s
    assert 'data-search-projects="alpha,beta"' in s
    assert "shell-projects" in s  # project menu stays


def test_297__js_ranks_groups_highlights():
    js = (ROOT / "site/assets/lookout.js").read_text()
    for needle in ('"pages"', "function score", "<mark", 'createElement("mark")', "name=scope", '" (" + hits.length'):
        assert needle.replace("<mark", 'createElement("mark")') in js or needle in js
