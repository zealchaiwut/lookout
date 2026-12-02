"""#143: UAT harness reports metrics; default LOOKOUT_LLM-unset run spends zero tokens."""
import importlib.util
from pathlib import Path

import llm

REPO = Path(__file__).resolve().parent.parent


def _load():
    spec = importlib.util.spec_from_file_location("backend_uat", REPO / "scripts" / "backend_uat.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_table_has_required_columns():
    m = _load()
    out = m.table([{"backend": "cli", "calls": 3, "failures": 0, "median_s": 1.0,
                    "worst_s": 2.0, "http_404": 0, "size_guard_skips": 0}])
    for col in ("calls", "failures", "median_s", "worst_s", "http_404", "size_guard_skips"):
        assert col in out


def test_llm_unset_spends_zero_tokens(monkeypatch, tmp_path):
    monkeypatch.delenv("LOOKOUT_LLM", raising=False)
    called = []
    monkeypatch.setattr(llm, "_attempt", lambda *a, **k: called.append(1) or "x")
    assert llm.ask("hi", fallback="fb", cache_dir=tmp_path) == "fb"
    assert called == []
