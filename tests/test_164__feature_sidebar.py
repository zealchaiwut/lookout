"""Issue #164 — feature sidebar: By area / By screen / By code (no-JS safe)."""
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import render_site as rs  # noqa: E402

CAT = """features:
  - id: sync
    label: Sync data
    area: integrations
    status: confirmed
    screens: [Home]
  - id: load
    label: Training load
    area: training
    status: confirmed
    screens: [Home, Plan]
  - id: sugg1
    label: Suggested one
    area: training
    status: candidate
  - id: sugg2
    label: Suggested two
    area: training
    status: candidate
"""


def _build(tmp_path, catalog):
    v = tmp_path / "v"
    p = v / "projects" / "alpha"
    p.mkdir(parents=True)
    (p / "situation.md").write_text("# Sit\n\ntext\n")
    if catalog:
        (p / "features.yaml").write_text(CAT)
    raw = p / "raw" / "2026-01-01T00:00:00Z"
    raw.mkdir(parents=True)
    (raw / "code_index.json").write_text(json.dumps(
        {"screens": [{"screen": "Home", "api_calls": []}, {"screen": "Plan", "api_calls": []},
                     {"screen": "Empty", "api_calls": []}]}))
    out = tmp_path / "o"
    rs.generate_site(v, out)
    return (out / "notes/projects/alpha/situation.html").read_text()


def _tree(h):
    return re.search(r'<div class="feature-tree".*?</nav>\s*</div>', h, re.S).group(0)


def _variant(t, vid):
    return re.search(rf'<details id="{vid}".*?</details>\s*(?=<details id="ft-|</nav>)', t, re.S).group(0)


def test_164__three_lists_present_without_js_two_collapsed(tmp_path):
    t = _tree(_build(tmp_path, True))
    assert "<script" not in t
    opens = re.findall(r'<details id="(ft-\w+)" class="ft-variant"[^>]*?( open)?>', t)
    assert [i for i, _ in opens] == ["ft-logic", "ft-screen", "ft-code"]
    assert [bool(o) for _, o in opens] == [True, False, False]
    assert "By area" in t and "By screen" in t and "By code" in t


def test_164__by_area_confirmed_and_pending_box(tmp_path):
    t = _tree(_build(tmp_path, True))
    area = _variant(t, "ft-logic")
    assert "Confirmed · 2" in area
    assert "Sync data" in area and "Training load" in area and "Suggested one" not in area
    assert "2 suggested features" in area
    assert 'href="../../../features/index.html"' in area and "ft-pending" in area


def test_164__by_screen_lists_features_per_screen(tmp_path):
    t = _tree(_build(tmp_path, True))
    s = _variant(t, "ft-screen")
    home = re.search(r"<summary>Home.*?</details>", s, re.S).group(0)
    assert "Sync data" in home and "Training load" in home
    plan = re.search(r"<summary>Plan.*?</details>", s, re.S).group(0)
    assert "Training load" in plan and "Sync data" not in plan
    assert "Empty" in s


def test_164__by_code_is_existing_tree(tmp_path):
    t = _tree(_build(tmp_path, True))
    code = _variant(t, "ft-code")
    assert 'class="tree"' in code and "Overview" in code and "Projects" in code


def test_164__no_catalog_shows_empty_state_with_resync(tmp_path):
    t = _tree(_build(tmp_path, False))
    area = _variant(t, "ft-logic")
    assert "ft-empty" in area and "suggests features" in area
    assert 'href="../../../resync.html"' in area
    assert "ft-pending" not in area


def test_164__current_feature_highlighted(tmp_path):
    v = tmp_path / "v"
    p = v / "projects" / "alpha"
    (p / "atlas").mkdir(parents=True)
    (p / "situation.md").write_text("# S\n")
    (p / "features.yaml").write_text(CAT)
    (p / "atlas" / "sync.md").write_text("# Sync\n\ntext\n")
    out = tmp_path / "o"
    rs.generate_site(v, out)
    h = (out / "notes/projects/alpha/atlas/sync.html").read_text()
    area = _variant(_tree(h), "ft-logic")
    assert re.search(r'class="ft-leaf current" data-slug="sync"', area)
    assert re.search(r'<details open><summary>integrations', area)


def test_164__tab_choice_persisted_in_localstorage():
    js = (ROOT / "site" / "assets" / "lookout.js").read_text()
    assert "localStorage.setItem" in js and "localStorage.getItem" in js and "data-sidebar-tabs" in js
