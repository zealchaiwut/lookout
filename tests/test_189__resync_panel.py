"""Issue #189 — Resync panel with live progress."""
import io
import json
import re
import sys
import threading
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import project_home  # noqa: E402
import render_site as rs  # noqa: E402
import resync  # noqa: E402
import serve_site as ss  # noqa: E402

LABELS = ["Pull latest code", "Read the code index", "Features and graphs",
          "Capture screens from UAT", "Diagrams", "Wiki and findings", "Build the site"]


@pytest.fixture(autouse=True)
def _clean():
    resync.reset()
    yield
    resync.reset()


@pytest.fixture
def vault(tmp_path):
    for p in ("alpha", "beta"):
        snap = tmp_path / "v" / "projects" / p / "raw" / "2026-05-01T10:00:00Z"
        snap.mkdir(parents=True)
        (snap / "manifest.json").write_text(json.dumps({"timestamp": "2026-05-01T10:00:00Z", "sources": {}}))
    return tmp_path / "v"


def _ok(note=""):
    return lambda ctx: (resync.DONE, note)


def _runners(**over):
    r = {k: _ok() for k, _ in resync.STEPS}
    r.update(over)
    return r


def test_189__steps_in_order_with_labels():
    assert [l for _, l in resync.STEPS] == LABELS


def test_189__panel_has_scope_options_start_and_steps(tmp_path):
    v = tmp_path / "v"
    (v / "projects" / "alpha").mkdir(parents=True)
    ty = tmp_path / "t.yaml"
    ty.write_text("snapshot_branch: main\ntargets:\n  alpha: {}\n  beta: {}\n")
    out = tmp_path / "o"
    rs.generate_site(v, out, targets_yaml=ty)
    t = (out / "alpha" / "index.html").read_text()
    panel = re.search(r'<div class="resync-panel".*?</form>', t, re.S).group(0)
    assert "alpha only" in panel and "about 2 min" in panel and "All 2 projects" in panel
    for txt in ("Capture screens from UAT", "Desktop and phone sizes", "Log in to UAT", "Run LLM steps", "Start resync"):
        assert txt in panel
    assert re.search(r'name="llm"[^>]*>', panel) and "checked" not in re.search(r'name="llm"[^>]*>', panel).group(0)
    for l in LABELS:
        assert l in panel
    assert (out / "resync.html").is_file() and "rs-form" in (out / "resync.html").read_text()


def test_189__no_js_form_posts(tmp_path):
    out = tmp_path / "o"
    v = tmp_path / "v"
    (v / "projects" / "alpha").mkdir(parents=True)
    ty = tmp_path / "t.yaml"
    ty.write_text("snapshot_branch: main\ntargets:\n  alpha: {}\n")
    rs.generate_site(v, out, targets_yaml=ty)
    assert '<form class="rs-form" method="post" action="/resync/alpha"' in (out / "resync.html").read_text()


def test_189__progress_per_step_and_site_built_last(vault, tmp_path):
    seen = []

    def spy(key):
        def fn(ctx):
            seen.append((key, [s["state"] for s in resync.status()["steps"]]))
            return resync.DONE, "x"
        return fn
    st = resync.run(["alpha"], {}, vault, tmp_path / "o", runners={k: spy(k) for k, _ in resync.STEPS})
    assert [k for k, _ in seen] == [k for k, _ in resync.STEPS]
    assert seen[3][1][:3] == ["done"] * 3 and seen[3][1][3] == "running" and seen[3][1][4] == "pending"
    assert st["running"] is False and all(s["state"] == "done" for s in st["steps"])


def test_189__capture_progress_note(vault, tmp_path):
    def cap(ctx):
        ctx["progress"](14, 22)
        assert resync.status()["steps"][3]["note"] == "14 of 22 shots"
        return resync.DONE, "22 shots, 2 changed"
    st = resync.run(["alpha"], {}, vault, tmp_path / "o", runners=_runners(capture=cap))
    assert st["steps"][3]["note"] == "22 shots, 2 changed"


def test_189__expired_session_needs_login_rest_complete_and_manifest(vault, tmp_path):
    st = resync.run(["alpha"], {}, vault, tmp_path / "o",
                    runners=_runners(capture=lambda c: (resync.NEEDS_LOGIN, "needs login")))
    states = {s["key"]: s["state"] for s in st["steps"]}
    assert states["capture"] == "needs_login"
    assert all(v == "done" for k, v in states.items() if k != "capture")
    mf = json.loads(next((vault / "projects/alpha/raw").iterdir()).joinpath("manifest.json").read_text())
    assert mf["resync"]["capture"]["status"] == "failed"
    html = project_home.render_data_sources(vault, "alpha")
    assert "UAT session expired" in html and "Log in to UAT" in html


def test_189__failed_step_marked_rest_continue(vault, tmp_path):
    def boom(ctx):
        raise RuntimeError("no git")
    st = resync.run(["alpha"], {}, vault, tmp_path / "o", runners=_runners(pull=boom))
    assert st["steps"][0]["state"] == "failed" and "no git" in st["steps"][0]["note"]
    assert all(s["state"] == "done" for s in st["steps"][1:])
    assert "no git" in project_home.render_data_sources(vault, "alpha")


def test_189__later_success_clears_failure(vault, tmp_path):
    resync.run(["alpha"], {}, vault, tmp_path / "o",
               runners=_runners(capture=lambda c: (resync.NEEDS_LOGIN, "")))
    resync.run(["alpha"], {}, vault, tmp_path / "o", runners=_runners())
    assert "UAT session expired" not in project_home.render_data_sources(vault, "alpha")


def test_189__two_resyncs_cannot_run_at_once(vault, tmp_path):
    gate, entered = threading.Event(), threading.Event()

    def slow(ctx):
        entered.set()
        gate.wait(5)
        return resync.DONE, ""
    t = threading.Thread(target=resync.run, args=(["alpha"], {}, vault, tmp_path / "o"),
                         kwargs={"runners": _runners(pull=slow)})
    t.start()
    assert entered.wait(5)
    assert resync.begin(["beta"], {}) is False
    gate.set()
    t.join(5)
    assert resync.begin(["beta"], {}) is True


class _H(ss.Handler):
    def __init__(self, method, path, body=b"", accept=""):
        self.client_address = ("127.0.0.1", 1)
        self.path = path
        self.headers = {"Host": "localhost:8899", "Content-Length": str(len(body)), "Accept": accept}
        self.rfile = io.BytesIO(body)
        self.wfile = io.BytesIO()
        self.sent, self.hdrs = [], {}
        getattr(self, "do_" + method)()

    def send_response(self, code, *a): self.sent.append(code)
    def send_header(self, k, v): self.hdrs[k] = v
    def end_headers(self): pass
    def _send(self, code, body=b"", ctype=""): self.sent.append(code); self.body = body


def test_189__status_endpoint_and_post_guard(monkeypatch, tmp_path):
    started = []
    monkeypatch.setattr(ss, "_run_resync", lambda *a, **k: started.append(a))
    _H.valid_targets = ["alpha", "beta"]
    _H.out_dir = tmp_path
    h = _H("GET", "/resync/status")
    assert h.sent == [200] and json.loads(h.body)["running"] is False
    h = _H("POST", "/resync/alpha", b"capture=1")
    assert h.sent == [303] and h.hdrs["Location"] == "/resync-status" and len(started) == 1
    assert started[0][0] == ["alpha"] and started[0][1]["capture"] is True
    h = _H("POST", "/resync/beta", b"", accept="application/json")   # first run still holds the slot
    assert h.sent == [409] and len(started) == 1
    st = json.loads(_H("GET", "/resync/status").body)
    assert st["running"] is True and [s["label"] for s in st["steps"]] == LABELS


def test_189__scope_all_runs_every_project(monkeypatch, tmp_path):
    started = []
    monkeypatch.setattr(ss, "_run_resync", lambda *a, **k: started.append(a))
    _H.valid_targets = ["alpha", "beta"]
    _H.out_dir = tmp_path
    _H("POST", "/resync/alpha", b"scope=all")
    assert started[0][0] == ["alpha", "beta"]


def test_189__no_js_status_page_refreshes_then_stops(vault, tmp_path):
    resync.begin(["alpha"], {})
    page = resync.render_status_page(resync.status()).decode()
    assert 'http-equiv="refresh"' in page and "Pull latest code" in page
    resync.run(["alpha"], {}, vault, tmp_path / "o", runners=_runners(capture=lambda c: (resync.NEEDS_LOGIN, "")),
               claimed=True)
    page = resync.render_status_page(resync.status()).decode()
    assert 'http-equiv="refresh"' not in page and "Log in to UAT" in page and "/login/alpha" in page


def test_189__js_polls_status_and_reloads():
    js = (ROOT / "site/assets/lookout.js").read_text()
    assert "/resync/status" in js and "location.assign(location.href)" in js
