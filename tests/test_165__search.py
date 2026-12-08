"""Issue #165 — search index, search.html fallback, Cmd+K."""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import render_site as rs  # noqa: E402

CAT = """features:
  - id: sync
    label: Activity sync and reconcile
    area: integrations
    status: confirmed
    entry_points:
    - POST /api/sync/strava/reconcile
  - id: sugg
    label: Suggested thing
    area: plan
    status: candidate
"""


def _build(tmp_path):
    v = tmp_path / "v"
    p = v / "projects" / "alpha"
    (p / "wiki").mkdir(parents=True)
    (p / "situation.md").write_text("# Sit\n\ntext\n")
    (p / "features.yaml").write_text(CAT)
    (p / "wiki" / "sync.md").write_text("# Sync\n\n## Reconcile flow\n\ntext\n")
    raw = p / "raw" / "2026-01-01T00:00:00Z"
    raw.mkdir(parents=True)
    (raw / "code_index.json").write_text(json.dumps({
        "python": {"routes": [{"method": "POST", "path": "/api/sync/strava/reconcile",
                               "handler": "reconcile", "file": "backend/main.py"}],
                   "modules": {"backend/services/reconcile.py": {"path": "backend/services/reconcile.py"}}},
        "screens": []}))
    out = tmp_path / "o"
    rs.generate_site(v, out)
    return out


def test_165__index_covers_kinds(tmp_path):
    out = _build(tmp_path)
    idx = json.loads((out / "alpha" / "search-index.json").read_text())
    hits = [e for e in idx if "reconcile" in (e["t"] + e["s"]).lower()]
    assert {e["k"] for e in hits} >= {"features", "apis", "files", "wiki"}
    assert any(e["k"] == "features" and e["t"] == "Activity sync and reconcile" for e in idx)
    assert (out / "alpha" / "search-index.json").stat().st_size < 1_000_000


def test_165__search_html_works_without_js(tmp_path):
    h = (_build(tmp_path) / "search.html").read_text()
    for k in ("features", "apis", "files", "wiki", "findings"):
        assert f'id="kind-{k}"' in h and f'href="#kind-{k}"' in h
    assert "backend/services/reconcile.py" in h and "/api/sync/strava/reconcile" in h


def test_165__header_form_and_cmd_k(tmp_path):
    out = _build(tmp_path)
    h = (out / "notes/projects/alpha/situation.html").read_text()
    assert 'data-search-index="../../../alpha/search-index.json"' in h
    assert 'action="../../../search.html"' in h
    js = (out / "assets" / "lookout.js").read_text()
    assert "metaKey" in js and 'e.key === "/"' in js and "ArrowDown" in js and "Enter" in js
