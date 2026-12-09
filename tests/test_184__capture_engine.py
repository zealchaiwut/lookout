import json
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(REPO_ROOT))

import capture  # noqa: E402

INDEX = {"screens": [{"screen": "frontend/pages/home.html"},
                     {"screen": "frontend/pages/training-log.html"}]}


def _yaml(tmp_path, base="http://localhost:3000", uat=True, prod=("perf-coach.onrender.com",)):
    t = {"github": "x/y"}
    if uat:
        t["uat"] = {"base_url": base, "routes": "auto", "pages_root": "frontend/pages",
                    "extra_routes": ["/plans/{plan_id}"], "samples": {}}
    p = tmp_path / "targets.yaml"
    p.write_text(yaml.safe_dump({"production_hosts": list(prod), "targets": {"perf-coach": t}}))
    return p


def fake(url, w, h):
    return f"png:{url}:{w}x{h}".encode()


def test_184__captures_both_viewports_and_manifest(tmp_path):
    out, entries = capture.capture("perf-coach", tmp_path, _yaml(tmp_path), fake, INDEX)
    got = [e for e in entries if e["status"] == "captured"]
    assert len(got) == 4  # 2 screens x 2 viewports
    assert {e["viewport"] for e in got} == {"desktop", "phone"}
    e = got[0]
    assert (out / e["screen"]).read_bytes().startswith(b"png:")
    assert e["size"] and len(e["sha256"]) == 64
    assert json.loads((out / "screens.json").read_text()) == entries
    assert str(out).startswith(str(tmp_path / "projects" / "perf-coach" / "screens"))


def test_184__viewport_sizes(tmp_path):
    calls = []

    def rec(url, w, h):
        calls.append((w, h))
        return b"x"
    capture.capture("perf-coach", tmp_path, _yaml(tmp_path), rec, INDEX)
    assert set(calls) == {(1440, 900), (390, 844)}


def test_184__missing_sample_not_captured_with_param(tmp_path):
    _, entries = capture.capture("perf-coach", tmp_path, _yaml(tmp_path), fake, INDEX)
    miss = [e for e in entries if e["route"] == "/plans/{plan_id}"]
    assert len(miss) == 2
    assert all(e["status"] == "not captured" and "plan_id" in e["reason"] for e in miss)


def test_184__sample_fills_param(tmp_path):
    p = _yaml(tmp_path)
    d = yaml.safe_load(p.read_text())
    d["targets"]["perf-coach"]["uat"]["samples"] = {"plan_id": 7}
    p.write_text(yaml.safe_dump(d))
    _, entries = capture.capture("perf-coach", tmp_path, p, fake, INDEX)
    assert all(e["status"] == "captured" for e in entries)


def test_184__refuses_production_url(tmp_path):
    p = _yaml(tmp_path, base="https://perf-coach.onrender.com")
    with pytest.raises(capture.CaptureRefused):
        capture.capture("perf-coach", tmp_path, p, fake, INDEX)
    assert not (tmp_path / "projects").exists()


def test_184__refuses_missing_uat(tmp_path):
    with pytest.raises(capture.CaptureRefused):
        capture.capture("perf-coach", tmp_path, _yaml(tmp_path, uat=False), fake, INDEX)


def test_184__cli_refusal_exit_code(tmp_path):
    p = _yaml(tmp_path, base="https://perf-coach.onrender.com")
    r = subprocess.run([sys.executable, str(REPO_ROOT / "capture.py"), "perf-coach",
                        "--vault", str(tmp_path), "--targets-yaml", str(p)],
                       capture_output=True, text=True)
    assert r.returncode == 2 and "refused" in r.stderr


def test_184__playwright_only_inside_capture_function():
    src = (REPO_ROOT / "capture.py").read_text()
    for line in src.splitlines():
        if line.strip().startswith(("import playwright", "from playwright")):
            assert line.startswith(" "), "playwright import must not be module-level"
    assert "playwright" in (REPO_ROOT / "requirements-capture.txt").read_text()


def test_184__live_capture_skips_without_playwright():
    pytest.importorskip("playwright")
    pytest.skip("live capture needs a running UAT server")
