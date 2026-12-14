"""#213: Map layout — layers by call depth, one lane per edge, full labels, geometry lint."""
import re
from pathlib import Path

import geometry_lint as gl
import map_layout as ml
import map_view as mv

ROOT = Path(__file__).parent.parent
VAULT = ROOT / "vault"
TARGETS = """targets:
  demo:
    github: acme/demo
    runtimes:
      render: "Render.com web service"
      neon: "Neon serverless Postgres"
      "frontend/**": browser
"""


def _n(i, typ, title, runtime="render", **kw):
    return dict({"id": i, "type": typ, "title": title, "runtime": runtime, "file": f"b/{i}.py",
                 "symbol": i if typ == "python" else "", "summary": "Does a thing.", "reads": [], "writes": []}, **kw)


def _render(tmp_path, graph, slug="f"):
    t = tmp_path / "targets.yaml"
    t.write_text(TARGETS)
    return mv.render_map_page("demo", {slug: graph}, tmp_path / "vault", t, only=slug)


def _race():
    return {"title": "Race", "summary": "s", "entry_points": ["est"], "nodes": [
        _n("perf", "ui", "Performance", "browser"),
        _n("api", "api", "GET /api/performance"),
        _n("est", "python", "estimate_race_finish", reads=["workouts"]),
        _n("a", "python", "today_bangkok"), _n("b", "python", "fmt_hms"),
        _n("c", "python", "compute_race_day_estimate_with_a_very_long_name_indeed", writes=["predictions"]),
        _n("d", "python", "endurance_speed_from_cache"),
    ], "edges": [{"from": "perf", "to": "api", "kind": "calls"}, {"from": "api", "to": "est", "kind": "calls"},
                 {"from": "est", "to": "a", "kind": "calls"}, {"from": "est", "to": "b", "kind": "calls"},
                 {"from": "est", "to": "c", "kind": "calls"}, {"from": "c", "to": "d", "kind": "calls"},
                 {"from": "a", "to": "b", "kind": "calls"}]}


def test_213__layers_by_call_depth_left_to_right(tmp_path):
    h = _render(tmp_path, _race())
    x = {m.group(1): int(m.group(2)) for m in re.finditer(r'data-node="f--([^"]+)"[^>]*style="left:(\d+)px', h)}
    assert x["perf"] < x["api"] < x["est"] < x["a"] < x["d"]
    assert x["a"] == x["c"] < x["b"]  # b is also called by a, so it sits one layer deeper


def test_213__browser_and_api_boxes_present(tmp_path):
    h = _render(tmp_path, _race())
    assert 'data-kind="Screen"' in h and 'data-kind="API"' in h
    assert re.findall(r'data-runtime="([^"]+)"', h)[:2] == ["browser", "render"]


def test_213__no_overlap_no_card_crossing_on_new_layout(tmp_path):
    assert gl.lint_map_html(_render(tmp_path, _race())) == []


def test_213__every_edge_has_own_lane_and_arrow_only_at_target(tmp_path):
    h = _render(tmp_path, _race())
    edges = re.findall(r'<path class="mp-edge"[^>]*>', h)
    assert len(edges) == 9
    assert all(e.count("marker-end") == 1 and "marker-start" not in e for e in edges)
    ds = [re.search(r' d="([^"]+)"', e).group(1) for e in edges]
    assert len(set(ds)) == len(ds)


def test_213__intra_layer_call_is_short_arc_beside_cards(tmp_path):
    g = _race()
    lay = ml.layout({n["id"]: {"runtime": n["runtime"], "rank": {"a": 3, "b": 3}.get(n["id"], 0), "row": k,
                               "title": n["title"]} for k, n in enumerate(g["nodes"][3:5])},
                    [{"from": "a", "to": "b"}], ["render"])
    r = lay["routes"][0]["pts"]
    a, b = lay["cards"]["a"], lay["cards"]["b"]
    assert r[0][0] == a["x"] + a["w"] and r[-1][0] == b["x"] + b["w"]   # leaves and enters on the card side
    assert max(p[0] for p in r) - (a["x"] + a["w"]) < 60                  # stays beside the cards


def test_213__no_ellipsis_labels_wrap_to_two_lines_and_full_name_on_hover(tmp_path):
    h = _render(tmp_path, _race())
    long = "compute_race_day_estimate_with_a_very_long_name_indeed"
    assert "…" not in h
    m = re.search(r'<a class="mp-box[^"]*"[^>]*title="%s"[^>]*>.*?</a>' % long, h, re.S)
    assert m and m.group(0).count("<br>") <= 1
    assert f'data-name="{long}"' in h
    assert "text-overflow: ellipsis" not in (ROOT / "site/assets/lookout.css").read_text().split(".mp-name")[1].split("}")[0]


def test_213__wrap_label_never_truncates():
    for t in ["x" * 60, "a_b_c_d_e_f_g_h_i_j_k_l_m_n_o_p", "GET /api/some/very/long/route/name"]:
        lines, w = ml.fit_label(t)
        assert "".join(lines).replace(" ", "") == t.replace(" ", "")
        assert "…" not in "".join(lines)


def test_213__above_nine_boxes_stay_one_runtime_column_diagram(tmp_path):
    nodes = [_n(f"n{i}", "python", f"fn_{i}") for i in range(12)]
    edges = [{"from": "n0", "to": f"n{i}", "kind": "calls"} for i in range(1, 12)]
    h = _render(tmp_path, {"title": "Big", "summary": "s", "entry_points": ["n0"], "nodes": nodes, "edges": edges})
    # ux pass B6: one canvas, no Overview / group split; the diagram scrolls instead
    assert h.count('class="mp-canvas"') == 1 and "Overview" not in h and "mp-part" not in h
    assert h.count('class="mp-box') == 12
    assert h.count("mp-focal") == 1
    assert gl.lint_map_html(h) == []


def test_213__lint_flags_overlapping_segments_and_card_crossing():
    # the 9 Dec layout: every edge through one gap, on the same vertical, and one through a card
    bus = {"a->b": [(100, 10), (120, 10), (120, 80), (200, 80)],
           "a->c": [(100, 20), (120, 20), (120, 140), (200, 140)]}
    f = gl.lint_routes(bus, {})
    assert any(x.startswith("overlap:") for x in f)
    thru = {"a->b": [(0, 50), (300, 50)]}
    f = gl.lint_routes(thru, {"mid": (100, 30, 200, 70)})
    assert any(x.startswith("crosses-card:") for x in f)
    assert gl.lint_routes({"a->b": [(0, 50), (90, 50)]}, {"mid": (100, 30, 200, 70)}) == []


def test_213__old_layout_fails_lint_new_passes():
    # old: one shared mid-gap vertical for every edge of a column pair
    old = {f"e{k}": [(190, 40 + 20 * k), (230, 40 + 20 * k), (230, 200 + 20 * k), (270, 200 + 20 * k)] for k in range(4)}
    assert gl.lint_routes(old, {})
    lay = ml.layout({"a": {"runtime": "r", "rank": 0, "row": 0, "title": "a"},
                     **{f"t{k}": {"runtime": "r", "rank": 1, "row": k, "title": f"t{k}"} for k in range(4)}},
                    [{"from": "a", "to": f"t{k}"} for k in range(4)], ["r"])
    cards = {i: (c["x"], c["y"], c["x"] + c["w"], c["y"] + c["h"]) for i, c in lay["cards"].items()}
    new = {r["to"]: [tuple(p) for p in r["pts"]] for r in lay["routes"]}
    assert gl.lint_routes(new, cards) == []


def test_213__real_perf_coach_race_finish_estimate_lints_clean():
    g = mv.load_graphs(VAULT, "perf-coach")
    h = mv.render_map_page("perf-coach", g, VAULT, only="race-finish-estimate")
    assert gl.lint_map_html(h) == []
    assert "…" not in h
    for s in g:
        assert gl.lint_map_html(mv.render_map_page("perf-coach", g, VAULT, only=s)) == [], s
