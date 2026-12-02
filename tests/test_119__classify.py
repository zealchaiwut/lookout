import json

import classify_graph as cg
import llm
import trace_graph as tg

def _repo(tmp_path):
    r = tmp_path / "repo"
    (r / "svc").mkdir(parents=True)
    (r / "svc" / "__init__.py").write_text("")
    (r / "svc" / "sync_runner.py").write_text(
        "from svc import reconcile\n\n\ndef run_sync(uid):\n    return reconcile.reconcile(uid)\n")
    (r / "svc" / "reconcile.py").write_text("def reconcile(uid):\n    return uid\n")
    (r / "tests").mkdir()
    (r / "tests" / "test_sync.py").write_text("from svc.sync_runner import run_sync\n")
    return r


def _vault(tmp_path, entry_points=True, label="Activity sync"):
    from extractors.python import PythonAdapter
    repo = _repo(tmp_path)
    v = tmp_path / "vault"
    raw = v / "projects" / "t" / "raw" / "2026-01-01T00:00:00Z"
    raw.mkdir(parents=True)
    (raw / "code_index.json").write_text(json.dumps(PythonAdapter().extract(repo)))
    ep = "  entry_points: ['svc/sync_runner.py::run_sync']\n" if entry_points else ""
    (v / "projects" / "t" / "features.yaml").write_text(
        f"features:\n- id: activity-sync\n  label: {label}\n  status: candidate\n{ep}")
    return v, repo


def _good():
    return json.dumps({
        "title": "Activity sync", "summary": "Syncs activities.",
        "entry_points": ["run_sync"],
        "nodes": [
            {"id": "run_sync", "type": "job", "title": "run_sync", "runtime": "mac-mini",
             "file": "svc/sync_runner.py", "symbol": "run_sync", "line_start": 4,
             "line_end": 5, "summary": "Runs the sync."},
            {"id": "reconcile", "type": "python", "title": "reconcile", "runtime": "render",
             "file": "svc/reconcile.py", "symbol": "reconcile", "summary": "Reconciles."}],
        "edges": [{"from": "run_sync", "to": "reconcile", "kind": "calls"}],
        "open_questions": []})


def _fake(monkeypatch, replies, prompts):
    monkeypatch.setenv("LOOKOUT_LLM", "1")

    def ask(prompt, **kw):
        prompts.append(prompt)
        return replies[min(len(prompts), len(replies)) - 1]
    monkeypatch.setattr(llm, "ask", ask)


INDEX = {"python": {
    "llm_call_sites": [{"file": "svc/ask.py", "line": 5, "call": "client.messages.create",
                        "kind": "anthropic", "model": "claude-haiku-4-5"}],
    "models": [{"class": "Run", "table": "runs", "file": "svc/models.py", "line": 3,
                "columns": []}]}}
RT = {"web/**": "browser", "svc/*.py": "render", "neon": "Neon db"}


def _g(*nodes):
    return {"nodes": list(nodes), "edges": [], "open_questions": []}


def _n(i, t, f, **kw):
    return {"id": i, "type": t, "title": i, "runtime": "bogus", "summary": "s", "file": f, **kw}


def test_119__unmatched_llm_claim_downgraded_with_warning():
    g = cg.classify(_g(_n("a", "llm", "svc/other.py", llm={"model": "gpt-9", "provider": "x"})),
                    INDEX, RT)
    assert g["nodes"][0]["type"] == "python" and "llm" not in g["nodes"][0]
    assert any("'a'" in q and "downgraded" in q for q in g["open_questions"])


def test_119__llm_model_from_index_not_llm_text():
    n = _n("a", "python", "svc/ask.py", line_start=1, line_end=9)
    g = cg.classify(_g(n), INDEX, RT)
    assert g["nodes"][0]["type"] == "llm"
    assert g["nodes"][0]["llm"] == {"model": "claude-haiku-4-5", "provider": "anthropic"}
    assert g["open_questions"] == []


def test_119__db_from_model_table():
    g = cg.classify(_g(_n("m", "python", "svc/models.py", line_start=1, line_end=9),
                       _n("r", "python", "x.py", reads=["runs"])), INDEX, RT)
    assert [n["type"] for n in g["nodes"]] == ["db", "db"]


def test_119__every_node_has_runtime():
    g = cg.classify(_g(_n("a", "python", "web/app.js"), _n("b", "python", "svc/x.py"),
                       _n("c", "external", None), _n("d", "python", "zzz/q.py")), INDEX, RT)
    assert [n["runtime"] for n in g["nodes"]] == ["browser", "render", "external", "unknown"]


def test_119__runtimes_change_relabels_without_llm(tmp_path, monkeypatch):
    v, repo = _vault(tmp_path)
    _fake(monkeypatch, [_good()], [])
    r = tg.trace("t", "activity-sync", v, repo, now="2026-02-01T00:00:00Z",
                 runtimes={"svc/sync_*.py": "mac-mini", "svc/rec*.py": "render"})
    assert {n["id"]: n["runtime"] for n in r["graph"]["nodes"]} == {
        "run_sync": "mac-mini", "reconcile": "render"}

    def boom(*a, **k):
        raise AssertionError("LLM called")
    monkeypatch.setattr(llm, "ask", boom)
    ty = tmp_path / "targets.yaml"
    ty.write_text("targets:\n  t:\n    runtimes:\n      'svc/*.py': neon\n")
    g = cg.reclassify("t", "activity-sync", v, ty)
    assert {n["runtime"] for n in g["nodes"]} == {"neon"}
    saved = json.loads((v / "projects/t/features/activity-sync.json").read_text())
    assert {n["runtime"] for n in saved["nodes"]} == {"neon"}
