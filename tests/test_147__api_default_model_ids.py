import llm


def test_147__api_defaults_are_ica_ids():
    assert llm.DEFAULT_MODELS["api"] == {"haiku": "claude-haiku-4-5", "sonnet": "claude-sonnet-5-5"}


def test_147__resolve_defaults():
    assert llm.resolve_model_id("api", "haiku", {}) == "claude-haiku-4-5"
    assert llm.resolve_model_id("api", "sonnet", {}) == "claude-sonnet-5-5"


def test_147__overridable():
    cfg = {"models": {"api": {"haiku": "custom-h"}}}
    assert llm.resolve_model_id("api", "haiku", cfg) == "custom-h"
