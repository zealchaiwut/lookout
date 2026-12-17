import json
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

REPO = Path(__file__).parent.parent
sys.path.insert(0, str(REPO))
import llm  # noqa: E402

YAML = """# top comment
contract_version: 1
llm:
  # which backend
  backend: cli   # trailing
  model: haiku
  api:
    base_url: http://x/v3
targets:
  a:
    local: ~/a
"""


@pytest.fixture(autouse=True)
def _clean(monkeypatch):
    monkeypatch.delenv("LOOKOUT_LLM_BACKEND", raising=False)
    llm.set_backend_override(None)
    yield
    llm.set_backend_override(None)


def _cfg(tmp_path, monkeypatch, text=YAML):
    p = tmp_path / "targets.yaml"
    p.write_text(text)
    monkeypatch.setenv("LOOKOUT_TARGETS_YAML", str(p))
    return p


def test_142__use_round_trips_byte_identical(tmp_path, monkeypatch):
    p = _cfg(tmp_path, monkeypatch)
    llm.use_backend("api")
    mid = p.read_text()
    assert "backend: api   # trailing" in mid
    assert mid.replace("backend: api", "backend: cli") == YAML
    llm.use_backend("cli")
    assert p.read_text() == YAML


def test_142__use_adds_block_when_absent(tmp_path, monkeypatch):
    p = _cfg(tmp_path, monkeypatch, "a: 1\n")
    llm.use_backend("api")
    assert p.read_text() == "a: 1\nllm:\n  backend: api\n"
    with pytest.raises(ValueError):
        llm.use_backend("proxy")


def test_142__status_no_network_key_unset(tmp_path, monkeypatch, capsys):
    _cfg(tmp_path, monkeypatch)
    llm.use_backend("api")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    import urllib.request
    monkeypatch.setattr(urllib.request, "urlopen",
                        lambda *a, **k: pytest.fail("network"))
    s = llm.status()
    assert s["backend"] == "api" and s["backend_source"] == "targets.yaml llm.backend"
    assert s["api_key_set"] == "no" and s["base_url"] == "http://x/v3"
    assert set(s["models"]) == {"haiku", "sonnet"}
    llm._print_status()
    assert "unset" in capsys.readouterr().out


def test_142__status_never_prints_key_value(tmp_path, monkeypatch, capsys):
    _cfg(tmp_path, monkeypatch)
    llm.use_backend("api")
    monkeypatch.setenv("OPENAI_API_KEY", "s3cret-value")
    llm._print_status()
    out = capsys.readouterr().out
    assert "s3cret-value" not in out and "api_key_set: yes" in out


def test_142__status_cli_and_sources(tmp_path, monkeypatch):
    _cfg(tmp_path, monkeypatch)
    assert llm.status()["backend_source"] == "targets.yaml llm.backend"
    monkeypatch.setenv("LOOKOUT_LLM_BACKEND", "api")
    assert llm.status()["backend_source"] == "env LOOKOUT_LLM_BACKEND"
    llm.set_backend_override("cli")
    assert llm.status()["backend_source"] == "--llm-backend override"
    assert llm.status()["models"]["haiku"] == "haiku"


def test_142__ping_reports_per_model(tmp_path, monkeypatch):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            if "sonnet" in body["model"]:
                self.send_response(400)
                self.end_headers()
                return
            out = json.dumps({"choices": [{"message": {"content": "pong"}}]}).encode()
            self.send_response(200)
            self.end_headers()
            self.wfile.write(out)

    srv = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        _cfg(tmp_path, monkeypatch,
             f"llm:\n  backend: api\n  api:\n    base_url: http://127.0.0.1:{srv.server_port}\n")
        monkeypatch.setenv("OPENAI_API_KEY", "k")
        res = {r["alias"]: r for r in llm.ping()}
    finally:
        srv.shutdown()
    assert res["haiku"]["ok"] and "latency_ms" in res["haiku"]
    assert not res["sonnet"]["ok"] and "400" in res["sonnet"]["error"]


def test_142__stats_per_backend(tmp_path, monkeypatch):
    _cfg(tmp_path, monkeypatch)
    monkeypatch.setenv("LOOKOUT_LLM", "1")
    monkeypatch.setattr(llm, "STATS", {"hits": 0, "misses": 0, "calls": 0, "failures": 0,
                                       "skipped": 0, "backend": "", "by_backend": {}})
    monkeypatch.setattr(llm.shutil, "which", lambda b: None)
    llm.ask("p", fallback="fb", cache_dir=tmp_path / "c")
    assert llm.STATS["backend"] == "cli"
    assert llm.STATS["by_backend"]["cli"]["failures"] == 1


def test_142__sweep_status_md_shows_backend(monkeypatch):
    import all_runner
    monkeypatch.setenv("LOOKOUT_LLM_BACKEND", "api")
    st = all_runner._update_sweep_status({}, [("a", True, "")], "now")
    assert st["llm_backend"] == "api"
    assert "LLM backend: `api`" in all_runner._render_sweep_status(st)


def test_142__bin_lookout_accepts_flag():
    src = (REPO / "bin" / "lookout").read_text()
    assert "--llm-backend" in src
