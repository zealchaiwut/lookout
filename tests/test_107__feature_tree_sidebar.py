"""Issue #107 — feature tree sidebar (no-JS, by Logic area or by Screen)."""
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import render_site as rs  # noqa: E402

# 3 areas, 7 features
FEATS = [
    ("a1", "Alpha one", "Area A", "Home"), ("a2", "Alpha two", "Area A", "Home"),
    ("a3", "Alpha three", "Area A", "Settings"),
    ("b1", "Beta one", "Area B", "Settings"), ("b2", "Beta two", "Area B", "Home"),
    ("c1", "Cee one", "Area C", "Search"), ("c2", "Cee two", "Area C", "Search"),
]


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    vault = tmp_path_factory.mktemp("v")
    p = vault / "projects" / "alpha"
    (p / "atlas").mkdir(parents=True)
    (p / "features").mkdir()
    (p / "situation.md").write_text("# Sit\n\ntext\n")
    entries = []
    for slug, title, area, screen in FEATS:
        entries.append({"slug": slug, "title": title, "area": area, "screen": screen})
    (p / "features" / "index.json").write_text(json.dumps(entries))
    # a1: wiki + diagram ; a2: wiki only ; others: none
    (p / "atlas" / "a1.md").write_text("# A1\n\n```mermaid\ngraph TD\n A-->B\n```\n")
    (p / "atlas" / "a2.md").write_text("# A2\n\ntext\n")
    out = tmp_path_factory.mktemp("o")
    rs.generate_site(vault, out)
    return out


def _tree(out, rel):
    t = (out / rel).read_text()
    return re.search(r'<div class="feature-tree".*?</nav>\s*</div>', t, re.S).group(0)


def test_107__no_js_details_summary(built):
    t = _tree(built, "notes/projects/alpha/atlas/a1.html")
    assert "<details" in t and "<summary" in t and "<script" not in t


def test_107__badges_link_only_to_existing_pages(built):
    t = _tree(built, "notes/projects/alpha/atlas/a1.html")
    leaf = lambda s: re.search(rf'<li class="ft-leaf[^"]*" data-slug="{s}">.*?</li>', t, re.S).group(0)
    assert re.findall(r">([WDTM])</a>", leaf("a1")) == ["W", "D"]
    assert re.findall(r">([WDTM])</a>", leaf("a2")) == ["W"]
    assert re.findall(r">([WDTM])</a>", leaf("c1")) == []
    assert 'href="a1.html"' in leaf("a1")


def test_107__counts_per_group(built):
    # #164: By area / By screen are <details id=ft-logic|ft-screen>; all 7 features are confirmed
    t = _tree(built, "notes/projects/alpha/atlas/a1.html")
    logic = re.search(r'<details id="ft-logic".*?</details>\s*<details id="ft-screen"', t, re.S).group(0)
    screen = re.search(r'<details id="ft-screen".*?</details>\s*<details id="ft-code"', t, re.S).group(0)
    assert re.findall(r'<span class="count">\((\d+)\)</span>', logic) == ["3", "2", "2"]
    assert len(re.findall(r'class="ft-leaf', logic)) == 7
    assert re.findall(r'<span class="count">\((\d+)\)</span>', screen) == ["3", "2", "2"]
    assert len(re.findall(r'class="ft-leaf', screen)) == 7
    assert 'data-ft-tab="ft-screen"' in t and 'data-ft-tab="ft-logic"' in t


def test_107__current_feature_highlighted_and_group_open(built):
    t = _tree(built, "notes/projects/alpha/atlas/a1.html")
    logic = re.search(r'<details id="ft-logic".*?</details>\s*<details id="ft-screen"', t, re.S).group(0)
    assert 'ft-leaf current" data-slug="a1"' in logic
    assert logic.count('aria-current="page"') == 1
    assert re.search(r'<details open><summary>Area A', logic)
    assert not re.search(r'<details open><summary>Area C', logic)
    t2 = _tree(built, "notes/projects/alpha/atlas/a2.html")
    assert 'ft-leaf current" data-slug="a2"' in t2
