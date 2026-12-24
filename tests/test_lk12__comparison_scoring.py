"""LK-12 (#291): the comparison scores four code indexes on 20 checked questions.

Reads only the recorded fixtures under tests/fixtures/lk12; nothing is run.
"""
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIX = ROOT / "tests" / "fixtures" / "lk12"
spec = importlib.util.spec_from_file_location("cmp_tools", ROOT / "scripts" / "compare_code_graph_tools.py")
cmp_tools = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cmp_tools)

Q = json.loads((FIX / "questions.json").read_text())
R = json.loads((FIX / "recorded_results.json").read_text())
ALL = ["ours", "codebase-memory-mcp", "code-review-graph", "graphify"]


def test_20_questions_cover_the_five_kinds_and_three_projects():
    qs = Q["questions"]
    assert len(qs) == 20 and len({q["id"] for q in qs}) == 20
    assert {q["type"] for q in qs} == set(cmp_tools.TYPES)
    assert {q["project"] for q in qs} == {"commander", "perf-coach", "viral-radar"}
    assert all(q["expected"] for q in qs)


def test_every_tool_has_an_answer_for_every_question():
    assert set(R["answers"]) == set(ALL)
    ids = {q["id"] for q in Q["questions"]}
    for tool in ALL:
        assert set(R["answers"][tool]) == ids


def test_score_question_counts_right_wrong_missing():
    q = {"expected": ["a", "b", "c"]}
    s = cmp_tools.score_question(q, ["a", "x"])
    assert (s["right"], s["wrong"], s["missing"], s["exact"]) == (1, 1, 2, False)
    assert cmp_tools.score_question(q, ["a", "b", "c"])["exact"] is True
    assert cmp_tools.score_question(q, None)["missing"] == 3


def test_accepted_alias_counts_as_right():
    q = {"expected": ["fuel_entries"], "accept": {"fuel_entries": ["FuelEntry"]}}
    assert cmp_tools.score_question(q, ["FuelEntry"])["exact"] is True


def test_route_params_fold():
    assert cmp_tools.norm_route("/api/v2/p/{page_slug}/inbox?x=1") == "/api/v2/p/{}/inbox"
    assert cmp_tools.norm_route("/api/p/${slug}/x/:id") == "/api/p/{}/x/{}"


def test_scores_reproduce_from_recorded_data():
    scored = cmp_tools.score_all(Q, R)
    exact = {t: sum(1 for v in scored[t].values() if v["exact"]) for t in ALL}
    assert exact == {"ours": 12, "codebase-memory-mcp": 9, "code-review-graph": 11, "graphify": 4}


def test_known_gaps_are_recorded():
    scored = cmp_tools.score_all(Q, R)
    # our index links no page script that builds its URL from a variable (Q01, Q02)
    assert not scored["ours"]["Q01"]["exact"] and not scored["ours"]["Q02"]["exact"]
    # nobody links a function to its table
    for t in ALL:
        assert not any(scored[t][i]["exact"] for i in ("Q09", "Q10", "Q11", "Q12"))
    # graphify has no route nodes
    assert not any(scored["graphify"][f"Q0{i}"]["exact"] for i in range(5, 9))


def test_report_has_tables_and_run_facts():
    out = cmp_tools.render(Q, R)
    for t in ALL:
        assert f"| {t} |" in out
    for col in ("commander", "perf-coach", "viral-radar", "page_to_route", "Run time", "Disk", "Export format", "Needs a model"):
        assert col in out


def test_run_facts_recorded_for_every_tool_and_project():
    for t in ALL:
        m = R["tools"][t]
        for k in ("version", "export_format", "needs_model", "network"):
            assert m[k]
        for p in Q["projects"]:
            assert m["run_seconds"][p] > 0 and m["disk_bytes"][p] > 0


def test_score_mode_runs_from_files(capsys):
    assert cmp_tools.main(["score"]) == 0
    assert "By project" in capsys.readouterr().out
