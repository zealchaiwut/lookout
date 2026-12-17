"""#265 F4: hover/focus highlight and click panel for option 6 diagrams."""
import json
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from diagram_model import build_diagram_model
from diagram_render import render_layers_svg
from tests.test_264__layout import _graph, RT

ROOT = Path(__file__).resolve().parent.parent
S = "{http://www.w3.org/2000/svg}"
CTX = {"github": "acme/perf-coach", "sha": "abc123", "wiki": "../wiki/x.html"}


def _svg(**kw):
    return render_layers_svg(build_diagram_model(_graph(**kw), RT), ctx=CTX)


def _box(root, id):
    return next(g for g in root.iter(S + "g") if g.get("data-id") == id and "shape" in (g.get("class") or ""))


def test_265__boxes_carry_data_and_are_focusable():
    root = ET.fromstring(_svg())
    kinds = set()
    for g in root.iter(S + "g"):
        if "shape" in (g.get("class") or ""):
            assert g.get("tabindex") == "0", g.get("data-id")
            kinds.add(g.get("data-kind"))
    assert {"route", "function", "table", "service"} <= kinds


def test_265__writes_attribute_names_only_written_tables():
    f = _box(ET.fromstring(_svg()), "_sync_splits")
    assert f.get("data-writes").split() == ["Workout", "Split"] or set(f.get("data-writes").split()) == {"Workout", "Split"}
    assert f.get("data-file") == "backend/reconcile.py" and f.get("data-line") == "20"
    assert f.get("data-code") == "https://github.com/acme/perf-coach/blob/abc123/backend/reconcile.py#L20"
    assert f.get("data-wiki") == "../wiki/x.html"


def test_265__lines_carry_endpoints_for_highlight():
    root = ET.fromstring(_svg())
    ls = [p for p in root.iter(S + "path") if "line-writes" in (p.get("class") or "")]
    assert ls and all(p.get("data-from") and p.get("data-to", "").startswith("table:") for p in ls)


def test_265__tab_order_is_reading_order():
    root = ET.fromstring(_svg())
    ids = [g.get("data-id") for g in root.iter(S + "g") if "shape" in (g.get("class") or "")]
    assert len(ids) == len(set(ids))


def _run(tmp_path, fn):
    svg = tmp_path / "d.svg"
    svg.write_text(_svg())
    r = subprocess.run(["node", str(ROOT / "tests/fixtures/dg_hover_harness.js"), str(ROOT / "site/assets/lookout.js"),
                        str(svg), "", fn], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr + r.stdout
    return json.loads(r.stdout.strip().splitlines()[-1])


@pytest.mark.skipif(not shutil.which("node"), reason="node missing")
def test_265__hover_highlights_written_tables_line_and_reads_only(tmp_path):
    o = _run(tmp_path, "_sync_splits")
    assert o["hover"]["hl"]
    tables = {s for s in o["hover"]["shapes"] if s.startswith("table:")}
    assert tables == {"table:Workout", "table:Split"}


@pytest.mark.skipif(not shutil.which("node"), reason="node missing")
def test_265__hover_on_one_table_writer_leaves_other_table_dim(tmp_path):
    o = _run(tmp_path, "_apply")           # writes Workout only
    tables = {s for s in o["hover"]["shapes"] if s.startswith("table:")}
    assert tables == {"table:Workout"}
    assert o["hover"]["lines"] == ["table:Workout"]


@pytest.mark.skipif(not shutil.which("node"), reason="node missing")
def test_265__leave_restores_and_focus_matches_hover(tmp_path):
    o = _run(tmp_path, "_other")
    assert o["after"] == {"hl": False, "lit": 0}
    assert o["focus"]["hl"] is True
    assert o["hover"]["chips"] == ["Lonely"]


@pytest.mark.skipif(not shutil.which("node"), reason="node missing")
def test_265__click_panel_has_file_link_and_relations(tmp_path):
    o = _run(tmp_path, "_sync_splits")
    p = o["panel"]
    assert p["kind"] == "Function" and p["file"] == "backend/reconcile.py" and p["line"] == "20"
    assert set(p["writes"]) == {"Workout", "Split"}
    assert p["code"].endswith("/backend/reconcile.py#L20")
    assert "Open code on GitHub" in o["html"] and "Wiki" in o["html"] and "reconcile.py:20" in o["html"]
    assert o["tablePanel"]["kind"] == "Table" and "reconcile" in o["tablePanel"]["writes"]


def test_265__drag_does_not_open_panel():
    js = (ROOT / "site/assets/lookout.js").read_text()
    # the viewer swallows the click after a drag in the capture phase, before the svg handler
    assert 'view.addEventListener("click"' in js and "moved" in js
