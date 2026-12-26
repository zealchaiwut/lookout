"""#330: Overview in four parts, and the crawler checks that guard this sprint. No network, no model."""
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import project_home as ph  # noqa: E402
import uat_crawl as uc  # noqa: E402


def _vault(tmp_path, cand=3):
    v = tmp_path / "vault"
    d = v / "projects" / "alpha"
    (d / "wiki").mkdir(parents=True)
    (d / "wiki" / "a.md").write_text("# A\n\nAlpha a does a.\n\n## Open questions\n- one\n")
    feats = "".join(f"  - id: c{i}\n    label: Cand {i}\n    status: candidate\n" for i in range(cand))
    (d / "features.yaml").write_text(
        "features:\n  - id: a\n    label: Alpha A\n    status: confirmed\n"
        "  - id: b\n    label: Beta B\n    status: confirmed\n" + feats)
    (d / "feature_words.yaml").write_text(
        "features:\n  a:\n    name: Alpha A\n    question: Why does A happen?\n"
        "  b:\n    name: Beta B\n    question: How does B work?\n")
    (d / "history.json").write_text('{"project": [{"title": "T", "date": "2026-01-01"}]}')
    (d / "map").mkdir()
    (d / "map" / "a.md").write_text("x")
    local = tmp_path / "local"
    local.mkdir()
    (local / "PRODUCT.md").write_text("# P\n\nAlpha coaches runners.\n")
    ty = tmp_path / "t.yaml"
    ty.write_text(f"targets:\n  alpha:\n    github: me/alpha\n    local: {local}\n")
    return v, ty


def test_330__overview_four_parts_in_order_each_once(tmp_path):
    v, ty = _vault(tmp_path)
    h = ph.render_body(v, "alpha", None, ty)
    refs = [h.index(f'data-ref="{r}"') for r in ("ov.description", "ov.questions", "ov.help")]
    assert refs == sorted(refs)
    for t in ("What do you want to understand?", "Help Lookout know more"):
        assert h.count(t) == 1
    assert h.count("Alpha coaches runners.") == 1
    assert h.count("From PRODUCT.md") == 1


def test_330__one_question_per_confirmed_feature_links_to_feature(tmp_path):
    v, ty = _vault(tmp_path)
    h = ph.render_body(v, "alpha", None, ty)
    assert "Why does A happen?" in h and "How does B work?" in h
    assert h.count('class="ph-q"') == 2
    assert 'href="map/a.html"' in h and "Browse all 2 features" in h


def test_330__removed_parts_and_kept_links(tmp_path):
    v, ty = _vault(tmp_path)
    h = ph.render_body(v, "alpha", None, ty)
    for gone in ("Likely features", 'class="ob-brief"', "What it is for", "Main features", "Start here"):
        assert gone not in h
    for kept in ("Recent changes", "Known issues", "Glossary"):
        assert kept in h


def test_330__help_rows_have_actions_and_real_counts(tmp_path):
    v, ty = _vault(tmp_path, cand=3)
    rows = {r["ref"]: r for r in ph.help_rows(v, "alpha")}
    assert rows["ov.sort"]["bold"].startswith("3 names") and rows["ov.sort"]["label"] == "Sort them"
    assert rows["ov.open"]["label"] == "Read it" and "ov.data" in rows
    assert "ov.sort" not in {r["ref"] for r in ph.help_rows(*_vault(tmp_path / "z", cand=0)[:1], "alpha")}


def test_330__no_innerhtml_in_lookout_js():
    assert "innerHTML" not in (ROOT / "site" / "assets" / "lookout.js").read_text()


def _site(tmp_path, features, map_, trace, overview):
    s = tmp_path / "site"
    for rel, body in {"features/index.html": "".join(
            f'<article class="ft-card" data-feature="{f}"></article>' for f in features),
            "map/index.html": '<div class="mp-area-name">X</div>' + "".join(f'<a href="{f}.html">{f}</a>' for f in map_),
            "trace/index.html": '<div class="mp-area-name">X</div>' + "".join(f'<a href="{f}.html">{f}</a>' for f in trace),
            "index.html": overview}.items():
        p = s / "p" / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(f"<html><body>{body}</body></html>")
    return s


def test_330__crawler_feature_lists_agree_and_disagree(tmp_path):
    ok = _site(tmp_path / "ok", ["a", "b"], ["a", "b"], ["a", "b"], "<h2>X</h2>")
    assert uc.feature_list_failures(ok, "p") == []
    bad = _site(tmp_path / "bad", ["a", "b"], ["a"], ["a", "b", "c"], "<h2>X</h2>")
    assert len(uc.feature_list_failures(bad, "p")) == 2


def test_330__crawler_flags_repeated_overview_heading(tmp_path):
    ok = _site(tmp_path / "ok", [], [], [], "<h1>p</h1><h2>How it runs</h2><h2>Help</h2>")
    assert uc.overview_heading_failures(ok, "p") == []
    bad = _site(tmp_path / "bad", [], [], [], "<h2>How it runs</h2><h2>How it runs</h2>")
    assert uc.overview_heading_failures(bad, "p")


def test_330__crawler_declares_new_checks_and_sizes():
    for k in ("diagram_fill", "text_overflow", "right_gap"):
        assert k in uc.BROWSER_CHECKS
    assert {v[1] for v in uc.VIEWPORTS} >= {1440, 1920, 2150, 390}
    assert uc.MIN_DIAGRAM_FILL == 0.6


def test_330__overflow_and_fill_checks_in_browser(tmp_path):
    if not uc.playwright_available():
        pytest.skip("no Playwright")
    from playwright.sync_api import sync_playwright
    page = ('<html><body><main class="content"><div data-ref="map.viewer" style="width:1000px;height:600px">'
            '<svg style="width:{w}px;height:{h}px"></svg></div>'
            '<div style="width:60px;white-space:nowrap">{t}</div></main></body></html>')
    with sync_playwright() as pw:
        try:
            b = pw.chromium.launch()
        except Exception:
            pytest.skip("no browser")
        pg = b.new_page()
        pg.set_content(page.format(w=300, h=200, t="a very long unbroken line of text"))
        assert pg.evaluate(uc._JS_FILL)[0]["fill"] < uc.MIN_DIAGRAM_FILL
        assert pg.evaluate(uc._JS_OVERFLOW)
        pg.set_content(page.format(w=950, h=580, t="ok"))
        assert pg.evaluate(uc._JS_FILL)[0]["fill"] >= uc.MIN_DIAGRAM_FILL
        assert pg.evaluate(uc._JS_OVERFLOW) == []
        b.close()
