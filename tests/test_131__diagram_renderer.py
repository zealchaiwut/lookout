"""#131: diagram renderer (diagram-design grammar) + geometry lint."""
import json
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

import diagram_render as dr

ROOT = Path(__file__).parent.parent
FEATS = ROOT / "vault" / "projects" / "perf-coach" / "features"
RUNTIMES = {"render": "Render.com web service", "mac-mini": "Local Mac Mini",
            "external": "Third-party service"}
NS = "{http://www.w3.org/2000/svg}"


def _load(slug):
    return json.loads((FEATS / f"{slug}.json").read_text())


def _fixture(n=14):
    zones = ["render", "mac-mini", "external"]
    nodes = [{"id": f"n{i}", "title": f"node {i}", "type": "python",
              "runtime": zones[i % 3]} for i in range(n)]
    nodes[4]["type"] = "llm"
    edges = [{"from": f"n{i}", "to": f"n{i + 1}", "kind": "calls"} for i in range(n - 1)]
    edges += [{"from": "n0", "to": f"n{i}", "label": "a very long arrow label here"}
              for i in (5, 8, 11)]
    return {"title": "Fixture", "entry_points": ["n0"], "nodes": nodes, "edges": edges}


@pytest.mark.parametrize("slug", ["race-finish-estimate", "activity-sync-and-reconcile"])
def test_real_graphs_lint_clean(slug):
    parts = dr.render_diagrams(_load(slug), RUNTIMES)
    assert parts
    for p in parts:
        assert dr.lint_svg(p["svg"]) == [], p["name"]


def test_14_node_fixture_splits_into_overview_and_details():
    parts = dr.render_diagrams(_fixture(14), RUNTIMES)
    kinds = [p["kind"] for p in parts]
    assert kinds[0] == "overview" and kinds.count("overview") == 1
    assert kinds.count("detail") >= 2
    assert all(p["nodes"] <= 9 for p in parts)
    detail_total = sum(p["nodes"] for p in parts if p["kind"] == "detail")
    assert detail_total == 14
    for p in parts:
        assert dr.lint_svg(p["svg"]) == [], (p["name"], dr.lint_svg(p["svg"]))


def test_small_graph_not_split():
    parts = dr.render_diagrams(_fixture(9), RUNTIMES)
    assert len(parts) == 1


def test_svg_role_and_title():
    for p in dr.render_diagrams(_load("race-finish-estimate"), RUNTIMES):
        root = ET.fromstring(p["svg"])
        assert root.get("role") == "img"
        assert root.find(NS + "title").text


def test_zone_boundaries_dashed_and_labelled():
    svg = dr.render_diagrams(_load("race-finish-estimate"), RUNTIMES)[0]["svg"]
    root = ET.fromstring(svg)
    zones = [g for g in root.iter(NS + "g") if g.get("class") == "zone"]
    assert zones
    for z in zones:
        assert z.find(NS + "rect").get("stroke-dasharray")
    assert "Render.com web service" in svg


def test_corners_rounded_r8_and_no_diagonals():
    svg = dr.render_diagrams(_fixture(8), RUNTIMES)[0]["svg"]
    assert "A8 8 0 0" in svg
    assert dr.lint_svg(svg) == []


def test_labels_at_most_14_chars_on_paper_masks():
    svg = dr.render_diagrams(_fixture(8), RUNTIMES)[0]["svg"]
    root = ET.fromstring(svg)
    labels = [g for g in root.iter(NS + "g") if g.get("class") == "edge-label"]
    assert labels
    for g in labels:
        assert len(g.find(NS + "text").text) <= 14
        assert "var(--bg)" in g.find(NS + "rect").get("style")


def test_at_most_two_accents_llm_first():
    g = _fixture(8)
    g["nodes"][1]["type"] = "llm"
    g["nodes"][2]["type"] = "llm"
    g["nodes"][3]["type"] = "llm"
    root = ET.fromstring(dr.render_svg(g, RUNTIMES))
    acc = [x.get("data-id") for x in root.iter(NS + "g") if "accent" in (x.get("class") or "")]
    assert acc == ["n1", "n2"]


def test_accent_falls_back_to_highest_fan_in():
    g = {"title": "t", "entry_points": ["a"],
         "nodes": [{"id": i, "runtime": "render"} for i in "abcd"],
         "edges": [{"from": "a", "to": "d"}, {"from": "b", "to": "d"}, {"from": "a", "to": "c"}]}
    assert dr.pick_accents(g["nodes"], g["edges"]) == {"d"}


def _wrap(body):
    return ('<svg xmlns="http://www.w3.org/2000/svg" role="img"><title>t</title>' + body + "</svg>")


def _node(i, x, y):
    return (f'<g class="node" data-id="{i}"><rect x="{x}" y="{y}" width="100" height="40"/></g>')


def test_lint_flags_diagonal():
    svg = _wrap(_node("a", 0, 0) + _node("b", 300, 0)
                + '<path class="edge" data-from="a" data-to="b" d="M100 20 L300 60"/>')
    assert any(f.startswith("diagonal") for f in dr.lint_svg(svg))


def test_lint_flags_transit_behind_box():
    svg = _wrap(_node("a", 0, 0) + _node("b", 400, 0) + _node("c", 200, 0)
                + '<path class="edge" data-from="a" data-to="b" d="M100 20 L400 20"/>')
    assert any(f.startswith("transit") and "c" in f for f in dr.lint_svg(svg))


def test_lint_flags_shared_stroke():
    svg = _wrap(_node("a", 0, 0) + _node("b", 400, 100) + _node("c", 400, 200)
                + '<path class="edge" data-from="a" data-to="b" d="M100 20 L200 20 L200 120 L400 120"/>'
                + '<path class="edge" data-from="a" data-to="c" d="M100 20 L200 20 L200 220 L400 220"/>')
    assert any(f.startswith("shared-stroke") for f in dr.lint_svg(svg))


def test_lint_flags_label_gap_and_length():
    lab = ('<g class="edge-label"><rect x="102" y="10" width="40" height="16"/>'
           '<text>this label is too long</text></g>')
    fails = dr.lint_svg(_wrap(_node("a", 0, 0) + lab))
    assert any(f.startswith("label-gap") for f in fails)
    assert any(f.startswith("label:") for f in fails)


def test_lint_flags_missing_role_title_and_accents():
    assert len(dr.lint_svg('<svg xmlns="http://www.w3.org/2000/svg"></svg>')) == 2
    three = "".join(f'<g class="node accent" data-id="{i}"><rect x="{i * 200}" y="0" width="10" height="10"/></g>'
                    for i in range(3))
    assert any(f.startswith("accent") for f in dr.lint_svg(_wrap(three)))


def test_cli_exit_zero_on_clean(tmp_path):
    rc = dr.main(["perf-coach", "race-finish-estimate", "--out", str(tmp_path)])
    assert rc == 0 and list(tmp_path.glob("*.svg"))
