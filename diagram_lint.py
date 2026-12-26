"""diagram_lint.py — geometry lint for option 6 diagrams (#268, sprint-40 F7).

A diagram fails when
* crosses-box: a line passes through a box other than the ones it starts or ends on,
* shared-segment: two lines overlap on an axis-aligned run,
* many-lines: more than one line joins the same (module, table) pair,
* small-label: a label is under MIN_LABEL_PX at default zoom,
* no-link: a box has no line (or read/write chip) joining it to anything.

`lint_option6_svg` reads the SVG that diagram_render.render_layers_svg draws.
`lint_legacy_map_html` reads the old column/bus Map page (.mp-box cards and .mp-edge paths) so the
17 Dec output can be checked against the same rules.
"""
import re
import xml.etree.ElementTree as ET
from html import unescape

MIN_LABEL_PX = 12
S = "{http://www.w3.org/2000/svg}"
_NUM = re.compile(r"-?\d+(?:\.\d+)?")


def _path_segments(d: str) -> list:
    """Straight (L) segments of a path; rounded-corner arcs are not strokes of their own."""
    from diagram_render import _parse_path
    return [(p, q) for kind, p, q in _parse_path(d) if kind == "L" and p != q]


def _inside(p, q, rect, tol=0.5) -> bool:
    x0, y0, x1, y1 = rect
    return (min(p[0], q[0]) < x1 - tol and max(p[0], q[0]) > x0 + tol
            and min(p[1], q[1]) < y1 - tol and max(p[1], q[1]) > y0 + tol)


def _overlap(p1, q1, p2, q2):
    """Length of the shared axis-aligned run of two segments, 0 when none."""
    if p1[1] == q1[1] == p2[1] == q2[1]:
        return max(0, min(max(p1[0], q1[0]), max(p2[0], q2[0])) - max(min(p1[0], q1[0]), min(p2[0], q2[0])))
    if p1[0] == q1[0] == p2[0] == q2[0]:
        return max(0, min(max(p1[1], q1[1]), max(p2[1], q2[1])) - max(min(p1[1], q1[1]), min(p2[1], q2[1])))
    return 0


def lint_geometry(lines: list, boxes: dict) -> list:
    """lines: [{name, from, to, segs, ends}], ends = box ids the line may touch;
    boxes: {id: (x0, y0, x1, y1)}."""
    fails, flat = [], []
    for ln in lines:
        for p, q in ln["segs"]:
            if p[0] != q[0] and p[1] != q[1]:
                fails.append(f"diagonal: {ln['name']} has a diagonal segment {p}->{q}")
                continue
            flat.append((ln, p, q))
            for bid, rect in boxes.items():
                if bid not in ln["ends"] and _inside(p, q, rect):
                    fails.append(f"crosses-box: {ln['name']} passes through box {bid}")
    seen = set()
    for i in range(len(flat)):
        for j in range(i + 1, len(flat)):
            (a, p1, q1), (b, p2, q2) = flat[i], flat[j]
            if a is b or _overlap(p1, q1, p2, q2) <= 0:
                continue
            key = (a["name"], b["name"])
            if key not in seen:
                seen.add(key)
                fails.append(f"shared-segment: {a['name']} and {b['name']} overlap on one run")
    return list(dict.fromkeys(fails))


def lint_pairs(pairs: list) -> list:
    """pairs: [(module, table)] one per drawn line; more than one per pair fails."""
    out, seen = [], {}
    for m, t in pairs:
        seen[(m, t)] = seen.get((m, t), 0) + 1
    for (m, t), n in seen.items():
        if n > 1:
            out.append(f"many-lines: {n} lines join {m} and {t} (one per module and table)")
    return out


# ---------------------------------------------------------------------------
# Option 6 SVG
# ---------------------------------------------------------------------------

def _rect(g):
    """Bounding box of a shape's outline: its first rect, polygon, or the table cylinder."""
    r = g.find(S + "rect")
    if r is not None:
        x, y = float(r.get("x")), float(r.get("y"))
        return (x, y, x + float(r.get("width")), y + float(r.get("height")))
    poly = g.find(S + "polygon")
    if poly is not None:
        pts = [tuple(map(float, c.split(","))) for c in poly.get("points").split()]
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        return (min(xs), min(ys), max(xs), max(ys))
    cap = g.find(S + "ellipse")
    cyl = g.find(S + "path")
    v = re.search(r"V(-?[\d.]+)", cyl.get("d") or "") if cyl is not None else None
    cx, cy, rx, ry = (float(cap.get(k)) for k in ("cx", "cy", "rx", "ry"))
    return (cx - rx, cy - ry, cx + rx, (float(v.group(1)) + ry) if v else cy + ry)


def _scale(root) -> float:
    vb = (root.get("viewBox") or "").split()
    try:
        return float(root.get("width")) / float(vb[2])
    except (TypeError, ValueError, IndexError, ZeroDivisionError):
        return 1.0


def lint_option6_svg(svg: str) -> list:
    root = ET.fromstring(svg)
    classes = lambda e: (e.get("class") or "").split()
    modules, tops, kids = {}, {}, {}
    for g in root.iter(S + "g"):
        c = classes(g)
        if "module" in c:
            modules[g.get("data-id")] = g
            for ch in g.iter(S + "g"):
                if ch is not g and "shape" in classes(ch):
                    kids.setdefault(g.get("data-id"), set()).add(ch.get("data-id"))
        elif "shape" in c and "shape-function" not in c and "shape-service" not in c:
            tops[g.get("data-id")] = g
    rel = {g.get("data-id"): int(g.get("data-rel") or 0) for g in list(modules.values()) + list(tops.values())}
    boxes = {mid: _rect(g) for mid, g in modules.items()}
    inner = {}
    for mid, g in modules.items():
        for ch in g.iter(S + "g"):
            if "shape" in classes(ch) and ch.get("data-id"):
                inner[ch.get("data-id")] = _rect(ch)
    boxes.update({i: r for i, r in inner.items() if i not in boxes})
    top_ids = set(modules) | {i for i, g in tops.items() if i not in inner}
    for i, g in tops.items():
        if i not in inner:
            boxes[i] = _rect(g)
    where = {f: m for m, fs in kids.items() for f in fs}

    # lines sit in a group translated by (0, MARGIN); bands' bodies share that offset, so compare in
    # the lines' own frame
    lines, pairs, linked = [], [], set()
    shift = {}
    for g in root.iter(S + "g"):
        if "lines" in classes(g):
            m = re.search(r"translate\(\s*(-?[\d.]+)[ ,]+(-?[\d.]+)", g.get("transform") or "")
            shift = (float(m.group(1)), float(m.group(2))) if m else (0.0, 0.0)
    # boxes drawn inside the same band frame as the lines' frame: their y is relative to the body
    # group's translate (same MARGIN), so no extra offset is needed for either
    for p in root.iter(S + "path"):
        if "line" not in classes(p):
            continue
        a, b = p.get("data-from"), p.get("data-to")
        owner = a if a in modules else where.get(a, a)
        ends = {a, b, owner} | kids.get(owner, set()) | kids.get(b, set())
        lines.append({"name": f"{a}->{b}", "from": a, "to": b, "segs": _path_segments(p.get("d") or ""), "ends": ends})
        linked.update({a, b, owner})
        if b.startswith("table:"):
            pairs.append((owner, b))
    fails = lint_geometry(lines, boxes)
    fails += lint_pairs(pairs)

    # small labels, measured at the size the SVG is shown
    k = _scale(root)
    for t in root.iter(S + "text"):
        fs = t.get("font-size")
        if fs and float(fs) * k < MIN_LABEL_PX - 1e-6:
            fails.append(f"small-label: {(t.text or '').strip()!r} is {float(fs) * k:g}px (min {MIN_LABEL_PX})")

    # chips name the tables a box reads or writes; a table chip links its box to that table
    chip_tables, chip_owner = set(), set()
    for g in root.iter(S + "g"):
        if "chip" in classes(g) and g.get("data-table"):
            chip_tables.add("table:" + g.get("data-table"))
    for tid, g in tops.items():
        if g.get("data-kind") == "route":
            chip_owner.add(tid)
    for mid, g in modules.items():
        if any("chip" in classes(c) for c in g.iter(S + "g")):
            chip_owner.add(mid)
    notes = " ".join((t.text or "") for g in root.iter(S + "g") if "db-note" in classes(g) for t in g.iter(S + "text"))
    marked = {mid for mid, g in modules.items()
              if any("no caller traced yet" in (t.text or "") for t in g.iter(S + "text"))}   # #321: says so on the box
    for bid in sorted(top_ids):
        ok = bid in marked or bid in linked or bid in chip_owner or rel.get(bid, 0) > 0 or (bid.startswith("table:") and (bid in chip_tables or bid[6:] in notes))
        if not ok:
            fails.append(f"no-link: box {bid} has no link")
    return fails


# ---------------------------------------------------------------------------
# The 17 Dec Map page (column/bus renderer, removed in #266)
# ---------------------------------------------------------------------------

_BOX = re.compile(r'<a class="mp-box[^"]*"[^>]*?data-node="([^"]+)"[^>]*?data-kind="(\w+)"[^>]*?'
                  r'data-code="([^"]*)"[^>]*?style="([^"]+)"')
_EDGE = re.compile(r'<path class="mp-edge"[^>]*?d="([^"]+)"[^>]*?data-from="([^"]*)"[^>]*?data-to="([^"]*)"')
_PX = lambda style, k: float(re.search(rf"{k}:(-?[\d.]+)px", style).group(1))
_FONT_PX = re.compile(r"\.(mp-[\w-]+)\s*\{[^}]*?font:\s*\d+\s+(\d+)px", re.S)


def lint_legacy_map_html(html: str, css: str = "") -> list:
    """Lint every diagram canvas on a legacy Map page. css (optional) is the stylesheet, used to find
    labels under 12 px."""
    fails = []
    for canvas in html.split('class="mp-canvas"')[1:]:
        boxes, module_of = {}, {}
        for nid, kind, code, style in _BOX.findall(canvas):
            x, y = _PX(style, "left"), _PX(style, "top")
            boxes[nid] = (x, y, x + _PX(style, "width"), y + _PX(style, "height"))
            module_of[nid] = unescape(code).split("#")[0] or nid
        lines, pairs, linked = [], [], set()
        for k, (d, a, b) in enumerate(_EDGE.findall(canvas)):
            a, b = unescape(a), unescape(b)
            lines.append({"name": f"{a}->{b}#{k}", "from": a, "to": b, "segs": _path_segments(unescape(d)), "ends": {a, b}})
            linked.update({a, b})
            if "--table:" in b:
                pairs.append((module_of.get(a, a), b))
        fails += lint_geometry(lines, boxes)
        fails += lint_pairs(pairs)
        fails += [f"no-link: box {n} has no link" for n in boxes if n not in linked]
    for cls, px in _FONT_PX.findall(css or ""):
        if int(px) < MIN_LABEL_PX and f'class="{cls}' in html or (int(px) < MIN_LABEL_PX and f'"{cls}"' in html):
            fails.append(f"small-label: .{cls} is {px}px (min {MIN_LABEL_PX})")
    return fails
