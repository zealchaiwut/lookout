"""Issue #106 — shared page shell: nav, project switcher, search, version stamp."""
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import render_site as rs  # noqa: E402

LABELS = ["Features", "Wiki", "Diagrams", "Map", "Trace", "Findings"]


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    vault = tmp_path_factory.mktemp("v")
    (vault / "map.md").write_text("# Map\n\ntext\n")
    for proj, ts, extra in (("alpha", "2026-05-01T10:00:00Z", {"sha": "abc123def456"}),
                            ("beta", "2026-04-01T10:00:00Z", {})):
        p = vault / "projects" / proj
        (p / "atlas").mkdir(parents=True)
        (p / "situation.md").write_text("# Sit\n\ntext\n")
        (p / "atlas" / "flow.md").write_text("# Flow\n\ntext\n")
        old = p / "raw" / "2026-01-01T00:00:00Z"
        old.mkdir(parents=True)
        (old / "manifest.json").write_text(json.dumps({"timestamp": "2026-01-01T00:00:00Z", "sha": "OLDOLD"}))
        new = p / "raw" / ts
        new.mkdir()
        (new / "manifest.json").write_text(json.dumps({"timestamp": ts, **extra}))
    ty = tmp_path_factory.mktemp("t") / "targets.yaml"
    ty.write_text("snapshot_branch: trunk\ntargets:\n  alpha: {}\n  beta: {}\n  gamma: {}\n")
    out = tmp_path_factory.mktemp("o")
    rs.generate_site(vault, out, targets_yaml=ty)
    return out


def _pages(out):
    return [p for p in out.rglob("*.html") if "http-equiv=\"refresh\"" not in p.read_text()]  # redirects have no shell (#202)


def _nav(text):
    return re.search(r'<nav class="shell-nav".*?</nav>', text, re.S).group(0)


def _norm(nav):
    # the nav is per project (#202): normalise the project folder so only labels and tab targets compare
    nav = re.sub(r'href="((?:\.\./)*)(?:alpha|beta|gamma)/', r'href="\1', nav)
    return re.sub(r'href="(\.\./)*', 'href="', re.sub(r' (class="active"|aria-current="true")', "", nav))


def test_106__every_page_renders_same_nav(built):
    pages = _pages(built)
    assert len(pages) >= 4
    navs = set()
    for p in pages:
        t = p.read_text()
        if p.relative_to(built).parts[0] not in ("alpha", "beta", "gamma"):
            assert ">Overview</a>" in _nav(t)  # outside any project: Overview only (#203)
            continue
        nav = _nav(t)
        for lab in LABELS:
            assert f">{lab}</a>" in nav
        navs.add(_norm(nav))
    assert len(navs) == 1


def test_106__active_item_matches_page_type(built):
    def active(p):
        return re.findall(r'<a class="active"[^>]*aria-current="true">(\w+)</a>', _nav(p.read_text()))
    assert active(built / "alpha/map/index.html") == ["Map"]
    assert active(built / "notes/projects/alpha/situation.html") == ["Wiki"]
    assert active(built / "notes/projects/alpha/atlas/flow.html") == ["Diagrams"]
    assert active(built / "index.html") == ["Overview"]
    assert "aria-current" in (built / "alpha/map/index.html").read_text()


def test_106__project_switcher_lists_all_targets(built):
    t = (built / "notes/map.html").read_text()
    sw = re.search(r'<details class="shell-projects">.*?</details>', t, re.S).group(0)
    for name in ("alpha", "beta", "gamma"):
        assert f">{name}</a>" in sw


def test_106__search_box_present(built):
    assert 'type="search"' in (built / "index.html").read_text()


def test_106__version_stamp_reads_manifest_not_clock(built):
    t = (built / "notes/projects/alpha/situation.html").read_text()
    stamp = re.search(r'class="version-stamp"[^>]*>(.*?)</span>', t).group(1)
    assert stamp == "trunk · abc123def456 · 2026-05-01"
    # older snapshot sha must not leak; project without sha shows blank placeholder
    t2 = (built / "notes/projects/beta/situation.html").read_text()
    stamp2 = re.search(r'class="version-stamp"[^>]*>(.*?)</span>', t2).group(1)
    assert stamp2 == "trunk · 2026-04-01"  # empty sha is hidden, never invented
    assert "OLDOLD" not in t + t2


def test_106__version_stamp_independent_of_clock(tmp_path, monkeypatch):
    v = tmp_path / "v" / "projects" / "a" / "raw" / "2020-02-02T00:00:00Z"
    v.mkdir(parents=True)
    (v / "manifest.json").write_text(json.dumps({"timestamp": "2020-02-02T00:00:00Z"}))
    parts = rs.version_stamp_parts(tmp_path / "v", "a", {"snapshot_branch": "main"})
    assert parts == {"branch": "main", "sha": "", "date": "2020-02-02"}


def test_106__gather_manifest_records_sha():
    src = (ROOT / "gather.py").read_text()
    assert 'manifest["sha"]' in src and "rev-parse" in src


def test_106__390px_no_horizontal_scroll(built):
    css = (built / "style.css").read_text()
    assert re.search(r"html, body \{[^}]*overflow-x: hidden", css)
    assert re.search(r"\.shell \{[^}]*flex-wrap: wrap", css)
    assert re.search(r"\.shell-nav \{[^}]*flex-wrap: wrap", css)
    assert re.search(r"\.shell-search input \{[^}]*max-width: 100%", css)
    page = (built / "notes/map.html").read_text()
    assert 'name="viewport" content="width=device-width' in page
    assert '<header class="shell">' in page
