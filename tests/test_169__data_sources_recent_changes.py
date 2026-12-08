"""Issue #169 — Data sources panel and recent changes on project home."""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import project_home as ph  # noqa: E402

TY = "targets:\n  x:\n    github: o/x\n"


def _vault(tmp_path, srcs=None, history=None, spec=None):
    p = tmp_path / "vault" / "projects" / "x"
    snap = p / "raw" / "2026-01-01T00:00:00Z"
    snap.mkdir(parents=True)
    ok = {"status": "ok", "error": ""}
    srcs = srcs if srcs is not None else {"brief": ok, "sprints_history": ok}
    (snap / "manifest.json").write_text(json.dumps({"timestamp": "2026-01-01T00:00:00Z", "sources": srcs}))
    if spec:
        (snap / "spec.json").write_text(json.dumps(spec))
    if history is not None:
        (p / "history.json").write_text(json.dumps({"project": history}))
    return tmp_path / "vault"


def _ty(tmp_path):
    f = tmp_path / "targets.yaml"
    f.write_text(TY)
    return f


def test_169__commander_down_says_so_with_fix(tmp_path):
    down = {"status": "absent", "error": "Read timed out"}
    v = _vault(tmp_path, {"brief": down, "sprints_history": down})
    h = ph.render_data_sources(v, "x")
    assert "Commander is not reachable" in h and "Start Commander, then Resync" in h
    assert h.count("ph-src ") >= 6 and "ph-sq" in h


def test_169__green_dot_when_read(tmp_path):
    v = _vault(tmp_path)
    h = ph.render_data_sources(v, "x")
    assert 'class="ph-src ok"' in h
    assert "Commander is not reachable" not in h


def test_169__spec_missing_api(tmp_path):
    spec = {"files": {"PRODUCT.md": {"present": True}, "api.yaml": {"present": False}}}
    h = ph.render_data_sources(_vault(tmp_path, spec=spec), "x")
    assert "api.yaml" in h


def test_169__recent_changes_match_history_last_five(tmp_path):
    ev = [{"date": f"2026-01-0{i}", "timestamp": f"2026-01-0{i}T00:00:00Z", "commit": f"c{i}",
           "title": f"Change {i}", "issues": [i], "pr": None} for i in range(1, 8)]
    v = _vault(tmp_path, history=ev)
    h = ph.render_recent_changes(v, "x", _ty(tmp_path))
    assert h.count('class="ph-change"') == 5
    assert "Change 7" in h and "Change 3" in h and "Change 2" not in h
    assert "issues/7" in h and "Full history" in h


def test_169__empty_sections_hidden_and_no_placeholder(tmp_path):
    v = _vault(tmp_path)
    body = ph.render_body(v, "x", None, _ty(tmp_path))
    assert "Recent changes</h2>" not in body
    assert "Nothing to show for:" in body and "Recent changes" in body
    assert "No items found" not in body


def test_169__rendered_site_has_no_no_items_found(tmp_path):
    import render_site
    v = _vault(tmp_path)
    out = tmp_path / "site"
    render_site.generate_site(v, out, _ty(tmp_path))
    page = (out / "x" / "index.html").read_text()
    assert "Data sources" in page and "No items found" not in page
