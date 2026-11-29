"""features_index.py — verify feature graphs and write features/index.json.

For a given target, reads every vault/projects/<target>/features/*.json,
runs verify_graph on each, checks staleness (commit_sha vs HEAD), and
writes vault/projects/<target>/features/index.json.

Each entry in index.json:
  slug           — feature slug (matches filename without .json)
  title          — human-readable title from the graph
  node_count     — total number of nodes
  llm_node_count — number of nodes with type == 'llm'
  verified       — true if verify_graph returned no failures
  traced_at      — ISO 8601 datetime from the graph
  stale          — true if commit_sha is >30 commits behind target HEAD
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).parent
TARGETS_YAML = REPO_ROOT / "targets.yaml"

_STALE_COMMIT_THRESHOLD = 30


def _target_local_path(target: str, targets_yaml: Path = TARGETS_YAML) -> Path | None:
    try:
        with open(targets_yaml) as fh:
            data = yaml.safe_load(fh) or {}
        local = (data.get("targets", {}).get(target) or {}).get("local")
        return Path(local).expanduser() if local else None
    except Exception:
        return None


def _commits_ahead(source_root: Path, commit_sha: str) -> int | None:
    """Return how many commits HEAD is ahead of commit_sha, or None on error."""
    result = subprocess.run(
        ["git", "-C", str(source_root), "rev-list", "--count", f"{commit_sha}..HEAD"],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        return None
    try:
        return int(result.stdout.strip())
    except ValueError:
        return None


def _process_graph(graph: dict, source_root: Path | None) -> dict:
    from verify_graph import verify_graph  # noqa: PLC0415

    nodes = graph.get("nodes", [])
    node_count = len(nodes)
    llm_node_count = sum(1 for n in nodes if n.get("type") == "llm")
    commit_sha = graph.get("commit_sha") or None

    if source_root and source_root.exists():
        failures = verify_graph(graph, source_root, commit_sha=commit_sha)
        verified = len(failures) == 0
    else:
        verified = False

    stale = False
    if source_root and source_root.exists() and commit_sha:
        ahead = _commits_ahead(source_root, commit_sha)
        if ahead is not None and ahead > _STALE_COMMIT_THRESHOLD:
            stale = True

    return {
        "slug": graph.get("slug", ""),
        "title": graph.get("title", ""),
        "node_count": node_count,
        "llm_node_count": llm_node_count,
        "verified": verified,
        "traced_at": graph.get("traced_at", ""),
        "stale": stale,
    }


def generate_features_index(
    target: str,
    vault_dir: Path | None = None,
    targets_yaml: Path = TARGETS_YAML,
) -> Path:
    """Generate features/index.json for target. Returns the written path."""
    if vault_dir is None:
        vault_dir = REPO_ROOT / "vault"

    features_dir = vault_dir / "projects" / target / "features"
    source_root = _target_local_path(target, targets_yaml)

    entries: list[dict] = []
    if features_dir.is_dir():
        for graph_path in sorted(features_dir.glob("*.json")):
            if graph_path.name == "index.json":
                continue
            try:
                graph = json.loads(graph_path.read_text(encoding="utf-8"))
                entry = _process_graph(graph, source_root)
            except Exception as exc:
                entry = {
                    "slug": graph_path.stem,
                    "title": "",
                    "node_count": 0,
                    "llm_node_count": 0,
                    "verified": False,
                    "traced_at": "",
                    "stale": False,
                    "error": f"{type(exc).__name__}: {exc}",
                }
            entries.append(entry)

    features_dir.mkdir(parents=True, exist_ok=True)
    index_path = features_dir / "index.json"
    index_path.write_text(json.dumps(entries, indent=2), encoding="utf-8")
    return index_path
