import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

import llm
from llm_backends import BackendError, get_backend
from llm_backends.openai_http import ApiBackend
import llm_backends.openai_http as oh


class Fake:
    def __init__(self, statuses=(200,), delay=0.0):
        self.statuses = list(statuses)
        self.delay = delay
        self.requests = []
        self.active = 0
        self.peak = 0
        self.lock = threading.Lock()
        fake = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_POST(self):
                n = int(self.headers.get("Content-Length", 0))
                body = json.loads(self.rfile.read(n))
                with fake.lock:
                    fake.requests.append((self.path, dict(self.headers), body))
                    fake.active += 1
                    fake.peak = max(fake.peak, fake.active)
                    status = fake.statuses.pop(0) if len(fake.statuses) > 1 else fake.statuses[0]
                time.sleep(fake.delay)
                try:
                    payload = json.dumps({"choices": [{"message": {"content": "hello"}}]}
                                         if status == 200 else {"error": "x"}).encode()
                    self.send_response(status)
                    self.send_header("Content-Length", str(len(payload)))
                    self.end_headers()
                    self.wfile.write(payload)
                except OSError:
                    pass
                finally:
                    with fake.lock:
                        fake.active -= 1

        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.srv.server_port}"

    def close(self):
        self.srv.shutdown()


@pytest.fixture
def mk(monkeypatch):
    monkeypatch.setenv("ICA_TEST_KEY", "sekret-value")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "anthropic-secret")
    monkeypatch.setattr(oh, "RETRY_BACKOFF", 0.01)
    fakes = []

    def make(statuses=(200,), delay=0.0, **cfg):
        f = Fake(statuses, delay)
        fakes.append(f)
        c = {"base_url": f.url, "api_key_env": "ICA_TEST_KEY"}
        c.update(cfg)
        return f, ApiBackend(c)
    yield make
    for f in fakes:
        f.close()


def test_request_shape(mk):
    f, b = mk(max_tokens=77)
    assert b.complete("hi", "global/model-x", 5) == "hello"
    path, headers, body = f.requests[0]
    assert path == "/chat/completions"
    assert headers["Authorization"] == "Bearer sekret-value"
    assert body["model"] == "global/model-x" and body["max_tokens"] == 77
    assert body["messages"] == [{"role": "user", "content": "hi"}]
    assert "thinking" not in body


def test_no_anthropic_key_sent(mk):
    f, b = mk()
    b.complete("hi", "m", 5)
    assert "anthropic-secret" not in json.dumps(f.requests[0][1])
    with pytest.raises(BackendError):
        ApiBackend({"api_key_env": "ANTHROPIC_API_KEY", "base_url": f.url}).complete("hi", "m", 5)
    assert len(f.requests) == 1


def test_retry_once_on_404(mk):
    f, b = mk(statuses=(404, 200))
    assert b.complete("hi", "m", 5) == "hello"
    assert len(f.requests) == 2


def test_two_5xx_fall_back(mk):
    f, b = mk(statuses=(503, 500))
    with pytest.raises(BackendError):
        b.complete("hi", "m", 5)
    assert len(f.requests) == 2


def test_timeout(mk):
    f, b = mk(delay=1.5)
    with pytest.raises(BackendError):
        b.complete("hi", "m", 1)


def test_concurrency_limit(mk):
    f, b = mk(delay=0.3, max_concurrent=3)
    ts = [threading.Thread(target=b.complete, args=("hi", "m", 5)) for _ in range(4)]
    [t.start() for t in ts]
    time.sleep(0.15)
    assert f.peak == 3 and len(f.requests) == 3  # fourth waits
    [t.join() for t in ts]
    assert len(f.requests) == 4 and f.peak == 3


def test_missing_key_names_variable_not_value(mk, monkeypatch, capsys):
    f, b = mk(api_key_env="NOPE_KEY_VAR")
    monkeypatch.delenv("NOPE_KEY_VAR", raising=False)
    with pytest.raises(BackendError) as e:
        b.complete("hi", "m", 5)
    assert "NOPE_KEY_VAR" in str(e.value) and not f.requests


def test_oversized_prompt_never_sent(mk):
    f, b = mk(max_prompt_tokens=10)
    with pytest.raises(BackendError):
        b.complete("x" * 100, "m", 5)
    assert not f.requests
    b.complete("x" * 40, "m", 5)  # exactly 10 tokens is allowed
    assert len(f.requests) == 1


def test_default_oversize_limit(mk):
    f, b = mk()
    with pytest.raises(BackendError):
        b.complete("x" * (60001 * 4), "m", 5)
    assert not f.requests


def test_get_backend_and_ask_fallback(mk, monkeypatch, tmp_path):
    assert isinstance(get_backend("api"), ApiBackend)
    f, b = mk(statuses=(500,))
    monkeypatch.setattr(llm, "get_backend", lambda name: b)
    monkeypatch.setenv("LOOKOUT_LLM", "1")
    monkeypatch.setenv("LOOKOUT_LLM_BACKEND", "api")
    out = llm.ask("hi", fallback="FB", cache_dir=tmp_path, timeout=5)
    assert out == "FB"
