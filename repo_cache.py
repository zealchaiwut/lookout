"""repo_cache.py — Lookout's own read-only clone of each target's develop branch (#281).

Lookout reads every project from <cache>/<target>, never from the project's own
working folders, and never writes to them. The cache lives outside the repo
(default ~/.cache/lookout/repos; override with LOOKOUT_REPO_CACHE).

Set LOOKOUT_NO_FETCH=1 to skip network access (tests, offline runs): an
existing cache is read as-is and a missing one falls back to the optional
`local:` path.
"""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

DEFAULT_BRANCH = "develop"


def cache_root() -> Path:
    env = os.environ.get("LOOKOUT_REPO_CACHE")
    return Path(env).expanduser() if env else Path.home() / ".cache" / "lookout" / "repos"


def cache_path(target: str) -> Path:
    return cache_root() / target


def remote_url(cfg: dict) -> str:
    """`remote:` override (a URL or path), else the GitHub slug."""
    if cfg.get("remote"):
        return str(cfg["remote"])
    slug = cfg.get("github") or ""
    return f"https://github.com/{slug}.git" if slug else ""


def _git(args, cwd=None, runner=subprocess.run):
    return runner(["git", *args], cwd=cwd, capture_output=True, text=True, timeout=300)


def head_sha(path: Path, runner=subprocess.run) -> str:
    try:
        r = _git(["-C", str(path), "rev-parse", "HEAD"], runner=runner)
        return r.stdout.strip() if r.returncode == 0 else ""
    except Exception:
        return ""


def sync(target: str, cfg: dict, branch: str = DEFAULT_BRANCH, runner=subprocess.run) -> dict:
    """Clone or fast-forward the cache to origin/<branch>. Returns
    {"path", "sha", "branch", "status": ok|error|skipped, "error"}."""
    path = cache_path(target)
    out = {"path": str(path), "sha": "", "branch": branch, "status": "ok", "error": ""}
    if os.environ.get("LOOKOUT_NO_FETCH"):
        out["status"] = "skipped"
        out["sha"] = head_sha(path, runner) if path.is_dir() else ""
        return out
    url = remote_url(cfg)
    if not url:
        out.update(status="error", error="no github or remote configured")
        return out
    try:
        if not (path / ".git").is_dir():
            path.parent.mkdir(parents=True, exist_ok=True)
            r = _git(["clone", "--branch", branch, "--single-branch", url, str(path)], runner=runner)
        else:
            r = _git(["-C", str(path), "fetch", "--prune", "origin", branch], runner=runner)
            if r.returncode == 0:
                r = _git(["-C", str(path), "checkout", "--force", "-B", branch, "FETCH_HEAD"], runner=runner)
        if r.returncode != 0:
            out.update(status="error", error=(r.stderr or r.stdout).strip()[:300])
    except Exception as exc:
        out.update(status="error", error=str(exc))
    out["sha"] = head_sha(path, runner)
    return out


def read_path(target: str, cfg: dict | None) -> Path | None:
    """Folder every stage reads: the cache if present, else the optional `local:`."""
    p = cache_path(target)
    if (p / ".git").is_dir():
        return p
    local = (cfg or {}).get("local")
    return Path(str(local)).expanduser() if local else None
