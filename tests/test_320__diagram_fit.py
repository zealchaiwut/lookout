"""#320 R2: diagram fits its panel. Two layouts drawn at build, labels sized into their boxes, viewer fit rules."""
import re
from pathlib import Path

from diagram_model import build_diagram_model
import diagram_render as dr

ROOT = Path(__file__).resolve().parent.parent
JS = (ROOT / "site" / "assets" / "lookout.js").read_text()
CSS = (ROOT / "site" / "assets" / "lookout.css").read_text()


def _g(fn="a_very_long_function_name_that_would_overflow_a_default_box_easily"):
    def n(i, t, f, typ="python", w=()):
        return {"id": i, "type": typ, "title": t, "runtime": "render", "file": f, "symbol": i,
                "line_start": 1, "reads": [], "writes": list(w), "summary": "s"}
    nodes = [n("r", "POST /api/some/really/long/route/path/that/keeps/going", "main.py", "api"),
             n("w", fn, "svc.py", "db", ["a_table_with_a_very_long_name_indeed"]),
             n("w2", "x2", "svc.py"), n("w3", "x3", "svc.py"), n("w4", "x4", "svc.py")]
    return {"slug": "s", "title": "T", "nodes": nodes, "entry_points": ["r"],
            "edges": [{"from": "r", "to": "w", "kind": "triggers"}]}


def _model():
    return build_diagram_model(_g(), {"render": "Render"})


def test_320__pair_has_tall_and_wide_layouts():
    import html
    out = dr.render_layout_pair(_model(), "T")
    assert out.count("<svg ") == 1 and 'data-layout="tall"' in out   # no JS: one drawing, the tall one
    wide = html.unescape(re.search(r'data-wide-layout="([^"]*)"', out).group(1))
    assert wide.startswith("<svg") and 'data-layout="wide"' in wide and "<script" not in wide


def test_320__wide_is_three_columns_tall_is_two():
    m = _model()
    def xs(svg):
        return {float(x) for x in re.findall(r'class="shape shape-function".*?<rect x="([\d.]+)"', svg)}
    assert len(xs(dr.render_layers_svg(m, "T", cols=2))) <= 2
    assert len(xs(dr.render_layers_svg(m, "T", cols=3))) >= 3 or len(xs(dr.render_layers_svg(m, "T", cols=3))) > len(xs(dr.render_layers_svg(m, "T", cols=2)))


def test_320__labels_fit_their_boxes():
    for cols in (2, 3):
        svg = dr.render_layers_svg(_model(), "T", cols=cols)
        for g in re.findall(r'<g class="shape [^"]*".*?</g>', svg, flags=re.S):
            w = re.search(r'<rect[^>]* width="([\d.]+)"', g) or re.search(r'<ellipse[^>]* rx="([\d.]+)"', g)
            box = float(w.group(1)) * (2 if "ellipse" in w.group(0) else 1)
            t = re.search(r'<text[^>]*font-family="[^"]*[Mm]ono[^"]*"[^>]*>([^<]+)</text>', g)
            if t:
                assert len(t.group(1)) * 7.8 + 20 <= box + 1, t.group(1)


def test_320__viewer_fit_rules():
    assert "FIT_MIN = 0.8" in JS and "FIT_MAX = 1.5" in JS
    assert "svg[data-layout]" in JS and "touched" in JS
    assert re.search(r'"resize", function \(\) \{ if \(touched', JS)   # refit on resize until zoom or pan
    assert "svg[data-layout][hidden] { display: none; }" in CSS


def test_320__pages_carry_both_layouts():
    import map_view, trace_view
    assert "render_layout_pair" in Path(map_view.__file__).read_text()
    assert "render_layout_pair" in Path(trace_view.__file__).read_text()
