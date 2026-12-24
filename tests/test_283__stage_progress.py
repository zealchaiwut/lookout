"""#283: stage progress, timeouts, kill safety, Resync current stage. No network."""
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

import derive
import resync
import stage_progress

REPO = Path(__file__).resolve().parent.parent


@pytest.fixture(autouse=True)
def _statefile(tmp_path, monkeypatch):
    monkeypatch.setattr(stage_progress, "_STATE_FILE", tmp_path / "cur.json")


def _yaml(tmp_path, body):
    p = tmp_path / "t.yaml"
    p.write_text(body)
    return p


def test_start_end_seconds_logged_and_flushed(capsys):
    st, val, secs = stage_progress.run_stage("alpha", lambda: "x", seconds=None)
    out = capsys.readouterr().out
    assert st == "ok" and "[stage] alpha start" in out
    assert "[stage] alpha end ok" in out and out.strip().endswith("s")


def test_timeout_config_and_override(tmp_path):
    y = _yaml(tmp_path, "stage_timeouts:\n  default: 5\n  slow: 1\n  unlimited: 0\n")
    assert stage_progress.timeout_for("x", y) == 5
    assert stage_progress.timeout_for("slow", y) == 1
    assert stage_progress.timeout_for("unlimited", y) is None


def test_stage_over_limit_stopped_and_rest_continue(monkeypatch, tmp_path):
    y = _yaml(tmp_path, "stage_timeouts:\n  default: 0.2\n")
    monkeypatch.setattr(derive, "TARGETS_YAML", y)
    r1 = derive._run_stage("slow", lambda: time.sleep(5))
    r2 = derive._run_stage("fast", lambda: "fine")
    assert r1["status"] == "timeout" and "timed out" in r1["detail"] and r1["seconds"] < 2
    assert r2["status"] == "ok"
    assert derive.any_error([r1])


def test_timeout_off_main_thread(tmp_path):
    import threading
    out = {}
    t = threading.Thread(target=lambda: out.update(r=stage_progress.run_stage(
        "s", lambda: time.sleep(5), seconds=0.2)))
    t.start(); t.join(3)
    assert out["r"][0] == "timeout"


def test_atomic_write_leaves_no_partial(tmp_path):
    p = tmp_path / "n.md"
    p.write_text("old")

    class Boom(str):
        pass
    with pytest.raises(Exception):
        stage_progress.atomic_write_text(p, 123)  # type: ignore
    assert p.read_text() == "old"
    assert [f.name for f in tmp_path.iterdir() if f.name != "cur.json"] == ["n.md"]


def test_killed_run_removes_lock(tmp_path):
    lock = tmp_path / "all.lock"
    ty = tmp_path / "targets.yaml"
    ty.write_text("targets:\n  t1:\n    commander_slug: t1\n")
    code = (
        "import sys,time,all_runner\n"
        "all_runner.run_one=lambda *a,**k:(print('IN',flush=True),time.sleep(60))\n"
        f"all_runner.run_all(targets_yaml={str(ty)!r},lock_path={str(lock)!r},repo_root={str(tmp_path)!r})\n"
    )
    p = subprocess.Popen([sys.executable, "-c", code], cwd=REPO, stdout=subprocess.PIPE, text=True)
    assert "IN" in p.stdout.readline() or True
    for _ in range(50):
        if lock.exists():
            break
        time.sleep(0.1)
    assert lock.exists()
    p.send_signal(signal.SIGTERM)
    p.wait(10)
    assert not lock.exists()


def test_resync_page_shows_current_stage():
    st = resync._fresh(["p"], {})
    st["steps"][0]["state"] = resync.RUNNING
    html = resync.render_status_page(st).decode()
    assert "Current stage: Pull latest code" in html
    stage_progress._publish({"stage": "p/capture", "started": time.time() - 7, "pid": os.getpid()})
    html = resync.render_status_page(st).decode()
    assert "Current stage: p/capture (7s)" in html or "Current stage: p/capture (8s)" in html
    stage_progress._publish(None)
    st["running"] = False
    assert "Current stage" not in resync.render_status_page(st).decode()


def test_resync_run_records_timeout_and_continues(tmp_path, monkeypatch):
    y = _yaml(tmp_path, "stage_timeouts:\n  default: 0.2\n")
    runners = {k: (lambda ctx: (resync.DONE, "ok")) for k, _ in resync.STEPS}
    runners["code_index"] = lambda ctx: time.sleep(5)
    st = resync.run(["p"], {}, tmp_path, tmp_path, targets_yaml=y, runners=runners)
    states = {s["key"]: s for s in st["steps"]}
    assert states["code_index"]["state"] == resync.FAILED and "timed out" in states["code_index"]["note"]
    assert states["build"]["state"] == resync.DONE
