"""#127 — verified LLM calculation narrative (LLM faked; no network)."""
import json
from pathlib import Path

import llm
import wiki_narrative as wn
import wiki_sections as ws
from extractors.python import PythonAdapter

STEPS = ["load history", "projection", "base score blend", "form factor",
         "VDOT conversion", "calibration", "Riegel floor and band"]


def _repo(tmp_path):
    r = tmp_path / "repo"
    (r / "svc").mkdir(parents=True)
    (r / "svc/__init__.py").write_text("")
    (r / "svc/est.py").write_text(
        "FORM = 1.05\nRIEGEL = 1.06\n\n"
        "def estimate(x):\n"
        "    load = x * 42\n"
        "    proj = load * FORM\n"
        "    return proj ** RIEGEL\n")
    return r


def _graph():
    return {"title": "Est", "summary": "s", "entry_points": ["estimate"],
            "nodes": [{"id": "estimate", "type": "python", "runtime": "render",
                       "file": "svc/est.py", "symbol": "estimate", "reads": [], "writes": []}]}


def _fake(monkeypatch, steps, prompts=None):
    monkeypatch.setenv("LOOKOUT_LLM", "1")
    def ask(prompt, **kw):
        if prompts is not None:
            prompts.append(prompt)
        return "```json\n" + json.dumps(steps) + "\n```"
    monkeypatch.setattr(llm, "ask", ask)


def _step(title, formula, line, f="svc/est.py"):
    return {"title": title, "formula": formula, "file": f, "line": line, "reads": "x"}


def test_127__valid_steps_kept_with_real_lines(tmp_path, monkeypatch):
    repo = _repo(tmp_path)
    prompts = []
    _fake(monkeypatch, [_step("load history", "load = x * 42", 5),
                        _step("form factor", "proj = load * FORM (FORM = 1.05)", 6),
                        _step("Riegel", "proj ** 1.06", 7)], prompts)
    idx = PythonAdapter().extract(repo)
    r = wn.narrate(_graph(), {**idx, "screens": []}, repo)
    assert [s["title"] for s in r["steps"]] == ["load history", "form factor", "Riegel"]
    assert r["open_questions"] == []
    assert "svc/est.py" in prompts[0] and "5:     load = x * 42" in prompts[0]
    lines = (repo / "svc/est.py").read_text().splitlines()
    assert all(1 <= s["line"] <= len(lines) for s in r["steps"])


def test_127__invented_constant_drops_step(tmp_path, monkeypatch):
    repo = _repo(tmp_path)
    _fake(monkeypatch, [_step("form factor", "proj = load * 1.05", 6),
                        _step("calibration", "clamp to 1.37", 6)])
    idx = PythonAdapter().extract(repo)
    r = wn.narrate(_graph(), {**idx, "screens": []}, repo)
    assert [s["title"] for s in r["steps"]] == ["form factor"]
    assert len(r["open_questions"]) == 1
    assert "calibration" in r["open_questions"][0] and "1.37" in r["open_questions"][0]


def test_127__nonexistent_line_or_file_dropped(tmp_path, monkeypatch):
    repo = _repo(tmp_path)
    _fake(monkeypatch, [_step("a", "x", 999), _step("b", "x", 5, f="svc/nope.py"),
                        _step("c", "x", "zz")])
    idx = PythonAdapter().extract(repo)
    r = wn.narrate(_graph(), {**idx, "screens": []}, repo)
    assert r["steps"] == [] and len(r["open_questions"]) == 3


def test_127__generate_appends_section_idempotently(tmp_path, monkeypatch):
    repo = _repo(tmp_path)
    v = tmp_path / "vault"
    (v / "projects/t/features").mkdir(parents=True)
    (v / "projects/t/features/est.json").write_text(json.dumps(_graph()))
    _fake(monkeypatch, [_step("form factor", "load * 1.05", 6), _step("bad", "9.99", 6)])
    out = wn.generate("t", "est", v, repo)
    out = wn.generate("t", "est", v, repo)
    txt = out.read_text()
    assert txt.count("## How it is calculated") == 1
    assert "## Unavailable reasons" in txt and "svc/est.py:6" in txt
    assert "## Open questions" in txt and "bad" in txt


def test_127__llm_off_leaves_wiki_untouched(tmp_path, monkeypatch):
    monkeypatch.delenv("LOOKOUT_LLM", raising=False)
    repo = _repo(tmp_path)
    v = tmp_path / "vault"
    (v / "projects/t/features").mkdir(parents=True)
    (v / "projects/t/features/est.json").write_text(json.dumps(_graph()))
    out = wn.generate("t", "est", v, repo)
    assert "How it is calculated" not in out.read_text()


def test_127__race_estimate_seven_steps_verified(tmp_path, monkeypatch):
    """Race-finish shape: seven required step topics, each citing a real line."""
    repo = tmp_path / "repo"
    (repo / "svc").mkdir(parents=True)
    body = ["RIEGEL = 1.06", ""] + [f"def s{i}(x):\n    return x * {i + 2}.5\n" for i in range(7)]
    (repo / "svc/race.py").write_text("\n".join(body))
    n = len((repo / "svc/race.py").read_text().splitlines())
    _fake(monkeypatch, [_step(t, f"x * {i + 2}.5", 4 + 3 * i, f="svc/race.py")
                        for i, t in enumerate(STEPS)])
    g = {"title": "Race", "summary": "", "entry_points": [], "nodes": []}
    r = wn.narrate(g, {"python": {"modules": {}}}, repo)
    assert [s["title"] for s in r["steps"]] == STEPS
    assert all(s["line"] <= n for s in r["steps"])
