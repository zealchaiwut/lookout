"""geometry_lint.py — geometry lint for the feature Map (#213).

Fails on
* overlapping edge segments: two different edges sharing part of a horizontal or
  vertical stroke (arrows would read as a bus),
* edges crossing cards: a segment passing through the inside of any card,
* diagonal segments.

`lint_routes` works on plain geometry; `lint_map_html` reads a rendered Map page
(`.mp-box` cards and `.mp-edge` paths, one `.mp-canvas` at a time).
"""
import re
from html import unescape

from diagram_render import _parse_path

_BOX = re.compile(r'<a class="mp-box[^"]*"[^>]*?data-node="([^"]+)"[^>]*?style="([^"]+)"')
_EDGE = re.compile(r'<path class="mp-edge"[^>]*?d="([^"]+)"[^>]*?data-from="([^"]*)"[^>]*?data-to="([^"]*)"')
_PX = lambda style, k: float(re.search(rf"{k}:(-?[\d.]+)px", style).group(1))


def _segments(pts):
    return [(pts[k], pts[k + 1]) for k in range(len(pts) - 1) if pts[k] != pts[k + 1]]


def lint_routes(routes: dict, cards: dict) -> list:
    """routes {name: [(x,y), ...]} (corner points); cards {id: (x0, y0, x1, y1)}."""
    return _lint({n: _segments(pts) for n, pts in routes.items()}, cards)


def _lint(routes: dict, cards: dict) -> list:
    """routes {name: [(p, q), ...]} straight segments."""
    fails, flat = [], []
    for name, segs in routes.items():
        for p, q in segs:
            if p[0] != q[0] and p[1] != q[1]:
                fails.append(f"diagonal: {name} has a diagonal segment {p}->{q}")
                continue
            flat.append((name, p, q))
            for cid, (x0, y0, x1, y1) in cards.items():
                if (min(p[0], q[0]) < x1 and max(p[0], q[0]) > x0
                        and min(p[1], q[1]) < y1 and max(p[1], q[1]) > y0):
                    fails.append(f"crosses-card: {name} passes through card {cid}")
    for i in range(len(flat)):
        for j in range(i + 1, len(flat)):
            (na, p1, q1), (nb, p2, q2) = flat[i], flat[j]
            if na == nb:
                continue
            if p1[1] == q1[1] == p2[1] == q2[1]:
                lo = max(min(p1[0], q1[0]), min(p2[0], q2[0]))
                hi = min(max(p1[0], q1[0]), max(p2[0], q2[0]))
                if hi > lo:
                    fails.append(f"overlap: {na} and {nb} share a horizontal stroke at y={p1[1]:g}")
            elif p1[0] == q1[0] == p2[0] == q2[0]:
                lo = max(min(p1[1], q1[1]), min(p2[1], q2[1]))
                hi = min(max(p1[1], q1[1]), max(p2[1], q2[1]))
                if hi > lo:
                    fails.append(f"overlap: {na} and {nb} share a vertical stroke at x={p1[0]:g}")
    return fails


def _path_segments(d: str) -> list:
    """Straight (L) segments of a path; rounded-corner arcs are not strokes of their own."""
    return [(p, q) for kind, p, q in _parse_path(d) if kind == "L" and p != q]


def lint_map_html(html: str) -> list:
    """Lint every diagram canvas on a Map page."""
    fails = []
    for canvas in html.split('class="mp-canvas"')[1:]:
        cards = {}
        for nid, style in _BOX.findall(canvas):
            x, y = _PX(style, "left"), _PX(style, "top")
            cards[nid] = (x, y, x + _PX(style, "width"), y + _PX(style, "height"))
        routes = {}
        for k, (d, a, b) in enumerate(_EDGE.findall(canvas)):
            routes[f"{unescape(a)}->{unescape(b)}#{k}"] = _path_segments(unescape(d))
        fails += _lint(routes, cards)
    return fails
