"""#136: deterministic stages in lookout --all; zero tokens by default."""
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(REPO_ROOT))

import all_runner  # noqa: E402
import nightly_stages as ns  # noqa: E402


@pytest.fixture
def vault(tmp_path):
    (tmp_path / "projects" / "t" / "raw" / "2026-01-01").mkdir(parents=True)
    return tmp_path


def _patch_all(monkeypatch, calls, fail=()):
    def mk(name):
        def f(ctx):
            calls.append(name)
            if name in fail:
                raise RuntimeError("boom")
            return ns.OK, "fine"
        return f
    for n in list(ns._FUNCS):
        monkeypatch.setitem(ns._FUNCS, n, mk(n))


def test_136__default_runs_only_deterministic_zero_llm(vault, monkeypatch):
    calls = []
    _patch_all(monkeypatch, calls)
    res = ns.run_stages("t", vault, REPO_ROOT / "targets.yaml")
    assert calls == list(ns.DETERMINISTIC_STAGES)
    assert "catalog_naming" not in calls
    assert res["catalog_naming"]["status"] == ns.SKIPPED


def test_136__llm_stage_only_with_budget(vault, monkeypatch):
    calls = []
    _patch_all(monkeypatch, calls)
    ns.run_stages("t", vault, REPO_ROOT / "targets.yaml", llm_budget=3)
    assert "catalog_naming" in calls


def test_136__real_default_run_makes_no_llm_calls(vault, monkeypatch):
    import llm
    asked = []
    monkeypatch.setattr(llm, "ask", lambda *a, **k: asked.append(a) or "")
    res = ns.run_stages("t", vault, REPO_ROOT / "targets.yaml")
    assert asked == []
    assert set(res) == set(ns.DETERMINISTIC_STAGES) | set(ns.LLM_STAGES)
    assert not any(r["status"] == ns.ERROR and "LLM" in r["detail"] for r in res.values())
    assert res["catalog_naming"]["status"] == ns.SKIPPED


def test_136__failing_stage_does_not_stop_others(vault, monkeypatch):
    calls = []
    _patch_all(monkeypatch, calls, fail={"history"})
    res = ns.run_stages("t", vault, REPO_ROOT / "targets.yaml")
    assert res["history"]["status"] == ns.ERROR
    assert calls == list(ns.DETERMINISTIC_STAGES)
    assert res["map"]["status"] == ns.OK


def test_136__sweep_status_shows_stages_per_target():
    stages = {"history": {"status": "error", "detail": "boom"},
              "map": {"status": "ok", "detail": "map.html"}}
    st = all_runner._update_sweep_status({}, [("t", True, "ok")], "now", {"t": stages})
    assert st["targets"]["t"]["stages"] == stages
    md = all_runner._render_sweep_status(st)
    assert "| `t` | history | error | boom |" in md
    assert "| `t` | map | ok | map.html |" in md
