import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
import capture  # noqa: E402
import screens_page  # noqa: E402


def _yaml(tmp_path):
    p = tmp_path / "t.yaml"
    p.write_text(yaml.safe_dump({"targets": {"app": {"uat": {
        "base_url": "http://localhost:8001", "routes": ["/"], "samples": {}}}}}))
    return p


def _prior(tmp_path):
    d = tmp_path / "projects/app/screens/2026-12-20T10-00-00Z"
    (d / "desktop").mkdir(parents=True)
    (d / "desktop/index.png").write_bytes(b"png")
    (d / "screens.json").write_text(json.dumps([{"route": "/", "viewport": "desktop",
                                                 "screen": "desktop/index.png", "status": "captured"}]))
    return d


def test_287__down_app_reports_not_running_with_last_date(tmp_path):
    _prior(tmp_path)
    shots = []
    out, entries = capture.capture("app", tmp_path, _yaml(tmp_path), lambda *a: shots.append(a) or b"x",
                                   index={}, prober=lambda url: False)
    assert not shots and out is None
    assert entries[0]["status"] == "not running" and "2026-12-20" in entries[0]["reason"]
    assert capture.read_run_status(tmp_path, "app")["last_capture"] == "2026-12-20"


def test_287__never_captured_says_never(tmp_path):
    _, entries = capture.capture("app", tmp_path, _yaml(tmp_path), None, index={}, prober=lambda u: False)
    assert "never" in entries[0]["reason"]


def test_287__screens_page_shows_not_running_and_keeps_old_shots(tmp_path):
    _prior(tmp_path)
    y = _yaml(tmp_path)
    capture.capture("app", tmp_path, y, None, index={}, prober=lambda u: False)
    html = screens_page.build(tmp_path, "app", tmp_path / "out", y)
    assert "Not running" in html and "2026-12-20" in html


def test_287__running_again_clears_status(tmp_path):
    y = _yaml(tmp_path)
    capture.capture("app", tmp_path, y, None, index={}, prober=lambda u: False)
    capture.capture("app", tmp_path, y, lambda *a: b"x", index={}, prober=lambda u: True)
    assert capture.read_run_status(tmp_path, "app") is None
