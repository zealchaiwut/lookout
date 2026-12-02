import json

import feature_catalog as fc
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


def test_118__verified_graph_includes_call_path_files(tmp_path, monkeypatch):
    v, repo = _vault(tmp_path)
    prompts = []
    _fake(monkeypatch, [_good()], prompts)
    r = tg.trace("t", "activity-sync", v, repo, now="2026-02-01T00:00:00Z")
    assert r["status"] == "written" and len(prompts) == 1
    g = json.loads((v / "projects/t/features/activity-sync.json").read_text())
    assert {n["file"] for n in g["nodes"]} == {"svc/sync_runner.py", "svc/reconcile.py"}
    # only call-path files are sent; tests are not
    assert "=== svc/reconcile.py ===" in prompts[0]
    assert "test_sync.py" not in prompts[0]


def test_118__seeds_from_entry_points_then_label_never_tests(tmp_path):
    v, repo = _vault(tmp_path)
    idx = fc.latest_code_index(v, "t")
    f = fc.parse_catalog(v / "projects/t/features.yaml")[0]
    assert tg.seed_files(f, idx) == (["svc/sync_runner.py"], "entry_points")
    f.pop("entry_points")
    files, how = tg.seed_files(f, idx)
    assert how == "label" and files == ["svc/sync_runner.py"]
    f["label"] = "sync test"
    assert "tests/test_sync.py" not in tg.seed_files(f, idx)[0]


def test_118__ambiguous_gives_open_questions_not_invented_nodes(tmp_path, monkeypatch):
    v, repo = _vault(tmp_path, entry_points=False, label="Quantum flux")
    prompts = []
    _fake(monkeypatch, ["unused"], prompts)
    r = tg.trace("t", "activity-sync", v, repo)
    assert prompts == [] and r["status"] == "open"
    g = json.loads(r["path"].read_text())
    assert g["nodes"] == [] and g["open_questions"]


def test_118__model_reports_unconfirmed_as_open_questions(tmp_path, monkeypatch):
    v, repo = _vault(tmp_path)
    reply = json.loads(_good())
    reply["nodes"], reply["edges"], reply["entry_points"] = [], [], []
    reply["open_questions"] = ["Which scheduler triggers run_sync?"]
    _fake(monkeypatch, [json.dumps(reply)], [])
    r = tg.trace("t", "activity-sync", v, repo)
    assert r["status"] == "written"
    assert r["graph"]["open_questions"] == ["Which scheduler triggers run_sync?"]


def test_118__failure_fed_back_once_then_corrected(tmp_path, monkeypatch):
    v, repo = _vault(tmp_path)
    bad = json.loads(_good())
    bad["nodes"][1]["file"] = "svc/ghost.py"
    prompts = []
    _fake(monkeypatch, [json.dumps(bad), _good()], prompts)
    r = tg.trace("t", "activity-sync", v, repo)
    assert r["status"] == "written" and len(prompts) == 2
    assert "file not found: svc/ghost.py" in prompts[1]


def test_118__two_failures_write_nothing_and_record_why(tmp_path, monkeypatch):
    v, repo = _vault(tmp_path)
    bad = json.loads(_good())
    bad["nodes"][1]["symbol"] = "nope"
    prompts = []
    _fake(monkeypatch, [json.dumps(bad)], prompts)
    r = tg.trace("t", "activity-sync", v, repo)
    d = v / "projects/t/features"
    assert r["status"] == "failed" and len(prompts) == 2
    assert not (d / "activity-sync.json").exists()
    assert "symbol not found" in (d / "activity-sync.trace-failed.json").read_text()


def test_118__budget_omits_oversize_files(tmp_path, monkeypatch):
    v, repo = _vault(tmp_path)
    prompts = []
    _fake(monkeypatch, [_good()], prompts)
    tg.trace("t", "activity-sync", v, repo, budget=90)
    assert "Files omitted for size: svc/reconcile.py" in prompts[0]


def test_118__llm_unset_exits_cleanly(tmp_path, monkeypatch, capsys):
    v, repo = _vault(tmp_path)
    monkeypatch.delenv("LOOKOUT_LLM", raising=False)
    rc = tg.main(["t", "activity-sync", "--vault", str(v), "--repo", str(repo)])
    assert rc == 0 and "skipped" in capsys.readouterr().out
    assert not (v / "projects/t/features").exists()
