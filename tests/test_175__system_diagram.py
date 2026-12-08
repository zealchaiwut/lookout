"""Issue #175 — System diagram per project."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import diagram_render as dr  # noqa: E402
import project_home as ph  # noqa: E402
import system_diagram as sysd  # noqa: E402
import render_site as rs  # noqa: E402

INDEX = {
    "screens": [{"screen": "frontend/pages/a.html", "api_calls": []}],
    "python": {"routes": [{"method": "GET", "path": "/api/x", "handler": "h", "file": "backend/main.py"}],
               "modules": {"backend/job_queue.py": {}},
               "models": [{"class": "Run", "table": "runs", "file": "m.py", "line": 1}],
               "llm_call_sites": [{"file": "backend/llm.py", "line": 3}]},
    "jobs": [{"kind": "launchd", "name": "sync-job", "file": "x.plist"}],
}
TY = """targets:
  full:
    runtimes:
      render: "Render.com web service"
      neon: "Neon serverless Postgres"
      mac-mini: "Local Mac Mini (launchd jobs)"
      external: "Third-party service"
      "frontend/**": browser
  bare: {}
"""


def _vault(tmp_path, project, index):
    p = tmp_path / "vault" / "projects" / project
    snap = p / "raw" / "2026-01-01T00:00:00Z"
    snap.mkdir(parents=True)
    (snap / "code_index.json").write_text(json.dumps(index))
    (snap / "manifest.json").write_text("{}")
    (p / "situation.md").write_text("# S\n\nx\n")
    ty = tmp_path / "targets.yaml"
    ty.write_text(TY)
    return tmp_path / "vault", ty


def test_175__zones_and_job_queue_link(tmp_path):
    v, ty = _vault(tmp_path, "full", INDEX)
    parts = sysd.render(v, "full", ty)
    svg = "".join(p["svg"] for p in parts)
    for label in ("Browser", "Render.com web service", "Neon serverless Postgres", "Local Mac Mini"):
        assert label in svg
    assert 'data-from="api" data-to="job:sync-job"' in svg and "job_queue" in svg


def test_175__lint_passes(tmp_path):
    v, ty = _vault(tmp_path, "full", INDEX)
    parts = sysd.render(v, "full", ty)
    assert parts
    for p in parts:
        assert dr.lint_svg(p["svg"]) == [], p["name"]


def test_175__split_above_nine_boxes(tmp_path):
    idx = json.loads(json.dumps(INDEX))
    idx["python"]["models"] = [{"class": f"C{i}", "table": f"t{i}", "file": "m.py", "line": 1} for i in range(12)]
    v, ty = _vault(tmp_path, "full", idx)
    parts = sysd.render(v, "full", ty)
    assert len(parts) > 1 and parts[0]["kind"] == "overview"
    for p in parts:
        assert dr.lint_svg(p["svg"]) == []


def test_175__no_runtimes_single_zone(tmp_path):
    v, ty = _vault(tmp_path, "bare", INDEX)
    parts = sysd.render(v, "bare", ty)
    svg = "".join(p["svg"] for p in parts)
    assert svg.count('class="zone"') == 1 and 'data-zone="system"' in svg
    for p in parts:
        assert dr.lint_svg(p["svg"]) == []


def test_175__linked_from_home_and_index(tmp_path):
    v, ty = _vault(tmp_path, "full", INDEX)
    assert 'href="diagrams/system.html"' in ph.render_how_it_runs(v, "full", ty)
    out = tmp_path / "out"
    rs.generate_site(v, out, ty)
    idx = (out / "full" / "diagrams" / "index.html").read_text()
    assert 'href="system.html"' in idx
    assert "<svg" in (out / "full" / "diagrams" / "system.html").read_text()
