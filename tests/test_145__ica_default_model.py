"""#145 item 5: claude-ica gets an ICA-served default model."""
import llm


def test_default_model_haiku_for_plain_claude(monkeypatch):
    monkeypatch.delenv("LOOKOUT_CLAUDE_BIN", raising=False)
    monkeypatch.delenv("COMMANDER_CLAUDE_BIN", raising=False)
    assert llm.default_model() == "haiku"


def test_default_model_sonnet_for_claude_ica(monkeypatch):
    monkeypatch.setenv("LOOKOUT_CLAUDE_BIN", "/opt/bin/claude-ica")
    assert llm.default_model() == "claude-sonnet-5-5"


def test_ask_uses_ica_default_when_unconfigured(monkeypatch, tmp_path):
    monkeypatch.setenv("LOOKOUT_LLM", "1")
    monkeypatch.setenv("LOOKOUT_CLAUDE_BIN", "claude-ica")
    monkeypatch.delenv("LOOKOUT_LLM_MODEL", raising=False)
    monkeypatch.delenv("LOOKOUT_LLM_BACKEND", raising=False)
    monkeypatch.setattr(llm, "load_config", lambda *a, **k: {})
    monkeypatch.setattr(llm, "_backend_override", None)
    seen = {}

    def fake_attempt(name, prompt, alias, *a, **k):
        seen["alias"] = alias
        return "ok"

    monkeypatch.setattr(llm, "_attempt", fake_attempt)
    assert llm.ask("hi", fallback="fb", cache_dir=tmp_path) == "ok"
    assert seen["alias"] == "claude-sonnet-5-5"


def test_explicit_model_env_wins(monkeypatch, tmp_path):
    monkeypatch.setenv("LOOKOUT_LLM", "1")
    monkeypatch.setenv("LOOKOUT_CLAUDE_BIN", "claude-ica")
    monkeypatch.setenv("LOOKOUT_LLM_MODEL", "other")
    monkeypatch.setattr(llm, "load_config", lambda *a, **k: {})
    seen = {}
    monkeypatch.setattr(llm, "_attempt", lambda n, p, alias, *a, **k: seen.setdefault("a", alias) or "x")
    llm.ask("hi", fallback="fb", cache_dir=tmp_path)
    assert seen["a"] == "other"
