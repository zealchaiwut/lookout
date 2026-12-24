"""Issue #294 — glossary. Recorded data only: no HTTP, GitHub or model calls."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import glossary  # noqa: E402
import lookout_mcp  # noqa: E402
import lookout_query  # noqa: E402
import search_index  # noqa: E402

FIX = json.loads((ROOT / "tests" / "fixtures" / "glossary_recorded.json").read_text())


def make(tmp_path):
    v = tmp_path / "vault"
    for rel, text in FIX.items():
        p = v / "projects" / "vr" / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
    return v


def by(terms):
    return {t["term"]: t for t in terms}


def test_294__collected_abbreviations_and_shared_words_first(tmp_path):
    t = glossary.build(make(tmp_path), "vr")
    names = [x["term"] for x in t]
    assert {"TSS", "BA", "ICA", "Gold", "Bronze"} <= set(names)
    abbr = [x for x in t if x["abbr"]]
    assert names[:len(abbr)] == [x["term"] for x in abbr]
    assert [x["term"] for x in abbr][0] in ("TSS", "BA")  # used on most pages


def test_294__definition_from_docs_with_link(tmp_path):
    t = by(glossary.build(make(tmp_path), "vr"))
    assert t["Gold"]["status"] == "documented" and "top 5 percent" in t["Gold"]["definition"]
    assert t["Gold"]["source"] == "PRODUCT.md"
    assert t["TSS"]["definition"] == "training stress score" and t["TSS"]["status"] == "documented"
    page = glossary.render_page(make(tmp_path), "vr")
    assert 'id="gold"' in page


def test_294__suggested_marked_not_confirmed(tmp_path):
    t = by(glossary.build(make(tmp_path), "vr"))
    assert t["ICA"]["status"] == "suggested"
    assert "not confirmed" in glossary.label(t["ICA"])
    assert "not confirmed" in glossary.render_page(make(tmp_path), "vr")
    assert t["BA"]["href"].startswith("vr/wiki/") and t["BA"]["href"].endswith(".html")


def test_294__owner_confirm_edit_hide_persist(tmp_path):
    v = make(tmp_path)
    glossary.review(v, "vr", "ICA", "confirm")
    glossary.review(v, "vr", "BA", "edit", "Base average of engagement")
    glossary.review(v, "vr", "Bronze", "hide")
    t = by(glossary.build(v, "vr"))  # a fresh build reads the saved file
    assert t["ICA"]["status"] == "confirmed"
    assert t["BA"]["definition"] == "Base average of engagement" and t["BA"]["status"] == "confirmed"
    assert t["Bronze"]["hidden"] and "Bronze" not in by(glossary.visible(list(t.values())))
    glossary.review(v, "vr", "Bronze", "show")
    assert not by(glossary.build(v, "vr"))["Bronze"]["hidden"]


def test_294__tooltip_json_and_script(tmp_path):
    v = make(tmp_path)
    glossary.review(v, "vr", "Bronze", "hide")
    out = tmp_path / "site"
    glossary.write_json(v, out, "vr")
    data = json.loads((out / "vr" / "glossary.json").read_text())
    assert any(d["t"] == "Gold" for d in data) and not any(d["t"] == "Bronze" for d in data)
    js = (ROOT / "site/assets/lookout.js").read_text()
    css = (ROOT / "site/assets/lookout.css").read_text()
    assert "gl-term" in js and "focus" in js and "click" in js and "done[t.t]" in js
    assert "underline dotted" in css


def test_294__search_and_mcp_return_terms(tmp_path):
    v = make(tmp_path)
    idx = search_index.build_index(v, "vr")
    assert any(e["k"] == "glossary" and e["t"] == "TSS" for e in idx)
    r = lookout_query.glossary_terms("vr", "stress", vault=v)
    assert r["terms"][0]["term"] == "TSS"
    import os
    os.environ["LOOKOUT_VAULT"] = str(v)
    try:
        assert "TSS" in lookout_mcp.find_feature("vr", "stress score")
    finally:
        os.environ.pop("LOOKOUT_VAULT")


def test_294__server_route_and_page_link():
    import serve_site
    assert hasattr(serve_site.Handler, "_glossary")
    assert "/glossary/" in (ROOT / "serve_site.py").read_text()
