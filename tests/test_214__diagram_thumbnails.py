import re
import diagrams_index as di
import diagram_render as dr

G = {"title": "t", "entry_points": ["a"],
     "nodes": [{"id": "a", "title": "Alpha", "type": "script", "runtime": "browser"},
               {"id": "b", "title": "Beta", "type": "api", "runtime": "web"}],
     "edges": [{"from": "a", "to": "b", "label": "GET /x"}]}


def test_214__thumbnail_matches_diagram_shape_without_labels():
    t = di.thumbnail(G)
    full = dr.render_diagrams(G, {})[0]["svg"]
    assert t.count('class="node') == full.count('class="node')
    assert t.count('class="edge"') == full.count('class="edge"') == 1
    assert "<text" not in t and "Alpha" not in t and "GET /x" not in t


def test_214__no_placeholder_boxes():
    assert 'width="44" height="24"' not in di.thumbnail(G)


def test_214__system_card_missing_shows_reason_and_build(tmp_path):
    body, pages = di.build(tmp_path, "nope")
    m = re.search(r'<div class="dx-card dx-missing" id="system".*?</div></div>', body, re.S)
    assert m and "Build diagram" in m.group(0) and "/build/diagram/nope/system/system" in m.group(0)
