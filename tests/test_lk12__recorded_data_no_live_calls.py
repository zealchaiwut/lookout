"""LK-12 (#291): the tests use recorded data. No HTTP, GitHub or model call; no tool installed."""
import ast
import json
import socket
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "compare_code_graph_tools.py"
FIX = ROOT / "tests" / "fixtures" / "lk12"
BANNED = {"requests", "urllib", "urllib3", "http", "httpx", "socket", "subprocess", "anthropic", "openai",
          "aiohttp", "smtplib", "ftplib", "graphify", "code_review_graph"}


def _imports(path):
    out = set()
    for n in ast.walk(ast.parse(path.read_text())):
        if isinstance(n, ast.Import):
            out |= {a.name.split(".")[0] for a in n.names}
        elif isinstance(n, ast.ImportFrom) and n.module:
            out.add(n.module.split(".")[0])
    return out


def test_script_imports_no_network_process_or_model_module():
    assert not (_imports(SCRIPT) & BANNED)


def test_scoring_runs_with_the_network_blocked(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("network used")
    monkeypatch.setattr(socket, "socket", boom)
    monkeypatch.setattr(socket, "create_connection", boom)
    import importlib.util
    spec = importlib.util.spec_from_file_location("cmp_tools2", SCRIPT)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    out = m.render(json.loads((FIX / "questions.json").read_text()),
                   json.loads((FIX / "recorded_results.json").read_text()))
    assert "LK-12 scores" in out


def test_recorded_fixture_holds_no_secret_or_token():
    text = (FIX / "recorded_results.json").read_text() + (FIX / "questions.json").read_text()
    for needle in ("ghp_", "sk-ant", "Bearer ", "password", "api_key", "/Users/zeal-server"):
        assert needle not in text, needle


def test_every_tool_records_that_it_ran_with_no_network():
    r = json.loads((FIX / "recorded_results.json").read_text())
    for t, m in r["tools"].items():
        assert "network" in m and m["network"]
