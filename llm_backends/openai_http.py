"""api backend: direct OpenAI-compatible calls (ICA v3) over urllib.

POST {base_url}/chat/completions with a Bearer token read from the env var named
by `api_key_env`. Never sends a `thinking` field, never reads the Anthropic key env var.
Config comes from the `llm.api` block of targets.yaml (see llm.DEFAULT_API).
"""
import json
import sys
import threading
import time
import urllib.error
import urllib.request

from llm_backends import BackendError

DEFAULT_MAX_TOKENS = 4096
DEFAULT_MAX_PROMPT_TOKENS = 60000
DEFAULT_MAX_CONCURRENT = 2
DEFAULT_TIMEOUT = 200
RETRY_STATUSES = (404, 408, 429)
RETRY_BACKOFF = 1.0
FORBIDDEN_KEY_ENV = "ANTHROPIC_API_KEY"

_sem_lock = threading.Lock()
_semaphores: dict[int, threading.BoundedSemaphore] = {}


def _semaphore(limit: int) -> threading.BoundedSemaphore:
    """Process-wide semaphore (one per distinct limit value)."""
    with _sem_lock:
        if limit not in _semaphores:
            _semaphores[limit] = threading.BoundedSemaphore(limit)
        return _semaphores[limit]


def _int(value, default: int) -> int:
    try:
        n = int(value)
        return n if n > 0 else default
    except (TypeError, ValueError):
        return default


def _log(msg: str) -> None:
    print(f"llm: api: {msg}", file=sys.stderr)


def key_is_set(env_name: str) -> bool:
    """Whether the named key env var is non-empty (never exposes the value)."""
    import os
    return bool(env_name and env_name != FORBIDDEN_KEY_ENV
                and os.environ.get(env_name, "").strip())


class ApiBackend:
    name = "api"

    def __init__(self, config: dict | None = None):
        self._config = config

    def _settings(self) -> dict:
        import llm  # lazy: llm imports this package
        if self._config is not None:
            cfg = self._config
        else:
            block = llm.load_config().get("api")
            cfg = block if isinstance(block, dict) else {}
        merged = dict(llm.DEFAULT_API)
        merged.update({k: v for k, v in cfg.items() if v is not None})
        return merged

    def available(self) -> bool:
        return True  # key presence is reported by complete(), with a log line

    def complete(self, prompt: str, model_id: str, timeout: int | None = None) -> str:
        import os
        s = self._settings()
        env_name = str(s.get("api_key_env") or "").strip()
        if not env_name or env_name == FORBIDDEN_KEY_ENV:
            raise BackendError(f"api_key_env '{env_name}' is not allowed")
        key = os.environ.get(env_name, "").strip()
        if not key:
            raise BackendError(f"api key env var {env_name} is not set")

        max_prompt = _int(s.get("max_prompt_tokens"), DEFAULT_MAX_PROMPT_TOKENS)
        est = len(prompt) // 4
        if est > max_prompt:
            raise BackendError(
                f"prompt too large (~{est} tokens > max_prompt_tokens {max_prompt}); not sent")

        timeout = _int(timeout if timeout is not None else s.get("timeout"), DEFAULT_TIMEOUT)
        url = str(s["base_url"]).rstrip("/") + "/chat/completions"
        body = json.dumps({
            "model": model_id,
            "max_tokens": _int(s.get("max_tokens"), DEFAULT_MAX_TOKENS),
            "messages": [{"role": "user", "content": prompt}],
        }).encode("utf-8")

        with _semaphore(_int(s.get("max_concurrent"), DEFAULT_MAX_CONCURRENT)):
            for attempt in (1, 2):
                try:
                    return self._post(url, body, key, timeout)
                except _Retryable as exc:
                    if attempt == 2:
                        raise BackendError(f"HTTP {exc.status} after retry") from None
                    _log(f"HTTP {exc.status}, retrying once")
                    time.sleep(RETRY_BACKOFF)
        raise BackendError("unreachable")  # pragma: no cover

    @staticmethod
    def _post(url: str, body: bytes, key: str, timeout: int) -> str:
        req = urllib.request.Request(url, data=body, method="POST", headers={
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
        })
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read()
        except urllib.error.HTTPError as exc:
            if exc.code in RETRY_STATUSES or exc.code >= 500:
                raise _Retryable(exc.code)
            raise BackendError(f"HTTP {exc.code}")
        except (urllib.error.URLError, OSError) as exc:  # includes timeouts
            raise BackendError(f"request failed ({type(exc).__name__}: {exc})")
        try:
            text = json.loads(raw)["choices"][0]["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError):
            raise BackendError("malformed response")
        text = (text or "").strip() if isinstance(text, str) else ""
        if not text:
            raise BackendError("empty response")
        return text


class _Retryable(Exception):
    def __init__(self, status: int):
        self.status = status
