#!/usr/bin/env python3
"""check_contrast.py — WCAG contrast of text-role tokens on paper.

Parses site/assets/lookout.css (light on bare :root, dark under
prefers-color-scheme: dark) and fails (exit 1) if any text-role token is under
4.5:1 against --paper in either scheme.

Usage: python3 scripts/check_contrast.py [css_path]
"""
import re
import sys
from pathlib import Path

DEFAULT_CSS = Path(__file__).resolve().parent.parent / "site" / "assets" / "lookout.css"
TEXT_ROLES = ["ink", "muted", "accent", "link",
              "series-1", "series-2", "series-3", "series-4", "series-5"]
MIN_RATIO = 4.5
_DECL = re.compile(r"--([\w-]+):\s*(#[0-9a-fA-F]{6})\s*;")


def luminance(hex_colour: str) -> float:
    h = hex_colour.lstrip("#")
    chans = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255
        chans.append(c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * chans[0] + 0.7152 * chans[1] + 0.0722 * chans[2]


def ratio(fg: str, bg: str) -> float:
    a, b = sorted((luminance(fg), luminance(bg)), reverse=True)
    return (a + 0.05) / (b + 0.05)


def parse_schemes(css: str) -> dict:
    marker = "@media (prefers-color-scheme: dark)"
    light_src, _, dark_src = css.partition(marker)
    light = dict(_DECL.findall(light_src))
    dark = dict(light)
    dark.update(dict(_DECL.findall(dark_src)))
    return {"light": light, "dark": dark}


def check(css: str) -> list:
    """Return a list of (scheme, role, ratio, ok) rows."""
    rows = []
    for scheme, tokens in parse_schemes(css).items():
        paper = tokens["paper"]
        for role in TEXT_ROLES:
            r = ratio(tokens[role], paper)
            rows.append((scheme, role, r, r >= MIN_RATIO))
    return rows


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    path = Path(argv[0]) if argv else DEFAULT_CSS
    rows = check(path.read_text(encoding="utf-8"))
    for scheme, role, r, ok in rows:
        print(f"{'ok  ' if ok else 'FAIL'} {scheme:5} {role:9} {r:5.2f}:1")
    bad = [row for row in rows if not row[3]]
    if bad:
        print(f"{len(bad)} token(s) below {MIN_RATIO}:1", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
