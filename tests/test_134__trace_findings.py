"""#134: Trace and Findings views on the real perf-coach graphs (read-only)."""
import re
from pathlib import Path

import map_view as mv
import trace_view as tv

VAULT = Path(__file__).parent.parent / "vault"


def _g():
    return mv.load_graphs(VAULT, "perf-coach")


def test_symptom_search_ranks_sync_feature_and_workouts_table_first():
    top = tv.search(tv.build_index(_g()), "strava stryd duplicate")
    assert top[0]["kind"] == "feature" and top[0]["feature"] == "activity-sync-and-reconcile"
    assert top[1]["kind"] == "table" and top[1]["label"] == "Workout"


def test_search_is_deterministic_and_fuzzy():
    idx = tv.build_index(_g())
    assert tv.search(idx, "strava stryd duplicate") == tv.search(idx, "strava stryd duplicate")
    assert tv.search(idx, "reconsile")[0]["feature"] == "activity-sync-and-reconcile"
    assert tv.search(idx, "") == []


def test_search_matches_files_symbols_tables():
    idx = tv.build_index(_g())
    assert any(r["kind"] == "node" for r in tv.search(idx, "reconcile.py"))
    assert tv.search(idx, "WorkoutSplit")[0]["label"] == "WorkoutSplit"


def test_trace_back_walks_to_sources():
    g = _g()["activity-sync-and-reconcile"]
    paths = tv.trace_back(g, "_sync_splits")
    assert paths and all(p[-1] == "_sync_splits" for p in paths)
    assert any(len(p) > 1 for p in paths)


def test_trace_page_has_runtime_badges_and_search():
    html = tv.render_trace_html("perf-coach", _g())
    assert "data-trace-search" in html and "<script" not in html
    one = tv.render_trace_feature("perf-coach", "race-finish-estimate", _g())  # one feature per page (#202)
    assert "<dt>Runs on</dt>" in one and "<script" not in one


def test_findings_have_ids_kinds_evidence_and_wiki_links():
    fs = tv.collect_findings(VAULT, "perf-coach", _g())
    assert fs and len({f["id"] for f in fs}) == len(fs)
    assert {"stale doc", "hypothesis"} <= {f["kind"] for f in fs}
    assert all(f["id"].startswith("F-") and f["evidence"] and f["wiki"] for f in fs)
    html = tv.render_findings_html("perf-coach", fs)
    for f in fs:
        assert f'id="{f["id"]}"' in html
    assert html.count('class="wiki-link"') == len(fs)
    assert "wiki/race-finish-estimate.html#debug" in html


def test_drift_flags_appear_with_ids(tmp_path):
    p = tmp_path / "projects" / "x"
    p.mkdir(parents=True)
    (p / "drift.md").write_text("# Drift Report\n\n## Flag 1: Removed Feature\n\n**Claim:** POST /a is gone\n\n"
                                "**Evidence:** README.md\n\n**Suggested fix:** edit docs\n")
    fs = tv.collect_findings(tmp_path, "x", {})
    assert len(fs) == 1 and fs[0]["kind"] == "confirmed in code" and fs[0]["id"].startswith("F-")
    assert "drift.html" in tv.render_findings_html("x", fs)


def test_verify_snippet_when_graph_knows_tables(tmp_path):
    g = {"nodes": [{"id": "a", "file": "x.py", "writes": ["Workout"]}]}
    p = tmp_path / "projects" / "x" / "wiki"
    p.mkdir(parents=True)
    (p / "f.md").write_text("## Debug\n\n### Contradiction candidates (unconfirmed)\n\n- Candidate: c\n"
                            '  - doc: "d" — a.md:1\n  - code: "q" — x.py:3\n')
    fs = tv.collect_findings(tmp_path, "x", {"f": g})
    assert 'SELECT * FROM "Workout"' in fs[0]["verify"]


def test_site_writes_trace_and_findings_pages(tmp_path):
    import render_site
    render_site.generate_site(VAULT, tmp_path)
    assert "data-trace-search" in (tmp_path / "perf-coach" / "trace" / "index.html").read_text()
    assert re.search(r'id="F-[0-9a-f]{6}"', (tmp_path / "perf-coach" / "findings" / "index.html").read_text())
    assert "trace-index" in (Path(__file__).parent.parent / "site/assets/lookout.js").read_text()
