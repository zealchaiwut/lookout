import json

import atlas_trace
import llm
import trace_graph as tg
from tests.test_118__trace_graph import _repo, _good  # noqa


def _setup(tmp_path, n=2):
    repo = _repo(tmp_path)
    (repo / "svc" / "other.py").write_text("def other():\n    return 1\n")
    v = tmp_path / "vault"
    d = v / "projects" / "t"
    d.mkdir(parents=True)
    from extractors.python import PythonAdapter
    raw = d / "raw" / "2026-01-01T00:00:00Z"
    raw.mkdir(parents=True)
    (raw / "code_index.json").write_text(json.dumps(PythonAdapter().extract(repo)))
    (d / "features.yaml").write_text(
        "features:\n"
        "- id: activity-sync\n  label: Activity sync\n  status: confirmed\n"
        "  entry_points: ['svc/sync_runner.py::run_sync']\n"
        "- id: other-thing\n  label: Other\n  status: confirmed\n"
        "  entry_points: ['svc/other.py::other']\n"
        "- id: maybe\n  label: Maybe\n  status: candidate\n")
    return v, repo


def _fake(monkeypatch, calls):
    monkeypatch.setenv("LOOKOUT_LLM", "1")
    other = json.dumps({"title": "Other", "summary": "o", "entry_points": ["other"],
        "nodes": [{"id": "other", "type": "python", "title": "other", "runtime": "render",
                   "file": "svc/other.py", "symbol": "other", "summary": "x"}],
        "edges": [], "open_questions": []})

    def ask(prompt, **kw):
        calls.append(prompt)
        return other if "id other-thing" in prompt else _good()
    monkeypatch.setattr(llm, "ask", ask)


def test_120__second_run_traces_nothing_and_only_touched_feature_is_stale(tmp_path, monkeypatch):
    v, repo = _setup(tmp_path)
    calls = []
    _fake(monkeypatch, calls)
    r1 = tg.trace_all_stale("t", v, repo)
    assert sorted(f for f, _ in r1) == ["activity-sync", "other-thing"]  # candidate skipped
    assert tg.trace_all_stale("t", v, repo) == [] and len(calls) == 2
    (repo / "svc" / "other.py").write_text("def other():\n    return 2\n")
    assert tg.stale_features("t", v, repo) == ["other-thing"]


def test_120__batch_size_default_three(tmp_path, monkeypatch):
    v, repo = _setup(tmp_path)
    _fake(monkeypatch, [])
    assert len(tg.trace_all_stale("t", v, repo, batch_size=1)) == 1
    assert len(tg.stale_features("t", v, repo)) == 1


def test_120__atlas_regenerated_lists_graph_files(tmp_path, monkeypatch):
    v, repo = _setup(tmp_path)
    _fake(monkeypatch, [])
    tg.trace_all_stale("t", v, repo)
    for fid in ("activity-sync", "other-thing"):
        g = json.loads((v / f"projects/t/features/{fid}.json").read_text())
        note = (v / f"projects/t/atlas/{fid}.md").read_text()
        fm = note.split("---")[1]
        listed = {l.strip()[2:] for l in fm.splitlines() if l.strip().startswith("- ")}
        assert listed == set(tg.graph_files(g))
        assert atlas_trace.extract_mermaid_block(note)
        assert "stale: false" in note


def test_120__failed_trace_stays_stale(tmp_path, monkeypatch):
    v, repo = _setup(tmp_path)
    monkeypatch.setenv("LOOKOUT_LLM", "1")
    monkeypatch.setattr(llm, "ask", lambda *a, **k: "nope")
    tg.trace_all_stale("t", v, repo)
    assert len(tg.stale_features("t", v, repo)) == 2
