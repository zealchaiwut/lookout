"""history.py — project, feature and node timelines with supersedes links (issue #124).

A derive stage. For one target it reads the local git repo, the sprint/PR facts
gather wrote (raw/<latest>/facts.json) and the feature graphs, and writes
vault/projects/<target>/history.json:

  {"project":  [event, ...],
   "features": {slug: [event, ...]},
   "nodes":    {slug: {node_id: [event, ...]}}}

Feature timelines also carry `relation`: direct (change touches a graph file) or
imported (change touches a file a graph file imports, one hop).

Event: date, timestamp, sprint, issues, pr, commit, title, files, features,
and `supersedes` — a list of {issue, commit, via} links to an earlier change.

Supersedes detection is deterministic, no LLM:
  explicit — the later change's message says revert/supersede/stop/replace/undo
             and names an earlier issue number (#N).
  blame    — the subject says revert/supersede/stop/replace/undo and the
             lines it deletes were introduced (git blame) by an earlier change
             that carries an issue number.
Events are sorted by (timestamp, commit); output is byte-stable for a given repo.
"""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import gather

REPO_ROOT = Path(__file__).parent
_COMMIT_LIMIT = 3000
_SEP = "\x1e"
_FIELD = "\x1f"
_HUNK_RE = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
_VERB = r"(?:revert|supersed|stop|replac|undo|undid)\w*"
_EXPLICIT_RE = re.compile(
    r"\b(?:revert|supersed|stop|replac|undo|undid)\w*\b[^\n]{0,80}?(?<!\()#(\d+)", re.I)
_VERB_RE = re.compile(r"\b" + _VERB + r"\b", re.I)


def _git(repo: Path, *args: str) -> str:
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True,
                       text=True, errors="replace")
    return r.stdout if r.returncode == 0 else ""


def _read_log(repo: Path) -> list[dict]:
    """Non-merge commits with files and new/old-side hunk ranges, one git call."""
    out = _git(repo, "log", "--all", "--no-merges", "--no-renames", "-U0",
               f"-{_COMMIT_LIMIT}",
               f"--format={_SEP}%H{_FIELD}%aI{_FIELD}%P{_FIELD}%s{_FIELD}%b{_FIELD}")
    commits = []
    for chunk in out.split(_SEP):
        if not chunk.strip():
            continue
        parts = chunk.split(_FIELD, 5)
        if len(parts) < 6:
            continue
        sha, ts, parents, subj, body, patch = parts
        files, hunks, cur = [], {}, None
        for line in patch.splitlines():
            if line.startswith("+++ "):
                p = line[4:]
                cur = p[2:] if p.startswith("b/") else None
                if cur:
                    files.append(cur)
                    hunks.setdefault(cur, [])
            elif line.startswith("--- ") and not line.startswith("--- a/"):
                continue
            elif cur and (m := _HUNK_RE.match(line)):
                a, b, c, d = m.groups()
                hunks[cur].append((int(a), int(b if b is not None else 1),
                                   int(c), int(d if d is not None else 1)))
        # deleted files have "+++ /dev/null": pick them up from the --- line
        for line in patch.splitlines():
            if line.startswith("--- a/"):
                f = line[6:]
                if f not in files:
                    files.append(f)
                    hunks.setdefault(f, [])
        commits.append({"sha": sha, "ts": ts, "parents": parents.split(),
                        "subject": subj, "body": body,
                        "files": sorted(set(files)), "hunks": hunks})
    return commits


def _load_facts(project_dir: Path) -> dict:
    raw = project_dir / "raw"
    if raw.is_dir():
        for d in sorted((x for x in raw.iterdir() if x.is_dir()), reverse=True):
            f = d / "facts.json"
            if f.is_file():
                try:
                    return json.loads(f.read_text(encoding="utf-8"))
                except ValueError:
                    return {}
    return {}


def _commit_issues(c: dict) -> list[int]:
    s = c["subject"]
    own = ({int(n) for n in gather._ISSUE_PAREN_RE.findall(s)}
           | set(gather.parse_linked_issues(s)))
    # "revert #1879" names the change being undone, not this change's own issue.
    targets = {int(m.group(1)) for m in _EXPLICIT_RE.finditer(s)}
    return sorted(own - targets)


def _load_graphs(project_dir: Path) -> dict:
    graphs = {}
    fdir = project_dir / "features"
    if fdir.is_dir():
        for p in sorted(fdir.glob("*.json")):
            if p.name == "index.json" or p.name.endswith(".files.json"):
                continue
            try:
                g = json.loads(p.read_text(encoding="utf-8"))
            except ValueError:
                continue
            if isinstance(g, dict) and isinstance(g.get("nodes"), list):
                graphs[g.get("slug") or p.stem] = g
    return graphs


def _blame_issues(repo: Path, c: dict, by_sha: dict) -> dict[int, str]:
    """{issue: introducing commit} for lines this change deletes."""
    if not c["parents"]:
        return {}
    parent = c["parents"][0]
    found: dict[int, str] = {}
    for path, hunks in sorted(c["hunks"].items()):
        for a, b, _c, _d in hunks:
            if b == 0:
                continue
            out = _git(repo, "blame", "--root", "-s", "-l", "-L", f"{a},{a + b - 1}",
                       parent, "--", path)
            for line in out.splitlines():
                sha = line.split(" ", 1)[0].lstrip("^")
                src = by_sha.get(sha)
                if not src or sha == c["sha"]:
                    continue
                for n in src["issues"]:
                    if n not in c["issues"]:
                        found.setdefault(n, sha)
    return found


def _supersedes(repo: Path, c: dict, by_sha: dict, first_for_issue: dict) -> list[dict]:
    text = c["subject"] + "\n" + c["body"]
    if not _VERB_RE.search(text):
        return []
    # Blame is the expensive path, so it only runs when the *subject* says so.
    use_blame = bool(_VERB_RE.search(c["subject"]))
    links: dict[int, dict] = {}
    for m in _EXPLICIT_RE.finditer(text):
        n = int(m.group(1))
        prior = first_for_issue.get(n)
        if prior and n not in c["issues"] and by_sha[prior]["ts"] < c["ts"]:
            links[n] = {"issue": n, "commit": prior[:8], "via": "explicit"}
    for n, sha in (_blame_issues(repo, c, by_sha).items() if use_blame else ()):
        if by_sha[sha]["ts"] <= c["ts"]:
            links.setdefault(n, {"issue": n, "commit": sha[:8], "via": "blame"})
    return [links[k] for k in sorted(links)]


def _imported_files(repo: Path, rel: str, ranges: list[tuple[int, int]]) -> set[str]:
    """Repo files imported from inside the given line ranges of a Python file.

    Only imports within a graph node's own line range count, so module-level
    plumbing (models, logging) does not attach every change to every feature.
    """
    import ast
    p = repo / rel
    if not rel.endswith(".py") or not p.is_file() or not ranges:
        return set()
    try:
        tree = ast.parse(p.read_text(encoding="utf-8", errors="replace"))
    except (SyntaxError, ValueError):
        return set()
    mods: set[str] = set()
    for n in ast.walk(tree):
        if not isinstance(n, (ast.Import, ast.ImportFrom)):
            continue
        if not any(s <= n.lineno <= e for s, e in ranges):
            continue
        if isinstance(n, ast.Import):
            mods |= {a.name for a in n.names}
        elif n.module and not n.level:
            # Class imports (CapWords, e.g. ORM models) are skipped: every
            # schema change would otherwise attach to every feature.
            names = [a.name for a in n.names if not a.name[:1].isupper()]
            if names:
                mods.add(n.module)
                mods |= {f"{n.module}.{x}" for x in names}
    found = set()
    for m in mods:
        base = m.replace(".", "/")
        for cand in (base + ".py", base + "/__init__.py"):
            if (repo / cand).is_file():
                found.add(cand)
    return found


def _overlaps(hunks, start, end) -> bool:
    for _a, _b, c, d in hunks:
        lo, hi = c, c + max(d, 1) - 1
        if lo <= end and hi >= start:
            return True
    return False


def build_history(repo: Path | None, project_dir: Path) -> dict:
    facts = _load_facts(project_dir)
    graphs = _load_graphs(project_dir)
    result = {"project": [], "features": {}, "nodes": {}}
    if repo is None or not Path(repo).is_dir():
        return result
    repo = Path(repo)

    commits = _read_log(repo)
    for c in commits:
        c["issues"] = _commit_issues(c)
    commits.sort(key=lambda c: (c["ts"], c["sha"]))
    by_sha = {c["sha"]: c for c in commits}
    first_for_issue: dict[int, str] = {}
    for c in commits:
        for n in c["issues"]:
            first_for_issue.setdefault(n, c["sha"])

    issue_labels = {int(k): v.get("labels", [])
                    for k, v in (facts.get("issues") or {}).items()}
    bulk = gather.parse_bulk_create_sprints(repo)
    branch_map = gather._git_merge_branch_map(repo)
    fact_changes = {ch["id"]: ch for ch in facts.get("changes", [])
                    if ch.get("kind") == "commit"}
    prs = sorted(facts.get("prs", []), key=lambda p: p["number"])

    feature_files = {slug: ({n.get("file") for n in g["nodes"] if n.get("file")})
                     for slug, g in graphs.items()}

    def pr_for(c):
        for p in prs:
            if p.get("mergeCommit") == c["sha"] or set(c["issues"]) & set(p.get("linked_issues", [])):
                return p["number"]
        return None

    imported_files = {}
    for slug, g in graphs.items():
        acc: set[str] = set()
        for f in feature_files[slug]:
            rngs = [(n["line_start"], n["line_end"]) for n in g["nodes"]
                    if n.get("file") == f and isinstance(n.get("line_start"), int)
                    and isinstance(n.get("line_end"), int)]
            acc |= _imported_files(repo, f, rngs)
        imported_files[slug] = acc - feature_files[slug]

    for c in commits:
        known = fact_changes.get(c["sha"][:12])
        if known:
            sprint = known.get("sprint", "")
        else:
            sprint = gather.resolve_sprint(
                c["issues"], issue_labels, bulk, branch_map.get(c["sha"], ""))["sprint"]
        touched = sorted(f for f, fs in feature_files.items() if fs & set(c["files"]))
        ev = {"date": c["ts"][:10], "timestamp": c["ts"], "sprint": sprint,
              "issues": c["issues"], "pr": pr_for(c), "commit": c["sha"][:8],
              "title": c["subject"], "files": c["files"], "features": touched,
              "supersedes": _supersedes(repo, c, by_sha, first_for_issue)}
        result["project"].append(ev)
        related = sorted(s_ for s_, fs in imported_files.items()
                         if s_ not in touched and fs & set(c["files"]))
        for s_ in related:
            result["features"].setdefault(s_, []).append(
                {**ev, "relation": "imported"})
        for slug in touched:
            result["features"].setdefault(slug, []).append({**ev, "relation": "direct"})
            for node in graphs[slug]["nodes"]:
                f, s, e = node.get("file"), node.get("line_start"), node.get("line_end")
                if f in c["hunks"] and isinstance(s, int) and isinstance(e, int) \
                        and _overlaps(c["hunks"][f], s, e):
                    result["nodes"].setdefault(slug, {}).setdefault(
                        node["id"], []).append(ev)
    for slug in graphs:
        result["features"].setdefault(slug, [])
        result["nodes"].setdefault(slug, {})
        for node in graphs[slug]["nodes"]:
            result["nodes"][slug].setdefault(node["id"], [])
    result["features"] = dict(sorted(result["features"].items()))
    result["nodes"] = {k: dict(sorted(v.items())) for k, v in sorted(result["nodes"].items())}
    return result


def generate_history(target: str, vault_dir: Path | None = None,
                     local_path: Path | None = None) -> Path:
    """Write vault/projects/<target>/history.json and return its path."""
    import derive
    vault_dir = Path(vault_dir) if vault_dir else REPO_ROOT / "vault"
    project_dir = vault_dir / "projects" / target
    repo = local_path if local_path is not None else derive._target_local_path(target)
    data = build_history(repo, project_dir)
    project_dir.mkdir(parents=True, exist_ok=True)
    out = project_dir / "history.json"
    out.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return out
