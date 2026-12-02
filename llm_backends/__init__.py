"""Pluggable LLM backends for llm.py.

Every backend implements:

    name: str
    available() -> bool
    complete(prompt, model_id, timeout) -> str   # raises BackendError on failure

`llm.ask` catches BackendError and falls back (to `fallback_backend`, then to
the caller's fallback string).
"""


class BackendError(Exception):
    """Raised by a backend when it cannot produce a completion."""


def get_backend(name: str):
    """Return a backend instance by name; BackendError if unknown/unavailable."""
    if name == "cli":
        from llm_backends import cli
        return cli.CliBackend()
    if name == "api":
        try:
            from llm_backends import openai_http as api
        except ImportError as exc:
            raise BackendError("api backend is not installed") from exc
        return api.ApiBackend()
    raise BackendError(f"unknown llm backend '{name}'")
