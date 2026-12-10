"""#155: sprint-22 review follow-ups (trace anchors, frontend resolve, drift link intent)."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import trace_view as tv
from extractors.frontend import FrontendAdapter


def _graphs(table):
    return {"feat": {"title": "Feat", "nodes": [
        {"id": "a", "title": "A", "kind": "api", "reads": [table], "edges": []}], "edges": []}}


def test_item6_table_anchor_is_slugged_and_index_matches_target():
    html = tv.render_trace_feature("p", "feat", _graphs('User Table "x" <b>&/y'))
    ids = re.findall(r'id="(table-[^"]*)"', html)
    hrefs = re.findall(r'href="#(table-[^"]*)"', html)
    assert ids and all(re.fullmatch(r"table-[a-z0-9-]+", i) for i in ids)
    assert set(hrefs) <= set(ids)


def test_item6_slug_helper_stable():
    assert tv.anchor_slug("Workout Log!") == "workout-log"
    assert tv.anchor_slug("!!!") == "x"


def test_item1_drift_findings_link_to_drift_page_by_design():
    f = {"id": "F-1", "kind": "stale doc", "title": "t", "evidence": [], "wiki": "drift", "anchor": ""}
    assert tv._wiki_href(f, "proj") == "../../notes/projects/proj/drift.html"


def test_item5_frontend_resolve_suffix_match_with_slash_boundary(tmp_path):
    (tmp_path / "frontend/pages").mkdir(parents=True)
    (tmp_path / "frontend/js").mkdir()
    (tmp_path / "frontend/js/x.js").write_text("1")
    (tmp_path / "frontend/js/xx.js").write_text("2")
    (tmp_path / "frontend/js/ax.js").write_text("3")
    page = tmp_path / "frontend/pages/p.html"
    page.write_text("")
    r = FrontendAdapter._resolve
    assert r(tmp_path, page, "js/x.js") == "frontend/js/x.js"
    assert r(tmp_path, page, "/js/x.js") == "frontend/js/x.js"
    assert r(tmp_path, page, "x.js") is not None
    assert r(tmp_path, page, "https://cdn/x.js") is None
    assert r(tmp_path, page, "js/missing.js") is None
    # boundary: "s/x.js" must not match ".../js/x.js" half-way through a dir name
    assert r(tmp_path, page, "s/x.js") is None
