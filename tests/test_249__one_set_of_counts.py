"""#249: one segmented switch + one sentence; switch, sidebar box and home Start here card share counts."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import features_page as fp  # noqa: E402
import project_home as ph  # noqa: E402
import render_site as rs  # noqa: E402

FEATS = [
    {"id": "a1", "label": "Alpha", "area": "Racing", "status": "candidate", "evidence": ["llm: x"]},
    {"id": "a2", "label": "Beta", "area": "Racing", "status": "candidate", "evidence": ["llm: y"]},
    {"id": "a3", "label": "Gamma", "status": "confirmed", "evidence": ["README.md"]},
    {"id": "a4", "label": "Delta", "status": "dismissed", "evidence": ["x"]},
    {"id": "a5", "label": "Eps", "status": "candidate", "merged_into": "a3", "evidence": ["x"]},
]


def _page():
    return fp._project_section("proj", FEATS, {}, {}, None)


def _n(h, label):
    return int(re.search(rf"{label} · (\d+)", h).group(1))


def test_249__segmented_switch_counts_add_up():
    h = _page()
    assert 'class="fp-seg"' in h
    t, c, d = _n(h, "To review"), _n(h, "Confirmed"), _n(h, "Dismissed")
    assert (t, c, d) == (2, 1, 2) and t + c + d == len(FEATS)


def test_249__old_header_removed_and_sentence_present():
    h = _page()
    head = h[:h.index('<div class="chips"')]
    for gone in ("fp-progress", "reviewed", "progressbar", "Found by", "fp-foundby"):
        assert gone not in head
    assert "Found by:" not in h  # per-feature "Found by" detail headings are unaffected
    assert "Lookout found <b" in h and ">5</b> possible features in proj. Most came from LLM names and groups." in h


def test_249__switch_sidebar_and_home_card_agree(tmp_path):
    import yaml
    d = tmp_path / "projects" / "proj"
    d.mkdir(parents=True)
    (d / "features.yaml").write_text(yaml.safe_dump({"features": FEATS}))
    switch = _n(_page(), "To review")
    card = [a for a in ph.next_actions(tmp_path, "proj") if a["text"].startswith("Review")][0]["n"]
    entries = fp.catalog_entries(tmp_path, "proj")
    sidebar = sum(1 for e in entries if e.get("status") == "candidate")
    assert switch == card == sidebar == 2
