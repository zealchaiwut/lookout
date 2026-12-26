"""Issue #168 — How it runs strip and Main features cards."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import project_home as ph  # noqa: E402

TY = """targets:
  x:
    runtimes:
      render: "Render.com web service"
      neon: "Neon serverless Postgres"
      mac-mini: "Local Mac Mini (launchd jobs)"
      "frontend/**": browser
"""
INDEX = {"screens": [{"screen": "frontend/a.html"}, {"screen": "frontend/b.html"}],
         "python": {"routes": [{"path": "/api/plan/x"}, {"path": "/api/sync/y"}, {"path": "/api/plan/z"}],
                    "modules": {"backend/services/a.py": {}, "backend/services/b.py": {}, "main.py": {}},
                    "models": [{"table": "workouts"}, {"table": "plans"}]},
         "jobs": [{"name": "nightly"}]}


def _vault(tmp_path, index=True, mermaid=True):
    p = tmp_path / "vault" / "projects" / "x"
    (p / "wiki").mkdir(parents=True)
    (p / "features").mkdir()
    (p / "features.yaml").write_text(
        "features:\n  - id: f1\n    label: Feature one\n    status: confirmed\n"
        "  - id: f2\n    label: Feature two\n    status: confirmed\n"
        "  - id: f3\n    label: Cand\n    status: candidate\n")
    (p / "wiki" / "f1.md").write_text("# F1\n\nDoes the first thing. More detail here.\n"
                                      + ("\n```mermaid\ngraph TD\n```\n" if mermaid else ""))
    (p / "features" / "f1.json").write_text("{}")
    if index:
        snap = p / "raw" / "2026-01-01T00:00:00Z"
        snap.mkdir(parents=True)
        (snap / "code_index.json").write_text(json.dumps(INDEX))
    return tmp_path / "vault"


def _ty(tmp_path, text=TY):
    f = tmp_path / "targets.yaml"
    f.write_text(text)
    return f


def test_168__four_runtime_boxes_in_order_with_counts(tmp_path):
    v = _vault(tmp_path)
    boxes = ph.runtime_boxes(v, "x", _ty(tmp_path))
    assert [b["kind"] for b in boxes] == ["browser", "web", "database", "worker"]
    lives = {b["kind"]: b["lives"] for b in boxes}
    assert "a.html" in lives["browser"] and "2 screens" in lives["browser"]
    assert "2 API groups" in lives["web"] and "2 service files" in lives["web"]
    assert "workouts" in lives["database"] and "plans" in lives["database"]
    assert "nightly" in lives["worker"]
    h = ph.render_how_it_runs(v, "x", _ty(tmp_path))
    assert h.count("→") == 3 and 'href="diagrams/index.html#system"' in h and "Open system diagram" in h


def test_168__no_runtimes_uses_index_or_hides(tmp_path):
    v = _vault(tmp_path / "a")
    ty = _ty(tmp_path / "a", "targets:\n  x: {}\n")
    assert [b["kind"] for b in ph.runtime_boxes(v, "x", ty)] == ["browser", "web", "database", "worker"]
    v2 = _vault(tmp_path / "b", index=False)
    assert ph.render_how_it_runs(v2, "x", _ty(tmp_path / "b", "targets:\n  x: {}\n")) == ""


def test_168__feature_cards_confirmed_only_with_links(tmp_path):
    v = _vault(tmp_path)
    cards = ph.feature_cards(v, "x")
    assert [c["id"] for c in cards] == ["f1", "f2"]
    assert cards[0]["summary"] == "Does the first thing."
    assert cards[1]["summary"] == "Feature two"  # fallback to catalog label
    assert [n for n, _ in cards[0]["links"]] == ["Wiki", "Diagram", "Trace"]
    assert cards[1]["links"] == []


def test_168__links_resolve_in_rendered_site(tmp_path):
    import render_site
    v = _vault(tmp_path)
    (v / "projects" / "x" / "features" / "f1.json").write_text(json.dumps(
        {"title": "F1", "nodes": [{"id": "n1", "title": "N", "type": "endpoint"}], "edges": []}))
    out = tmp_path / "site"
    render_site.generate_site(v, out, _ty(tmp_path))
    home = out / "x" / "index.html"
    import re
    page = home.read_text()
    assert "What do you want to understand?" in page and "How it runs" in page  # #330: Main features became the questions
    for href in re.findall(r'<(?:a) href="(\.\./[^"#]+)', page):
        assert (home.parent / href).resolve().exists(), href


def test_168__real_perf_coach():
    v = ROOT / "vault"
    if not (v / "projects/perf-coach/features.yaml").is_file():
        return
    cards = ph.feature_cards(v, "perf-coach")
    assert len(cards) == 6  # #324 confirms Training Load
    for c in cards:
        for _, href in c["links"]:
            if href.startswith("../notes/"):
                assert (v / href[len("../notes/"):].replace(".html", ".md")).is_file()
