import json
import sys
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import newcomer_eval as ne  # noqa: E402

REC = Path(__file__).parent / "fixtures" / "newcomer_eval" / "recorded_run.json"
REC_QUESTIONS = json.loads((REC.parent / "recorded_questions.json").read_text())["questions"]  # the set the run answered


def test_each_project_has_ten_checked_questions():
    assert ne.PROJECTS == ["commander", "perf-coach", "viral-radar"]
    for p in ne.PROJECTS:
        qs = ne.load_questions(p)
        assert len(qs) == 10 and [q["id"] for q in qs] == list(range(1, 11))
        assert all(q["question"] and "expect" in q for q in qs)


def test_scores_recorded_run_and_lists_unanswered(tmp_path, capsys):
    with mock.patch("subprocess.run", side_effect=AssertionError("no model call")), \
         mock.patch.object(ne, "load_questions", return_value=REC_QUESTIONS):
        rc = ne.main(["viral-radar", "--from-recorded", str(REC), "--vault", str(tmp_path), "--date", "2026-12-24"])
    assert rc == 0
    run = json.loads((tmp_path / "newcomer-eval" / "viral-radar.json").read_text())[0]
    assert run["out_of"] == 10 and run["score"] == 7
    assert run["unanswered"] == [4, 9]
    assert run["pages_opened"] == ["wiki/index.html", "x/index.html"]
    out = capsys.readouterr().out
    assert "viral-radar: 7/10" in out and "[4, 9]" in out


def test_runs_append(tmp_path):
    for _ in range(2):
        ne.main(["viral-radar", "--from-recorded", str(REC), "--vault", str(tmp_path)])
    assert len(json.loads((tmp_path / "newcomer-eval" / "viral-radar.json").read_text())) == 2


def test_prints_expected_calls_and_agent_gets_only_pages(tmp_path, capsys):
    site = tmp_path / "site" / "viral-radar"
    (site / "wiki").mkdir(parents=True)
    (site / "index.html").write_text("<p>hi</p>")
    (site / "wiki" / "index.html").write_text("<p>w</p>")
    (tmp_path / "site" / "secret.py").write_text("source")
    seen = {}

    def fake(argv, cwd, **kw):
        seen["files"] = sorted(str(p.relative_to(cwd)) for p in Path(cwd).rglob("*") if p.is_file())
        seen["argv"] = argv
        return mock.Mock(returncode=0, stdout=REC.read_text(), stderr="")
    with mock.patch.object(ne.subprocess, "run", side_effect=fake):
        rc = ne.main(["viral-radar", "--site", str(tmp_path / "site"), "--vault", str(tmp_path / "v"), "--yes"])
    assert rc == 0
    assert seen["files"] == ["index.html", "wiki/index.html"]
    assert seen["argv"][0] == "claude-ica" and "Read,Glob,Grep" in seen["argv"]
    assert "Expected model calls: 1" in capsys.readouterr().out


def test_declining_makes_no_call(tmp_path):
    with mock.patch.object(ne.subprocess, "run", side_effect=AssertionError), \
         mock.patch("builtins.input", return_value="n"):
        assert ne.main(["viral-radar", "--vault", str(tmp_path)]) == 1


def test_repeating_the_question_scores_nothing():
    for p in ne.PROJECTS:
        qs = ne.load_questions(p)
        assert ne.score(qs, {str(q["id"]): q["question"] for q in qs})[0] == 0, p


def test_every_fact_is_needed_but_any_wording_of_it_counts():
    qs = [{"id": 1, "expect": [["20%", "0.20"], ["1 day", "one day"]], "match": "all"}]
    assert ne.score(qs, {"1": "within one day and 0.20 of the duration"}) == (1, [])
    assert ne.score(qs, {"1": "within one day"}) == (0, [])


def test_long_unanswered_reply_is_listed():
    qs = [{"id": 1, "expect": ["x"], "match": "all"}]
    assert ne.score(qs, {"1": "UNANSWERED. None of the pages in this directory say x or anything like it."}) == (0, [1])
