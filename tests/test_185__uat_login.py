import io
import json
import os
import stat
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(REPO_ROOT))

import capture  # noqa: E402
import serve_site as ss  # noqa: E402

INDEX = {"screens": [{"screen": "frontend/pages/home.html"}]}
TOKEN = "s3cret-token-value"


def _yaml(tmp_path):
    uat = {"base_url": "http://localhost:3000", "routes": "auto", "pages_root": "frontend/pages",
           "login": {"token_env": "LOOKOUT_UAT_TOKEN", "test_login_path": "/auth/test-login",
                     "session": "vault/.auth/perf-coach.json"}}
    p = tmp_path / "targets.yaml"
    p.write_text(yaml.safe_dump({"targets": {"perf-coach": {"uat": uat}}}))
    return p


def _session(root, expires=4102444800):
    f = root / "vault/.auth/perf-coach.json"
    f.parent.mkdir(parents=True)
    f.write_text(json.dumps({"cookies": [{"name": "s", "value": "v", "expires": expires}]}))
    return f


def _run(tmp_path, shooter, env=None, poster=None):
    return capture.capture("perf-coach", tmp_path / "v", _yaml(tmp_path), shooter, INDEX,
                           env=env or {}, poster=poster, repo_root=tmp_path)


def ok_shooter(url, w, h, auth=None):
    return b"png"


def test_185__token_capture_no_browser_and_not_leaked(tmp_path, capsys):
    posted = []

    def poster(url, token):
        posted.append((url, token))
        return [{"name": "sid", "value": "c", "url": url}]
    seen = []

    def shooter(url, w, h, auth=None):
        seen.append(auth)
        return b"png"
    out, entries = _run(tmp_path, shooter, {"LOOKOUT_UAT_TOKEN": TOKEN}, poster)
    assert posted == [("http://localhost:3000/auth/test-login", TOKEN)]
    assert all(e["status"] == "captured" for e in entries)
    assert entries[0]["sign_in"]["state"] == "token"
    assert seen[0]["cookies"] and "storage_state" not in seen[0]
    assert TOKEN not in (out / "screens.json").read_text()
    cap = capsys.readouterr()
    assert TOKEN not in cap.out + cap.err


def test_185__session_works_then_session_expired(tmp_path):
    _session(tmp_path)
    out, entries = _run(tmp_path, ok_shooter)
    assert all(e["status"] == "captured" for e in entries)
    assert entries[0]["sign_in"]["state"] == "session" and entries[0]["sign_in"]["expires"]

    def expired(url, w, h, auth=None):
        raise capture.SessionExpired("redirected")
    _, entries = _run(tmp_path, expired)
    assert {e["status"] for e in entries} == {"session_expired"}


def test_185__neither_reports_needs_login_without_raising(tmp_path):
    calls = []
    _, entries = _run(tmp_path, lambda *a, **k: calls.append(1) or b"x")
    assert calls == []
    assert {e["status"] for e in entries} == {"needs_login"}
    assert entries[0]["sign_in"]["label"] == "needs login"


def test_185__token_env_only_named_var_read(tmp_path):
    # another env var holding a token must not be used
    _, entries = _run(tmp_path, ok_shooter, {"OTHER_TOKEN": TOKEN})
    assert entries[0]["status"] == "needs_login"


def test_185__signin_state_for_panel(tmp_path):
    y = _yaml(tmp_path)
    assert capture.signin_state("perf-coach", y, {}, tmp_path)["state"] == "needs_login"
    _session(tmp_path)
    assert capture.signin_state("perf-coach", y, {}, tmp_path)["state"] == "session"
    s = capture.signin_state("perf-coach", y, {"LOOKOUT_UAT_TOKEN": "x"}, tmp_path)
    assert s["state"] == "token"


def test_185__login_saves_state_mode_600(tmp_path):
    state = {"cookies": [{"name": "a", "value": "b"}], "origins": []}
    f = capture.login("perf-coach", _yaml(tmp_path), tmp_path, runner=lambda *a: state)
    assert f == tmp_path / "vault/.auth/perf-coach.json"
    assert stat.S_IMODE(f.stat().st_mode) == 0o600
    assert json.loads(f.read_text()) == state


def test_185__login_window_closed_without_session_saves_nothing(tmp_path):
    with pytest.raises(capture.LoginFailed):
        capture.login("perf-coach", _yaml(tmp_path), tmp_path,
                      runner=lambda *a: {"cookies": [], "origins": []})
    assert not (tmp_path / "vault/.auth/perf-coach.json").exists()


def test_185__auth_dir_gitignored():
    r = subprocess.run(["git", "check-ignore", "vault/.auth/perf-coach.json"],
                       cwd=REPO_ROOT, capture_output=True)
    assert r.returncode == 0


def test_185__auth_not_in_site_output():
    assert not any(".auth" in str(p) for p in (REPO_ROOT / "site").rglob("*")) if (REPO_ROOT / "site").exists() else True


def _post(path, client="127.0.0.1", host="localhost:8899"):
    class H(ss.Handler):
        def __init__(self):
            self.client_address = (client, 1)
            self.path = path
            self.headers = {"Host": host, "Content-Length": "0"}
            self.rfile = io.BytesIO(b"")
            self.wfile = io.BytesIO()
            self.sent = []
        def send_response(self, code, *a): self.sent.append(code)
        def send_header(self, *a): pass
        def end_headers(self): pass
    H.valid_targets = ["perf-coach"]
    h = H()
    h.do_POST()
    return h.sent[0]


def test_185__post_login_localhost_only(monkeypatch):
    started = []
    monkeypatch.setattr(capture, "login", lambda p, *a, **k: started.append(p))
    assert _post("/login/perf-coach", client="10.0.0.5") == 403
    assert _post("/login/perf-coach", host="evil.com") == 403
    assert _post("/login/nope") == 404
    assert _post("/login/perf-coach") == 202
    import time
    for _ in range(50):
        if started:
            break
        time.sleep(0.02)
    assert started == ["perf-coach"]
