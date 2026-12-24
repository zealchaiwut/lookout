import json
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
import capture  # noqa: E402

DATA = yaml.safe_load((ROOT / "targets.yaml").read_text())
FIX = json.loads((ROOT / "tests/fixtures/recorded_capture_responses.json").read_text())
PROJECTS = ["commander", "perf-coach", "viral-radar", "lookout"]


@pytest.mark.parametrize("p", PROJECTS)
def test_287__uat_block_has_url_start_page_samples(p):
    uat = DATA["targets"][p]["uat"]
    assert uat["base_url"].startswith("http://localhost:")
    assert uat["start_page"].startswith("/")
    assert "samples" in uat
    capture.check_allowed(DATA, DATA["targets"][p])  # not production, account ok


def test_287__perf_coach_uses_test_login_and_lookout_test():
    lg = DATA["targets"]["perf-coach"]["uat"]["login"]
    assert lg["test_login_path"] == "/auth/test-login"
    assert lg["account"] == "lookout-test"
    assert lg["token_env"] == "LOOKOUT_UAT_TOKEN"


def test_287__viral_radar_password_from_env():
    uat = DATA["targets"]["viral-radar"]["uat"]
    assert uat["login"]["password_env"] == "VR_AUTH_PASSWORD"
    auth = capture.resolve_auth("viral-radar", uat, env={"VR_AUTH_PASSWORD": "s3"})
    assert auth["http_credentials"] == {"username": "lookout-capture", "password": "s3"}
    assert "s3" not in auth["label"]
    assert capture.resolve_auth("viral-radar", uat, env={}, repo_root="/nonexistent")["state"] == "needs_login"


def test_287__perf_coach_token_login_uses_recorded_cookies():
    uat = DATA["targets"]["perf-coach"]["uat"]
    seen = {}

    def poster(url, token):
        seen.update(url=url, token=token)
        return [{"name": "session", "value": "x", "url": url}]
    a = capture.resolve_auth("perf-coach", uat, env={"LOOKOUT_UAT_TOKEN": "s3cr3t-val"}, poster=poster)
    assert a["state"] == "token" and seen["url"].endswith("/auth/test-login")
    assert "s3cr3t-val" not in json.dumps({k: v for k, v in a.items() if k != "cookies"})


def test_287__http_poster_sends_bearer_header(monkeypatch):
    import urllib.request
    got = {}

    class R:
        headers = type("H", (), {"get_all": lambda s, n: FIX["perf-coach"]["test_login"]["set_cookie"]})()
        def __enter__(s): return s
        def __exit__(s, *a): pass

    def fake_open(req, timeout=0):
        got["auth"] = req.get_header("Authorization")
        return R()
    monkeypatch.setattr(urllib.request, "urlopen", fake_open)
    cookies = capture.http_login_poster("http://localhost:9001/auth/test-login", "tok")
    assert got["auth"] == "Bearer tok" and cookies[0]["name"] == "session"


def test_287__docs_name_settings_without_secrets():
    t = (ROOT / "docs/lookout-uat-setup.md").read_text()
    for need in ("APP_ENV=uat", "LOOKOUT_UAT_TOKEN", "VR_AUTH_PASSWORD", "lookout-test"):
        assert need in t
