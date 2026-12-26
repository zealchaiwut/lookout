"""Issue #328 — Trace data: real actions and steps (no LLM, no HTTP)."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import action_trace  # noqa: E402
import feature_catalog  # noqa: E402
import lookout_query as q  # noqa: E402
import map_view  # noqa: E402
import trace_view as tv  # noqa: E402

VAULT = ROOT / "vault"
INDEX = feature_catalog.latest_code_index(VAULT, "perf-coach")
GRAPHS = map_view.load_graphs(VAULT, "perf-coach")


def _refresh(sentences=None):
    acts = action_trace.actions_for(GRAPHS["week-board"], INDEX, sentences)
    return next(a for a in acts if a["route"] == "POST /api/plan/draft/refresh")


def test_328__week_board_lists_actions_including_jobs():
    acts = action_trace.actions_for(GRAPHS["week-board"], INDEX)
    assert len(acts) >= 4
    assert any(a["starts"] == "job" for a in acts)
    assert all(a["steps"] for a in acts)


def test_328__refresh_the_week_draft_has_seven_steps_in_order():
    steps = _refresh()["steps"]
    assert [s["n"] for s in steps] == list(range(1, 8))
    assert steps[0]["kind"] == "screen" and steps[0]["file"].endswith("training-plan.js")
    assert steps[1]["title"] == "POST /api/plan/draft/refresh"
    assert [s["symbol"] for s in steps[2:]] == ["refresh_draft_sync", "generate_draft_payload",
                                                "balance_week_sessions", "upsert_draft", "get_draft"]
    assert all(s["file"] and s["line"] for s in steps)
    assert steps[4 + 1]["writes"] == ["PlanDraft"] and steps[4 + 1]["reads"] == ["PlanDraft"]
    assert steps[6]["reads"] == ["PlanDraft"] and steps[6]["writes"] == []
    assert all(s["sentence"] for s in steps)


def test_328__sentence_comes_from_stubbed_llm_answer_else_box_summary():
    fallback = _refresh()["steps"][2]["sentence"]
    assert fallback == next(n for n in GRAPHS["week-board"]["nodes"] if n["id"] == "refresh_draft_sync")["summary"]
    got = _refresh({"refresh_draft_sync": "It loads the draft you have now."})["steps"][2]["sentence"]
    assert got == "It loads the draft you have now."


def test_328__action_without_page_control_starts_at_route():
    acts = action_trace.actions_for(GRAPHS["week-board"], INDEX)
    a = next(x for x in acts if x["route"] == "GET /plan/draft")
    assert a["screen"] is None and a["screen_note"] == "Screen not linked yet"
    assert a["steps"][0]["kind"] == "route"
    linked = _refresh()
    assert linked["screen_note"] is None and linked["screen"]


def test_328__labels_only_real_routes_are_api_and_tables_not_notes():
    g = GRAPHS["activity-sync-and-reconcile"]
    tg = tv.build_trace_graph(g)
    tree = tv._tree_html(tg, g)
    assert "writes 3 tables" in tree and " notes" not in tree and "1 note" not in tree
    fake = {"runtime": "route", "type": "python"}
    assert tv.chip_label(fake) == "FN"
    assert tv.chip_label({"runtime": "route", "type": "api"}) == "API"
    api_chips = re.findall(r'tt-chip tt-route">API<', tree)
    api_nodes = [n for n in g["nodes"] if n["type"] == "api"]
    assert len(api_chips) <= len(api_nodes)


def test_328__trace_in_lookout_query_exposes_actions_and_keeps_old_fields():
    r = q.trace("perf-coach", "week board refresh draft", vault=VAULT)
    assert r["feature"] == "week-board"
    for k in ("stages", "also", "label", "commit", "markdown"):
        assert k in r
    a = next(x for x in r["actions"] if x["route"] == "POST /api/plan/draft/refresh")
    assert len(a["steps"]) == 7
    assert "POST /api/plan/draft/refresh" in r["markdown"] or "## Actions" in r["markdown"]


def test_328__generate_writes_stored_actions(tmp_path):
    done = action_trace.generate(tmp_path, "p", {"week-board": GRAPHS["week-board"]}, INDEX)
    assert done == ["week-board"]
    stored = action_trace.load(tmp_path, "p", "week-board")
    assert any(len(a["steps"]) == 7 for a in stored)
