"""Scoped vault commits and raw-snapshot retention (#284).

A refresh commits only what its own target wrote, plus the shared map/index
files it regenerates. Raw snapshots (vault/projects/*/raw/) are gitignored:
they stay on disk, newest KEEP_SNAPSHOTS per project, and older ones are only
removed by an explicit prune.
"""
import subprocess
from pathlib import Path

KEEP_SNAPSHOTS = 5

# Shared files a refresh regenerates (relative to the repo root).
SHARED_PATHS = (
    "vault/map.md",
    "vault/index.md",
    "vault/atlas-coverage.md",
    "vault/ideas/index.md",
    "vault/journal/index.md",
)


def _git(repo_root, *args):
    return subprocess.run(["git", *args], cwd=repo_root, capture_output=True, text=True)


def scoped_paths(repo_root, target) -> list[str]:
    """Paths (repo-relative) a refresh of `target` may commit."""
    repo_root = Path(repo_root)
    project = f"vault/projects/{target}"
    # Only paths git reports as changed/new under the project dir; raw/ is
    # ignored, so it never shows up here.
    out = _git(repo_root, "status", "--porcelain", "--untracked-files=all", "--", project).stdout
    paths = []
    for line in out.splitlines():
        p = line[3:].strip().strip('"')
        if " -> " in p:
            p = p.split(" -> ", 1)[1]
        if p and "/raw/" not in p and not p.startswith(f"{project}/raw/"):
            paths.append(p)
    for p in SHARED_PATHS:
        if (repo_root / p).exists() or _git(repo_root, "ls-files", "--", p).stdout.strip():
            paths.append(p)
    return sorted(set(paths))


def commit_scoped(repo_root, target, message) -> int:
    """Stage and commit only scoped_paths(). Returns git commit's exit code."""
    repo_root = Path(repo_root)
    paths = scoped_paths(repo_root, target)
    if not paths:
        return 0
    _git(repo_root, "add", "-A", "--", *paths)
    # --only: ignore anything else already staged in the index.
    result = subprocess.run(
        ["git", "commit", "-m", message, "--only", "--", *paths], cwd=repo_root
    )
    return result.returncode


def list_snapshots(raw_dir) -> list[Path]:
    raw_dir = Path(raw_dir)
    if not raw_dir.is_dir():
        return []
    return sorted(d for d in raw_dir.iterdir() if d.is_dir())


def prune_plan(vault_dir, target=None, keep=KEEP_SNAPSHOTS) -> dict[str, list[Path]]:
    """{project: [snapshots older than the newest `keep`]} (only non-empty)."""
    projects = Path(vault_dir) / "projects"
    plan = {}
    if not projects.is_dir():
        return plan
    for pdir in sorted(projects.iterdir()):
        if target and pdir.name != target:
            continue
        snaps = list_snapshots(pdir / "raw")
        old = snaps[:-keep] if keep > 0 else snaps
        if old:
            plan[pdir.name] = old
    return plan


def prune(vault_dir, target=None, keep=KEEP_SNAPSHOTS, apply=False, out=print) -> int:
    """List snapshots beyond the retention; delete them only when apply=True."""
    import shutil
    plan = prune_plan(vault_dir, target, keep)
    total = sum(len(v) for v in plan.values())
    if not total:
        out(f"prune: nothing to remove (keeping newest {keep} per project)")
        return 0
    for project, snaps in plan.items():
        for s in snaps:
            out(f"{'removing' if apply else 'would remove'}: {project}/raw/{s.name}")
    if apply:
        for snaps in plan.values():
            for s in snaps:
                shutil.rmtree(s)
        out(f"prune: removed {total} snapshot(s)")
    else:
        out(f"prune: {total} snapshot(s) older than the newest {keep}; re-run with --apply to remove")
    return total
