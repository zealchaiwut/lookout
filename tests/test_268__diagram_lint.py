"""#268 F7: geometry lint and uat_crawl enforce the option 6 rules."""
import glob
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

import diagram_model
import diagram_render as dr
import diagram_lint as gl

ROOT = Path(__file__).resolve().parent.parent
FIX = ROOT / "tests" / "fixtures" / "diagram" / "map_17dec_legacy.html"
FEATURES = [p for p in sorted(glob.glob(str(ROOT / "vault/projects/perf-coach/features/*.json")))
            if not p.endswith(".files.json")]
sys.path.insert(0, str(ROOT / "scripts"))
import uat_crawl  # noqa: E402


def _n(id, title, file, line, type="python", reads=(), writes=()):
    return {"id": id, "type": type, "title": title, "runtime": "render", "file": file,
            "symbol": id, "line_start": line, "reads": list(reads), "writes": list(writes), "summary": "s"}


def _svg():
    f = "backend/r.py"
    g = {"slug": "s", "title": "T", "entry_points": ["post"], "nodes": [
        _n("post", "POST /api/x", "backend/main.py", 1, "api", [], ["A"]),
        _n("r1", "r1", f, 10, "db", [], ["A"]), _n("r2", "r2", f, 20, "db", [], ["A", "B"])],
        "edges": [{"from": "post", "to": "r1", "kind": "triggers"}]}
    return dr.render_layers_svg(diagram_model.build_diagram_model(g, {}))


def test_268__clean_svg_passes():
    assert dr.lint_svg(_svg()) == []


def test_268__legacy_17dec_map_fails():
    fails = gl.lint_legacy_map_html(FIX.read_text(), (ROOT / "site/assets/lookout.css").read_text())
    kinds = {f.split(":")[0] for f in fails}
    assert "many-lines" in kinds and "small-label" in kinds


@pytest.mark.parametrize("path", FEATURES)
def test_268__new_renderer_passes_on_perf_coach(path):
    g = json.load(open(path))
    g["slug"] = Path(path).stem
    assert dr.lint_svg(dr.render_layers_svg(diagram_model.build_diagram_model(g, {}))) == []


def test_268__line_through_a_box_fails():
    boxes = {"a": (0, 0, 10, 10), "b": (50, 0, 60, 10), "mid": (20, 0, 40, 10)}
    ln = {"name": "a->b", "segs": [((10, 5), (50, 5))], "ends": {"a", "b"}}
    assert any(f.startswith("crosses-box") for f in gl.lint_geometry([ln], boxes))
    boxes.pop("mid")
    assert gl.lint_geometry([ln], boxes) == []


def test_268__shared_segment_fails_on_either_axis():
    h = [{"name": "p", "segs": [((0, 5), (30, 5))], "ends": set()},
         {"name": "q", "segs": [((20, 5), (60, 5))], "ends": set()}]
    v = [{"name": "p", "segs": [((5, 0), (5, 30))], "ends": set()},
         {"name": "q", "segs": [((5, 20), (5, 60))], "ends": set()}]
    assert any("shared-segment" in f for f in gl.lint_geometry(h, {}))
    assert any("shared-segment" in f for f in gl.lint_geometry(v, {}))
    touching = [{"name": "p", "segs": [((0, 5), (20, 5))], "ends": set()},
                {"name": "q", "segs": [((20, 5), (60, 5))], "ends": set()}]
    assert gl.lint_geometry(touching, {}) == []


def test_268__more_than_one_line_per_module_table_pair_fails():
    assert gl.lint_pairs([("m", "table:A"), ("m", "table:B"), ("n", "table:A")]) == []
    assert any("many-lines" in f for f in gl.lint_pairs([("m", "table:A"), ("m", "table:A")]))


def test_268__label_under_12px_fails():
    svg = _svg()
    small = re.sub(r'font-size="13"', 'font-size="11"', svg, count=1)
    assert any(f.startswith("small-label") for f in dr.lint_svg(small))
    w = int(re.search(r'<svg[^>]* width="(\d+)"', svg).group(1))
    zoomed_out = re.sub(r'(<svg[^>]* )width="\d+"', rf'\g<1>width="{w // 2}"', svg, count=1)
    assert any(f.startswith("small-label") for f in dr.lint_svg(zoomed_out))


def test_268__box_without_link_fails():
    svg = _svg()
    lone = re.sub(r'<g class="lines"', '<g class="lines-x"', svg)  # drop every line
    lone = re.sub(r'<path class="line [^>]*/>', "", lone)
    lone = re.sub(r'data-rel="\d+"', 'data-rel="0"', lone)
    lone = re.sub(r'<g class="chip [^>]*>.*?</g>', "", lone, flags=re.S)
    assert any(f.startswith("no-link") for f in dr.lint_svg(lone))


def test_268__crawl_reports_per_page_and_exits_non_zero(tmp_path):
    good = _svg()
    bad = re.sub(r'font-size="13"', 'font-size="9"', good, count=1)
    for tab, svg in (("map", good), ("trace", bad)):
        d = tmp_path / "proj" / tab
        d.mkdir(parents=True)
        (d / "f.html").write_text(f"<html><body>{svg}</body></html>")
    assert uat_crawl.diagram_failures(tmp_path, "proj/map/f.html") == []
    fails = uat_crawl.diagram_failures(tmp_path, "proj/trace/f.html")
    assert fails and all(f.startswith("proj/trace/f.html:") for f in fails)
    res = uat_crawl.static_checks(tmp_path)
    assert res["diagrams"] == fails
    r = subprocess.run([sys.executable, str(ROOT / "scripts/uat_crawl.py"), str(tmp_path),
                        "--no-browser", "--no-report"], capture_output=True, text=True)
    assert r.returncode == 1 and "proj/trace/f.html" in r.stdout
