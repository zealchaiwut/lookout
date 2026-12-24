"""#289: page problems become findings. Recorded crawl data only; no live HTTP, GitHub or model."""
import json
from pathlib import Path

import findings
import project_home

FX = json.loads((Path(__file__).parent / "fixtures" / "recorded_pages.json").read_text())
BAD, CLEAN, RESTRICTED = FX["runs"]["bad"], FX["runs"]["clean"], FX["restricted"]
INDEX = {"screens": [{"screen": "pages/trends.html"}]}


def rec(tmp, crawl, day, **kw):
    return findings.record_page_problems(tmp, "demo", crawl, day, restricted=RESTRICTED, **kw)


def by_problem(store):
    out = {}
    for r in store.values():
        out.setdefault(r["problem"], []).append(r)
    return out


def test_289__all_six_kinds_created(tmp_path):
    got = by_problem(rec(tmp_path, BAD, "2026-12-01"))
    assert set(got) == {"error_status", "dead_menu_link", "still_loading", "console_error",
                        "sideways_scroll", "unauthorised_page"}


def test_289__fields_present(tmp_path):
    shots = tmp_path / "projects" / "demo" / "screens" / "20261201"
    shots.mkdir(parents=True)
    (shots / "screens.json").write_text(json.dumps(
        [{"route": "/trends", "viewport": "desktop", "screen": "desktop/trends.png"}]))
    store = rec(tmp_path, BAD, "2026-12-01", uat={"pages_root": "pages"}, index=INDEX)
    f = by_problem(store)["dead_menu_link"][0]
    assert f["page"] == "/trends" and f["first_seen"] == f["last_seen"] == "2026-12-01"
    assert f["source_file"] == "pages/trends.html"
    assert f["screenshot"].endswith("desktop/trends.png")


def test_289__same_problem_many_pages_is_one(tmp_path):
    got = by_problem(rec(tmp_path, BAD, "2026-12-01"))
    assert len(got["console_error"]) == 1 and got["console_error"][0]["pages"] == ["/perf", "/log"]
    assert len(got["sideways_scroll"]) == 1 and len(got["sideways_scroll"][0]["pages"]) == 2


def test_289__closes_after_two_clean_runs_and_reopens(tmp_path):
    rec(tmp_path, BAD, "2026-12-01")
    s = rec(tmp_path, CLEAN, "2026-12-02")
    assert all(r["status"] == "open" for r in s.values())
    s = rec(tmp_path, CLEAN, "2026-12-03")
    assert all(r["status"] == "closed" for r in s.values())
    assert findings.open_page_findings(tmp_path, "demo") == []
    s = rec(tmp_path, BAD, "2026-12-04")
    r = by_problem(s)["dead_menu_link"][0]
    assert r["status"] == "open" and r["reopened"] == 1
    assert r["first_seen"] == "2026-12-01" and r["last_seen"] == "2026-12-04"


def test_289__problem_returning_resets_clean_count(tmp_path):
    rec(tmp_path, BAD, "2026-12-01")
    rec(tmp_path, CLEAN, "2026-12-02")
    s = rec(tmp_path, BAD, "2026-12-03")
    assert all(r["clean_runs"] == 0 and r["status"] == "open" for r in s.values())


def test_289__build_includes_open_page_findings(tmp_path):
    rec(tmp_path, BAD, "2026-12-01")
    (tmp_path / "projects" / "demo" / "wiki").mkdir(parents=True, exist_ok=True)
    fs = findings.load(tmp_path, "demo")
    assert {f["kind"] for f in fs} == {"Page problem"} and len(fs) == 6


def test_289__overview_shows_top_five(tmp_path):
    rec(tmp_path, BAD, "2026-12-01")
    html = project_home.render_known_issues(tmp_path, "demo")
    assert "Known issues" in html and html.count('class="ph-issue"') == 5
    assert "1 more" in html
    assert project_home.render_known_issues(tmp_path, "nothing") == ""
