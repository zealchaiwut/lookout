import subprocess
import pytest
import llm
import llm_backends
from llm_backends import BackendError


class Fake:
    def __init__(self, name, text=None, fail=False):
        self.name, self.text, self.fail, self.calls = name, text or name + "-answer", fail, []

    def available(self):
        return True

    def complete(self, prompt, model_id, timeout):
        self.calls.append((prompt, model_id, timeout))
        if self.fail:
            raise BackendError("boom")
        return self.text


@pytest.fixture
def env(monkeypatch, tmp_path):
    monkeypatch.setenv("LOOKOUT_LLM", "1")
    for k in ("LOOKOUT_LLM_BACKEND", "LOOKOUT_LLM_MODEL", "LOOKOUT_LLM_TIMEOUT",
              "LOOKOUT_CLAUDE_BIN", "COMMANDER_CLAUDE_BIN"):
        monkeypatch.delenv(k, raising=False)
    cfg = tmp_path / "t.yaml"
    monkeypatch.setenv("LOOKOUT_TARGETS_YAML", str(cfg))
    llm.set_backend_override(None)
    fakes = {"cli": Fake("cli"), "api": Fake("api")}
    monkeypatch.setattr(llm, "get_backend", lambda n: fakes[n])
    yield fakes, cfg, tmp_path / "cache"
    llm.set_backend_override(None)


def ask(cache):
    return llm.ask("p", fallback="fb", cache_dir=cache)


def test_default_is_cli_without_llm_block(env):
    fakes, cfg, cache = env
    cfg.write_text("targets: {}\n")
    assert ask(cache) == "cli-answer"
    assert fakes["cli"].calls[0][1] == "haiku" and not fakes["api"].calls


def test_cli_cache_key_unchanged():
    import hashlib
    assert llm._cache_key("haiku", "p") == hashlib.sha256(b"haiku\np").hexdigest()


def test_resolution_order(env, monkeypatch):
    fakes, cfg, cache = env
    cfg.write_text("llm:\n  backend: api\n")
    assert llm.resolve_backend() == "api"
    monkeypatch.setenv("LOOKOUT_LLM_BACKEND", "cli")
    assert llm.resolve_backend() == "cli"
    llm.set_backend_override("api")
    assert llm.resolve_backend() == "api"


def test_api_model_ids_and_override_of_models(env):
    fakes, cfg, cache = env
    cfg.write_text("llm:\n  backend: api\n  model: sonnet\n  models:\n    api:\n      sonnet: claude-sonnet-5-5\n")
    ask(cache)
    assert fakes["api"].calls[0][1] == "claude-sonnet-5-5"
    assert llm.resolve_model_id("api", "haiku", {}) == "global/anthropic.claude-haiku-4-5-20251001-v1:0"


def test_cache_not_shared_between_backends(env, monkeypatch):
    fakes, cfg, cache = env
    cfg.write_text("targets: {}\n")
    assert ask(cache) == "cli-answer"
    monkeypatch.setenv("LOOKOUT_LLM_BACKEND", "api")
    assert ask(cache) == "api-answer"
    monkeypatch.delenv("LOOKOUT_LLM_BACKEND")
    assert ask(cache) == "cli-answer" and len(fakes["cli"].calls) == 1


def test_fallback_backend_called_once(env):
    fakes, cfg, cache = env
    fakes["api"].fail = True
    cfg.write_text("llm:\n  backend: api\n  fallback_backend: cli\n")
    assert ask(cache) == "cli-answer"
    assert len(fakes["api"].calls) == 1 and len(fakes["cli"].calls) == 1


def test_both_fail_returns_caller_fallback(env):
    fakes, cfg, cache = env
    fakes["api"].fail = fakes["cli"].fail = True
    cfg.write_text("llm:\n  backend: api\n  fallback_backend: cli\n")
    assert ask(cache) == "fb" and len(fakes["cli"].calls) == 1


def test_unknown_backend_is_not_fatal(monkeypatch, tmp_path):
    monkeypatch.setenv("LOOKOUT_LLM", "1")
    monkeypatch.setenv("LOOKOUT_LLM_BACKEND", "nope")
    assert llm.ask("p", fallback="fb", cache_dir=tmp_path) == "fb"


def test_cli_backend_runs_claude(monkeypatch):
    monkeypatch.setenv("LOOKOUT_CLAUDE_BIN", "claude-ica")
    monkeypatch.setattr("shutil.which", lambda n: "/x/" + n)
    seen = {}

    def fake(argv, **kw):
        seen["argv"] = argv
        return subprocess.CompletedProcess(argv, 0, stdout=" hi \n", stderr="")
    monkeypatch.setattr(subprocess, "run", fake)
    assert llm_backends.get_backend("cli").complete("p", "haiku", 5) == "hi"
    assert seen["argv"] == ["claude-ica", "-p", "p", "--model", "haiku"]


def test_cli_flag_extraction():
    import importlib.machinery, importlib.util
    loader = importlib.machinery.SourceFileLoader("lookout_bin", "bin/lookout")
    spec = importlib.util.spec_from_loader("lookout_bin", loader)
    m = importlib.util.module_from_spec(spec)
    loader.exec_module(m)
    argv = ["lookout", "--llm-backend", "api", "crux"]
    assert m._extract_llm_backend(argv) == "api" and argv == ["lookout", "crux"]
