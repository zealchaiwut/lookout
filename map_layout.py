"""map_layout.py — layered layout and lane routing for the feature Map (#213).

Pure geometry, no HTML. A feature's boxes are placed in layers by call depth
inside runtime bands (screen, API route, service, called functions, tables, left
to right), so most edges run between neighbouring layers.

Routing grammar
* Every edge gets its own lane: orthogonal polyline with rounded corners, its
  own vertical channel in each gap it passes, its own attach point on a card
  side (unique within a gap) and, when it skips a layer, its own horizontal
  lane above the bands. Gap width grows with the number of edges in it, so no
  two edges share a segment.
* Edges within one layer leave and enter on the card's right side and loop
  through the gap beside it: a short arc, never through a column gap bus.
* Labels wrap to at most as many lines as needed (two when it fits); nothing is
  ever cut with an ellipsis.

`layout(...)` input
  nodes  {id: {"runtime": band key, "rank": int, "row": int, "title": str}}
  edges  [{"from": id, "to": id}]  (self loops are ignored)
  bands  [band key, ...] left to right
Output  {"width","height","bands":[{key,x,w,h}],"cards":{id:{x,y,w,h,lines}},
         "routes":[{"i","from","to","pts"}]}
"""
import re

BOX_W = 176
BOX_W_MAX = 288
BAND_PAD = 18
BAND_HEAD = 40
ROW_GAP = 26
GAP_PAD = 14
CH_STEP = 14          # one vertical channel
ATTACH_STEP = 14      # minimum spacing between attach points in one gap
LANE_STEP = 14
LANE_TOP = 14
MARGIN = 16
CHAR_W = 8.0
CARD_PAD_X = 24
LINE_H = 17
CORNER_R = 8
_BREAK = re.compile(r"(?<=[_./\-\s:])")


def wrap_label(text: str, n: int) -> list:
    """Greedy wrap into lines of <= n chars, breaking after _ . / - : or space."""
    text = str(text)
    lines, cur = [], ""
    for tok in (t for t in _BREAK.split(text) if t):
        while len(tok) > n:                       # a token longer than a line: hard split
            room = n - len(cur)
            if room <= 2 and cur:
                lines.append(cur)
                cur = ""
                room = n
            cur, tok = cur + tok[:room], tok[room:]
            lines.append(cur)
            cur = ""
        if len(cur) + len(tok) > n and cur:
            lines.append(cur.rstrip())
            cur = ""
        cur += tok
    if cur.strip():
        lines.append(cur.rstrip())
    return [l for l in lines if l.strip()] or [text]


def fit_label(text: str, width: int = BOX_W) -> tuple:
    """-> (lines, width): two lines at the base width, a wider card before a third line."""
    n = max(int((width - CARD_PAD_X) / CHAR_W), 8)
    lines = wrap_label(text, n)
    w = width
    while len(lines) > 2 and w < BOX_W_MAX:
        w += 16
        n = int((w - CARD_PAD_X) / CHAR_W)
        lines = wrap_label(text, n)
    return lines, w


def simplify(pts: list) -> list:
    out = []
    for p in pts:
        if not out or out[-1] != p:
            out.append(p)
    i = 1
    while i < len(out) - 1:
        a, b, c = out[i - 1], out[i], out[i + 1]
        if a[0] == b[0] == c[0] or a[1] == b[1] == c[1]:
            del out[i]
        else:
            i += 1
    return out


def rounded(pts: list) -> str:
    """SVG path through orthogonal points with r<=8 rounded corners."""
    if len(pts) < 2:
        return ""
    d = [f"M{pts[0][0]:g} {pts[0][1]:g}"]
    for i in range(1, len(pts) - 1):
        p0, p1, p2 = pts[i - 1], pts[i], pts[i + 1]
        l1 = abs(p1[0] - p0[0]) + abs(p1[1] - p0[1])
        l2 = abs(p2[0] - p1[0]) + abs(p2[1] - p1[1])
        r = min(CORNER_R, l1 / 2, l2 / 2)
        d1 = ((p1[0] > p0[0]) - (p1[0] < p0[0]), (p1[1] > p0[1]) - (p1[1] < p0[1]))
        d2 = ((p2[0] > p1[0]) - (p2[0] < p1[0]), (p2[1] > p1[1]) - (p2[1] < p1[1]))
        sx, sy = p1[0] - d1[0] * r, p1[1] - d1[1] * r
        ex, ey = p1[0] + d2[0] * r, p1[1] + d2[1] * r
        sweep = 1 if d1[0] * d2[1] - d1[1] * d2[0] > 0 else 0
        d.append(f"L{sx:g} {sy:g}")
        d.append(f"A{r:g} {r:g} 0 0 {sweep} {ex:g} {ey:g}")
    d.append(f"L{pts[-1][0]:g} {pts[-1][1]:g}")
    return " ".join(d)


def _free_y(y: float, top: float, h: float, used: list) -> float:
    """Nearest y on this card side that is >= ATTACH_STEP from every y already used in the gap."""
    lo, hi = top + 6, top + h - 6
    for step in range(0, 400):
        for cand in ((y,) if step == 0 else (y + step * 2, y - step * 2)):
            if lo <= cand <= hi and all(abs(cand - u) >= ATTACH_STEP for u in used):
                return cand
    return y  # no room: caller sized the card from the edge count, so this is unreachable in practice


def layout(nodes: dict, edges: list, bands: list) -> dict:
    ids = list(nodes)
    # -- slots: (band, depth) left to right ------------------------------------
    bidx = {b: k for k, b in enumerate(bands)}
    keyed = sorted({(bidx.get(nodes[i]["runtime"], len(bands)), nodes[i].get("rank", 0)) for i in ids})
    slot_index = {k: s for s, k in enumerate(keyed)}
    slot = {i: slot_index[(bidx.get(nodes[i]["runtime"], len(bands)), nodes[i].get("rank", 0))] for i in ids}
    nslot = len(keyed)
    members = [[] for _ in range(nslot)]
    for i in sorted(ids, key=lambda i: (nodes[i].get("row", 0), ids.index(i))):
        members[slot[i]].append(i)

    # -- edge classes ------------------------------------------------------------
    info = []
    for i, e in enumerate(edges):
        a, b = e["from"], e["to"]
        if a == b or a not in nodes or b not in nodes:
            continue
        sa, sb = slot[a], slot[b]
        if sb > sa:
            sides, gs, ge = ("R", "L"), sa + 1, sb
        elif sb < sa:
            sides, gs, ge = ("L", "R"), sa, sb + 1
        else:
            sides, gs, ge = ("R", "R"), sa + 1, sa + 1
        info.append({"i": i, "from": a, "to": b, "sides": sides, "gs": gs, "ge": ge, "lane": gs != ge})
    lanes = [x for x in info if x["lane"]]
    for k, x in enumerate(lanes):
        x["ly"] = LANE_TOP + LANE_STEP * k
    lane_h = LANE_TOP + LANE_STEP * len(lanes) + (10 if lanes else 0)

    # -- card sizes --------------------------------------------------------------
    count = {}
    for x in info:
        count[(x["from"], x["sides"][0])] = count.get((x["from"], x["sides"][0]), 0) + 1
        count[(x["to"], x["sides"][1])] = count.get((x["to"], x["sides"][1]), 0) + 1
    lines, width = {}, {}
    for i in ids:
        lines[i], width[i] = fit_label(nodes[i].get("title") or i)
    slot_w = [max([width[i] for i in m] or [BOX_W]) for m in members]
    height = {}
    for i in ids:
        need = max(count.get((i, "L"), 0), count.get((i, "R"), 0)) + 1
        height[i] = max(32 + LINE_H * len(lines[i]), ATTACH_STEP * need + 4)

    # -- vertical placement --------------------------------------------------------
    top0 = lane_h + BAND_HEAD
    y_of, bottom = {}, top0
    for m in members:
        y = top0
        for i in m:
            y_of[i] = y
            y += height[i] + ROW_GAP
        bottom = max(bottom, y - ROW_GAP)
    band_top, band_h = lane_h, bottom + BAND_PAD - lane_h

    # -- attach points: unique y within a gap ----------------------------------------
    sides_of = {}
    for x in info:
        sides_of.setdefault((x["from"], x["sides"][0]), []).append((x, "s", x["to"]))
        sides_of.setdefault((x["to"], x["sides"][1]), []).append((x, "e", x["from"]))
    used = {}
    ay = {}
    for i in ids:
        for side in "LR":
            lst = sides_of.get((i, side), [])
            lst.sort(key=lambda t: (y_of[t[2]] + height[t[2]] / 2, t[0]["i"], t[1]))
            gap = slot[i] + 1 if side == "R" else slot[i]
            for k, (x, role, _) in enumerate(lst):
                want = y_of[i] + height[i] * (k + 1) / (len(lst) + 1)
                y = _free_y(want, y_of[i], height[i], used.setdefault(gap, []))
                used[gap].append(y)
                ay[(x["i"], role)] = round(y)

    # -- channels: one per edge per gap, ordered to limit crossings --------------------
    chan = {}
    per_gap = {}
    for x in info:
        ys, yt = ay[(x["i"], "s")], ay[(x["i"], "e")]
        if not x["lane"]:
            grp = 0 if yt >= ys else 1
            key = (-ys) if grp == 0 else ys
            per_gap.setdefault(x["gs"], []).append((grp, key, x["i"], "s"))
        else:
            per_gap.setdefault(x["gs"], []).append((2, ys, x["i"], "s"))
            per_gap.setdefault(x["ge"], []).append((3, -yt, x["i"], "e"))
    nch = [0] * (nslot + 1)
    for g, lst in per_gap.items():
        lst.sort()
        nch[g] = len(lst)
        for j, (_, _, ei, role) in enumerate(lst):
            chan[(ei, role)] = j

    # -- horizontal placement --------------------------------------------------------
    def boundary(g):  # extra width where a band edge falls inside the gap
        if g == 0 or g == nslot:
            return BAND_PAD
        return 2 * BAND_PAD if keyed[g - 1][0] != keyed[g][0] else 0
    gap_x, slot_x, x = [], [], MARGIN
    for g in range(nslot + 1):
        gw = boundary(g) + (2 * GAP_PAD + CH_STEP * nch[g] if nch[g] else GAP_PAD)
        gap_x.append(x)
        x += gw
        if g < nslot:
            slot_x.append(x)
            x += slot_w[g]
    total_w = x + MARGIN

    def cx(g, j):
        """x of channel j in gap g: past any band edge that falls inside the gap."""
        edge = BAND_PAD if g in (0, nslot) else boundary(g) // 2
        return gap_x[g] + edge + GAP_PAD + CH_STEP * j + CH_STEP // 2

    cards = {}
    for i in ids:
        s = slot[i]
        cards[i] = {"x": slot_x[s], "y": y_of[i], "w": slot_w[s], "h": height[i], "lines": lines[i]}

    routes = []
    for x_ in info:
        a, b = cards[x_["from"]], cards[x_["to"]]
        ys, yt = ay[(x_["i"], "s")], ay[(x_["i"], "e")]
        x0 = a["x"] + a["w"] if x_["sides"][0] == "R" else a["x"]
        x1 = b["x"] if x_["sides"][1] == "L" else b["x"] + b["w"]
        cs = cx(x_["gs"], chan[(x_["i"], "s")])
        if not x_["lane"]:
            pts = [(x0, ys), (cs, ys), (cs, yt), (x1, yt)]
        else:
            ce = cx(x_["ge"], chan[(x_["i"], "e")])
            ly = x_["ly"]
            pts = [(x0, ys), (cs, ys), (cs, ly), (ce, ly), (ce, yt), (x1, yt)]
        routes.append({"i": x_["i"], "from": x_["from"], "to": x_["to"], "pts": simplify(pts)})

    band_boxes = []
    for b in bands:
        ss = [s for s, k in enumerate(keyed) if k[0] == bidx[b]]
        if not ss:
            continue
        left = slot_x[ss[0]] - BAND_PAD
        right = slot_x[ss[-1]] + slot_w[ss[-1]] + BAND_PAD
        band_boxes.append({"key": b, "x": left, "y": band_top, "w": right - left, "h": band_h})
    return {"width": total_w, "height": band_top + band_h + MARGIN, "bands": band_boxes,
            "cards": cards, "routes": routes}
