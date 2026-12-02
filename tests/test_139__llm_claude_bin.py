import subprocess
import llm


def _run(monkeypatch, tmp_path, env):
    for k in ("LOOKOUT_CLAUDE_BIN", "COMMANDER_CLAUDE_BIN"):
        monkeypatch.delenv(k, raising=False)
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setenv("LOOKOUT_LLM", "1")
    monkeypatch.setattr(llm.shutil, "which", lambda n: "/x/" + n)
    seen = {}

    def fake(argv, **kw):
        seen["argv"] = argv
        return subprocess.CompletedProcess(argv, 0, stdout="ok", stderr="")
    monkeypatch.setattr(llm.subprocess, "run", fake)
    llm.ask("p", fallback="fb", cache_dir=tmp_path)
    return seen["argv"]


def test_lookout_bin(monkeypatch, tmp_path):
    assert _run(monkeypatch, tmp_path, {"LOOKOUT_CLAUDE_BIN": "claude-ica"})[0] == "claude-ica"


def test_commander_bin(monkeypatch, tmp_path):
    assert _run(monkeypatch, tmp_path, {"COMMANDER_CLAUDE_BIN": "cmd-bin"})[0] == "cmd-bin"


def test_lookout_wins(monkeypatch, tmp_path):
    argv = _run(monkeypatch, tmp_path, {"LOOKOUT_CLAUDE_BIN": "a", "COMMANDER_CLAUDE_BIN": "b"})
    assert argv[0] == "a"


def test_default(monkeypatch, tmp_path):
    assert _run(monkeypatch, tmp_path, {})[0] == "claude"


def test_unknown_binary_unavailable(monkeypatch, tmp_path):
    monkeypatch.setenv("LOOKOUT_CLAUDE_BIN", "no-such-bin-xyz")
    monkeypatch.setenv("LOOKOUT_LLM", "1")
    assert llm.available() is False
    assert llm.ask("p", fallback="fb", cache_dir=tmp_path) == "fb"
