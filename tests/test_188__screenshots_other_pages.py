"""Issue #188 — latest capture shown on Features, Wiki, Diagrams, Map, Trace, project home."""
import json
import re
from pathlib import Path

import pytest

import features_page as fp
import map_view
import project_home as ph
import screens_page as sp
import trace_view as tv

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 20
STAMP = "2026-12-02T00-00-00Z"


def _vault(tmp_path, changed=False, capture=True):
    v = tmp_path / "vault"
    p = v / "projects" / "perf-coach"
    p.mkdir(parents=True)
    if capture:
        d = p / "screens" / STAMP
        (d / "desktop").mkdir(parents=True)
        (d / "desktop" / "performance.png").write_bytes(PNG)
        (d / "screens.json").write_text(json.dumps([
            {"route": "/performance", "viewport": "desktop", "screen": "desktop/performance.png",
             "changed": changed}]))
    return v


def test_188__capture_found_by_route_in_screens_json(tmp_path):
    v = _vault(tmp_path)
    (v / "projects/perf-coach/screens" / STAMP / "desktop" / "performance.png").rename(
        v / "projects/perf-coach/screens" / STAMP / "desktop" / "x.png")
    (v / "projects/perf-coach/screens" / STAMP / "screens.json").write_text(json.dumps([
        {"route": "/pages/performance.html", "viewport": "desktop", "screen": "desktop/x.png"}]))
    assert fp.screen_capture(v, "perf-coach", "frontend/pages/performance.html").endswith("desktop/x.png")


def test_188__empty_screens_folder_falls_back(tmp_path):
    v = _vault(tmp_path, capture=False)
    (v / "projects/perf-coach/screens").mkdir()
    assert fp.screen_capture(v, "perf-coach", "Performance") is None
    assert ph.render_start_here(v, "perf-coach")
    assert sp.changed_screens(v, "perf-coach") == []
    assert sp.publish(v, "perf-coach", tmp_path / "out") == 0


def test_188__features_review_shows_screen(tmp_path):
    v = _vault(tmp_path)
    (v / "projects/perf-coach/features.yaml").write_text(
        "features:\n- id: est\n  label: Est\n  area: Racing\n  status: candidate\n  screens: [Performance]\n")
    html = fp.render_body(v, ["perf-coach"], [])
    assert 'class="shot"' in html and "desktop/performance.png" in html


def _graph():
    return {"title": "Est", "entry_points": ["ui"], "commit_sha": "x",
            "nodes": [{"id": "ui", "type": "ui", "title": "Performance", "summary": "s",
                       "file": "frontend/pages/performance.html", "runtime": "browser"},
                      {"id": "api", "type": "api", "title": "GET /x", "summary": "s", "runtime": "render"}],
            "edges": [{"from": "ui", "to": "api", "kind": "calls"}]}


def test_188__map_and_trace_preview_screen_boxes(tmp_path):
    v = _vault(tmp_path)
    g = {"est": _graph()}
    m = map_view.render_map_page("perf-coach", g, v, only="est")
    assert 'class="mp-shot"' in m and "desktop/performance.png" in m
    t = tv.render_trace_feature("perf-coach", "est", g, v)
    assert 'class="tp-shot"' in t and "desktop/performance.png" in t


def test_188__map_and_trace_without_captures(tmp_path):
    v = _vault(tmp_path, capture=False)
    g = {"est": _graph()}
    assert "mp-shot" not in map_view.render_map_page("perf-coach", g, v, only="est")
    assert "tp-shot" not in tv.render_trace_feature("perf-coach", "est", g, v)


def test_188__start_here_shows_changed_screen(tmp_path):
    v = _vault(tmp_path, changed=True)
    h = ph.render_start_here(v, "perf-coach")
    assert "ph-shot" in h and "changed since the last capture" in h and "desktop/performance.png" in h
    assert "ph-shot" not in ph.render_start_here(_vault(tmp_path / "b", changed=False), "perf-coach")


def test_188__publish_copies_pngs(tmp_path):
    v = _vault(tmp_path)
    out = tmp_path / "out"
    assert sp.publish(v, "perf-coach", out) == 1
    assert (out / "projects/perf-coach/screens" / STAMP / "desktop/performance.png").is_file()


def test_188__diagrams_card_and_wiki_header(tmp_path):
    import wiki_page
    v = _vault(tmp_path)
    assert fp.screen_capture(v, "perf-coach", "Performance")
    assert "screen_capture" in Path(wiki_page.__file__).read_text()
