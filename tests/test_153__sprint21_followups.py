"""#153 — sprint-21 review follow-ups: failed drift LLM reported distinctly, empty reasons dropped, docs/prompt."""
import ast
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_128__wiki_drift as t128
import llm
import wiki_drift as wd
import wiki_narrative
import wiki_sections as ws


def test_153__failed_llm_reported_distinctly(tmp_path, monkeypatch):
    repo, v = t128._repo(tmp_path), t128._vault(tmp_path)
    monkeypatch.setenv("LOOKOUT_LLM", "1")
    monkeypatch.setattr(llm, "ask", lambda p, **k: k["fallback"])
    txt = wd.generate("t", "est", v, repo).read_text()
    assert "LLM call failed" in txt and "None raised." not in txt


def test_153__empty_list_still_none_raised(tmp_path, monkeypatch):
    repo, v = t128._repo(tmp_path), t128._vault(tmp_path)
    t128._fake(monkeypatch, [])
    txt = wd.generate("t", "est", v, repo).read_text()
    assert "None raised." in txt and "LLM call failed" not in txt


def test_153__empty_reason_not_emitted(tmp_path):
    (tmp_path / "m.py").write_text(
        'def a():\n    return {"reason": ""}\ndef b():\n    return {"reason": "no data"}\n')
    out = ws.unavailable_reasons(tmp_path, {}, "m.py", {})
    assert [r["reason"] for r in out] == ["no data"]


def test_153__narrative_prompt_cites_code_not_docstrings():
    p = wiki_narrative.build_prompt({"title": "x", "nodes": []}, "")
    assert "never docstring" in p


def test_153__docs_cover_tunables_rule_and_llm_failure():
    d = (Path(__file__).resolve().parent.parent / "docs/wiki.md").read_text()
    assert "TUNABLE_HOPS" in d and "LLM call failed" in d
