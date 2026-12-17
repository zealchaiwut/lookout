"""Issue #247 — Review queue: one grouped list, filter, chips, group-by, previous/next, J/K wraparound."""
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import features_page as fp  # noqa: E402

FEATS = [
    {"id": "a1", "label": "Alpha", "area": "README.md", "status": "candidate", "files": ["x/a.py"], "evidence": ["e"]},
    {"id": "a2", "label": "Beta", "area": "docs/features", "status": "candidate", "evidence": ["e"]},
    {"id": "a3", "label": "Gamma", "area": "Racing", "status": "candidate", "entry_points": ["GET /g"], "evidence": ["e"]},
    {"id": "a4", "label": "Delta", "area": "Racing", "status": "confirmed", "evidence": ["e"]},
]


def _page():
    return fp._project_section("p", FEATS, {}, {}, None)


def test_247__single_list_grouped_collapsible_with_counts():
    h = _page()
    assert h.count("<details") >= 3 and "Next area" not in h and 'class="fp-area cur"' not in h
    assert re.search(r'data-area="Racing"[^>]*><summary[^>]*>.*?<span class="count"[^>]*>2</span>', h)
    for a in ("README.md", "docs/features", "Racing"):
        assert f'data-area="{a}"' in h


def test_247__source_label_for_doc_folders_area_for_features():
    h = _page()
    assert "Source: <b>README.md</b>" in h and "Source: <b>docs/features</b>" in h
    assert "Area: <b>Racing</b>" in h


def test_247__filter_box_chips_group_by():
    h = _page()
    assert 'class="fp-filter"' in h
    for c in ("All · 4", "Linked to code · 2", "Likely duplicates"):
        assert c in h
    for o in ("Source", "Code area", "None"):
        assert f">{o}</option>" in h
    assert "fp-prev" in h and "fp-next" in h and "fp-pos" in h


def test_247__shortcuts_in_js():
    js = (ROOT / "site" / "assets" / "lookout.js").read_text()
    for k in ("'j'", "'k'", "'c'", "'d'", "'m'", "'x'"):
        assert k in js


def test_247__k_wraps_and_filter_keeps_selection():
    """Run the real lookout.js against a tiny fake DOM in node."""
    node = shutil.which("node")
    if not node:
        pytest.skip("node not available")
    script = ROOT / "tests" / "fixtures" / "fp_nav_harness.js"
    out = subprocess.run([node, str(script), str(ROOT / "site" / "assets" / "lookout.js")],
                         capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stdout + out.stderr
    assert "OK" in out.stdout
