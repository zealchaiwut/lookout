"""#264 F3: functions grouped in file box, one counted line per table, reads as chips."""
import re
import xml.etree.ElementTree as ET

import pytest

from diagram_model import build_diagram_model
from diagram_render import render_layers_svg

S = "{http://www.w3.org/2000/svg}"
RT = {"render": "Render", "neon": "Neon"}


def _n(id, title, file, line, type="python", reads=(), writes=(), runtime="render"):
    return {"id": id, "type": type, "title": title, "runtime": runtime, "file": file,
            "symbol": id, "line_start": line, "reads": list(reads), "writes": list(writes), "summary": "s"}


def _graph(extra_fns=0, second_writer=False):
    f = "backend/reconcile.py"
    nodes = [
        _n("post_sync", "POST /api/strava/sync", "backend/main.py", 1, "api", ["StravaActivity"]),
        _n("reconcile", "reconcile", f, 10, "db", ["StrydActivity"], ["Workout"]),
        _n("_sync_splits", "_sync_splits", f, 20, "python", [], ["Workout", "Split"]),
        _n("_apply", "_apply", f, 30, "python", [], ["Workout"]),
        _n("_other", "_other", f, 40, "python", ["Lonely"], []),
    ]
    edges = [{"from": "post_sync", "to": "reconcile", "kind": "triggers"}]
    for i in range(extra_fns):
        nodes.append(_n(f"x{i}", f"x{i}", f, 100 + i))
    if second_writer:
        nodes.append(_n("post2", "POST /api/other", "backend/main.py", 5, "api"))
        nodes.append(_n("other_w", "other_w", "backend/other.py", 1, "python", [], ["Workout"]))
        edges.append({"from": "post2", "to": "other_w", "kind": "triggers"})
    return {"slug": "s", "title": "T", "nodes": nodes, "edges": edges, "entry_points": ["post_sync"]}


def _svg(g):
    return render_layers_svg(build_diagram_model(g, RT))


def _root(g):
    return ET.fromstring(_svg(g))


def _cls(r, c):
    return [e for e in r.iter() if c in (e.get("class") or "").split()]


def _pts(path):
    return [(float(a), float(b)) for a, b in re.findall(r"(-?[\d.]+) (-?[\d.]+)", path.get("d"))]


def _rect(g):
    r = g.find(S + "rect")
    x, y, w, h = (float(r.get(k)) for k in "x y width height".split())
    return x, y, x + w, y + h


def _segs(pts):
    return list(zip(pts, pts[1:]))


def _hit_box(seg, box, tol=0.5):
    (x1, y1), (x2, y2) = seg
    bx1, by1, bx2, by2 = box
    return (max(min(x1, x2), bx1 + tol) < min(max(x1, x2), bx2 - tol) and
            max(min(y1, y2), by1 + tol) < min(max(y1, y2), by2 - tol)) or (
        # segment strictly passing through interior
        min(x1, x2) < bx2 - tol and max(x1, x2) > bx1 + tol and by1 + tol < y1 < by2 - tol and y1 == y2) or (
        min(y1, y2) < by2 - tol and max(y1, y2) > by1 + tol and bx1 + tol < x1 < bx2 - tol and x1 == x2)


def _cross(a, b):
    (ax1, ay1), (ax2, ay2) = a
    (bx1, by1), (bx2, by2) = b
    ah, bh = ay1 == ay2, by1 == by2
    if ah and bh:
        return ay1 == by1 and max(min(ax1, ax2), min(bx1, bx2)) < min(max(ax1, ax2), max(bx1, bx2))
    if not ah and not bh:
        return ax1 == bx1 and max(min(ay1, ay2), min(by1, by2)) < min(max(ay1, ay2), max(by1, by2))
    h, v = (a, b) if ah else (b, a)
    (hx1, hy), (hx2, _), (vx, vy1), (_, vy2) = h[0], h[1], v[0], v[1]
    return min(hx1, hx2) <= vx <= max(hx1, hx2) and min(vy1, vy2) <= hy <= max(vy1, vy2)


def test_264__functions_inside_module_two_columns():
    r = _root(_graph())
    mod = _cls(r, "module")[0]
    mx1, my1, mx2, my2 = _rect(mod)
    fns = _cls(mod, "shape-function")
    assert len(fns) == 3
    for f in fns:
        x1, y1, x2, y2 = _rect(f)
        assert mx1 <= x1 and x2 <= mx2 and my1 <= y1 and y2 <= my2
    assert len({_rect(f)[0] for f in fns}) == 2   # two columns


def test_264__more_than_10_collapses_and_expands():
    r = _root(_graph(extra_fns=12))
    mod = _cls(r, "module")[0]
    more = _cls(mod, "more")[0]
    n = len(_cls(mod, "shape-function"))
    extra = _cls(mod, "fn-extra")[0]
    shown = n - len(_cls(extra, "shape-function"))
    assert shown + 1 <= 10 + 1 and shown <= 10
    assert any(t.text == f"+{n - shown} more" for t in more.iter(S + "text"))
    # JS off: the extra list is not hidden by an inline attribute; hiding is only under .js
    assert extra.get("display") is None and "display:none" not in (extra.get("style") or "")
    svg = _svg(_graph(extra_fns=12))
    assert ".js .collapsed .fn-extra{display:none}" in svg


def test_264__one_line_per_module_table_pair_with_label():
    r = _root(_graph())
    w = _cls(r, "line-writes")
    assert sorted(p.get("data-to") for p in w) == ["table:Split", "table:Workout"]
    labels = {t.text for t in _cls(r, "line-label")}
    assert "writes · 3 functions" in labels or "writes · 2 functions" in labels
    assert "writes · _sync_splits" in labels


def test_264__reads_are_chips_not_paths():
    r = _root(_graph())
    chips = {t.text for c in _cls(r, "chip-read") for t in c.iter(S + "text")}
    assert any("StravaActivity" in c for c in chips) and any("StrydActivity" in c for c in chips)
    assert not [p for p in _cls(r, "line") if p.get("data-to") == "table:StravaActivity"]
    assert not [p for p in _cls(r, "line") if "line-reads" in p.get("class")]


def test_264__neighbouring_bands_only_and_no_more_than_6_lines():
    r = _root(_graph())
    lines = _cls(r, "line")
    assert 0 < len(lines) <= 6
    for p in lines:
        assert p.get("class").split()[-1] in ("line-calls", "line-writes")
        if "line-calls" in p.get("class"):
            assert p.get("data-from") == "post_sync" and p.get("data-to").startswith("mod:")
        else:
            assert p.get("data-from").startswith("mod:") and p.get("data-to").startswith("table:")


def test_264__geometry_no_crossing_no_box_hit():
    r = _root(_graph(second_writer=True))
    boxes = {}
    for g in r.iter(S + "g"):
        k = g.get("data-kind")
        if ("shape" in (g.get("class") or "").split() and k in ("route", "table")) or "module" in (g.get("class") or "").split():
            boxes[g.get("data-id")] = _rect(g) if k != "table" else _table_box(g)
    lines = _cls(r, "line")
    segs = []
    for p in lines:
        pts = _pts(p)
        ends = {p.get("data-from"), p.get("data-to")}
        for s in _segs(pts):
            for id, box in boxes.items():
                if id not in ends and not (id.startswith("table:") and False):
                    assert not _hit_box(s, box), (p.get("data-from"), p.get("data-to"), id)
            segs.append((p, s))
    for i, (pa, a) in enumerate(segs):
        for pb, b in segs[i + 1:]:
            assert not _cross(a, b), (pa.get("data-to"), pb.get("data-to"))


def _table_box(g):
    e = g.find(S + "ellipse")
    cx, cy, rx, ry = (float(e.get(k)) for k in ("cx", "cy", "rx", "ry"))
    bottom = float(re.findall(r"V(-?[\d.]+)", g.find(S + "path").get("d"))[-1]) + ry
    return cx - rx, cy - ry, cx + rx, bottom


def test_264__second_writer_gets_dashed_same_table_copy():
    r = _root(_graph(second_writer=True))
    tbls = _cls(r, "shape-table")
    dashed = [t for t in tbls if t.find(S + "path").get("stroke-dasharray")]
    assert len(dashed) == 1
    assert "Workout ↑ same table" in [t.text for t in dashed[0].iter(S + "text")]
    assert len(tbls) == 3  # Workout, Split, dashed Workout


def test_264__tables_ordered_by_first_writer():
    r = _root(_graph())
    order = []
    for t in _cls(r, "shape-table"):
        order.append((_table_box(t)[1], t.get("data-id")))
    assert [i for _, i in sorted(order)][0] == "table:Workout"


def test_264__db_note_lists_read_only_tables():
    r = _root(_graph())
    txt = " ".join(t.text for n in _cls(r, "db-note") for t in n.iter(S + "text"))
    assert "Not written here" in txt and "Lonely" in txt


def test_264__deterministic():
    assert _svg(_graph(second_writer=True)) == _svg(_graph(second_writer=True))
