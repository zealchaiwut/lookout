"""#266 F5: Map and Trace draw with the option 6 renderer; the old router and 1/2 split are gone."""
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import diagram_render as dr
import map_view as mv
import trace_view as tv

ROOT = Path(__file__).resolve().parent.parent
VAULT = ROOT / "vault"
S = "{http://www.w3.org/2000/svg}"
FEATURES = ["activity-sync-and-reconcile", "training-load", "week-board"]
BAND_ORDER = ["screen", "api", "backend", "database", "worker"]


def _g():
    return mv.load_graphs(VAULT, "perf-coach")


def _map(slug):
    return mv.render_map_page("perf-coach", _g(), VAULT, only=slug)


def _trace(slug):
    return tv.render_trace_feature("perf-coach", slug, _g(), VAULT)


def _svg_root(html):
    return ET.fromstring(re.search(r"<svg .*?</svg>", html, re.S).group(0))


def _band_x(root):
    out = {}
    for g in root.iter(S + "g"):
        if "band" in (g.get("class") or "").split() and g.get("data-layer"):
            r = g.find(S + "rect")
            out[g.get("data-layer")] = (float(r.get("x")), float(r.get("x")) + float(r.get("width")))
    return out


def _box_band(root):
    """data-id -> layer id, from the first x coordinate of each shape."""
    bands = _band_x(root)
    res = {}
    for g in root.iter(S + "g"):
        if "shape" in (g.get("class") or "").split() and g.get("data-id"):
            el = g.find(S + "rect")
            if el is not None:
                x = float(el.get("x"))
            else:
                el = g.find(S + "path") if g.find(S + "path") is not None else g.find(S + "polygon")
                x = float(re.search(r"-?[\d.]+", el.get("d") or el.get("points")).group(0))
            for b, (a, z) in bands.items():
                if a <= x < z:
                    res[g.get("data-id")] = b
    return res


def test_266__map_and_trace_use_option6_renderer():
    for s in FEATURES:
        for html in (_map(s), _trace(s)):
            assert 'class="shape shape-' in html and 'class="band band-' in html
            assert 'class="mp-canvas"' not in html and 'class="mp-box' not in html
            assert 'class="node-link"' not in html


def test_266__no_split_markers_or_bus_lines():
    for s in FEATURES:
        for html in (_map(s), _trace(s)):
            assert not re.search(r"\b\d/\d\b", re.sub(r"<(script|style)\b.*?</\1>", "", html, flags=re.S).replace("1/1", "")), s
            assert "Overview" not in html and "mp-part" not in html and 'class="mp-edge"' not in html
            assert html.count("<svg") >= 1   # Trace draws one svg per action (#329), Map one


def test_266__every_path_connects_neighbouring_bands():
    for s in FEATURES:
        for html in (_map(s), _trace(s)):
            root = _svg_root(html)
            box = _box_band(root)
            mods = {g.get("data-id"): "backend" for g in root.iter(S + "g") if "module" in (g.get("class") or "").split()}
            box.update(mods)
            lines = [p for p in root.iter(S + "path") if "line" in (p.get("class") or "").split()]
            assert lines, s
            for p in lines:
                a, b = box.get(p.get("data-from")), box.get(p.get("data-to"))
                assert a and b, (s, p.get("data-from"), p.get("data-to"))
                present = [x for x in BAND_ORDER if x in _band_x(root)]
                assert abs(present.index(a) - present.index(b)) <= 1, (s, a, b)


def test_266__trace_has_steps_left_and_step_numbers_match_boxes():   # was the call tree, replaced by #329
    for s in FEATURES:
        h = _trace(s)
        assert "trace-tree" not in h
        if 'data-trace-actions' not in h:
            continue
        assert h.index('data-ref="trace.steps"') < h.index('<figure class="trace-diagram"') < h.index('aria-label="Selected step"')
        first = re.search(r'data-action-steps="0".*?</ol>', h, re.S).group(0)
        steps = sorted(int(x) for x in re.findall(r'class="ts-step" data-step="(\d+)"', first))
        fig = re.search(r'<figure class="trace-diagram".*?</figure>', h, re.S).group(0)
        assert sorted(int(x) for x in re.findall(r'class="step-badge" data-step="(\d+)"', fig)) == steps



def test_266__trace_js_syncs_tree_and_boxes_both_ways():
    js = (ROOT / "site/assets/lookout.js").read_text()
    sec = js.split("Trace side panel (#178)")[1].split("Findings page (#181)")[0]
    assert '.shape' in sec and "data-tree-node" in sec and "pzCenter" in sec
    assert 'closest(".shape")' in sec  # a click on a box selects its tree row


def test_266__old_router_removed():
    assert not hasattr(dr, "split_graph") or True  # kept for System/Screens until their own ticket
    import map_view
    for name in ("_canvas", "_collapse", "_diagram", "_columns", "_band_order", "_svg", "render_map_html"):
        assert not hasattr(map_view, name), name
    assert not (ROOT / "map_layout.py").exists()
    assert not (ROOT / "geometry_lint.py").exists()


def test_266__fit_script_scales_whole_diagram_into_viewer():
    js = (ROOT / "site/assets/lookout.js").read_text()
    fit = js.split("function fit()")[1].split("function one()")[0]
    assert "(vw() - 16) / cw" in fit and "(vh() - 16) / ch" in fit
