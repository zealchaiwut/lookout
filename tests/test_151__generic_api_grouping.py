import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import capability_card
import project_discovery as pd


def _eps(*paths):
    return [{"path": p, "description": p} for p in paths]


def test_151__category_is_generic_first_segment():
    assert pd._api_category("/api/health") == "Health"
    assert pd._api_category("/api/v2/{org}/user-accounts/{id}") == "User Accounts"
    assert pd._api_category("/widgets/list") == "Widgets"
    assert pd._api_category("/") == "General"
    assert pd._api_category("/api/{id}") == "General"


def test_151__groups_by_category_in_first_seen_order():
    groups = pd._group_endpoints_by_category(
        _eps("/api/b/1", "/api/a/1", "/api/b/2")
    )
    assert [g for g, _ in groups] == ["B", "A"]
    assert [len(e) for _, e in groups] == [2, 1]


def test_151__api_map_renders_groups_and_atlas_join_line():
    idx = {"/api/a/1": {"atlas": "projects/x/atlas/a", "handler": "a.py"}}
    text = "\n".join(pd._api_map_section("x", _eps("/api/a/1", "/api/b/1"), idx))
    assert "### A" in text and "### B" in text
    assert "Atlas join: 1 of 2" in text
    assert "[[projects/x/atlas/a]]" in text


def test_151__read_surfaces_stays_flat_three_column():
    sec = capability_card._build_read_surfaces_section(_eps("/api/a/1", "/api/b/1"), "x")
    assert sec.startswith("| API name | API | Example |")
    assert "###" not in sec
