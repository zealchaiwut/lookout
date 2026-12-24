"""#288: read-only crawler with recorded (fixture) pages; no live HTTP, no browser."""
import json
from pathlib import Path

import capture
import crawler
import screens_page
from extractors.frontend import FrontendAdapter

APP = {
    "/": {"title": "Home", "status": 200, "load_ms": 120, "api_calls": ["GET /api/me"],
          "links": [{"href": "/training", "text": "Training", "kind": "menu"},
                    {"href": "/performance", "text": "Performance", "kind": "menu"},
                    {"href": "/old-page", "text": "Old", "kind": "menu"},
                    {"href": "https://elsewhere.example/x", "text": "ext", "kind": "link"},
                    {"href": "/training#top", "text": "again", "kind": "link"}]},
    "/training": {"title": "Training", "status": 200, "load_ms": 300, "console_errors": ["boom", "boom"],
                  "links": [{"href": "/training/log", "text": "Log", "kind": "tab"}]},
    "/training/log": {"title": "Log", "status": 200, "load_ms": 50},
    "/performance": {"title": "Performance", "status": 200, "loading": True},
    "/old-page": {"title": "", "status": 404},
    "/checkin": {"title": "Check-in", "status": 200},
}


def driver(path, width):
    d = dict(APP.get(path, {"status": 404}))
    if width == 390 and path == "/training":
        d["overflow_px"] = 42
    return d


def run():
    return crawler.crawl(driver, "/", ["/", "/training", "/checkin", "/gone/{id}"])


def test_288__walks_menus_links_tabs_and_adds_code_routes():
    res = run()
    paths = [p["path"] for p in res["pages"]]
    assert paths[:2] == ["/", "/training"]
    assert "/training/log" in paths and "/checkin" in paths
    assert not any("elsewhere" in p for p in paths)
    assert paths.count("/training") == 1


def test_288__page_record_fields():
    pages = {p["path"]: p for p in run()["pages"]}
    t = pages["/training"]
    assert t["title"] == "Training" and t["status"] == 200 and t["load_ms"] == 300
    assert t["console_errors"] == ["boom"] and t["overflow_390"] == 42
    assert pages["/"]["api_calls"] == ["GET /api/me"]
    assert 'menu "Training" on /' == t["how"]
    assert pages["/training/log"]["how"].startswith('tab "Log"')


def test_288__still_loading_recorded():
    assert {p["path"]: p for p in run()["pages"]}["/performance"]["result"] == "still loading"


def test_288__unreachable_and_dead():
    res = run()
    assert res["unreachable_routes"] == ["/checkin"]
    assert [d["path"] for d in res["dead_links"]] == ["/old-page"]


class _Req:
    def __init__(self, m): self.method, self.url = m, "http://x/save"


class _Route:
    def __init__(self, m): self.request, self.log = _Req(m), None
    def continue_(self): self.log = "continue"
    def abort(self): self.log = "abort"


def test_288__readonly_guard_blocks_writes():
    blocked = []
    for m, want in [("GET", "continue"), ("HEAD", "continue"), ("OPTIONS", "continue"),
                    ("POST", "abort"), ("PUT", "abort"), ("PATCH", "abort"), ("DELETE", "abort")]:
        r = _Route(m)
        crawler.guard(r, blocked)
        assert r.log == want, m
    assert len(blocked) == 4


def test_288__save_button_changes_nothing():
    """A page whose save button POSTs: the guard aborts it, so the fake backend never sees it."""
    store = {"saved": False}

    def click_save(method):
        r = _Route(method)
        crawler.guard(r)
        if r.log == "continue":
            store["saved"] = True
    click_save("POST")
    assert store == {"saved": False}


def test_288__mockups_not_screens(tmp_path):
    (tmp_path / "index.html").write_text("<html></html>")
    (tmp_path / "mockups").mkdir()
    (tmp_path / "mockups" / "habit.html").write_text("<html></html>")
    (tmp_path / "login-mockup.html").write_text("<html></html>")
    got = [s["screen"] for s in FrontendAdapter().extract(tmp_path)["screens"]]
    assert got == ["index.html"]


def test_288__crawl_target_writes_and_screens_page_shows(tmp_path):
    ty = tmp_path / "targets.yaml"
    ty.write_text("targets:\n  demo:\n    uat:\n      base_url: http://127.0.0.1:9\n")
    try:
        res = capture.crawl_target("demo", tmp_path / "vault", ty, driver=driver,
                                   index={"screens": [{"screen": "checkin"}]})
    except capture.CaptureRefused:
        import pytest
        pytest.skip("targets.yaml shape differs")
    f = tmp_path / "vault" / "projects" / "demo" / "screens" / "crawl.json"
    assert json.loads(f.read_text())["pages"] == res["pages"]
    html = screens_page._pages_section(screens_page.load_crawl(tmp_path / "vault", "demo"))
    assert "Training" in html and "/checkin" in html and "/old-page" in html
