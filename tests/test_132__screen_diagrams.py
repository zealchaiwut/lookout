"""#132: screen diagrams from the screens map (synthetic perf-coach Training fixture)."""
import xml.etree.ElementTree as ET

import diagram_render as dr
import screen_diagrams as sd

VIEWS = {"Overview": ["overview.js"], "Week": ["week.js"], "Log": ["log.js"],
         "Trends": ["trends.js"]}


def _route(path, handler):
    return {"method": "GET", "path": path, "handler": handler, "file": "backend/main.py"}


def _call(js, path, handler):
    return {"path": path, "method": "GET", "function": "f", "file": f"frontend/js/{js}",
            "line": 10, "route": _route(path, handler)}


def _fn(name, line):
    return {"name": name, "line": line, "end_line": line + 5, "fan_in": 1}


def _index():
    handlers = {"week_plan": "WeekPlan", "log_list": "Workout", "trend_series": "Snapshot",
                "overview_card": "Workout"}
    fns = [_fn(h, 10 * i + 1) for i, h in enumerate(handlers)]
    calls = [{"name": "photo_import", "line": 3, "resolved":
              "backend/services/coach_week_photo.py::photo_import"}]
    return {
        "screens": [{"screen": "frontend/pages/training.html", "scripts": [],
                     "api_calls": [_call("overview.js", "/api/overview", "overview_card"),
                                   _call("week.js", "/api/week", "week_plan"),
                                   _call("log.js", "/api/log", "log_list"),
                                   _call("trends.js", "/api/trends", "trend_series")]}],
        "python": {
            "modules": {"backend/main.py": {"path": "backend/main.py", "functions": fns,
                                            "classes": [], "calls": calls},
                        "backend/services/coach_week_photo.py": {
                            "path": "backend/services/coach_week_photo.py",
                            "functions": [_fn("photo_import", 1)], "classes": [], "calls": []}},
            "routes": [], "constants": [], "fan_in": {},
            "models": [{"class": c, "table": t, "columns": [], "file": "backend/models.py",
                        "line": 5 + i} for i, (c, t) in enumerate(
                            [("WeekPlan", "week_plans"), ("Workout", "workouts"),
                             ("Snapshot", "snapshots")])],
            "llm_call_sites": [{"file": "backend/services/coach_week_photo.py", "line": 7,
                                "call": "complete_structured", "kind": "wrapper", "model": None}]}}


def _repo(tmp_path):
    lines = {"week_plan": "WeekPlan", "log_list": "Workout", "trend_series": "Snapshot",
             "overview_card": "Workout"}
    src = ""
    for i, (h, m) in enumerate(lines.items()):
        src += f"def {h}():\n    {m}\n" + "\n" * 8
    (tmp_path / "backend").mkdir(exist_ok=True)
    (tmp_path / "backend" / "main.py").write_text(src)
    return tmp_path


def _built(tmp_path):
    idx = _index()
    return sd.build_screen(idx["screens"][0], idx, _repo(tmp_path), VIEWS)


def test_overview_has_views_api_groups_tables(tmp_path):
    ov = _built(tmp_path)["overview"]
    ids = [n["id"] for n in ov["nodes"]]
    assert len([i for i in ids if i.startswith("view:")]) == 4
    assert len([i for i in ids if i.startswith("api:")]) == 4
    assert len([i for i in ids if i.startswith("tbl:")]) == 3


def test_week_marks_coach_week_photo_only_llm(tmp_path):
    week = _built(tmp_path)["views"]["Week"]
    llm = [n for n in week["nodes"] if n["type"] == "llm"]
    assert [n["title"] for n in llm] == ["coach_week_photo"]
    views = _built_views = week  # noqa: F841
    b = sd.build_screen(_index()["screens"][0], _index(), None, VIEWS)
    for name in ("Log", "Trends", "Overview"):
        assert not [n for n in b["views"][name]["nodes"] if n["type"] == "llm"]


def test_html_static_legend_nodelist_and_lint_clean(tmp_path):
    b = _built(tmp_path)
    html = sd.render_screen_html(b)
    assert 'class="legend"' in html and "LLM node: coach_week_photo" in html
    assert 'data-node="llm:coach_week_photo"' in html
    assert "backend/services/coach_week_photo.py:7" in html
    for g in [b["overview"], *b["views"].values()]:
        for d in dr.render_diagrams(g, sd.RUNTIME_LABELS):
            assert dr.lint_svg(d["svg"]) == [], d["name"]
            ET.fromstring(d["svg"])


def test_lookout_js_has_node_click_handler():
    from pathlib import Path
    js = (Path(__file__).parent.parent / "site/assets/lookout.js").read_text()
    assert "figure[data-diagram]" in js
