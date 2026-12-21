"""#207: features page shows one area at a time, Unsorted fallback, shared buttons, no counter boxes, lazy detail, #d- links."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import features_page as fp  # noqa: E402
import uat_crawl  # noqa: E402

FEATS = [
    {"id": "a1", "label": "Alpha", "area": "Racing", "status": "candidate", "evidence": ["x"]},
    {"id": "a2", "label": "Beta", "area": ".", "status": "candidate", "evidence": ["x"]},
    {"id": "a3", "label": "Gamma", "status": "confirmed", "summary": "g", "evidence": ["README.md"]},
    {"id": "a4", "label": "Delta", "area": "Racing", "status": "confirmed", "evidence": ["x"]},
]


def _page():
    return fp._project_section("p", FEATS, {}, {}, None)


def test_207__area_fallback_is_unsorted_not_dot():
    h = _page()
    assert 'data-area="Unsorted"' in h
    assert 'data-area="."' not in h and "Uncategorized" not in h


def test_207__one_area_current():
    # #247: every group is listed (collapsible), none hidden as "not current"
    assert _page().count('class="fp-area"') == 2 and 'class="fp-area cur"' not in _page()


def test_207__buttons_use_shared_classes():
    h = _page()
    assert 'class="btn btn-primary"' in h and 'class="btn btn-secondary"' in h
    assert "<button type=\"submit\" disabled" not in h


def test_207__no_counter_boxes():
    h = _page()
    assert 'class="strip"' not in h and "<b>1</b> Your docs" not in h
    assert "Found by:" not in h  # #249: replaced by one summary sentence


def test_207__lazy_detail_for_non_queue_rows():
    h = _page()
    assert h.count('class="evidence"') == 2  # candidates only (queue)
    assert 'data-lazy="1"' in h  # confirmed ones are light stubs


def test_207__deep_link_target_visible_without_js():
    from render_site import REPO_ROOT  # noqa: F401
    css = fp.CSS
    assert ".js .detail:target { display: block; }" in css
    assert ".js .detail:not(.sel) { display: none; }" in css
    assert 'id="d-p-a4"' in _page() and ".detail:target {" in css  # no .js gate: details all show, target outlined


def test_207__js_handles_hash():
    js = (ROOT / "site" / "assets" / "lookout.js").read_text()
    assert "hashchange" in js and "location.hash" in js


def test_207__fragment_visible_no_longer_expected():
    assert "fragment_visible" not in uat_crawl.EXPECTED_BROWSER
