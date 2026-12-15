"""#253 pan/zoom viewer: shared by Map and Trace, 70vh, no-JS scroll fallback."""
import shutil, subprocess
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parent.parent
JS = (ROOT / "site/assets/lookout.js").read_text()
CSS = (ROOT / "site/assets/lookout.css").read_text()


def test_253__one_viewer_for_map_and_trace():
    assert JS.count("Pan and zoom viewer (#253)") == 1
    assert 'figure.mp-diagram, figure.trace-diagram' in JS


def test_253__controls_and_gestures():
    for needle in ["Zoom out", "Zoom in", "Fit to view", "Actual size", "pz-pct", "pz-mini",
                   '"f"', "ArrowLeft", "ArrowDown", "ctrlKey || e.metaKey", "pointerdown",
                   'e.key === " "', "pinch"]:
        assert needle in JS, needle


def test_253__sized_70vh_full_width_and_no_js_scroll():
    assert "height: 70vh" in CSS and "width: 100%" in CSS
    base = [l for l in CSS.splitlines() if l.startswith(".mp-diagram, .trace-diagram")][-1]
    assert "overflow: auto" in base and "max-height: 70vh" in base


@pytest.mark.skipif(not shutil.which("node"), reason="node missing")
def test_253__js_parses():
    r = subprocess.run(["node", "--check", str(ROOT / "site/assets/lookout.js")], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
