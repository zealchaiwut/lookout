"""Issue #170 — Feature review page: queue and detail."""
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import features_page as fp  # noqa: E402
import render_site as rs  # noqa: E402

YAML = """\
features:
- id: aaa
  label: Alpha
  area: Auth
  status: candidate
  entry_points: ["GET /alpha"]
  files: [a.py, b.py]
  evidence: ['llm: grouped']
- id: bbb
  label: Beta
  area: Racing
  status: candidate
  entry_points: ["POST /api/beta"]
  files: [c.py]
  screens: [Races]
- id: ccc
  label: Gamma
  area: Racing
  status: confirmed
- id: ddd
  label: Delta
  area: Racing
  status: dismissed
- id: eee
  label: beta
  area: Racing
  status: candidate
"""


@pytest.fixture
def vault(tmp_path):
    p = tmp_path / "vault" / "projects" / "t"
    p.mkdir(parents=True)
    (p / "situation.md").write_text("# S\n")
    (p / "features.yaml").write_text(YAML)
    return tmp_path / "vault"


def _body(vault):
    return fp.render_body(vault, ["t"], [])


def test_170__default_area_racing_else_first_pending():
    f = [{"id": "x", "area": "Auth", "status": "candidate"}, {"id": "y", "area": "Racing", "status": "confirmed"}]
    assert fp.default_area(f) == "Racing"
    g = [{"id": "x", "area": "Auth", "status": "confirmed"}, {"id": "y", "area": "Zed", "status": "candidate"}]
    assert fp.default_area(g) == "Zed"


def test_170__page_opens_on_racing(vault):
    h = _body(vault)
    # #247: one list with every group, no one-area-at-a-time queue or Next area link
    assert re.search(r'class="fp-area"[^>]*data-area="Racing"', h) and "Area: <b>Racing</b>" in h
    assert "Next area" not in h


def test_170__progress_and_chip_counts_match_yaml(vault):
    h = _body(vault)
    assert "of 5 reviewed" not in h  # #249: progress line replaced by the segmented switch
    assert "To review · 3" in h and "Confirmed · 1" in h and "Dismissed · 1" in h
    assert "Has a screen · 1" in h and "Likely duplicates · 2" in h


def test_170__row_has_label_mono_entry_badge(vault):
    h = _body(vault)
    assert 'class="entry">POST /api/beta' in h and 'class="badge candidate">To review' in h
    assert re.search(r'fp-row sel[^>]*data-id="bbb"', h)


def test_170__detail_panel_actions_and_evidence(vault):
    h = _body(vault)
    d = h[h.index('id="d-t-aaa"'):]
    d = d[:d.index("</article>")]
    assert "Suggested" in d and "Confirm</button>" in d and "Merge into" in d
    assert "Rename</button>" in d and "Dismiss</button>" in d
    assert 'list="merge-targets-t"' in d and '<option value="ccc">' in h and '<option value="bbb">' not in h[h.index('<datalist'):h.index('</datalist>')]  # confirmed only
    for w in ("Entry point", "Files", "Found by", "Linked to code"):
        assert w in d


def test_170__works_without_javascript(vault):
    h = _body(vault)
    for fid in ("aaa", "bbb", "ccc"):
        assert f'<a href="#d-t-{fid}">' in h and f'id="d-t-{fid}"' in h
    assert 'method="post" action="/features/t/confirm"' in h
    # hiding is gated on the .js class that only the script adds
    assert ".js .detail:not(.sel)" in fp.CSS and "<script" not in h
    assert "classList.add('js')" in (ROOT / "site" / "assets" / "lookout.js").read_text()


def test_170__site_generates(vault, tmp_path):
    out = tmp_path / "o"
    rs.generate_site(vault, out)
    page = (out / "t" / "features" / "index.html").read_text()
    assert "Lookout found" in page and "possible features in t" in page
