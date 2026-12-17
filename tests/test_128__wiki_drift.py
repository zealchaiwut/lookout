"""#128 — wiki drift checks: stale docs (deterministic) + verified contradiction candidates (LLM faked)."""
import json
import subprocess

import llm
import wiki_drift as wd
import wiki_narrative as wn

DOCSTRING = "Preference order:\n1. Latest stored row.\n2. Live recompute."


def _git(r, *a, env=None):
    subprocess.run(["git", "-C", str(r), "-c", "user.name=t", "-c", "user.email=t@t", *a],
                   check=True, capture_output=True, env=env)


def _repo(tmp_path):
    r = tmp_path / "repo"
    (r / "svc").mkdir(parents=True)
    (r / "docs").mkdir()
    (r / "svc/__init__.py").write_text("")
    (r / "svc/est.py").write_text(
        f'"""{DOCSTRING}"""\n\n\ndef estimate(x):\n    live = x * 2\n    if x > 1:\n        return live\n    return 0\n')
    (r / "docs/proj.md").write_text("# Projection\nUses svc/est.py estimate.\n")
    _git(r, "init", "-q")
    _git(r, "add", "-A")
    _git(r, "commit", "-qm", "init", "--date=2026-01-01T00:00:00")
    (r / "svc/est.py").write_text((r / "svc/est.py").read_text() + "# tweak\n")
    _git(r, "commit", "-qam", "feat: tweak estimate")
    return r


def _vault(tmp_path):
    v = tmp_path / "vault"
    (v / "projects/t/features").mkdir(parents=True)
    g = {"title": "Est", "summary": "s", "entry_points": ["estimate"],
         "nodes": [{"id": "estimate", "type": "python", "runtime": "render",
                    "file": "svc/est.py", "symbol": "estimate", "reads": [], "writes": []}]}
    (v / "projects/t/features/est.json").write_text(json.dumps(g))
    (v / "projects/t/features.yaml").write_text(
        "features:\n- id: est\n  label: Est\n  area: calc\n  status: confirmed\n"
        "  entry_points: ['svc/est.py::estimate']\n  evidence:\n  - 'svc/est.py: x'\n"
        "- id: proj\n  label: Proj\n  area: calc\n  status: candidate\n"
        "  evidence:\n  - 'docs/proj.md: topic document'\n")
    return v


def _fake(monkeypatch, cands):
    monkeypatch.setenv("LOOKOUT_LLM", "1")
    monkeypatch.setattr(llm, "ask", lambda p, **k: json.dumps(cands))


GOOD = {"claim": "Docstring says stored row first; code always recomputes",
        "doc_file": "svc/est.py", "doc_line": 2, "doc_quote": "1. Latest stored row.",
        "code_file": "svc/est.py", "code_line": 7, "code_quote": "live = x * 2"}


def test_128__stale_doc_flagged_with_later_commits(tmp_path, monkeypatch):
    monkeypatch.delenv("LOOKOUT_LLM", raising=False)
    repo, v = _repo(tmp_path), _vault(tmp_path)
    txt = wd.generate("t", "est", v, repo).read_text()
    assert "## Debug" in txt and "`docs/proj.md`" in txt
    assert "feat: tweak estimate" in txt and "last edited" in txt


def test_128__fresh_doc_not_flagged(tmp_path, monkeypatch):
    monkeypatch.delenv("LOOKOUT_LLM", raising=False)
    repo, v = _repo(tmp_path), _vault(tmp_path)
    (repo / "docs/proj.md").write_text("# Projection\nUses svc/est.py estimate. Updated.\n")
    _git(repo, "commit", "-qam", "docs: refresh")
    txt = wd.generate("t", "est", v, repo).read_text()
    assert "No mapped doc is older" in txt


def test_128__candidate_with_both_spans_shown_as_candidate(tmp_path, monkeypatch):
    repo, v = _repo(tmp_path), _vault(tmp_path)
    _fake(monkeypatch, [GOOD])
    txt = wd.generate("t", "est", v, repo).read_text()
    assert "Contradiction candidates (unconfirmed)" in txt
    assert '"1. Latest stored row." — svc/est.py:2' in txt
    assert '"live = x * 2" — svc/est.py:7' in txt
    assert "confirmed finding" in txt  # only in the "not confirmed findings" disclaimer
    assert "Confirmed" not in txt.split("## Debug")[1]


def test_128__unverifiable_candidates_dropped(tmp_path, monkeypatch):
    repo, v = _repo(tmp_path), _vault(tmp_path)
    _fake(monkeypatch, [{**GOOD, "doc_quote": "invented quote"},
                        {**GOOD, "code_file": "svc/nope.py"},
                        {**GOOD, "code_line": 99}])
    txt = wd.generate("t", "est", v, repo).read_text()
    assert "None raised." in txt and "invented quote" not in txt


def test_128__idempotent_and_survives_narrative(tmp_path, monkeypatch):
    repo, v = _repo(tmp_path), _vault(tmp_path)
    _fake(monkeypatch, [GOOD])
    wd.generate("t", "est", v, repo)
    out = wd.generate("t", "est", v, repo)
    assert out.read_text().count("## Debug") == 1
    monkeypatch.setattr(llm, "ask", lambda p, **k: json.dumps(
        [{"title": "a", "formula": "x * 2", "file": "svc/est.py", "line": 5, "reads": ""}]))
    wn.generate("t", "est", v, repo)
    wn.generate("t", "est", v, repo)
    t = out.read_text()
    assert t.count("## Debug") == 1 and t.count("## How it is calculated") == 1
    assert t.index("## How it is calculated") < t.index("## Debug")
