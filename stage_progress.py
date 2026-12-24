"""stage_progress.py — visible, bounded pipeline stages (#283).

* run_stage(): prints + logs start/end/seconds unbuffered, enforces a per-stage
  time limit from targets.yaml (`stage_timeouts:`), and records the stage as
  `timeout` instead of hanging the run.
* current(): the stage running right now (for the Resync page).
* atomic_write_text(): temp file + rename, so a kill never leaves a half note.
* term_as_exit(): turn SIGTERM into SystemExit so `finally` cleanup (locks) runs.

targets.yaml:
    stage_timeouts:
      default: 600        # seconds; 0/absent = no limit
      capture: 1200       # per-stage override
"""
import contextlib
import json
import os
import signal
import sys
import threading
import time
from pathlib import Path

import yaml

TIMEOUT = "timeout"
DEFAULT_SECONDS = 900
_STATE_FILE = Path(os.environ.get("LOOKOUT_STAGE_FILE", "/tmp/lookout-current-stage.json"))
_current: dict | None = None
_lock = threading.Lock()


class StageTimeout(Exception):
    pass


def atomic_write_text(path, text: str, encoding: str = "utf-8") -> None:
    path = Path(path)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        tmp.write_text(text, encoding=encoding)
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            tmp.unlink()


def timeout_for(name: str, targets_yaml=None) -> float | None:
    """Seconds allowed for `name`; None means unlimited."""
    if targets_yaml is None:
        import derive
        targets_yaml = derive.TARGETS_YAML
    try:
        data = yaml.safe_load(Path(targets_yaml).read_text(encoding="utf-8")) or {}
        cfg = data.get("stage_timeouts")
    except Exception:
        cfg = None
    if not isinstance(cfg, dict):
        return DEFAULT_SECONDS
    val = cfg.get(name, cfg.get("default", DEFAULT_SECONDS))
    try:
        val = float(val)
    except (TypeError, ValueError):
        return DEFAULT_SECONDS
    return val if val > 0 else None


def log(msg: str) -> None:
    print(msg, flush=True)
    sys.stderr.flush()


def _publish(cur) -> None:
    global _current
    with _lock:
        _current = cur
    try:
        if cur is None:
            _STATE_FILE.unlink(missing_ok=True)
        else:
            atomic_write_text(_STATE_FILE, json.dumps(cur))
    except OSError:
        pass


def current() -> dict | None:
    """{"stage", "started", "pid"} for the active stage, or None. Reads the shared
    file so a page in one process sees a run in another (bin/lookout --all)."""
    with _lock:
        if _current:
            return dict(_current)
    try:
        data = json.loads(_STATE_FILE.read_text(encoding="utf-8"))
        os.kill(int(data["pid"]), 0)
        return data
    except (OSError, ValueError, KeyError, TypeError):
        return None


def elapsed(cur: dict) -> int:
    return max(0, int(time.time() - cur["started"]))


def _call_with_limit(fn, seconds):
    if not seconds:
        return fn()
    if threading.current_thread() is threading.main_thread() and hasattr(signal, "setitimer"):
        def _alarm(signum, frame):
            raise StageTimeout(f"stopped after {seconds:g}s")
        old = signal.signal(signal.SIGALRM, _alarm)
        signal.setitimer(signal.ITIMER_REAL, seconds)
        try:
            return fn()
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)
            signal.signal(signal.SIGALRM, old)
    # Not the main thread (e.g. the Resync server): run in a daemon thread and abandon it.
    box: dict = {}

    def target():
        try:
            box["v"] = fn()
        except BaseException as exc:  # noqa: BLE001
            box["e"] = exc
    t = threading.Thread(target=target, daemon=True)
    t.start()
    t.join(seconds)
    if t.is_alive():
        raise StageTimeout(f"stopped after {seconds:g}s")
    if "e" in box:
        raise box["e"]
    return box.get("v")


def run_stage(name: str, fn, seconds="config", targets_yaml=None, label: str = ""):
    """Run fn() with logging and a time limit. Returns (status, value_or_detail, secs)
    where status is "ok", "error" or "timeout". Never raises for ordinary failures."""
    limit = timeout_for(name, targets_yaml) if seconds == "config" else seconds
    tag = f"{label}{name}"
    log(f"[stage] {tag} start" + (f" (limit {limit:g}s)" if limit else ""))
    started = time.time()
    _publish({"stage": tag, "started": started, "pid": os.getpid()})
    status, val = "ok", None
    try:
        val = _call_with_limit(fn, limit)
    except StageTimeout as exc:
        status, val = TIMEOUT, f"timed out: {exc}"
    except Exception as exc:
        import traceback
        traceback.print_exc(file=sys.stderr)
        status, val = "error", f"{type(exc).__name__}: {exc}"
    finally:
        _publish(None)
    secs = time.time() - started
    log(f"[stage] {tag} end {status} {secs:.1f}s")
    return status, val, secs


@contextlib.contextmanager
def term_as_exit():
    """While active, SIGTERM raises SystemExit so finally-blocks (lock cleanup) run."""
    if threading.current_thread() is not threading.main_thread():
        yield
        return
    old = signal.signal(signal.SIGTERM, lambda s, f: sys.exit(143))
    try:
        yield
    finally:
        signal.signal(signal.SIGTERM, old)
