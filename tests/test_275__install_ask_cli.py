import json
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

import lookout_cli as cli

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def vault(tmp_path, monkeypatch):
    v = tmp_path / "vault"
    p = v / "projects" / "demo"
    (p / "features").mkdir(parents=True)
    (p / "features.yaml").write_text(yaml.safe_dump({"features": [
        {"id": "sync", "label": "Activity sync", "status": "confirmed", "entry_points": []}]}))
    (p / "features" / "sync.json").write_text(json.dumps({
        "commit_sha": "abc123", "title": "Sync", "summary": "syncs activities", "entry_points": ["a"],
        "nodes": [{"id": "a", "type": "python", "title": "run", "symbol": "run_sync", "file": "svc.py",
                   "line_start": 1, "line_end": 2, "runtime": "render", "summary": "x"}], "edges": []}))
    monkeypatch.setenv("LOOKOUT_VAULT", str(v))
    monkeypatch.setenv("LOOKOUT_TARGETS", str(tmp_path / "none.yaml"))
    return v


def test_install_prints_command_snippet_and_hook(vault, capsys):
    assert cli.main(["mcp", "install", "demo"]) == 0
    out = capsys.readouterr().out
    assert "claude mcp add lookout --" in out and "lookout_mcp.py" in out
    for tool in ("find_feature", "feature_context", "impact", "refresh"):
        assert tool in out
    assert "resync --fast demo" in out and "post-commit" in out


def test_install_does_not_touch_any_repo(vault, tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    before = sorted(tmp_path.rglob("*"))
    cli.main(["mcp", "install", "demo"])
    assert sorted(tmp_path.rglob("*")) == before


def test_install_unknown_project_errors(vault, capsys):
    assert cli.main(["mcp", "install", "nope"]) == 1
    assert "unknown project" in capsys.readouterr().err


def test_ask_find_context_impact(vault, capsys):
    assert cli.main(["ask", "find", "demo", "activity", "sync"]) == 0
    assert "sync" in capsys.readouterr().out
    assert cli.main(["ask", "context", "demo", "sync"]) == 0
    assert "svc.py:1" in capsys.readouterr().out
    assert cli.main(["ask", "impact", "demo", "svc.py"]) == 0
    assert "sync" in capsys.readouterr().out


def test_ask_trace_and_decisions_run(vault, capsys):
    assert cli.main(["ask", "trace", "demo", "sync fails"]) == 0
    assert cli.main(["ask", "decisions", "demo", "sync"]) == 0


def test_ask_context_honours_budget(vault, capsys):
    cli.main(["ask", "context", "demo", "sync", "--budget", "50"])
    assert len(capsys.readouterr().out) < 50 * 4 + 400


def test_ask_for_text_finds_then_prints_top_pack(vault, tmp_path, capsys):
    body = tmp_path / "issue.md"
    body.write_text("Activity sync drops runs after reconcile")
    assert cli.main(["ask", "for-text", "demo", str(body)]) == 0
    out = capsys.readouterr().out
    assert "sync" in out and "svc.py:1" in out


def test_ask_for_text_reads_stdin(vault, capsys, monkeypatch):
    import io
    monkeypatch.setattr(sys, "stdin", io.StringIO("activity sync"))
    assert cli.main(["ask", "for-text", "demo"]) == 0
    assert "svc.py:1" in capsys.readouterr().out


def test_ask_bad_usage_exits_2(vault, capsys):
    assert cli.main(["ask", "find", "demo"]) == 2
    assert cli.main(["ask", "bogus", "demo", "x"]) == 2
    assert cli.main(["ask", "context", "demo", "sync", "--budget", "x"]) == 2


def test_bin_lookout_dispatches_ask(vault):
    r = subprocess.run([sys.executable, str(ROOT / "bin" / "lookout"), "ask", "find", "demo", "sync"],
                       capture_output=True, text=True, cwd=ROOT)
    assert r.returncode == 0 and "sync" in r.stdout
