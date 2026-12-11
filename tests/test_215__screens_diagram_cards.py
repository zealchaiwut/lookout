"""Issue #215 — screen diagram cards on the Diagrams index; Screens setup steps. In-process."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import render_site as rs  # noqa: E402

TY = """targets:
  proj:
    screen_views:
      frontend/pages/training-log.html:
        Log: [training-log.js]
        Plan: [training-plan.js]
        Performance: [training-performance.js]
  bare:
    runtimes: {}
"""


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    t = tmp_path_factory.mktemp("s")
    for name in ("proj", "bare"):
        p = t / "vault" / "projects" / name
        p.mkdir(parents=True)
        (p / "situation.md").write_text("# Sit\n\ntext\n")
    # screens map has no resolvable calls at all: views must still be listed with a reason
    snap = t / "vault" / "projects" / "proj" / "raw" / "2026-01-01T00:00:00Z"
    snap.mkdir(parents=True)
    (snap / "code_index.json").write_text(json.dumps({"screens": [], "python": {"routes": [], "modules": {}, "models": []}}))
    (snap / "manifest.json").write_text("{}")
    ty = t / "targets.yaml"
    ty.write_text(TY)
    out = t / "out"
    rs.generate_site(t / "vault", out, ty)
    return out


def test_215__screens_count_and_training_subviews(site):
    h = (site / "proj" / "diagrams" / "index.html").read_text()
    assert "Screens · 3" in h
    for v in ("Log", "Plan", "Performance"):
        assert f"<b>{v}</b>" in h
    assert "makes no API calls the code index could resolve" in h


def test_215__screens_empty_shows_setup_steps(site):
    h = (site / "bare" / "screens" / "index.html").read_text()
    assert "data-sc-empty" in h and "uat:" in h and "Capture now" in h and "lookout login bare" in h
    assert "No index generated" not in h
