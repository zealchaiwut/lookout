"""doctor.py — `lookout doctor`: check every target and print one fix per problem (#281)."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import requests
import yaml

import repo_cache

SPEC_FILES = {
    "PRODUCT.md": ("PRODUCT.md",),
    "DESIGN.md": ("DESIGN.md",),
    "SCHEMA.md": ("SCHEMA.md", "schema.yaml", "schema.yml"),
}


def _remote_has_branch(cfg, branch, runner):
    url = repo_cache.remote_url(cfg)
    if not url:
        return None, "no remote"
    r = runner(["git", "ls-remote", "--heads", url, branch],
               capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        return None, (r.stderr or "").strip()[:200]
    return bool(r.stdout.strip()), ""


def check_target(name, cfg, branch="develop", runner=subprocess.run, http_get=requests.get):
    """Return a list of (check, ok, detail, fix)."""
    res = []
    has, err = _remote_has_branch(cfg, branch, runner)
    if has is None:
        res.append(("repo", False, err or "unreachable",
                    f"Set `github:` (or `remote:`) for '{name}' in targets.yaml and check `gh auth status`."))
    else:
        res.append(("repo", True, repo_cache.remote_url(cfg), ""))
        res.append(("branch", has, branch,
                    "" if has else f"Push a '{branch}' branch to {cfg.get('github')} or set snapshot_branch in targets.yaml."))
    root = repo_cache.cache_path(name)
    if not (root / ".git").is_dir():
        root = None
        res.append(("spec files", False, "no cached clone",
                    f"Run `bin/lookout {name}` once to fetch the clone."))
    else:
        for label, cands in SPEC_FILES.items():
            ok = any((root / c).is_file() for c in cands)
            res.append((label, ok, "found" if ok else "missing",
                        "" if ok else f"Add {label} to the {branch} branch of {cfg.get('github')}."))
    uat = (cfg.get("uat") or {}).get("base_url")
    if uat:
        try:
            ok = http_get(uat, timeout=10).status_code < 500
            detail = "answers"
        except Exception as exc:
            ok, detail = False, str(exc)[:120]
        res.append(("uat url", ok, f"{uat} {detail if ok else ''}".strip() if ok else f"{uat}: {detail}",
                    "" if ok else f"Start the UAT server for '{name}' or fix uat.base_url in targets.yaml."))
    return res


def run(targets_yaml: Path, runner=subprocess.run, http_get=requests.get, out=None) -> int:
    out = out or sys.stdout
    data = yaml.safe_load(Path(targets_yaml).read_text()) or {}
    branch = data.get("snapshot_branch", "develop")
    problems = 0
    for name, cfg in (data.get("targets") or {}).items():
        print(f"{name}", file=out)
        for check, ok, detail, fix in check_target(name, cfg or {}, branch, runner, http_get):
            print(f"  [{'ok' if ok else 'FAIL'}] {check}: {detail}", file=out)
            if not ok:
                problems += 1
                print(f"        fix: {fix}", file=out)
        sha = repo_cache.head_sha(repo_cache.cache_path(name), runner) if repo_cache.cache_path(name).is_dir() else ""
        if sha:
            print(f"  read at commit {sha[:12]}", file=out)
    print(f"{problems} problem(s)", file=out)
    return 1 if problems else 0
