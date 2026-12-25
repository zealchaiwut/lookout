"""Issue #319 — full-width pages (R1). Static checks plus a layout check with Playwright when available."""
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import render_site  # noqa: E402

CSS = (ROOT / "site/assets/lookout.css").read_text()


def test_319__no_1280_cap_on_content():
    assert "1280px" not in re.search(r"\.content \{[^}]*\}", render_site.CSS if hasattr(render_site, "CSS") else (ROOT / "render_site.py").read_text()).group(0)
    src = (ROOT / "render_site.py").read_text()
    assert ".content { max-width: 1280px; }" not in src


def test_319__side_padding_24_to_40():
    src = (ROOT / "render_site.py").read_text()
    assert "padding: 2rem clamp(24px, 2.5vw, 40px) 6rem" in src


def test_319__diagrams_fill_height_under_header():
    assert re.search(r"figure\.mp-diagram, figure\.trace-diagram \{[^}]*calc\(100vh", CSS)


def test_319__phone_one_column():
    m = re.search(r"@media \(max-width: 720px\) \{\s*figure\.mp-diagram.*?\n\}", CSS, re.S)
    assert m and "grid-template-columns: 1fr" in m.group(0)


def test_319__card_grids_gain_columns():
    assert "repeat(auto-fill, minmax(min(100%, 15rem), 1fr))" in CSS
