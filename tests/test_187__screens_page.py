"""Issue #187 — Screens page. In-process, no network."""
import json
import re
from pathlib import Path

import pytest

import render_site as rs

TY = """targets:
  proj:
    uat:
      base_url: http://uat.test
      pages_root: pages
      samples: {}
  bare:
    uat:
      base_url: http://uat.test
"""
PNG = (b"\x89PNG\r\n\x1a\n" + b"0" * 20)


def _entry(route, vp, stamp, **kw):
    e = {"route": route, "screen": f"{vp}/{route.strip('/') or 'index'}.png", "viewport": vp,
         "status": "captured", "reason": None, "changed": False, "previous": None, "commits": []}
    e.update(kw)
    return e


def _cap(p, stamp, entries):
    d = p / "screens" / stamp
    for e in entries:
        if e.get("screen"):
            f = d / e["screen"]
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(PNG)
    (d / "screens.json").write_text(json.dumps(entries))


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    t = tmp_path_factory.mktemp("s")
    for n in ("proj", "bare"):
        p = t / "vault" / "projects" / n
        p.mkdir(parents=True)
        (p / "situation.md").write_text("# S\n\nx\n")
    p = t / "vault" / "projects" / "proj"
    old = [_entry(r, v, "2026-12-01T00-00-00Z") for r in ("/log", "/home") for v in ("desktop", "phone")]
    _cap(p, "2026-12-01T00-00-00Z", old)
    new = []
    for v in ("desktop", "phone"):
        new.append(_entry("/log", v, "", changed=True, previous="2026-12-01T00-00-00Z", bbox=[0, 0, 5, 5],
                          commits=[{"commit": "abcdef1234", "title": "tweak log"}]))
        new.append(_entry("/home", v, ""))
        new.append(_entry("/plans/{plan_id}", v, "", screen=None, status="not captured",
                          reason="missing sample for parameter plan_id"))
    _cap(p, "2026-12-02T00-00-00Z", new)
    ty = t / "targets.yaml"
    ty.write_text(TY)
    out = t / "out"
    rs.generate_site(t / "vault", out, ty)
    return out


def _html(site, proj="proj"):
    return (site / proj / "screens" / "index.html").read_text()


def test_187__every_route_at_both_sizes(site):
    h = _html(site)
    grids = re.findall(r'<div class="sc-grid" data-sc-grid data-vp="(\w+)".*?</div>\s*(?=<div class="sc-grid"|</div>)', h, re.S)
    assert set(grids) == {"desktop", "phone"}
    for vp in ("desktop", "phone"):
        assert f'alt="Log on {vp}"' in h and f'alt="Home on {vp}"' in h
    assert "http://uat.test/log" in h
    assert list((site / "proj" / "screens" / "img").rglob("*.png"))


def test_187__switch_is_client_side_not_a_reload(site):
    h = _html(site)
    assert 'data-sc-vp="desktop"' in h and 'data-sc-vp="phone"' in h
    assert "<form" not in h.split('data-sc-vp="desktop"')[1].split("data-sc-filters")[0]
    js = (Path(rs.__file__).parent / "site/assets/lookout.js").read_text()
    assert "data-sc-vp" in js and "location.reload" not in js.split("Screens page (#187)")[1]


def test_187__not_captured_explains_itself(site):
    h = _html(site)
    assert "Not captured: missing sample for parameter plan_id" in h
    assert "Add a sample for plan_id under uat.samples" in h
    assert "/plans/{plan_id}" in h


def test_187__header_chips_and_filters(site):
    h = _html(site)
    assert "Source · UAT http://uat.test" in h
    assert "Last capture · 2 Dec 00:00" in h
    assert "2 of 3 screens" in h
    assert "All · 3" in h and "Changed since last capture · 1" in h and "Not captured · 1" in h
    assert "Capture now" in h and 'href="../../resync.html' in h


def test_187__before_after_with_outline_and_commits(site):
    h = _html(site)
    assert "Before / after" in h and 'id="cmp-log"' in h
    assert "abcdef1" in h and "tweak log" in h


def test_187__how_capture_works_shows_uat_config(site):
    h = _html(site)
    assert "How capture works" in h and "base_url: http://uat.test" in h and "viewports: [desktop, phone]" in h


def test_187__no_captures_shows_setup_steps(site):
    h = _html(site, "bare")
    assert "data-sc-empty" in h and "No screens captured yet" in h
    assert "<ol>" in h and "lookout login bare" in h
    assert "sc-grid" not in h.split("<style")[0] and 'data-sc-grid' not in h


def test_187__nav_links_to_project_screens(site):
    assert 'href="../../proj/screens/index.html"' in _html(site, "bare") or \
        "proj/screens/index.html" in (site / "proj" / "screens" / "index.html").read_text()


def test_187__capture_now_opens_resync_panel_with_capture_checked(site):
    h = _html(site)
    assert 'data-resync-toggle' in h and 'data-capture="1"' in h
    assert 'name="capture"' in h and "data-resync-capture" in h  # the checkbox the link ticks
    js = (Path(rs.__file__).parent / "site/assets/lookout.js").read_text()
    assert "box.checked = true" in js
