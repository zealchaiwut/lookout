import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import nightly_stages as ns
import capture

YAML = """targets:
  perf-coach:
    local: {local}
    uat:
      base_url: http://localhost:9999
      login: {{token_env: PC_TOK, test_login_path: /t, session: {sess}}}
  plain:
    local: {local}
"""


def _ctx(tmp_path):
    y = tmp_path / "t.yaml"
    y.write_text(YAML.format(local=tmp_path, sess=tmp_path / "none.json"))
    return y


def _run(tmp_path, target, monkeypatch, entries=None):
    y = _ctx(tmp_path)
    calls = []

    def fake(t, vault=None, targets_yaml=None, **kw):
        calls.append(t)
        return tmp_path, entries or [{"status": "captured"}]
    monkeypatch.setattr(capture, "capture", fake)
    ctx = {"target": target, "vault": tmp_path, "targets_yaml": y, "repo": None, "budget": 0}
    return ns._stage_capture(ctx), calls


def test_190__token_set_captures(tmp_path, monkeypatch):
    monkeypatch.setenv("PC_TOK", "x")
    (st, d), calls = _run(tmp_path, "perf-coach", monkeypatch)
    assert st == ns.OK and calls == ["perf-coach"]


def test_190__no_token_no_session_skipped(tmp_path, monkeypatch):
    monkeypatch.delenv("PC_TOK", raising=False)
    (st, d), calls = _run(tmp_path, "perf-coach", monkeypatch)
    assert st == ns.SKIPPED and d == "skipped: needs login" and calls == []


def test_190__no_uat_skipped(tmp_path, monkeypatch):
    (st, d), calls = _run(tmp_path, "plain", monkeypatch)
    assert st == ns.SKIPPED and calls == []


def test_190__expired_session_skipped(tmp_path, monkeypatch):
    monkeypatch.setenv("PC_TOK", "x")
    (st, d), _ = _run(tmp_path, "perf-coach", monkeypatch,
                      [{"status": "session_expired"}])
    assert st == ns.SKIPPED


def test_190__capture_stage_in_run_and_no_llm(tmp_path, monkeypatch):
    assert "capture" in ns.DETERMINISTIC_STAGES
    assert "capture" not in ns.LLM_STAGES
    monkeypatch.delenv("PC_TOK", raising=False)
    monkeypatch.setattr(ns, "_FUNCS", {**ns._FUNCS, **{k: (lambda c: (ns.OK, "")) for k in ns.DETERMINISTIC_STAGES if k != "capture"}})
    res = ns.run_stages("perf-coach", tmp_path, _ctx(tmp_path), llm_budget=0)
    assert res["capture"]["detail"] == "skipped: needs login"
    assert res["catalog_naming"]["status"] == ns.SKIPPED
