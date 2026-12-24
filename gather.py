"""
gather.py — point-in-time snapshot collector for Lookout.

Resolves a named target from targets.yaml, calls Commander's read-only GET
APIs, and writes a structured vault artifact under:
  vault/projects/<name>/raw/<ISO-8601-timestamp>/

Manifest JSON shape
-------------------
{
    "timestamp": str,       # ISO-8601 UTC timestamp of this snapshot run
    "target": str,          # target name as resolved from targets.yaml
    "sha": str,             # optional: short HEAD sha of the target repo
    "health": {             # from GET /api/health; empty dict when absent
        "status": str,      # health summary field returned by Commander
        ...                 # any additional fields returned by /api/health
    },
    "sources": {
        "<source_name>": {  # e.g. "brief", "sprints_history"
            "status": str,  # ok | not_configured | unreachable | timed_out | failed
            "error": str,   # empty string when ok; error desc otherwise
            "checked": str, # URL or path that was read
            "at": str       # ISO-8601 UTC time of the check
        }
    }
}

Local collector outputs (written alongside manifest.json)
----------------------------------------------------------
issues.json        — gh issue list + gh pr list for the target's GitHub slug
gitlog.txt         — git log --oneline -30, branch name, and porcelain
                     status
docs_manifest.json — path/sha256/heading/mtime for each tracked doc file;
                     includes "changed_files" key when a prior snapshot exists
notion_todos.json  — todos from the configured Notion database, normalized to
                     {id, title, status, project, url, last_edited}; written
                     only when notion_todos_db is configured in sources and
                     NOTION_TOKEN is set in .env

Exit codes
----------
0 — successful run OR Commander/local collectors unreachable (absent path)
1 — configuration or usage error (unknown target, missing targets.yaml,
    target local path does not exist)
"""
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests
import yaml
import source_status
from dotenv import load_dotenv

import repo_cache
import stage_progress
from collectors.notion import collect_notion_todos as _collect_notion_todos
from collectors.spec import collect_spec as _collect_spec
from collectors.api import collect_endpoints as _collect_endpoints_impl
from collectors.api import parse_endpoint_tables as _parse_endpoint_tables
from collectors.api import fill_path_params as _fill_path_params
from extractors import registry as _extractor_registry

REPO_ROOT = Path(__file__).parent
TARGETS_YAML = REPO_ROOT / "targets.yaml"

_TIMEOUT = 10
# Commander can be slow once and fine the next second, so its reads get a longer
# limit and two retries before the source counts as timed out.
_COMMANDER_TIMEOUT = 30
_COMMANDER_RETRIES = 2

# url -> {"status", "error"} for the most recent _safe_get of that url.
_LAST_GET: dict = {}

_DOC_FILENAMES = ["README.md", "PRODUCT.md", "DESIGN.md", "SCHEMA.md"]


def _load_targets():
    with open(TARGETS_YAML) as f:
        return yaml.safe_load(f)


def _safe_get(url, timeout=None, retries=None):
    """GET *url* with a timeout, retrying timeouts and connection errors.

    Returns (data, error_str). On success data is the parsed JSON and
    error_str is "". On failure data is None and error_str describes the
    problem. The classified status (ok, unreachable, timed_out, failed) is
    left in _LAST_GET[url] for the caller.
    """
    timeout = _COMMANDER_TIMEOUT if timeout is None else timeout
    retries = _COMMANDER_RETRIES if retries is None else retries
    last_err, status = "", source_status.FAILED
    for _ in range(retries + 1):
        try:
            resp = requests.get(url, timeout=timeout)
        except Exception as exc:
            last_err, status = str(exc), source_status.classify_exception(exc)
            if status == source_status.FAILED:
                break
            continue
        if not resp.ok:
            last_err, status = f"HTTP {resp.status_code}", source_status.FAILED
            break
        try:
            data = resp.json()
        except Exception as exc:
            last_err, status = f"invalid JSON: {exc}", source_status.FAILED
            break
        _LAST_GET[url] = {"status": source_status.OK, "error": ""}
        return data, ""
    _LAST_GET[url] = {"status": status, "error": last_err}
    return None, last_err


def _get_status(url: str, err: str) -> str:
    """Status for the most recent _safe_get(url) that returned *err*."""
    if not err:
        return source_status.OK
    rec = _LAST_GET.get(url)
    if rec and rec.get("error") == err:
        return rec["status"]
    return source_status.normalise({"status": "absent", "error": err})


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    h.update(path.read_bytes())
    return h.hexdigest()


def _first_heading(path: Path) -> str:
    for line in path.read_text(errors="replace").splitlines():
        if line.startswith("# "):
            return line
    return ""


_OPEN_LIMIT = 500   # generous ceiling; open sets are bounded in practice
_CLOSED_LIMIT = 200  # documented ceiling for closed items

_IDEA_FM_RE = re.compile(r"^---\n(.*?)---\n", re.DOTALL)


def _parse_fm_list(fm_body: str, key: str) -> list:
    """Parse a YAML frontmatter inline list field, e.g. targets: [a, b] or issues: [1, 2]."""
    m = re.search(rf"^{key}:\s*(.+)$", fm_body, re.MULTILINE)
    if not m:
        return []
    val = m.group(1).strip()
    if val.startswith("[") and val.endswith("]"):
        inner = val[1:-1].strip()
        if not inner:
            return []
        return [x.strip().strip("'\"") for x in inner.split(",") if x.strip()]
    return []


def _read_pinned_idea_issues(ideas_dir: Path, target_name: str) -> set:
    """Return issue numbers referenced by ideas whose targets include target_name.

    Only ideas that name target_name in their targets: list contribute. Ideas
    with an empty targets: list are excluded. The index.md ledger is skipped.
    """
    if not ideas_dir.exists():
        return set()
    pinned: set = set()
    for idea_path in sorted(ideas_dir.glob("*.md")):
        if idea_path.name == "index.md":
            continue
        text = idea_path.read_text(errors="replace")
        m = _IDEA_FM_RE.match(text)
        if not m:
            continue
        fm_body = m.group(1)
        targets = _parse_fm_list(fm_body, "targets")
        if target_name not in targets:
            continue
        for raw in _parse_fm_list(fm_body, "issues"):
            try:
                pinned.add(int(raw))
            except (ValueError, TypeError):
                pass
    return pinned


def _fetch_issue_by_number(slug: str, number: int, fields: str) -> dict | None:
    """Fetch a single issue by exact number via gh issue view. Returns None on failure."""
    _GH_CALLS["n"] += 1
    result = subprocess.run(
        ["gh", "issue", "view", str(number), "--repo", slug, "--json", fields],
        capture_output=True, text=True,
    )
    if result.returncode == 0 and result.stdout.strip():
        try:
            return json.loads(result.stdout)
        except Exception:
            return None
    return None


_GH_CALLS = {"n": 0}  # gh invocations made by _collect_gh; reset per run


def _gh_list(resource: str, slug: str, state: str, fields: str, limit: int) -> list:
    """Run one gh <resource> list call and return parsed JSON (empty list on failure)."""
    _GH_CALLS["n"] += 1
    result = subprocess.run(
        ["gh", resource, "list", "--repo", slug, "--state", state,
         "--json", fields, "--limit", str(limit)],
        capture_output=True, text=True,
    )
    if result.returncode == 0 and result.stdout.strip():
        return json.loads(result.stdout)
    return []


def _collect_gh(slug: str, out_dir: Path, pinned_numbers: set | None = None) -> dict:
    """Write issues.json from gh issue list + gh pr list.

    Open and closed items are fetched with independent limits so a large
    closed set cannot crowd out open issues. Closed limit is _CLOSED_LIMIT;
    open limit is _OPEN_LIMIT (effectively unbounded for real repos).

    Any issue numbers in pinned_numbers that are absent from the bulk results
    are fetched individually by exact number and merged in. Pinned fetches are
    non-fatal: a failed lookup is silently skipped and the issue stays absent.

    Returns a sources entry dict including pinned_requested and pinned_resolved
    counts so silent lookup failures are visible in manifest.json.
    """
    _GH_CALLS["n"] = 0
    t0 = time.monotonic()
    try:
        _fields = "number,title,state,labels,assignees,createdAt,updatedAt"

        open_issues = _gh_list("issue", slug, "open", _fields, _OPEN_LIMIT)
        closed_issues = _gh_list("issue", slug, "closed", _fields, _CLOSED_LIMIT)
        issues = open_issues + closed_issues

        # Fetch pinned issues not already present in bulk results
        present_numbers = {i["number"] for i in issues}
        pinned_requested = 0
        pinned_resolved = 0
        if pinned_numbers:
            missing = sorted(pinned_numbers - present_numbers)
            pinned_requested = len(missing)
            for num in missing:
                fetched = _fetch_issue_by_number(slug, num, _fields)
                if fetched is not None:
                    issues.append(fetched)
                    pinned_resolved += 1

        open_prs = _gh_list("pr", slug, "open", _fields, _OPEN_LIMIT)
        closed_prs = _gh_list("pr", slug, "closed", _fields, _CLOSED_LIMIT)
        prs = open_prs + closed_prs

        payload = {"issues": issues, "prs": prs}
        with open(out_dir / "issues.json", "w") as fh:
            json.dump(payload, fh, indent=2)
        return {
            "status": "ok",
            "error": "",
            "pinned_requested": pinned_requested,
            "pinned_resolved": pinned_resolved,
            "calls": _GH_CALLS["n"],
            "seconds": round(time.monotonic() - t0, 3),
        }

    except FileNotFoundError:
        return {"status": "absent", "error": "gh CLI not found",
                "pinned_requested": 0, "pinned_resolved": 0,
                "calls": _GH_CALLS["n"], "seconds": round(time.monotonic() - t0, 3)}
    except Exception as exc:
        return {"status": "absent", "error": str(exc),
                "pinned_requested": 0, "pinned_resolved": 0,
                "calls": _GH_CALLS["n"], "seconds": round(time.monotonic() - t0, 3)}


# ---------------------------------------------------------------------------
# Sprint / issue / PR facts (issue #123)
# ---------------------------------------------------------------------------

_FACTS_CACHE_NAME = "facts_cache.json"
_PR_LIMIT = 1000
_PR_DETAIL_FIELDS = (
    "number,title,body,mergedAt,updatedAt,files,labels,"
    "baseRefName,headRefName,mergeCommit,closingIssuesReferences"
)
_SPRINT_LABEL_RE = re.compile(r"^sprint-(\d+)$")
_SPRINT_BRANCH_RE = re.compile(r"(?:^|[/\s'\"])sprint/(sprint-\d+)\b")
_LINK_RE = re.compile(
    r"\b(close[sd]?|fix(?:e[sd])?|resolve[sd]?|refs?|references?)\b[:\s]+"
    r"((?:[\w.-]+/[\w.-]+)?#\d+(?:\s*(?:,|and|&)\s*#\d+)*)",
    re.IGNORECASE,
)
_ISSUE_PAREN_RE = re.compile(r"\(issues?\s+#(\d+)\)", re.IGNORECASE)


def _gh_json(args: list):
    """Run an authenticated, read-only gh command and parse its JSON output.

    Raises RuntimeError on a non-zero exit. Tests monkeypatch this function.
    """
    r = subprocess.run(["gh", *args], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.strip() or f"gh {' '.join(args[:2])} failed")
    return json.loads(r.stdout) if r.stdout.strip() else None


def parse_linked_issues(text: str) -> list:
    """Return sorted issue numbers a PR links to.

    Covers closes/fixes/resolves/refs keywords and bare "#N" mentions (real
    PR bodies list issues as "- #139 ..." or "(#1948)"), which count as refs.
    """
    found = set()
    for m in _LINK_RE.finditer(text or ""):
        for n in re.findall(r"#(\d+)", m.group(2)):
            found.add(int(n))
    for n in re.findall(r"(?<![\w&/])#(\d+)\b", text or ""):
        found.add(int(n))
    return sorted(found)


def parse_bulk_create_sprints(local_path: Path) -> dict:
    """Map issue number -> (sprint, doc path) from docs/bulk-create/*.md.

    A file contributes when it has a `Sprint label: sprint-N` line; every
    #N in the file is considered listed by it.
    """
    out: dict = {}
    d = Path(local_path) / "docs" / "bulk-create"
    if not d.is_dir():
        return out
    for p in sorted(d.glob("*.md")):
        text = p.read_text(errors="replace")
        m = re.search(r"^\W*Sprint label:\s*`?(sprint-\d+)`?", text,
                      re.MULTILINE | re.IGNORECASE)
        if not m:
            continue
        rel = f"docs/bulk-create/{p.name}"
        for n in re.findall(r"#(\d+)", text):
            out.setdefault(int(n), (m.group(1), rel))
    return out


def _git_merge_branch_map(local_path: Path) -> dict:
    """Map commit sha -> sprint name for commits merged through sprint/sprint-N.

    Reads merge commits whose subject names a sprint/sprint-N branch and
    attributes every commit they brought in (and the merge commit itself).
    """
    mapping: dict = {}
    try:
        r = subprocess.run(
            ["git", "-C", str(local_path), "log", "--all", "--merges",
             "--format=%H %P|%s"],
            capture_output=True, text=True,
        )
    except Exception:
        return mapping
    if r.returncode != 0:
        return mapping
    for line in r.stdout.splitlines():
        head, _, subject = line.partition("|")
        m = _SPRINT_BRANCH_RE.search(subject)
        parts = head.split()
        if not m or len(parts) < 3:
            continue
        sprint = m.group(1)
        mapping.setdefault(parts[0], sprint)
        rr = subprocess.run(
            ["git", "-C", str(local_path), "rev-list",
             f"{parts[1]}..{parts[2]}"],
            capture_output=True, text=True,
        )
        if rr.returncode == 0:
            for sha in rr.stdout.split():
                mapping.setdefault(sha, sprint)
    return mapping


def resolve_sprint(issue_numbers, issue_labels: dict, bulk: dict,
                   merge_branch: str = "") -> dict:
    """Resolve a sprint: issue label, then bulk-create file, then merge branch.

    Returns {"sprint", "rule", "reason"}; rule is one of "issue_label",
    "bulk_create", "merge_branch", or "" with a reason when unresolved.
    """
    for n in issue_numbers:
        for label in issue_labels.get(n, []) or []:
            m = _SPRINT_LABEL_RE.match(label)
            if m:
                return {"sprint": label, "rule": "issue_label",
                        "reason": f"issue #{n} carries label {label}"}
    for n in issue_numbers:
        if n in bulk:
            sprint, doc = bulk[n]
            return {"sprint": sprint, "rule": "bulk_create",
                    "reason": f"{doc} lists #{n} under Sprint label {sprint}"}
    if merge_branch:
        return {"sprint": merge_branch, "rule": "merge_branch",
                "reason": f"merged through branch sprint/{merge_branch}"}
    if not issue_numbers:
        why = "no linked issue and not merged through a sprint/sprint-N branch"
    else:
        why = ("no sprint label on linked issues, not listed in a "
               "bulk-create file, not merged through a sprint/sprint-N branch")
    return {"sprint": "", "rule": "", "reason": why}


def _load_facts_cache(path: Path) -> dict:
    try:
        data = json.loads(path.read_text())
        if isinstance(data, dict):
            data.setdefault("prs", {})
            data.setdefault("issues", {})
            return data
    except Exception:
        pass
    return {"prs": {}, "issues": {}}


_GQL_PAGE = 100
_PR_NODE = (
    "number title body mergedAt updatedAt baseRefName headRefName "
    "mergeCommit { oid } "
    "files(first: 100) { nodes { path } } "
    "labels(first: 50) { nodes { name } } "
    "closingIssuesReferences(first: 50) { nodes { number } }"
)
_PR_PAGE_QUERY = (
    "query($owner:String!,$name:String!,$after:String){repository(owner:$owner,name:$name){"
    "pullRequests(states:MERGED,first:%d,after:$after,orderBy:{field:UPDATED_AT,direction:DESC}){"
    "pageInfo{hasNextPage endCursor} nodes{%s}}}}" % (_GQL_PAGE, _PR_NODE)
)
_ISSUE_PAGE_QUERY = (
    "query($owner:String!,$name:String!,$after:String,$since:DateTime){repository(owner:$owner,name:$name){"
    "issues(first:%d,after:$after,filterBy:{since:$since},orderBy:{field:UPDATED_AT,direction:DESC}){"
    "pageInfo{hasNextPage endCursor} nodes{number updatedAt labels(first:50){nodes{name}}}}}}" % _GQL_PAGE
)


def _gql(gh, stats: dict, query: str, **variables) -> dict:
    """One `gh api graphql` call; counts the call and raises on GraphQL errors."""
    args = ["api", "graphql", "-f", f"query={query}"]
    for k, v in variables.items():
        if v is not None:
            args += ["-f", f"{k}={v}"]
    stats["calls"] += 1
    res = gh(args) or {}
    if res.get("errors"):
        raise RuntimeError("graphql: " + str(res["errors"][0].get("message", res["errors"])))
    return res.get("data") or {}


def _gql_pages(gh, stats, query, field, owner, name, stop_at=None, **extra):
    """Yield node lists page by page, newest-updated first.

    Stops once a page reaches items not newer than `stop_at` (the last good
    sync), so a rerun on an unchanged repo costs one call.
    """
    after = None
    while True:
        data = _gql(gh, stats, query, owner=owner, name=name, after=after, **extra)
        conn = ((data.get("repository") or {}).get(field)) or {}
        nodes = conn.get("nodes") or []
        yield nodes
        info = conn.get("pageInfo") or {}
        if not info.get("hasNextPage"):
            return
        if stop_at and nodes and (nodes[-1].get("updatedAt") or "") <= stop_at:
            return
        after = info.get("endCursor")


def _nodes(conn) -> list:
    return (conn.get("nodes") if isinstance(conn, dict) else conn) or []


def _names(conn) -> list:
    if isinstance(conn, dict):
        conn = conn.get("nodes") or []
    return [x.get("name", x) if isinstance(x, dict) else x for x in conn or []]


def _save_cache(path: Path, cache: dict) -> None:
    """Crash-safe write: temp file + atomic rename, so a kill never truncates."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(cache, indent=2, sort_keys=True))
    os.replace(tmp, path)


def _fetch_issue_labels(gh, stats, owner, name, numbers) -> dict:
    """Labels for specific issues, batched into aliased graphql calls."""
    out = {}
    numbers = sorted(numbers)
    for i in range(0, len(numbers), 50):
        chunk = numbers[i:i + 50]
        body = " ".join(f"i{n}: issue(number:{n}){{number labels(first:50){{nodes{{name}}}}}}"
                        for n in chunk)
        q = ("query($owner:String!,$name:String!){repository(owner:$owner,name:$name){%s}}"
             % body)
        data = _gql(gh, stats, q, owner=owner, name=name)
        repo = data.get("repository") or {}
        for n in chunk:
            node = repo.get(f"i{n}")
            if node:
                out[str(n)] = {"labels": _names(node.get("labels"))}
    return out


def collect_facts(slug: str, local_path, out_dir: Path,
                  vault_project_dir: Path, gh=None) -> dict:
    """Collect PR / issue / commit facts and resolve a sprint for each change.

    Reads merged PRs and issues in pages through `gh api graphql`, with every
    fact field in the same query. Incremental: the cache keeps a per-source
    "synced" watermark (newest updatedAt of the last fully good run) and later
    runs stop paging once they reach items older than it. The cache is written
    atomically after every page, so a killed run resumes. Writes facts.json to
    out_dir and the cache to <vault_project_dir>/facts_cache.json. Returns a
    sources entry dict including graphql `calls` and `seconds`.
    """
    gh = gh or _gh_json
    stats = {"calls": 0}
    t0 = time.monotonic()

    def _done(entry):
        entry["calls"] = stats["calls"]
        entry["seconds"] = round(time.monotonic() - t0, 3)
        return entry

    try:
        owner, _, repo_name = slug.partition("/")
        cache_path = Path(vault_project_dir) / _FACTS_CACHE_NAME
        cache = _load_facts_cache(cache_path)
        synced = cache.get("synced") if isinstance(cache.get("synced"), dict) else {}
        pr_since, issue_since = synced.get("prs"), synced.get("issues")
        newest_pr = newest_issue = ""

        for nodes in _gql_pages(gh, stats, _PR_PAGE_QUERY, "pullRequests",
                                owner, repo_name, stop_at=pr_since):
            for d in nodes:
                upd = d.get("updatedAt") or ""
                newest_pr = max(newest_pr, upd)
                linked = set(parse_linked_issues(d.get("body") or ""))
                linked |= set(parse_linked_issues(d.get("title") or ""))
                for ref in _nodes(d.get("closingIssuesReferences")):
                    linked.add(int(ref["number"]))
                cache["prs"][str(d["number"])] = {
                    "number": d["number"],
                    "title": d.get("title") or "",
                    "body": d.get("body") or "",
                    "mergedAt": d.get("mergedAt"),
                    "updatedAt": upd,
                    "files": [f.get("path") for f in _nodes(d.get("files"))],
                    "labels": _names(d.get("labels")),
                    "baseRefName": d.get("baseRefName") or "",
                    "headRefName": d.get("headRefName") or "",
                    "mergeCommit": (d.get("mergeCommit") or {}).get("oid", ""),
                    "linked_issues": sorted(linked),
                }
            _save_cache(cache_path, cache)

        linked_all = {n for pr in cache["prs"].values() for n in pr["linked_issues"]}
        # Issues changed since the last good run: refresh labels of cached ones.
        for nodes in _gql_pages(gh, stats, _ISSUE_PAGE_QUERY, "issues", owner,
                                repo_name, stop_at=issue_since, since=issue_since):
            for it in nodes:
                newest_issue = max(newest_issue, it.get("updatedAt") or "")
                if it["number"] in linked_all:
                    cache["issues"][str(it["number"])] = {
                        "labels": _names(it.get("labels"))}
            _save_cache(cache_path, cache)
        # Linked issues still unknown (e.g. new PR closing an old issue).
        missing = [n for n in linked_all if str(n) not in cache["issues"]]
        if missing:
            cache["issues"].update(
                _fetch_issue_labels(gh, stats, owner, repo_name, missing))

        # Only a fully good run advances the watermark.
        cache["synced"] = {"prs": newest_pr or pr_since,
                           "issues": newest_issue or issue_since}
        _save_cache(cache_path, cache)

        issue_labels = {int(k): v.get("labels", []) for k, v in cache["issues"].items()}
        bulk = parse_bulk_create_sprints(Path(local_path)) if local_path else {}
        branch_map = _git_merge_branch_map(Path(local_path)) if local_path else {}

        changes = []
        for key in sorted(cache["prs"], key=int):
            pr = cache["prs"][key]
            branch = ""
            for ref in (pr.get("baseRefName"), pr.get("headRefName")):
                m = _SPRINT_BRANCH_RE.search(ref or "")
                if m:
                    branch = m.group(1)
                    break
            branch = branch or branch_map.get(pr.get("mergeCommit", ""), "")
            res = resolve_sprint(pr["linked_issues"], issue_labels, bulk, branch)
            changes.append({"kind": "pr", "id": pr["number"], "title": pr["title"],
                            "issues": pr["linked_issues"], **res})

        # Commits merged without a PR record: resolve from the local git log.
        pr_commits = {p.get("mergeCommit") for p in cache["prs"].values()}
        if local_path:
            r = subprocess.run(
                ["git", "-C", str(local_path), "log", "--no-merges",
                 "--format=%H|%s", "-200"],
                capture_output=True, text=True)
            if r.returncode == 0:
                for line in r.stdout.splitlines():
                    sha, _, subj = line.partition("|")
                    if sha in pr_commits:
                        continue
                    issues = sorted({int(n) for n in _ISSUE_PAREN_RE.findall(subj)}
                                    | set(parse_linked_issues(subj)))
                    res = resolve_sprint(issues, issue_labels, bulk,
                                         branch_map.get(sha, ""))
                    changes.append({"kind": "commit", "id": sha[:12],
                                    "title": subj, "issues": issues, **res})

        payload = {"prs": [cache["prs"][k] for k in sorted(cache["prs"], key=int)],
                   "issues": {k: v for k, v in sorted(cache["issues"].items(),
                                                      key=lambda kv: int(kv[0]))},
                   "changes": changes}
        (Path(out_dir) / "facts.json").write_text(json.dumps(payload, indent=2))
        return _done({"status": "ok", "error": "", "prs": len(cache["prs"]),
                      "changes": len(changes)})
    except FileNotFoundError:
        return _done({"status": "absent", "error": "gh CLI not found"})
    except Exception as exc:
        return _done({"status": "absent", "error": str(exc)})


def _git_short_sha(local_path: Path) -> str:
    """Short HEAD sha of the target repo; '' when unavailable."""
    try:
        r = subprocess.run(
            ["git", "-C", str(local_path), "rev-parse", "--short=12", "HEAD"],
            capture_output=True, text=True,
        )
        return r.stdout.strip() if r.returncode == 0 else ""
    except Exception:
        return ""


def _collect_git(local_path: Path, out_dir: Path) -> dict:
    """Write gitlog.txt from git log, branch, and status.

    Returns a sources entry dict.
    """
    try:
        log_result = subprocess.run(
            ["git", "-C", str(local_path), "log", "--oneline", "-30"],
            capture_output=True, text=True,
        )
        branch_result = subprocess.run(
            ["git", "-C", str(local_path), "branch", "--show-current"],
            capture_output=True, text=True,
        )
        status_result = subprocess.run(
            ["git", "-C", str(local_path), "status", "--porcelain"],
            capture_output=True, text=True,
        )

        if log_result.returncode != 0:
            err = log_result.stderr.strip() or "git log failed"
            return {"status": "absent", "error": err}
        head_result = subprocess.run(
            ["git", "-C", str(local_path), "log", "-1", "--no-merges", "--format=%h %cs"],
            capture_output=True, text=True,
        )

        lines = [
            "=== branch ===",
            branch_result.stdout.strip(),
            "",
            "=== log ===",
            log_result.stdout.strip(),
            "",
            "=== head ===",
            head_result.stdout.strip() if head_result.returncode == 0 else "",
            "",
            "=== status ===",
            status_result.stdout.strip(),
        ]
        (out_dir / "gitlog.txt").write_text("\n".join(lines))
        return {"status": "ok", "error": ""}

    except FileNotFoundError:
        return {"status": "absent", "error": "git CLI not found"}
    except Exception as exc:
        return {"status": "absent", "error": str(exc)}


def _compute_changed_files(prior: dict, current: dict) -> list:
    """Return paths that differ (added, removed, or sha256-changed)."""
    prior_files = (
        prior.get("files", prior) if isinstance(prior, dict) else prior
    )
    current_files = (
        current.get("files", current) if isinstance(current, dict) else current
    )

    if isinstance(prior_files, list):
        prior_map = {e["path"]: e["sha256"] for e in prior_files}
    else:
        prior_map = {}

    if isinstance(current_files, list):
        current_map = {e["path"]: e["sha256"] for e in current_files}
    else:
        current_map = {}

    changed = []
    all_paths = set(prior_map) | set(current_map)
    for path in sorted(all_paths):
        if prior_map.get(path) != current_map.get(path):
            changed.append(path)
    return changed


def _collect_docs_manifest(
    local_path: Path, out_dir: Path, vault_project_dir: Path
) -> dict:
    """Scan doc files and write docs_manifest.json.

    Returns a sources entry dict.
    """
    try:
        files = []

        # Standard doc filenames at root — always recorded; absent files get null fields
        for name in _DOC_FILENAMES:
            p = local_path / name
            if p.exists() and p.is_file():
                files.append({
                    "path": name,
                    "sha256": _sha256(p),
                    "heading": _first_heading(p),
                    "mtime": p.stat().st_mtime,
                })
            else:
                files.append({
                    "path": name,
                    "sha256": None,
                    "heading": None,
                    "mtime": None,
                    "absent": True,
                })

        # Everything under docs/
        docs_dir = local_path / "docs"
        if docs_dir.exists() and docs_dir.is_dir():
            for p in sorted(docs_dir.rglob("*")):
                if p.is_file():
                    rel = str(p.relative_to(local_path))
                    heading = _first_heading(p) if p.suffix == ".md" else ""
                    files.append({
                        "path": rel,
                        "sha256": _sha256(p),
                        "heading": heading,
                        "mtime": p.stat().st_mtime,
                    })

        manifest = {"files": files}

        # Find the most recent prior snapshot with docs_manifest.json
        raw_dir = vault_project_dir / "raw"
        if raw_dir.exists():
            prior_snapshots = sorted(
                (
                    d for d in raw_dir.iterdir()
                    if d.is_dir() and (d / "docs_manifest.json").exists()
                ),
                key=lambda d: d.name,
            )
            if prior_snapshots:
                prior_json = prior_snapshots[-1] / "docs_manifest.json"
                prior_data = json.loads(prior_json.read_text())
                manifest["changed_files"] = _compute_changed_files(
                    prior_data, manifest
                )

        with open(out_dir / "docs_manifest.json", "w") as fh:
            json.dump(manifest, fh, indent=2)
        return {"status": "ok", "error": ""}

    except Exception as exc:
        return {"status": "absent", "error": str(exc)}


# ---------------------------------------------------------------------------
# Endpoint collection
# ---------------------------------------------------------------------------

def _collect_code_index(local_path: Path, out_dir: Path) -> dict:
    """Run the extractor registry; degrade to absent on error."""
    try:
        index = _extractor_registry.write_code_index(local_path, out_dir)
        return {
            "status": "ok",
            "error": "; ".join(
                f"{e['adapter']}: {e['error']}" for e in index["adapter_errors"]
            ),
            "adapters_used": index["adapters_used"],
        }
    except Exception as exc:
        return {"status": "absent", "error": str(exc), "adapters_used": []}


def _collect_endpoints(local_path: Path, out_dir: Path, target: str = "") -> dict:
    """Collect read surfaces: OpenAPI YAML preferred, Markdown tables as fallback.

    Writes endpoints.json in the schema capability_card.py expects.
    Delegates to collectors.api so the OpenAPI path and the table scrape share
    one implementation.
    """
    return _collect_endpoints_impl(local_path, out_dir, target=target)


# ---------------------------------------------------------------------------
# Atlas staleness detection and trace-cap selection (issue #17)
# ---------------------------------------------------------------------------

def _parse_atlas_files(text: str) -> list:
    """Extract the files list from atlas note YAML frontmatter."""
    m = re.match(r"^---\n(.*?)\n---", text, re.DOTALL)
    if not m:
        return []
    fm = m.group(1)
    # Multi-line files: block
    block = re.search(r"^files:\s*\n((?:[ \t]+-\s*.+\n?)*)", fm, re.MULTILINE)
    if block:
        items = re.findall(r"^[ \t]+-\s*(.+)$", block.group(1), re.MULTILINE)
        return [x.strip() for x in items if x.strip()]
    # Inline: files: [] or files: [a, b]
    inline = re.search(r"^files:\s*(.+)$", fm, re.MULTILINE)
    if inline:
        val = inline.group(1).strip()
        if val in ("[]", "null", "pending", ""):
            return []
        m2 = re.match(r"\[([^\]]+)\]", val)
        if m2:
            return [x.strip() for x in m2.group(1).split(",") if x.strip()]
    return []


def _set_frontmatter_stale(text: str, stale: bool) -> str:
    """Update the stale field in YAML frontmatter, preserving all other content."""
    val = "true" if stale else "false"
    if re.search(r"^stale:.*$", text, re.MULTILINE):
        return re.sub(r"^stale:.*$", f"stale: {val}", text, flags=re.MULTILINE, count=1)
    return re.sub(r"\n---\n$", f"\nstale: {val}\n---\n", text, count=1)


def _get_git_changed_files(local_path: Path) -> set:
    """Return set of file paths that appear in recent git log commits."""
    result = subprocess.run(
        ["git", "-C", str(local_path), "log", "--name-only", "--format=", "-20"],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        return set()
    changed = set()
    for line in result.stdout.splitlines():
        line = line.strip()
        if line:
            changed.add(line)
    return changed


def _get_traced_date(text: str):
    """Return the traced date string from atlas note frontmatter, or None."""
    m = re.search(r"^traced:\s*(.+)$", text, re.MULTILINE)
    if not m:
        return None
    val = m.group(1).strip()
    return None if val in ("null", "", "None") else val


def _is_note_needs_trace(text: str) -> bool:
    """Return True when note is stale or has never been traced."""
    stale_m = re.search(r"^stale:\s*(.+)$", text, re.MULTILINE)
    is_stale = bool(stale_m and stale_m.group(1).strip().lower() == "true")
    return is_stale or _get_traced_date(text) is None


def _update_atlas_index_stale(atlas_dir: Path, stale_slugs: list) -> None:
    """Update atlas index.md rows to reflect stale: true for the given note slugs."""
    index_path = atlas_dir / "index.md"
    if not index_path.exists():
        return

    slug_to_feature = {}
    for slug in stale_slugs:
        note_path = atlas_dir / f"{slug}.md"
        if note_path.exists():
            text = note_path.read_text()
            fm = re.search(r"^feature:\s*(.+)$", text, re.MULTILINE)
            if fm:
                slug_to_feature[slug] = fm.group(1).strip()

    index_text = index_path.read_text()
    for feature_name in slug_to_feature.values():
        escaped = re.escape(feature_name)
        index_text = re.sub(
            r"(\| " + escaped + r" \|[^|]+\|[^|]+\|)\s*false\s*(\|)",
            r"\1 true \2",
            index_text,
        )
    stage_progress.atomic_write_text(index_path, index_text)


def mark_stale_atlas_notes(local_path: Path, atlas_dir: Path) -> list:
    """Mark atlas notes stale when their files appear in git log changed files.

    Writes stale: true into each matching note's frontmatter and updates the
    atlas index.md. Returns list of note slugs that were marked stale.
    """
    atlas_dir = Path(atlas_dir)
    if not atlas_dir.exists():
        return []
    changed_files = _get_git_changed_files(Path(local_path))
    if not changed_files:
        return []

    marked = []
    for note_path in sorted(atlas_dir.glob("*.md")):
        if note_path.name == "index.md":
            continue
        text = note_path.read_text()
        files = _parse_atlas_files(text)
        if files and any(f in changed_files for f in files):
            note_path.write_text(_set_frontmatter_stale(text, True))
            marked.append(note_path.stem)

    if marked:
        _update_atlas_index_stale(atlas_dir, marked)

    return marked


def _write_atlas_pending_queue(atlas_dir: Path, pending_slugs: list) -> None:
    """Append or replace a pending queue section in atlas/index.md."""
    index_path = atlas_dir / "index.md"

    pending_lines = ["", "## Pending Queue", ""]
    for slug in pending_slugs:
        note_path = atlas_dir / f"{slug}.md"
        feature_name = slug
        if note_path.exists():
            text = note_path.read_text()
            fm = re.search(r"^feature:\s*(.+)$", text, re.MULTILINE)
            if fm:
                feature_name = fm.group(1).strip()
        pending_lines.append(f"- {feature_name} (`{slug}`)")
    pending_lines.append("")

    pending_block = "\n".join(pending_lines)

    if index_path.exists():
        index_text = index_path.read_text()
        # Remove any existing pending queue section before rewriting
        index_text = re.sub(
            r"\n## Pending Queue\n.*?(?=\n##|\Z)",
            "",
            index_text,
            flags=re.DOTALL,
        )
        stage_progress.atomic_write_text(index_path, index_text.rstrip() + "\n" + pending_block)
    else:
        stage_progress.atomic_write_text(index_path, "# Atlas Index\n" + pending_block)


def select_trace_batch(atlas_dir: Path, max_batch: int = 3) -> list:
    """Return slugs of at most max_batch notes to trace next (oldest-traced first).

    Candidates are notes with stale: true or traced: null. After selecting the
    batch, the remaining candidates are written into a pending queue section of
    atlas/index.md. Notes not in either group are untouched.
    """
    atlas_dir = Path(atlas_dir)
    if not atlas_dir.exists():
        return []

    candidates = []
    for note_path in sorted(atlas_dir.glob("*.md")):
        if note_path.name == "index.md":
            continue
        text = note_path.read_text()
        if _is_note_needs_trace(text):
            traced = _get_traced_date(text)
            candidates.append((traced, note_path.stem))

    # None (untraced) sorts before any ISO date string
    candidates.sort(key=lambda item: ("0000" if item[0] is None else item[0], item[1]))

    batch_slugs = [slug for _, slug in candidates[:max_batch]]
    pending_slugs = [slug for _, slug in candidates[max_batch:]]

    if pending_slugs:
        _write_atlas_pending_queue(atlas_dir, pending_slugs)

    return batch_slugs


def _collect_notion(notion_db: str, notion_token: str, target_name: str, out_dir: Path) -> dict:
    """Query Notion todos database or return absent when not configured.

    Returns {"status", "count", "error"} for the summary table.
    Also writes notion_todos.json to out_dir when successful.
    """
    if not notion_db or notion_db == "<placeholder>":
        return {"status": "absent", "count": 0, "error": "not configured"}
    result = _collect_notion_todos(target_name, notion_token, notion_db, out_dir)
    count = result.get("count", 0)
    return {"status": result["status"], "count": count, "error": result.get("error", "")}


def _collect_journal_summary(entries_path_str: str) -> dict:
    """Check journal entries path and count entries. Returns {"status", "count", "error"}."""
    if not entries_path_str:
        return {"status": "absent", "count": 0, "error": "not configured"}
    entries_path = Path(entries_path_str).expanduser()
    if not entries_path.exists():
        return {"status": "absent", "count": 0, "error": f"path not found: {entries_path}"}
    try:
        count = sum(1 for p in entries_path.iterdir() if p.suffix == ".md" and p.is_file())
        return {"status": "ok", "count": count, "error": ""}
    except Exception as exc:
        return {"status": "absent", "count": 0, "error": str(exc)}


def gather(target_name):
    """Run a snapshot for *target_name* and return a summary dict.

    Returns:
        {"commander": {"status", "count"}, "notion": {"status", "count"}, "journal": {"status", "count"}}
    """
    data = _load_targets()
    targets = data.get("targets", {})

    if target_name not in targets:
        known = ", ".join(targets) if targets else "(none)"
        print(
            f"Error: unknown target '{target_name}'.\n"
            f"Check targets.yaml for valid target names. Known: {known}",
            file=sys.stderr,
        )
        sys.exit(1)

    target = targets[target_name]
    sources_cfg = data.get("sources", {})
    commander_api = sources_cfg.get("commander_api", "http://localhost:8000")
    notion_db = sources_cfg.get("notion_todos_db", "")
    journal_entries_str = sources_cfg.get("journal_entries", "")
    slug = target.get("commander_slug", target_name)
    github_slug = target.get("github", "")

    # Lookout's own read-only clone of the snapshot branch (#281); `local:` is optional.
    cache = repo_cache.sync(target_name, target, data.get("snapshot_branch", "develop"))
    if cache["status"] == "error":
        print(f"warning: could not fetch {target_name}: {cache['error']}", file=sys.stderr)
    local_path = repo_cache.read_path(target_name, target)
    if local_path is not None and not local_path.exists():
        print(
            f"Error: target local path does not exist: {local_path}\n"
            f"Check the 'local' field for target"
            f" '{target_name}' in targets.yaml.",
            file=sys.stderr,
        )
        sys.exit(1)

    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    vault_project_dir = REPO_ROOT / "vault" / "projects" / target_name
    out_dir = vault_project_dir / "raw" / timestamp
    out_dir.mkdir(parents=True, exist_ok=True)

    brief_url = f"{commander_api}/api/projects/{slug}/brief"
    history_url = f"{commander_api}/api/sprints/history"
    health_data, _ = _safe_get(f"{commander_api}/api/health")
    health = health_data if isinstance(health_data, dict) else {}

    brief_data, brief_err = _safe_get(brief_url)
    history_data, history_err = _safe_get(history_url)

    if isinstance(history_data, list):
        filtered_history = [
            entry for entry in history_data
            if entry.get("slug") == slug or entry.get("project") == slug
        ]
    else:
        filtered_history = []

    brief_json = {
        "brief": brief_data,
        "sprints_history": (
            filtered_history if history_data is not None else []
        ),
    }
    with open(out_dir / "brief.json", "w") as fh:
        json.dump(brief_json, fh, indent=2)

    sources = {
        "brief": {
            "status": _get_status(brief_url, brief_err),
            "error": brief_err,
            "checked": brief_url,
            "at": timestamp,
        },
        "sprints_history": {
            "status": _get_status(history_url, history_err),
            "error": history_err,
            "checked": history_url,
            "at": timestamp,
        },
    }

    # Local collectors — output files absent on failure
    if github_slug:
        # Read pinned issue numbers from idea notes that target this project.
        # Ideas with empty targets: or targeting other projects contribute nothing.
        ideas_dir = REPO_ROOT / "vault" / "ideas"
        pinned_numbers = _read_pinned_idea_issues(ideas_dir, target_name)

        # The result was previously discarded, so a `gh` failure left no trace:
        # no issues.json, no source entry, and a run that still reported success.
        # That is exactly what happens under launchd, whose minimal PATH has no
        # `gh`. Record it so the failure is visible in the manifest.
        gh_result = _collect_gh(github_slug, out_dir, pinned_numbers)
        sources["github"] = {
            "status": gh_result.get("status", "absent"),
            "error": gh_result.get("error", ""),
            "pinned_requested": gh_result.get("pinned_requested", 0),
            "pinned_resolved": gh_result.get("pinned_resolved", 0),
            "calls": gh_result.get("calls", 0),
            "seconds": gh_result.get("seconds", 0),
        }
        sources["facts"] = collect_facts(
            github_slug, local_path, out_dir, vault_project_dir)

    if local_path is not None:
        _collect_git(local_path, out_dir)
        _collect_docs_manifest(local_path, out_dir, vault_project_dir)
        endpoints_result = _collect_endpoints(local_path, out_dir, target=target_name)
        sources["endpoints"] = {
            "status": endpoints_result["status"],
            "error": endpoints_result["error"],
            "count": endpoints_result["count"],
        }
        sources["code_index"] = _collect_code_index(local_path, out_dir)
        spec_result = _collect_spec(local_path, out_dir)
        sources["spec"] = {
            "status": spec_result["status"],
            "error": spec_result.get("error", ""),
            "score": spec_result.get("score", ""),
            "present": spec_result.get("present", 0),
            "absent": spec_result.get("absent", 0),
        }

    # Notion and journal collectors
    load_dotenv(REPO_ROOT / ".env", override=False)
    notion_token = os.environ.get("NOTION_TOKEN", "")
    notion_result = _collect_notion(notion_db, notion_token, target_name, out_dir)
    if notion_db and notion_db != "<placeholder>":
        sources["notion_todos"] = {
            "status": notion_result["status"],
            "error": notion_result["error"],
        }
    journal_result = _collect_journal_summary(journal_entries_str)

    # Every source records when it was checked, and what was checked.
    checked_paths = {"github": github_slug, "endpoints": str(local_path or ""),
                     "code_index": str(local_path or ""), "spec": str(local_path or ""),
                     "facts": github_slug}
    if notion_db and notion_db != "<placeholder>":
        checked_paths["notion_todos"] = notion_db
    for name, entry in sources.items():
        if isinstance(entry, dict):
            entry.setdefault("at", timestamp)
            if checked_paths.get(name):
                entry.setdefault("checked", checked_paths[name])

    manifest = {
        "timestamp": timestamp,
        "target": target_name,
        "health": health,
        "sources": sources,
    }
    if local_path is not None:
        sha = _git_short_sha(local_path)
        if sha:
            manifest["sha"] = sha
        full = repo_cache.head_sha(local_path)
        if full:
            manifest["read_commit"] = full
            manifest["read_branch"] = cache["branch"]
            manifest["read_from"] = "cache" if local_path == repo_cache.cache_path(target_name) else "local"
            print(f"gather: read {target_name} at {cache['branch']} {full[:12]}")
    with open(out_dir / "manifest.json", "w") as fh:
        json.dump(manifest, fh, indent=2)

    print(f"gather: snapshot written to {out_dir}")

    # Build commander summary from brief + sprints_history
    commander_ok = brief_err == "" or history_err == ""
    commander_count = (
        (1 if brief_err == "" and brief_data is not None else 0)
        + len(filtered_history)
    )
    commander_result = {
        "status": "ok" if commander_ok else _get_status(brief_url, brief_err),
        "count": commander_count,
    }

    return {
        "commander": commander_result,
        "notion": {"status": notion_result["status"], "count": notion_result["count"]},
        "journal": {"status": journal_result["status"], "count": journal_result["count"]},
    }


def main():
    if len(sys.argv) < 2 or not sys.argv[1]:
        print("Usage: python gather.py <target-name>", file=sys.stderr)
        sys.exit(1)
    gather(sys.argv[1])


if __name__ == "__main__":
    main()
