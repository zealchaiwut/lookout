"""diagram_render.py — inline-SVG diagram renderer for feature graphs (#131).

Turns a feature graph (schemas/feature_graph.schema.json) into inline SVG in
the diagram-design grammar, and lints generated SVG for geometry faults.

Grammar
* Columns are runtime zones (first appearance order); each zone is a dashed
  boundary rectangle labelled from the target's `runtimes` map.
* Connectors are orthogonal polylines with r=8 rounded corners. Attach points
  on a node side are fanned (evenly spaced, never shared between edges) and
  every edge gets its own vertical channel, so strokes never overlap.
  Edges that skip a column travel in a lane above the zones, never behind a
  box.
* Arrow labels are <= 14 characters and sit on paper (--bg) masks.
* At most 2 accent nodes: LLM nodes first, then the highest fan-in node.
* More than 9 nodes: split into one overview (one node per group) plus one
  detail diagram per group, each <= 9 nodes.
* Every SVG carries role="img" and a <title>.

Lint (`lint_svg`): no diagonals, label gap, no shared strokes, no transit
behind a non-endpoint box, plus role/title and accent-count checks.

Usage: python3 diagram_render.py <target> <feature-id> [--vault D]
           [--targets-yaml F] [--out DIR]
Renders the stored graph, lints it, writes SVGs to --out when given, and
exits 1 if any lint failure is found.
"""
import argparse
import hashlib
import json
import re
import sys
import xml.etree.ElementTree as ET
from html import escape
from pathlib import Path

REPO_ROOT = Path(__file__).parent

MAX_NODES = 9
MAX_LABEL = 14
CORNER_R = 8
NODE_W = 220
NODE_MIN_H = 48
ZONE_PAD = 14
ZONE_HEAD = 30
ROW_GAP = 36
GAP_PAD = 28
SLOT_W = 132          # one channel slot; wide enough for a 14-char label mask
LANE_STEP = 22
LANE_TOP = 20
LABEL_H = 20
LABEL_GAP = 4         # minimum clearance between a label mask and any box/mask
CHAR_W = 7.9
MARGIN = 20


# ---------------------------------------------------------------------------
# Graph helpers
# ---------------------------------------------------------------------------

def _zone(n: dict) -> str:
    return n.get("runtime") or "unknown"


def _order_nodes(graph: dict) -> list:
    """Nodes in BFS order from the entry points, then any leftovers."""
    nodes = [n for n in graph.get("nodes") or [] if n.get("id")]
    byid = {n["id"]: n for n in nodes}
    out_edges = {}
    for e in graph.get("edges") or []:
        out_edges.setdefault(e.get("from"), []).append(e.get("to"))
    seen, order = set(), []
    queue = [i for i in graph.get("entry_points") or [] if i in byid]
    queue += [n["id"] for n in nodes if n["id"] not in queue]
    for start in queue:
        if start in seen:
            continue
        frontier = [start]
        seen.add(start)
        while frontier:
            cur = frontier.pop(0)
            order.append(byid[cur])
            for nxt in out_edges.get(cur, []):
                if nxt in byid and nxt not in seen:
                    seen.add(nxt)
                    frontier.append(nxt)
    return order


def _clean_edges(graph: dict, ids: set) -> list:
    seen, out = set(), []
    for e in graph.get("edges") or []:
        a, b = e.get("from"), e.get("to")
        if a in ids and b in ids and a != b and (a, b) not in seen:
            seen.add((a, b))
            out.append(e)
    return out


def pick_accents(nodes: list, edges: list) -> set:
    """LLM nodes first (max 2), then the highest fan-in node; never > 2."""
    focal = [n["id"] for n in nodes if n.get("focal")][:2]
    if focal:  # a caller that names its focal node(s) gets exactly those
        return set(focal)
    accents = [n["id"] for n in nodes if n.get("type") == "llm"][:2]
    if len(accents) < 2:
        fan = {}
        for e in edges:
            fan[e["to"]] = fan.get(e["to"], 0) + 1
        best = _best(accents, nodes, fan)
        if best:
            accents.append(best)
    return set(accents)


def _best(exclude: list, nodes: list, fan: dict):
    best, best_n = None, 0
    for n in nodes:
        if n["id"] in exclude:
            continue
        if fan.get(n["id"], 0) > best_n:
            best, best_n = n["id"], fan[n["id"]]
    return best


# ---------------------------------------------------------------------------
# Splitting
# ---------------------------------------------------------------------------

def split_graph(graph: dict, max_nodes: int = MAX_NODES) -> list:
    """Return [{kind, name, title, graph}]. One entry when it already fits."""
    ordered = _order_nodes(graph)
    title = graph.get("title") or graph.get("slug") or "Feature"
    if len(ordered) <= max_nodes:
        return [{"kind": "single", "name": "diagram", "title": title,
                 "graph": dict(graph, nodes=ordered)}]

    by_zone, zones = {}, []
    for n in ordered:
        z = _zone(n)
        if z not in by_zone:
            by_zone[z] = []
            zones.append(z)
        by_zone[z].append(n)

    groups = []  # (zone, label, [nodes])
    for z in zones:
        members = by_zone[z]
        k = -(-len(members) // max_nodes)
        size = -(-len(members) // k)
        for i in range(k):
            chunk = members[i * size:(i + 1) * size]
            label = z if k == 1 else f"{z} {i + 1}/{k}"
            groups.append((z, label, chunk))

    gid = {}
    for gi, (_, _, chunk) in enumerate(groups):
        for n in chunk:
            gid[n["id"]] = f"g{gi}"

    ov_nodes = []
    for gi, (z, label, chunk) in enumerate(groups):
        has_llm = any(n.get("type") == "llm" for n in chunk)
        ov_nodes.append({"id": f"g{gi}", "type": "llm" if has_llm else "group",
                         "title": f"{label} ({len(chunk)})", "runtime": z,
                         "summary": f"{len(chunk)} nodes in {label}"})
    counts = {}
    for e in _clean_edges(graph, set(gid)):
        a, b = gid[e["from"]], gid[e["to"]]
        if a != b:
            counts[(a, b)] = counts.get((a, b), 0) + 1
    ov_edges = [{"from": a, "to": b, "label": f"{c} edge" + ("s" if c > 1 else "")}
                for (a, b), c in counts.items()]
    entry_groups = []
    for ep in graph.get("entry_points") or []:
        if ep in gid and gid[ep] not in entry_groups:
            entry_groups.append(gid[ep])
    out = [{"kind": "overview", "name": "overview", "title": f"{title} — overview",
            "graph": {"title": f"{title} — overview", "nodes": ov_nodes,
                      "edges": ov_edges, "entry_points": entry_groups}}]
    for gi, (z, label, chunk) in enumerate(groups):
        ids = {n["id"] for n in chunk}
        sub = {"title": f"{title} — {label}", "nodes": chunk,
               "edges": _clean_edges(graph, ids),
               "entry_points": [i for i in graph.get("entry_points") or [] if i in ids]}
        out.append({"kind": "detail", "name": f"detail-{gi + 1}",
                    "title": sub["title"], "graph": sub})
    return out


# ---------------------------------------------------------------------------
# Layout + SVG
# ---------------------------------------------------------------------------

def _trim(s: str, n: int) -> str:
    s = str(s)
    return s if len(s) <= n else s[:n - 1] + "…"


def _simplify(pts: list) -> list:
    out = []
    for p in pts:
        if out and out[-1] == p:
            continue
        out.append(p)
    i = 1
    while i < len(out) - 1:
        a, b, c = out[i - 1], out[i], out[i + 1]
        if (a[0] == b[0] == c[0]) or (a[1] == b[1] == c[1]):
            del out[i]
        else:
            i += 1
    return out


def _rounded(pts: list) -> str:
    if len(pts) < 2:
        return ""
    d = [f"M{pts[0][0]} {pts[0][1]}"]
    for i in range(1, len(pts) - 1):
        p0, p1, p2 = pts[i - 1], pts[i], pts[i + 1]
        l1 = abs(p1[0] - p0[0]) + abs(p1[1] - p0[1])
        l2 = abs(p2[0] - p1[0]) + abs(p2[1] - p1[1])
        r = min(CORNER_R, l1 // 2, l2 // 2)
        d1 = ((p1[0] > p0[0]) - (p1[0] < p0[0]), (p1[1] > p0[1]) - (p1[1] < p0[1]))
        d2 = ((p2[0] > p1[0]) - (p2[0] < p1[0]), (p2[1] > p1[1]) - (p2[1] < p1[1]))
        sx, sy = p1[0] - d1[0] * r, p1[1] - d1[1] * r
        ex, ey = p1[0] + d2[0] * r, p1[1] + d2[1] * r
        sweep = 1 if d1[0] * d2[1] - d1[1] * d2[0] > 0 else 0
        d.append(f"L{sx} {sy}")
        d.append(f"A{r} {r} 0 0 {sweep} {ex} {ey}")
    d.append(f"L{pts[-1][0]} {pts[-1][1]}")
    return " ".join(d)


def _overlap(a: tuple, b: tuple, gap: int = 0) -> bool:
    return (a[0] < b[2] + gap and b[0] < a[2] + gap
            and a[1] < b[3] + gap and b[1] < a[3] + gap)


def render_svg(graph: dict, runtimes=None, title=None) -> str:
    """Render one graph (callers split first) to an inline SVG string."""
    runtimes = runtimes or {}
    nodes = _order_nodes(graph)
    ids = {n["id"] for n in nodes}
    edges = _clean_edges(graph, ids)
    title = title or graph.get("title") or "Diagram"
    accents = pick_accents(nodes, edges)

    zones = []
    for n in nodes:
        if _zone(n) not in zones:
            zones.append(_zone(n))
    fixed = [z for z in graph.get("zone_order") or [] if z in zones]
    zones = fixed + [z for z in zones if z not in fixed]  # caller-fixed column order (#177)
    col = {n["id"]: zones.index(_zone(n)) for n in nodes}
    row, counter = {}, {}
    for n in nodes:
        c = col[n["id"]]
        row[n["id"]] = counter.get(c, 0)
        counter[c] = row[n["id"]] + 1
    rank = {n["id"]: (col[n["id"]], row[n["id"]]) for n in nodes}
    ncol = max(len(zones), 1)

    # -- classify edges: sides, gaps, lanes ---------------------------------
    info = []
    for i, e in enumerate(edges):
        a, b = col[e["from"]], col[e["to"]]
        if b > a:
            sides, xg, eg = ("R", "L"), a, b - 1
        elif b < a:
            sides, xg, eg = ("L", "R"), a - 1, b
        else:
            sides, xg, eg = ("R", "R"), a, a
        info.append({"e": e, "i": i, "sides": sides, "xg": xg, "eg": eg,
                     "lane": xg != eg,
                     # fan-out: edges of one group share a trunk (adjacent columns only)
                     "fan": e.get("fan") if (b == a + 1) else None})

    slots = [0] * ncol
    fan_first = {}
    for inf in info:
        f = inf["fan"]
        if f and f in fan_first:
            inf["xslot"] = inf["eslot"] = fan_first[f]["xslot"]
            continue
        if f:
            fan_first[f] = inf
        inf["xslot"] = slots[inf["xg"]]
        slots[inf["xg"]] += 1
        if inf["lane"]:
            inf["eslot"] = slots[inf["eg"]]
            slots[inf["eg"]] += 1
        else:
            inf["eslot"] = inf["xslot"]
    lanes = [inf for inf in info if inf["lane"]]
    for k, inf in enumerate(lanes):
        inf["lane_y"] = LANE_TOP + LANE_STEP * k

    # -- attachments per (node, side) ----------------------------------------
    attach = {}
    for inf in info:
        e = inf["e"]
        if not (inf["fan"] and fan_first[inf["fan"]] is not inf):  # one attach point per fan-out
            attach.setdefault((e["from"], inf["sides"][0]), []).append((rank[e["to"]], inf["i"], "x"))
        attach.setdefault((e["to"], inf["sides"][1]), []).append((rank[e["from"]], inf["i"], "e"))
    for k in attach:
        attach[k].sort()

    height = {}
    for n in nodes:
        m = max([len(attach.get((n["id"], s), [])) for s in "LR"] + [0])
        height[n["id"]] = max(NODE_MIN_H, 12 * (m + 1))

    # -- geometry ------------------------------------------------------------
    gap_w = [2 * GAP_PAD + SLOT_W * max(s, 1) for s in slots]
    col_x, x = [], MARGIN
    for c in range(ncol):
        col_x.append(x + ZONE_PAD)
        x = col_x[c] + NODE_W + ZONE_PAD + gap_w[c] - 2 * ZONE_PAD
        x = col_x[c] + NODE_W + gap_w[c]
    zone_top = LANE_TOP + LANE_STEP * len(lanes) + 10
    pos, col_bottom = {}, {}
    for c in range(ncol):
        y = zone_top + ZONE_HEAD
        for n in nodes:
            if col[n["id"]] == c:
                pos[n["id"]] = (col_x[c], y)
                y += height[n["id"]] + ROW_GAP
        col_bottom[c] = y - ROW_GAP + ZONE_PAD
    width = col_x[-1] + NODE_W + gap_w[-1] + MARGIN
    total_h = max(col_bottom.values()) + MARGIN

    def box(nid):
        px, py = pos[nid]
        return (px, py, px + NODE_W, py + height[nid])

    def chan_x(g, slot):
        return col_x[g] + NODE_W + GAP_PAD + SLOT_W * slot + SLOT_W // 2

    # -- fanned attach y, unique within a gap --------------------------------
    used = {g: set() for g in range(ncol)}
    ay = {}
    for n in nodes:
        for s in "LR":
            lst = attach.get((n["id"], s), [])
            g = col[n["id"]] if s == "R" else col[n["id"]] - 1
            top, h = pos[n["id"]][1], height[n["id"]]
            for k, (_, ei, role) in enumerate(lst):
                y = top + round(h * (k + 1) / (len(lst) + 1))
                step = 0
                while y in used[g] and step < h:
                    step += 1
                    y = min(max(y + (step if step % 2 else -step), top + 3), top + h - 3)
                used[g].add(y)
                ay[(ei, role)] = y

    for inf in info:
        if inf["fan"] and fan_first[inf["fan"]] is not inf:
            ay[(inf["i"], "x")] = ay[(fan_first[inf["fan"]]["i"], "x")]

    # -- routes --------------------------------------------------------------
    routes = []
    for inf in info:
        e = inf["e"]
        s_id, t_id = e["from"], e["to"]
        sb, tb = box(s_id), box(t_id)
        ys, yt = ay[(inf["i"], "x")], ay[(inf["i"], "e")]
        x0 = sb[2] if inf["sides"][0] == "R" else sb[0]
        x1 = tb[0] if inf["sides"][1] == "L" else tb[2]
        cx = chan_x(inf["xg"], inf["xslot"])
        if not inf["lane"]:
            pts = [(x0, ys), (cx, ys), (cx, yt), (x1, yt)]
        else:
            ex = chan_x(inf["eg"], inf["eslot"])
            ly = inf["lane_y"]
            pts = [(x0, ys), (cx, ys), (cx, ly), (ex, ly), (ex, yt), (x1, yt)]
        routes.append(_simplify(pts))

    # -- labels --------------------------------------------------------------
    node_boxes = {n["id"]: box(n["id"]) for n in nodes}
    masks, label_of = [], {}
    for inf, pts in zip(info, routes):
        e = inf["e"]
        if inf["fan"] and fan_first[inf["fan"]] is not inf:
            continue
        text = _trim(e.get("label") or e.get("kind") or "", MAX_LABEL)
        if not text:
            continue
        w = int(len(text) * CHAR_W) + 10
        segs = [(pts[k], pts[k + 1]) for k in range(len(pts) - 1)]
        segs.sort(key=lambda s: -(abs(s[1][0] - s[0][0]) + abs(s[1][1] - s[0][1])))
        placed = None
        for (p, q) in segs:
            length = abs(q[0] - p[0]) + abs(q[1] - p[1])
            horiz = p[1] == q[1]
            need = (w if horiz else LABEL_H) + 2 * CORNER_R + 2
            if length < need:
                continue
            for frac in (0.5, 0.4, 0.6, 0.3, 0.7):
                mx = round(p[0] + (q[0] - p[0]) * frac)
                my = round(p[1] + (q[1] - p[1]) * frac)
                r = (mx - w // 2, my - LABEL_H // 2, mx + w // 2 + w % 2, my + LABEL_H // 2)
                if any(_overlap(r, b, LABEL_GAP) for b in node_boxes.values()):
                    continue
                if any(_overlap(r, m, LABEL_GAP) for m, _ in masks):
                    continue
                placed = (r, text)
                break
            if placed:
                break
        if placed:
            masks.append(placed)
            label_of[inf["i"]] = placed

    # -- emit ----------------------------------------------------------------
    uid = hashlib.sha1(title.encode()).hexdigest()[:8]
    tid, mid = f"dg-t-{uid}", f"dg-a-{uid}"
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" role="img" aria-labelledby="{tid}"'
         f' viewBox="0 0 {width} {total_h}"'
         + (f' width="{width}" height="{total_h}" style="max-width:none;display:block;margin:.8rem 0;">'
            if graph.get("natural_size") else
            f' width="100%" style="max-width:{width}px;height:auto;display:block;margin:.8rem 0;">'),
         f'<title id="{tid}">{escape(title)}</title>',
         f'<defs><marker id="{mid}" markerWidth="10" markerHeight="7" refX="10" refY="3.5"'
         f' orient="auto" markerUnits="userSpaceOnUse">'
         f'<polygon points="0,0 10,3.5 0,7" style="fill:var(--accent);"/></marker></defs>']

    for c, z in enumerate(zones):
        zx = col_x[c] - ZONE_PAD
        label = runtimes.get(z) or z
        o.append(f'<g class="zone" data-zone="{escape(z)}">'
                 f'<rect x="{zx}" y="{zone_top}" width="{NODE_W + 2 * ZONE_PAD}"'
                 f' height="{col_bottom[c] - zone_top}" rx="6" stroke-dasharray="6 4"'
                 f' style="fill:none;stroke:var(--border);stroke-width:1;"/>'
                 f'<text x="{zx + 10}" y="{zone_top + 18}"'
                 f' style="fill:var(--text-muted);font:13px var(--mono, monospace);">'
                 f'{escape(_trim(label, 28))}</text></g>')

    for inf, pts in zip(info, routes):
        e = inf["e"]
        fan = f' data-fan="{escape(str(inf["fan"]))}"' if inf["fan"] else ""
        o.append(f'<path class="edge" data-from="{escape(e["from"])}" data-to="{escape(e["to"])}"{fan}'
                 f' d="{_rounded(pts)}" marker-end="url(#{mid})"'
                 f' style="fill:none;stroke:var(--border);stroke-width:1.5;"/>')

    for n in nodes:
        bx = node_boxes[n["id"]]
        acc = n["id"] in accents
        stroke = "var(--accent)" if acc else "var(--border)"
        sw = 2 if acc else 1
        label = _trim(n.get("title") or n["id"], 24)
        tip = n.get("summary") or n.get("title") or n["id"]
        title_y, badge = (bx[1] + bx[3]) // 2 + 4, ""
        if n.get("badge"):  # runtime label under the title
            mid_y = (bx[1] + bx[3]) // 2
            title_y = mid_y - 3
            badge = (f'<text class="badge" x="{bx[0] + NODE_W // 2}" y="{mid_y + 16}" text-anchor="middle"'
                     f' style="fill:var(--text-muted);font:13px var(--mono, monospace);">'
                     f'{escape(_trim(n["badge"], 26))}</text>')
        href = n.get("href")
        extra = f' data-panel="{escape(n["panel"], quote=True)}"' if n.get("panel") else ""
        o.append((f'<a class="node-link" href="{escape(href, quote=True)}">' if href else "") +
                 f'<g class="node{" accent" if acc else ""}" data-id="{escape(n["id"])}"{extra}>'
                 f'<title>{escape(tip)}</title>'
                 f'<rect x="{bx[0]}" y="{bx[1]}" width="{NODE_W}" height="{bx[3] - bx[1]}" rx="3"'
                 f' style="fill:var(--surface);stroke:{stroke};stroke-width:{sw};"/>'
                 f'<text x="{bx[0] + NODE_W // 2}" y="{title_y}" text-anchor="middle"'
                 f' style="fill:var(--text);font:13px var(--mono, monospace);">'
                 f'{escape(label)}</text>{badge}</g>' + ("</a>" if href else ""))

    for ei, (r, text) in label_of.items():
        o.append(f'<g class="edge-label" data-edge="{ei}">'
                 f'<rect x="{r[0]}" y="{r[1]}" width="{r[2] - r[0]}" height="{r[3] - r[1]}"'
                 f' style="fill:var(--bg);stroke:none;"/>'
                 f'<text x="{(r[0] + r[2]) / 2:g}" y="{(r[1] + r[3]) // 2 + 4}" text-anchor="middle"'
                 f' style="fill:var(--text-muted);font:13px var(--mono, monospace);">'
                 f'{escape(text)}</text></g>')
    o.append("</svg>")
    return "\n".join(o)


def render_diagrams(graph: dict, runtimes=None) -> list:
    """Split if needed, render each part. [{kind,name,title,nodes,svg}]."""
    out = []
    for part in split_graph(graph):
        g = part["graph"]
        out.append({"kind": part["kind"], "name": part["name"], "title": part["title"],
                    "nodes": len(g["nodes"]),
                    "svg": render_svg(g, runtimes, part["title"])})
    return out


# ---------------------------------------------------------------------------
# Geometry lint
# ---------------------------------------------------------------------------

_TOK = re.compile(r"([MLA])\s*([-\d.\s,]+)")


def _parse_path(d: str) -> list:
    """-> [(kind, (x0,y0), (x1,y1))] with kind 'L' or 'A'."""
    segs, cur = [], None
    for cmd, rest in _TOK.findall(d):
        nums = [float(v) for v in re.split(r"[\s,]+", rest.strip()) if v]
        if cmd == "M":
            cur = (nums[0], nums[1])
        elif cmd == "L":
            nxt = (nums[0], nums[1])
            segs.append(("L", cur, nxt))
            cur = nxt
        elif cmd == "A":
            nxt = (nums[5], nums[6])
            segs.append(("A", cur, nxt))
            cur = nxt
    return segs


def _bbox(p, q):
    return (min(p[0], q[0]), min(p[1], q[1]), max(p[0], q[0]), max(p[1], q[1]))


def _strictly_inside(seg_box, rect) -> bool:
    return (seg_box[0] < rect[2] and seg_box[2] > rect[0]
            and seg_box[1] < rect[3] and seg_box[3] > rect[1])


def lint_svg(svg: str) -> list:
    """Return a list of failure strings; empty means clean."""
    fails = []
    try:
        root = ET.fromstring(svg)
    except ET.ParseError as ex:
        return [f"svg: not well-formed XML ({ex})"]
    ns = "{http://www.w3.org/2000/svg}"
    if root.get("role") != "img":
        fails.append("svg: missing role=\"img\"")
    t = root.find(f"{ns}title")
    if t is None or not (t.text or "").strip():
        fails.append("svg: missing <title>")

    nodes = {}
    accents = 0
    for g in root.iter(f"{ns}g"):
        cls = (g.get("class") or "").split()
        if "node" in cls:
            r = g.find(f"{ns}rect")
            x, y = float(r.get("x")), float(r.get("y"))
            nodes[g.get("data-id")] = (x, y, x + float(r.get("width")), y + float(r.get("height")))
            accents += "accent" in cls
    if accents > 2:
        fails.append(f"accent: {accents} accent nodes (max 2)")

    edges, fans = [], []
    for p in root.iter(f"{ns}path"):
        if "edge" in (p.get("class") or "").split():
            edges.append((p.get("data-from"), p.get("data-to"), _parse_path(p.get("d") or "")))
            fans.append(p.get("data-fan"))

    for a, b, segs in edges:
        name = f"{a}->{b}"
        for kind, p, q in segs:
            if kind == "L" and p[0] != q[0] and p[1] != q[1]:
                fails.append(f"diagonal: {name} has a diagonal segment {p}->{q}")
            sb = _bbox(p, q)
            for nid, rect in nodes.items():
                if nid in (a, b):
                    continue
                if _strictly_inside(sb, rect):
                    fails.append(f"transit: {name} passes behind box {nid}")

    # shared strokes: collinear overlapping straight segments on different edges
    flat = []
    for idx, (a, b, segs) in enumerate(edges):
        for kind, p, q in segs:
            if kind == "L" and p != q:
                flat.append((idx, f"{a}->{b}", p, q))
    for i in range(len(flat)):
        for j in range(i + 1, len(flat)):
            ia, na, p1, q1 = flat[i]
            ib, nb, p2, q2 = flat[j]
            if ia == ib or (fans[ia] and fans[ia] == fans[ib]):  # same fan-out shares its trunk
                continue
            if p1[1] == q1[1] == p2[1] == q2[1]:
                lo = max(min(p1[0], q1[0]), min(p2[0], q2[0]))
                hi = min(max(p1[0], q1[0]), max(p2[0], q2[0]))
                if hi > lo:
                    fails.append(f"shared-stroke: {na} and {nb} overlap horizontally at y={p1[1]:g}")
            elif p1[0] == q1[0] == p2[0] == q2[0]:
                lo = max(min(p1[1], q1[1]), min(p2[1], q2[1]))
                hi = min(max(p1[1], q1[1]), max(p2[1], q2[1]))
                if hi > lo:
                    fails.append(f"shared-stroke: {na} and {nb} overlap vertically at x={p1[0]:g}")

    # label gap + length
    masks = []
    for g in root.iter(f"{ns}g"):
        if "edge-label" in (g.get("class") or "").split():
            r = g.find(f"{ns}rect")
            tx = g.find(f"{ns}text")
            x, y = float(r.get("x")), float(r.get("y"))
            rect = (x, y, x + float(r.get("width")), y + float(r.get("height")))
            text = (tx.text or "") if tx is not None else ""
            if len(text) > MAX_LABEL:
                fails.append(f"label: {text!r} longer than {MAX_LABEL} characters")
            for nid, nb in nodes.items():
                if _overlap(rect, nb, LABEL_GAP):
                    fails.append(f"label-gap: {text!r} within {LABEL_GAP}px of box {nid}")
            for other, otext in masks:
                if _overlap(rect, other, LABEL_GAP):
                    fails.append(f"label-gap: {text!r} within {LABEL_GAP}px of label {otext!r}")
            masks.append((rect, text))
    return fails


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main(argv=None) -> int:
    import classify_graph
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("target")
    ap.add_argument("feature")
    ap.add_argument("--vault", default=str(REPO_ROOT / "vault"))
    ap.add_argument("--targets-yaml", default=str(REPO_ROOT / "targets.yaml"))
    ap.add_argument("--out")
    args = ap.parse_args(argv)
    gp = Path(args.vault) / "projects" / args.target / "features" / f"{args.feature}.json"
    if not gp.is_file():
        print(f"no graph at {gp}", file=sys.stderr)
        return 2
    graph = json.loads(gp.read_text())
    runtimes = {k: v for k, v in classify_graph.load_runtimes(args.target, args.targets_yaml).items()
                if not any(c in k for c in ("/", "*", "."))}
    bad = 0
    for d in render_diagrams(graph, runtimes):
        fails = lint_svg(d["svg"])
        bad += len(fails)
        print(f"{d['name']}: {d['nodes']} nodes, {len(fails)} lint failure(s)")
        for f in fails:
            print(f"  {f}")
        if args.out:
            out = Path(args.out)
            out.mkdir(parents=True, exist_ok=True)
            (out / f"{args.feature}-{d['name']}.svg").write_text(d["svg"])
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())


# ---------------------------------------------------------------------------
# Option 6 (#263 F2): shapes per kind, tinted layer bands, legend.
# Drawn from the F1 diagram model (diagram_model.build_diagram_model).
# Positions here are a simple stacked placement; F3 owns the real layout.
# ---------------------------------------------------------------------------

V6_INK = "#2d3142"
V6_GREY = "#4f5d75"          # call lines
V6_WRITE = "#6a3fa0"         # write lines and tables (database purple)
V6_BLUE = "#2e5aa8"
V6_ACCENT = "#bf4520"
V6_FN_FILL, V6_FN_STROKE = "#f7f8fa", "#c9cdd6"
V6_BAND = {   # layer id -> (tint, ink, icon)
    "screen": ("#fdf3e3", "#9a6212", "▭"),
    "api": ("#e8f0fd", V6_BLUE, "◍"),
    "backend": ("#e4f3ec", "#2f7d4f", "☰"),
    "database": ("#efe9f8", V6_WRITE, "⛁"),
    "worker": ("#fde9e9", "#a33a3a", "⟳"),
}
V6_FONT = "Geist, system-ui, sans-serif"
V6_MONO = "'Geist Mono', monospace"
V6_FS = 13            # every label is >= 12 px
V6_FN_W, V6_FN_H = 190, 36
V6_SVC_W, V6_SVC_H = 250, 52
V6_TBL_W, V6_TBL_H = 190, 56
V6_ROUTE_W, V6_ROUTE_H = 230, 44


def _t(x, y, s, cls="", size=V6_FS, mono=True, weight=None, fill=V6_INK, anchor="start"):
    w = f' font-weight="{weight}"' if weight else ""
    c = f' class="{cls}"' if cls else ""
    return (f'<text{c} x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}" fill="{fill}"'
            f' font-family="{V6_MONO if mono else V6_FONT}"{w}>{escape(str(s))}</text>')


def shape_screen(x, y, w, h, label, nid=""):
    return (f'<g class="shape shape-screen" data-kind="screen" data-id="{escape(nid)}">'
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="#fff" stroke="{V6_INK}" stroke-width="1.5"/>'
            f'<path class="topbar" d="M{x} {y + 6}A6 6 0 0 1 {x + 6} {y}H{x + w - 6}A6 6 0 0 1 {x + w} {y + 6}V{y + 14}H{x}Z" fill="{V6_INK}"/>'
            + _t(x + w / 2, y + h / 2 + 10, label, anchor="middle") + '</g>')


def shape_route(x, y, w, h, label, nid=""):
    return (f'<g class="shape shape-route" data-kind="route" data-id="{escape(nid)}">'
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{h / 2:g}" fill="#eaf0fb" stroke="{V6_BLUE}" stroke-width="1.5"/>'
            + _t(x + w / 2, y + h / 2 + 4.5, label, anchor="middle") + '</g>')


def shape_service(x, y, w, h, label, nid="", entry=False):
    stroke = V6_ACCENT if entry else V6_INK
    cls = "shape shape-service" + (" entry" if entry else "")
    out = (f'<g class="{cls}" data-kind="service" data-id="{escape(nid)}">'
           f'<rect class="shadow" x="{x}" y="{y + 3}" width="{w}" height="{h}" rx="7" fill="{V6_INK}"/>'
           f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="7" fill="#fff" stroke="{stroke}" stroke-width="2.5"/>')
    if entry:
        out += _t(x + 14, y + 22, label, weight=600) + _t(x + 14, y + 40, "entry", cls="sublabel", size=12, mono=False, fill=V6_GREY)
    else:
        out += _t(x + 14, y + h / 2 + 4.5, label, weight=600)
    return out + '</g>'


def shape_function(x, y, w, h, label, nid=""):
    return (f'<g class="shape shape-function" data-kind="function" data-id="{escape(nid)}">'
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="4" fill="{V6_FN_FILL}" stroke="{V6_FN_STROKE}" stroke-width="1.5"/>'
            + _t(x + 10, y + h / 2 + 4.5, "ƒ", cls="fn-mark", mono=False, fill=V6_GREY)
            + _t(x + 26, y + h / 2 + 4.5, label) + '</g>')


def shape_table(x, y, w, h, label, nid="", dashed=False):
    ry = 9
    d = (f"M{x} {y + ry}A{w / 2:g} {ry} 0 0 1 {x + w} {y + ry}V{y + h - ry}"
         f"A{w / 2:g} {ry} 0 0 1 {x} {y + h - ry}Z")
    dash = ' stroke-dasharray="5 4"' if dashed else ""
    return (f'<g class="shape shape-table" data-kind="table" data-id="{escape(nid)}">'
            f'<path class="cylinder" d="{d}" fill="#fff" stroke="{V6_WRITE}" stroke-width="1.5"{dash}/>'
            f'<ellipse class="cap" cx="{x + w / 2:g}" cy="{y + ry}" rx="{w / 2:g}" ry="{ry}" fill="none" stroke="{V6_WRITE}" stroke-width="1.5"{dash}/>'
            + _t(x + w / 2, y + h / 2 + 8, label, anchor="middle") + '</g>')


def shape_job(x, y, w, h, label, nid=""):
    sk = 14
    pts = f"{x + sk},{y} {x + w},{y} {x + w - sk},{y + h} {x},{y + h}"
    return (f'<g class="shape shape-job" data-kind="job" data-id="{escape(nid)}">'
            f'<polygon points="{pts}" fill="#fff" stroke="#a33a3a" stroke-width="1.5"/>'
            + _t(x + w / 2, y + h / 2 + 4.5, label, anchor="middle") + '</g>')


def _band_title(layer, num):
    rt = layer.get("runtime") or ""
    return f"{num}. {layer['name']}" + (f" · {rt}" if rt else "")


def _legend(model, kinds):
    rel = {r["kind"] for r in model.get("relations") or []}
    has_fn = any(m["functions"] for m in model.get("modules") or [])
    entries = []   # (key, label)
    for key, label, on in (("screen", "Screen", "screen" in kinds), ("route", "API route", "route" in kinds),
                           ("service", "Service", "module" in kinds), ("function", "Function", has_fn),
                           ("table", "Table", "table" in kinds), ("job", "Worker job", "job" in kinds),
                           ("calls", "calls", "calls" in rel), ("writes", "writes", "writes" in rel),
                           ("reads", "reads X", "reads" in rel)):
        if on:
            entries.append((key, label))
    return entries


def _legend_svg(entries, x, y):
    out, cx = [f'<g class="legend">'], x
    for key, label in entries:
        out.append(f'<g class="legend-item" data-kind="{key}">')
        if key == "screen":
            out.append(f'<rect x="{cx}" y="{y}" width="34" height="22" rx="3" fill="#fff" stroke="{V6_INK}"/><rect x="{cx}" y="{y}" width="34" height="5" fill="{V6_INK}"/>'); cx += 42
        elif key == "route":
            out.append(f'<rect x="{cx}" y="{y}" width="34" height="22" rx="11" fill="#eaf0fb" stroke="{V6_BLUE}"/>'); cx += 42
        elif key == "service":
            out.append(f'<rect x="{cx}" y="{y}" width="34" height="22" rx="5" fill="#fff" stroke="{V6_INK}" stroke-width="2"/>'); cx += 42
        elif key == "function":
            out.append(f'<rect x="{cx}" y="{y}" width="34" height="22" rx="3" fill="{V6_FN_FILL}" stroke="{V6_FN_STROKE}"/>'); cx += 42
        elif key == "table":
            out.append(f'<rect x="{cx}" y="{y}" width="34" height="22" rx="11" fill="#fff" stroke="{V6_WRITE}"/>'); cx += 42
        elif key == "job":
            out.append(f'<polygon points="{cx + 6},{y} {cx + 34},{y} {cx + 28},{y + 22} {cx},{y + 22}" fill="#fff" stroke="#a33a3a"/>'); cx += 42
        elif key in ("calls", "writes"):
            col = V6_GREY if key == "calls" else V6_WRITE
            out.append(f'<line x1="{cx}" y1="{y + 11}" x2="{cx + 34}" y2="{y + 11}" stroke="{col}" stroke-width="2"/>'); cx += 42
        else:
            out.append(f'<rect x="{cx}" y="{y + 2}" width="52" height="19" rx="9" fill="#e8f0fd"/>'
                       + _t(cx + 26, y + 16, "reads X", size=12, mono=False, fill=V6_BLUE, anchor="middle")); cx += 60
        text = "reads as a chip, not a line" if key == "reads" else label
        if key != "reads":
            pass
        out.append(_t(cx, y + 16, text, cls="legend-label", size=V6_FS, mono=False, fill=V6_GREY))
        cx += int(len(text) * 7.4) + 28
        out.append('</g>')
    out.append('</g>')
    return "".join(out), cx


def render_layers_svg(model: dict, title=None) -> str:
    """Option 6 shapes, tinted bands and legend for one diagram model."""
    layers = model.get("layers") or []
    mods = {m["id"]: m for m in model.get("modules") or []}
    kinds = {i["kind"] for l in layers for i in l["items"]}
    pad, gap, head = 16, 28, 44
    x, band_h, parts = MARGIN, 0, []
    bands = []
    for num, layer in enumerate(layers, 1):
        items, y, body = layer["items"], head + 8, []
        lid = layer["id"]
        if lid == "backend":
            inner_w = 2 * V6_FN_W + 3 * pad
            for it in items:
                m = mods.get(it["id"]) or {"functions": [], "name": it["title"], "entry": None}
                fns = m["functions"]
                entry = next((f for f in fns if f["id"] == m.get("entry")), None)
                rest = [f for f in fns if f is not entry]
                rows = (len(rest) + 1) // 2
                ih = 34 + (V6_SVC_H + pad if entry else 0) + rows * (V6_FN_H + 10) + pad
                bx = x + pad
                g = [f'<g class="module" data-id="{escape(m.get("id", it["id"]))}">'
                     f'<rect x="{bx}" y="{y}" width="{inner_w}" height="{ih}" rx="10" fill="#fff" stroke="{V6_INK}" stroke-width="2"/>',
                     _t(bx + pad, y + 24, f"{m['name']} · {len(fns)} function{'' if len(fns) == 1 else 's'}", mono=False, weight=600)]
                cy = y + 34
                if entry:
                    g.append(shape_service(bx + pad, cy, V6_SVC_W, V6_SVC_H, entry["name"], entry["id"], entry=True)); cy += V6_SVC_H + pad
                for i, f in enumerate(rest):
                    g.append(shape_function(bx + pad + (i % 2) * (V6_FN_W + pad), cy + (i // 2) * (V6_FN_H + 10),
                                            V6_FN_W, V6_FN_H, f["name"], f["id"]))
                if not fns:
                    g.append(shape_service(bx + pad, cy, V6_SVC_W, V6_SVC_H, m["name"], it["id"]))
                    ih = max(ih, 34 + V6_SVC_H + pad)
                body.append("".join(g) + "</g>")
                y += ih + pad
            bw = inner_w + 2 * pad
        else:
            iw, ih, fn = {"screen": (V6_ROUTE_W, 56, shape_screen), "api": (V6_ROUTE_W, V6_ROUTE_H, shape_route),
                          "database": (V6_TBL_W, V6_TBL_H, shape_table), "worker": (V6_ROUTE_W, 44, shape_job)}[lid]
            for it in items:
                label = it["title"]
                body.append(fn(x + pad, y, iw, ih, label, it["id"]))
                y += ih + pad
            bw = iw + 2 * pad
        bands.append((x, bw, y, layer, num, "".join(body)))
        band_h = max(band_h, y)
        x += bw + gap
    band_h += pad
    for bx, bw, _y, layer, num, body in bands:
        tint, ink, icon = V6_BAND[layer["id"]]
        parts.append(f'<g class="band band-{layer["id"]}" data-layer="{layer["id"]}">'
                     f'<rect class="band-bg" x="{bx}" y="{MARGIN}" width="{bw}" height="{band_h}" rx="14" fill="{tint}"/>'
                     + _t(bx + pad, MARGIN + 28, icon, cls="band-icon", size=16, mono=False, fill=ink)
                     + _t(bx + pad + 24, MARGIN + 28, _band_title(layer, num), cls="band-title", size=15, mono=False, weight=600, fill=V6_INK)
                     + f'<g transform="translate(0,{MARGIN})">{body}</g></g>')
    ly = MARGIN + band_h + 24
    leg, lw = _legend_svg(_legend(model, kinds), MARGIN, ly)
    width = max(x - gap + MARGIN, lw, 2 * MARGIN + 100)
    height = ly + 22 + MARGIN
    ttl = escape(title or model.get("title") or "Diagram")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" role="img" viewBox="0 0 {width} {height}" width="{width}" height="{height}" '
            f'font-family="{V6_FONT}"><title>{ttl}</title>' + "".join(parts) + leg + '</svg>')
