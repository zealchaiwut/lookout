"""#157: review follow-ups for #136 nightly stages."""
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(REPO_ROOT))

import all_runner  # noqa: E402
import nightly_stages as ns  # noqa: E402

ERR = {"history": {"status": "error", "detail": "boom"}}
OKS = {"map": {"status": "ok", "detail": "x"}}


def test_157__code_index_refreshes_every_run(tmp_path, monkeypatch):
    from extractors import registry
    snap = tmp_path / "projects" / "t" / "raw" / "2026-01-01"
    snap.mkdir(parents=True)
    (snap / "code_index.json").write_text("{}")
    calls = []
    monkeypatch.setattr(registry, "write_code_index", lambda r, o: calls.append(o))
    ctx = {"repo": tmp_path, "vault": tmp_path, "target": "t"}
    assert ns._stage_code_index(ctx)[0] == ns.OK
    assert calls == [snap]


def _run_cli(*args):
    return subprocess.run([sys.executable, str(REPO_ROOT / "bin" / "lookout"), *args],
                          capture_output=True, text=True, timeout=60)


def test_157__bad_llm_budget_clean_error():
    for bad in (["--all", "--llm-budget", "abc"], ["--all", "--llm-budget=x"],
                ["--all", "--llm-budget", "-3"], ["--all", "--llm-budget"]):
        r = _run_cli(*bad)
        assert r.returncode == 2
        assert "Traceback" not in r.stderr
        assert "--llm-budget" in r.stderr


def test_157__usage_mentions_llm_budget():
    r = _run_cli("")
    assert "--llm-budget" in r.stderr


def test_157__stage_failures_tracked_and_reported():
    st = all_runner._update_sweep_status({}, [("t", True, "")], "n1", {"t": ERR})
    assert st["targets"]["t"]["consecutive_stage_failures"] == 1
    assert "stages failing" not in all_runner._render_sweep_status(st)
    st = all_runner._update_sweep_status(st, [("t", True, "")], "n2", {"t": ERR})
    assert st["targets"]["t"]["consecutive_stage_failures"] == 2
    md = all_runner._render_sweep_status(st)
    assert "## Repeating failures" in md and "stages failing 2 runs" in md and "history" in md
    st = all_runner._update_sweep_status(st, [("t", True, "")], "n3", {"t": OKS})
    assert st["targets"]["t"]["consecutive_stage_failures"] == 0


def test_157__stage_error_sets_exit_flag(tmp_path, monkeypatch):
    monkeypatch.setattr(all_runner, "load_targets_from_yaml", lambda p: ["t"])
    monkeypatch.setattr(all_runner.derive_module, "derive_vault", lambda v: [])
    monkeypatch.setattr(all_runner.derive_module, "print_summary", lambda *a: None)
    monkeypatch.setattr(all_runner, "_commit_sweep_status", lambda *a, **k: None)

    def fake_one(target, *a, stage_log=None, **k):
        stage_log[target] = ERR
        return True, "ok"
    monkeypatch.setattr(all_runner, "run_one", fake_one)
    (tmp_path / "vault").mkdir()
    (tmp_path / "t.yaml").write_text("targets: {}\n")
    _, failed = all_runner.run_all(targets_yaml=tmp_path / "t.yaml",
                                   lint_script=tmp_path / "l", lock_path=tmp_path / "lock",
                                   repo_root=tmp_path)
    assert failed is True


def test_157__stale_stages_cleared_when_target_fails_early():
    st = all_runner._update_sweep_status({}, [("t", True, "")], "n1", {"t": ERR})
    st = all_runner._update_sweep_status(st, [("t", False, "gather failed")], "n2", {})
    e = st["targets"]["t"]
    assert "stages" not in e and "failed_stages" not in e
    assert "consecutive_stage_failures" not in e


def test_157__catalog_naming_detail_says_candidates(monkeypatch):
    import catalog_naming
    monkeypatch.setattr(catalog_naming, "name_target", lambda *a, **k: {"candidates": [1, 2]})
    _, d = ns._stage_catalog_naming({"vault": Path("."), "target": "t", "budget": 5})
    assert "2 candidates" in d and "named" not in d
