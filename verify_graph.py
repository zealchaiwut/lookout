"""verify_graph.py — evidence verifier for feature graphs.

Given a target and a feature graph file, verify that every referenced
file, symbol, line range, edge, and LLM prompt file actually exists in
the target repository at the recorded commit SHA.

Checks performed for each node that carries a ``file`` field:

* The file exists in the target repo at the recorded commit.
* Every ``symbol`` is defined in that file (Python via ``ast``; other
  languages via per-extension definition regex).
* ``line_start`` and ``line_end``, when present, are within the file.

Edge check:

* Every ``from`` and ``to`` reference an existing node id.

LLM node check:

* ``llm.prompt_file``, when present, exists in the target repo.

Usage
-----
    python3 verify_graph.py <target> <graph_file>

Returns exit code 0 if all checks pass, 1 if any check fails.

Programmatic API
----------------
    from verify_graph import verify_graph

    failures = verify_graph(graph_dict, source_root_path, commit_sha=sha_or_none)
    # commit_sha=None reads from the filesystem; a sha string uses git-show.
"""
from __future__ import annotations

import ast
import json
import re
import subprocess
import sys
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).parent
TARGETS_YAML = REPO_ROOT / "targets.yaml"


# ---------------------------------------------------------------------------
# Symbol-definition regex for non-Python files, keyed by extension.
# ---------------------------------------------------------------------------
_SYMBOL_DEF_RE: dict[str, re.Pattern] = {
    ".js":   re.compile(r"(?:^|\s)(?:function\s+(\w+)|(?:const|let|var)\s+(\w+)\s*=|class\s+(\w+))", re.M),
    ".ts":   re.compile(r"(?:^|\s)(?:function\s+(\w+)|(?:const|let|var)\s+(\w+)\s*=|class\s+(\w+))", re.M),
    ".tsx":  re.compile(r"(?:^|\s)(?:function\s+(\w+)|(?:const|let|var)\s+(\w+)\s*=|class\s+(\w+))", re.M),
    ".jsx":  re.compile(r"(?:^|\s)(?:function\s+(\w+)|(?:const|let|var)\s+(\w+)\s*=|class\s+(\w+))", re.M),
    ".rb":   re.compile(r"^\s*def\s+(\w+)", re.M),
    ".go":   re.compile(r"^func\s+(?:\(\w+\s+\*?\w+\)\s+)?(\w+)\s*\(", re.M),
    ".java": re.compile(r"(?:public|private|protected|static)\s+(?:\w+\s+)+(\w+)\s*\(", re.M),
}


# ---------------------------------------------------------------------------
# File reading
# ---------------------------------------------------------------------------

def _get_file_content(source_root: Path, commit_sha: str | None, rel_path: str) -> str | None:
    """Return file content, or None if the file does not exist.

    When commit_sha is None the file is read straight from the filesystem.
    When commit_sha is provided the content is fetched via ``git show``.
    """
    if commit_sha is None:
        p = source_root / rel_path
        if not p.is_file():
            return None
        return p.read_text(encoding="utf-8", errors="replace")

    result = subprocess.run(
        ["git", "-C", str(source_root), "show", f"{commit_sha}:{rel_path}"],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        return None
    return result.stdout


# ---------------------------------------------------------------------------
# Symbol checking
# ---------------------------------------------------------------------------

def _python_symbols(content: str) -> set[str]:
    """Return all function/class/method names defined anywhere in a Python file."""
    try:
        tree = ast.parse(content)
    except SyntaxError:
        return set()
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names.add(node.name)
    return names


def _symbol_defined(file_path: str, content: str, sym_name: str) -> bool:
    """Return True if sym_name appears as a definition in content."""
    ext = Path(file_path).suffix.lower()
    if ext == ".py":
        return sym_name in _python_symbols(content)
    pat = _SYMBOL_DEF_RE.get(ext)
    if pat is None:
        return True  # Unknown extension — skip the check.
    names: set[str] = set()
    for m in pat.finditer(content):
        for g in m.groups():
            if g:
                names.add(g)
    return sym_name in names


# ---------------------------------------------------------------------------
# Core verifier
# ---------------------------------------------------------------------------

def verify_graph(
    graph: dict,
    source_root: Path,
    *,
    commit_sha: str | None = None,
) -> list[dict]:
    """Verify a feature graph against a target source tree.

    Parameters
    ----------
    graph:
        Parsed feature graph dict (matches feature_graph.schema.json).
    source_root:
        Path to the target's local repository clone.
    commit_sha:
        When None, files are read from the filesystem under source_root.
        When set, files are fetched via ``git show <sha>:<path>``.

    Returns
    -------
    List of failure dicts, each ``{"node_id": str, "reason": str}``.
    Empty list means all checks passed.
    """
    failures: list[dict] = []
    node_ids = {n["id"] for n in graph.get("nodes", [])}

    for node in graph.get("nodes", []):
        node_id = node["id"]
        file_rel = node.get("file")

        if file_rel:
            content = _get_file_content(source_root, commit_sha, file_rel)

            if content is None:
                failures.append({
                    "node_id": node_id,
                    "reason": f"file not found: {file_rel}",
                })
                continue  # Cannot check symbol or lines without content.

            lines = content.splitlines()
            line_count = len(lines)

            symbol = node.get("symbol")
            if symbol:
                sym_name = symbol.rsplit(".", 1)[-1]
                if not _symbol_defined(file_rel, content, sym_name):
                    failures.append({
                        "node_id": node_id,
                        "reason": f"symbol not found in {file_rel}: {symbol}",
                    })

            line_start = node.get("line_start")
            line_end = node.get("line_end")
            if line_start is not None and line_start > line_count:
                failures.append({
                    "node_id": node_id,
                    "reason": (
                        f"line_start {line_start} exceeds file length "
                        f"{line_count} in {file_rel}"
                    ),
                })
            if line_end is not None and line_end > line_count:
                failures.append({
                    "node_id": node_id,
                    "reason": (
                        f"line_end {line_end} exceeds file length "
                        f"{line_count} in {file_rel}"
                    ),
                })

        llm_cfg = node.get("llm")
        if llm_cfg:
            prompt_file = llm_cfg.get("prompt_file")
            if prompt_file:
                if _get_file_content(source_root, commit_sha, prompt_file) is None:
                    failures.append({
                        "node_id": node_id,
                        "reason": f"prompt_file not found: {prompt_file}",
                    })

    for edge in graph.get("edges", []):
        from_id = edge["from"]
        to_id = edge["to"]
        if from_id not in node_ids:
            failures.append({
                "node_id": from_id,
                "reason": f"dangling edge: source node '{from_id}' does not exist",
            })
        if to_id not in node_ids:
            failures.append({
                "node_id": to_id,
                "reason": f"dangling edge: target node '{to_id}' does not exist",
            })

    return failures


# ---------------------------------------------------------------------------
# Report formatting
# ---------------------------------------------------------------------------

def format_report(failures: list[dict]) -> str:
    if not failures:
        return "OK: all checks passed.\n"
    lines = [f"FAIL: {len(failures)} check(s) failed."]
    for f in failures:
        lines.append(f"  [{f['node_id']}] {f['reason']}")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _load_source_root(target_name: str, targets_yaml: Path) -> Path:
    with open(targets_yaml) as fh:
        data = yaml.safe_load(fh) or {}
    targets = data.get("targets", {})
    if target_name not in targets:
        sys.exit(f"Error: target '{target_name}' not found in {targets_yaml}")
    local_str = targets[target_name].get("local", "")
    if not local_str:
        sys.exit(f"Error: target '{target_name}' has no 'local' path in {targets_yaml}")
    return Path(local_str).expanduser()


def main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(
        description="Verify a feature graph against its target source tree.",
    )
    parser.add_argument("target", help="Target key from targets.yaml")
    parser.add_argument("graph_file", help="Path to the feature graph JSON file")
    parser.add_argument(
        "--targets-yaml",
        default=str(TARGETS_YAML),
        help="Path to targets.yaml (default: repo root)",
    )
    args = parser.parse_args(argv)

    graph_path = Path(args.graph_file)
    if not graph_path.is_file():
        sys.exit(f"Error: graph file not found: {graph_path}")

    graph = json.loads(graph_path.read_text())
    source_root = _load_source_root(args.target, Path(args.targets_yaml))
    commit_sha = graph.get("commit_sha") or None

    failures = verify_graph(graph, source_root, commit_sha=commit_sha)
    sys.stdout.write(format_report(failures))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
