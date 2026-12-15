"""#250: detail panel — doc paragraph with file:line link, code matches with reasons, no-match note,
Merge into select + Rename with shared styles, no disabled tile row, panel fills width and sticks."""
import json
import re
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import features_page as fp  # noqa: E402

INDEX = {"python": {
    "modules": {"backend/services/acwr.py": {"path": "backend/services/acwr.py",
                                              "functions": [{"name": "compute_acwr", "line": 1, "end_line": 5}],
                                              "classes": [], "calls": []}},
    "routes": [{"method": "GET", "path": "/api/acwr", "file": "backend/api.py", "handler": "acwr"}],
    "models": [{"class": "Acwr", "table": "acwr_daily", "columns": []}]}}

FEATS = [
    {"id": "acwr-guardrail", "label": "ACWR & Guardrail", "area": "calculations", "status": "candidate",
     "evidence": ["docs/calculations/acwr-guardrail.md: topic document"]},
    {"id": "deploy-notes", "label": "Deployment notes", "area": "readme", "status": "candidate",
     "evidence": ["README.md: feature table entry 'Deployment notes'"]},
    {"id": "conf", "label": "Confirmed One", "status": "confirmed", "evidence": ["x"]},
]


@pytest.fixture
def page(tmp_path):
    repo = tmp_path / "repo"
    (repo / "docs/calculations").mkdir(parents=True)
    (repo / "docs/calculations/acwr-guardrail.md").write_text(
        "# ACWR & Guardrail — Heuristics\n\nACWR is the ratio of acute to chronic load.\nSecond line.\n\n## Later\nno\n")
    (repo / "README.md").write_text("# proj\n\n## Features\n\n| Deployment notes | text |\n")
    vault = tmp_path / "vault"
    snap = vault / "projects" / "p" / "raw" / "2026-01-01T00:00:00Z"
    snap.mkdir(parents=True)
    (snap / "code_index.json").write_text(json.dumps(INDEX))
    (vault / "projects" / "p" / "features.yaml").write_text(yaml.safe_dump({"features": FEATS}))
    t = tmp_path / "targets.yaml"
    t.write_text(yaml.safe_dump({"targets": {"p": {"github": "o/p", "local": str(repo)}}}))
    return fp.render_body(vault, ["p"], [], t)


def _detail(h, fid):
    d = h[h.index(f'id="d-p-{fid}"'):]
    return d[:d.index("</article>")] if "</article>" in d else d


def test_250__doc_paragraph_with_file_line_link(page):
    d = _detail(page, "acwr-guardrail")
    assert "ACWR is the ratio of acute to chronic load. Second line." in d
    assert 'href="https://github.com/o/p/blob/HEAD/docs/calculations/acwr-guardrail.md#L1"' in d
    assert "acwr-guardrail.md:1" in d


def test_250__code_matches_with_reasons(page):
    d = _detail(page, "acwr-guardrail")
    assert "backend/services/acwr.py" in d and "file name match" in d
    assert "compute_acwr" in d and "function name match" in d
    assert "GET /api/acwr" in d and "route match" in d
    assert "acwr_daily" in d


def test_250__no_match_note(page):
    d = _detail(page, "deploy-notes")
    assert "No code matched this name. It may be a doc section rather than a feature." in d
    assert "Deployment notes" in d


def test_250__merge_select_and_rename_use_shared_styles(page):
    d = _detail(page, "acwr-guardrail")
    assert re.search(r'<select class="field" name="into"[^>]*>.*<option value="conf">Confirmed One</option>', d, re.S)
    assert 'class="field" name="label"' in d
    assert "<input name=" not in d and "list=" not in d
    assert 'class="btn btn-secondary"' in d


def test_250__disabled_tile_row_removed(page):
    for gone in ("Logic wiki", 'class="tile', "No Wiki", "Linked to code</h5>"):
        assert gone not in page
    assert ".tile" not in fp.CSS


def test_250__panel_fills_width_and_is_sticky():
    assert re.search(r"\.details\s*\{[^}]*position:\s*sticky", fp.CSS)
    assert re.search(r"\.fp-cols\s*\{[^}]*1fr", fp.CSS)
    assert (ROOT / "site/assets/lookout.css").read_text().count(".field {") == 1
