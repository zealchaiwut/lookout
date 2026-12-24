"""refresh_check.py — model-free refresh of changed projects (#285).

`check()` compares each project's develop commit on the remote with the commit
its notes were last read from, and re-runs the pipeline only for projects that
moved. No model calls are made (llm_budget is always 0). `nightly()` is the full
run: every project (GitHub data included), stale graphs, and the pages.

Both share the single-run lock used by `lookout --all`; if another run holds it
the job exits quietly and the next tick picks the work up.

State: <vault>/.refresh-state.json (gitignored) records the remote head seen per
project so pages can say "behind develop".
"""
from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).parent
STATE_NAME = ".refresh-state.json"


def _now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def remote_head(cfg: dict, branch: str, runner=subprocess.run) -> str:
    """Full sha of origin/<branch> via `git ls-remote`; '' if unreachable."""
    import repo_cache
    url = repo_cache.remote_url(cfg)
    if not url:
        return ""
    try:
        r = runner(["git", "ls-remote", url, f"refs/heads/{branch}"],
                   capture_output=True, text=True, timeout=60)
    except Exception:
        return ""
    if r.returncode != 0 or not r.stdout.strip():
        return ""
    return r.stdout.split()[0]


def read_commit(vault: Path, project: str) -> str:
    """Full commit the project's latest snapshot was read from ('' if none)."""
    raw = Path(vault) / "projects" / project / "raw"
    if not raw.is_dir():
        return ""
    for snap in sorted((d for d in raw.iterdir() if d.is_dir()), reverse=True):
        mf = snap / "manifest.json"
        if mf.is_file():
            try:
                data = json.loads(mf.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            return str(data.get("read_commit") or "")
    return ""


def load_state(vault: Path) -> dict:
    try:
        data = json.loads((Path(vault) / STATE_NAME).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_state(vault: Path, state: dict) -> None:
    p = Path(vault) / STATE_NAME
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(state, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def changed_projects(targets_yaml, vault, head_fn=remote_head) -> tuple[list, dict]:
    """(projects whose develop moved, {project: remote_sha}). Unreachable remotes
    are left out of both, so a network blip never triggers a refresh."""
    data = yaml.safe_load(Path(targets_yaml).read_text(encoding="utf-8")) or {}
    branch = data.get("snapshot_branch", "develop")
    changed, seen = [], {}
    for name, cfg in (data.get("targets") or {}).items():
        cfg = cfg or {}
        head = head_fn(cfg, cfg.get("snapshot_branch") or branch)
        if not head:
            continue
        seen[name] = head
        if head != read_commit(vault, name):
            changed.append(name)
    return changed, seen


def _record(vault, seen, refreshed=None):
    state = load_state(vault)
    heads = dict(state.get("remote_heads") or {})
    heads.update(seen)
    state["remote_heads"] = heads
    state["checked_at"] = _now()
    if refreshed is not None:
        state["refreshed"] = refreshed
    save_state(vault, state)


def check(targets_yaml=None, vault=None, head_fn=remote_head, run_fn=None, build_fn=None,
          lock_path=None) -> dict:
    """One 15-minute tick. Returns {"changed": [...], "ran": bool, "locked": bool}."""
    import all_runner
    targets_yaml = Path(targets_yaml or all_runner.TARGETS_YAML)
    vault = Path(vault or REPO_ROOT / "vault")
    lock = Path(lock_path or all_runner.LOCK_PATH)
    changed, seen = changed_projects(targets_yaml, vault, head_fn)
    _record(vault, seen)
    out = {"changed": changed, "ran": False, "locked": False}
    if not changed:
        return out
    if lock.exists():
        out["locked"] = True
        print(f"refresh: another run holds {lock}; will retry next check", file=sys.stderr)
        return out
    run_fn = run_fn or (lambda only: all_runner.run_all(
        targets_yaml=targets_yaml, lock_path=lock, repo_root=REPO_ROOT, llm_budget=0, only=only))
    run_fn(changed)
    out["ran"] = True
    (build_fn or _build_site)(vault)
    return out


def _build_site(vault):
    import render_site
    render_site.generate_site(Path(vault), REPO_ROOT / "site")


def nightly(targets_yaml=None, vault=None, run_fn=None, graphs_fn=None, build_fn=None) -> dict:
    """Full run: every project (GitHub, notes), stale graphs, then the pages."""
    import all_runner
    targets_yaml = Path(targets_yaml or all_runner.TARGETS_YAML)
    vault = Path(vault or REPO_ROOT / "vault")
    run_fn = run_fn or (lambda: all_runner.run_all(
        targets_yaml=targets_yaml, repo_root=REPO_ROOT, llm_budget=0))
    results, failed = run_fn()
    names = all_runner.load_targets_from_yaml(targets_yaml)

    def _graphs(name):
        import resync
        return resync.run_fast(name, vault, targets_yaml)
    for name in names:
        try:
            (graphs_fn or _graphs)(name)
        except Exception as exc:
            print(f"refresh: graphs for {name} failed: {exc}", file=sys.stderr)
    (build_fn or _build_site)(vault)
    return {"failed": bool(failed), "projects": names}


def pull_release(repo, runner=subprocess.run) -> bool:
    """Fast-forward a UAT checkout to the new release. Notes Lookout generated
    under vault/ are regenerable, so they are set aside (stashed, then dropped on
    success) instead of blocking the pull. Other local edits still block it."""
    def git(*a):
        return runner(["git", *a], cwd=repo, capture_output=True, text=True, timeout=300)
    stashed = False
    if git("status", "--porcelain", "--", "vault").stdout.strip():
        stashed = git("stash", "push", "--include-untracked", "-m", "lookout-generated-notes",
                      "--", "vault").returncode == 0
    ok = git("pull", "--ff-only").returncode == 0
    if stashed:
        if ok:
            git("stash", "drop")
        else:
            git("stash", "pop")
    return ok


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] == "--nightly":
        return 1 if nightly()["failed"] else 0
    check()
    return 0


if __name__ == "__main__":
    sys.exit(main())
