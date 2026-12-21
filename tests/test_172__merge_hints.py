"""Issue #172 — Merge hints and screen evidence."""
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import features_page as fp  # noqa: E402

YAML = """\
features:
- id: race-finish-estimate
  label: Race finish estimate
  area: calculations
  status: confirmed
  entry_points: ["backend/services/race_finish_estimate.py::estimate_race_finish"]
  files: [backend/services/race_finish_estimate.py, backend/utils/time.py]
- id: race-calibration
  label: Race calibration
  area: calculations
  status: candidate
  files: [backend/services/race_finish_estimate.py, backend/utils/time.py, backend/cal.py]
  screens: [Performance]
- id: helper-call
  label: Helper thing
  area: calculations
  status: candidate
  entry_points: ["backend/utils/time.py::today_bangkok"]
- id: lonely
  label: Something unrelated
  area: calculations
  status: candidate
- id: weight-tracking
  label: Weight tracking
  area: other
  status: candidate
- id: weight-tracking-2
  label: Weight Tracking
  area: other
  status: candidate
"""
GRAPH = {"nodes": [{"id": "x", "symbol": "estimate_race_finish"}, {"id": "t", "symbol": "today_bangkok"}],
         "edges": [{"from": "x", "to": "today_bangkok", "kind": "calls"}]}


@pytest.fixture
def vault(tmp_path):
    p = tmp_path / "vault" / "projects" / "t"
    (p / "features").mkdir(parents=True)
    (p / "situation.md").write_text("# S\n")
    (p / "features.yaml").write_text(YAML)
    (p / "features" / "race-finish-estimate.json").write_text(json.dumps(GRAPH))
    return tmp_path / "vault"


def _detail(h, fid):
    d = h[h.index(f'id="d-t-{fid}"'):]
    return d[:d.index("</article>")]


def test_172__race_calibration_hints_race_finish_estimate_with_shared_files(vault):
    h = fp.render_body(vault, ["t"], [])
    d = _detail(h, "race-calibration")
    assert "Looks like part of race-finish-estimate" in d
    assert "shares 2 files" in d and "race_finish_estimate.py" in d
    assert re.search(r'<option value="race-finish-estimate" selected>', d)  # #250: the hint pre-selects the select


def test_172__called_by_entry_point_hint(vault):
    d = _detail(fp.render_body(vault, ["t"], []), "helper-call")
    assert "today_bangkok is called by the entry point of Race finish estimate" in d


def test_172__near_duplicate_label_hint(vault):
    d = _detail(fp.render_body(vault, ["t"], []), "weight-tracking")
    assert "Looks like part of weight-tracking-2" in d and "nearly the same" in d


def test_172__no_hint_means_no_box_and_no_preselect(vault):
    d = _detail(fp.render_body(vault, ["t"], []), "lonely")
    assert "Looks like part of" not in d and " selected" not in d


def test_172__likely_duplicates_count_matches_hints(vault):
    feats = fp.load(vault, "t")
    n = len(fp.hints(feats, vault, "t"))
    assert n == 4
    assert f"Likely duplicates · {n}" in fp.render_body(vault, ["t"], [])
    assert fp.page_counts(feats, vault, "t")["dups"] == n
    h = fp.render_body(vault, ["t"], [])
    assert len(re.findall(r'fp-row[^"]* dup"', h)) == n


def test_172__screen_name_card_until_captures_exist(vault):
    d = _detail(fp.render_body(vault, ["t"], []), "race-calibration")
    assert "Where you see it" in d and 'class="screen-card"' in d and "<img" not in d


def test_172__screenshot_when_capture_exists(vault):
    shots = vault / "projects" / "t" / "screens" / "2026-12-08T00-00-00Z" / "desktop"
    shots.mkdir(parents=True)
    (shots / "performance.png").write_bytes(b"\x89PNG")
    d = _detail(fp.render_body(vault, ["t"], []), "race-calibration")
    assert 'class="shot"' in d and "performance.png" in d and "screen-card" not in d


def test_172__no_screen_hides_slot(vault):
    d = _detail(fp.render_body(vault, ["t"], []), "lonely")
    assert "Where you see it" not in d
