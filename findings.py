"""findings.py — one findings list per project (issue #180).

Sources: wiki "## Debug" sections (stale docs, contradiction candidates) and drift.md flags.
Each finding: stable id, kind, plain title, one-line detail, feature, since, up to three
biggest commits (by changed lines) + remaining count, file/line links, optional verify snippet.

Review state lives in the human-owned vault/projects/<project>/findings-review.yaml, one
`<id>: confirmed|dismissed` line per finding, written only by review() (POST
/findings/<project>/<id>/confirm|dismiss). Nothing here regenerates that file.

Usage: python3 findings.py <project> [--vault D] [--repo R]
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import re
import shlex
import subprocess
import sys
from html import escape
from pathlib import Path

REPO_ROOT = Path(__file__).parent
KINDS = ("Possible bug", "Doc out of date", "Code contradicts doc", "Page problem")
ACTIONS = {"confirm": "confirmed", "dismiss": "dismissed"}
MAX_COMMITS = 3
_ID_RE = re.compile(r"^f-[0-9a-f]{10}$")

_STALE_RE = re.compile(r"^- `([^`]+)` — last edited (\S+?);")
_COMMIT_RE = re.compile(r"^\s+- `([0-9a-f]+)` (\S+) (.*)$")
_CAND_RE = re.compile(r"^- Candidate: (.*)$")
_QUOTE_RE = re.compile(r'^\s+- (doc|code): "(.*)" — (.+):(\d+)$')
_FLAG_RE = re.compile(r"^## Flag \d+: (.*)$")


class FindingError(Exception):
    def __init__(self, msg, code=400):
        super().__init__(msg)
        self.code = code


def make_id(kind: str, feature: str, key: str) -> str:
    h = hashlib.sha1("\x1f".join((kind, feature, key)).encode("utf-8")).hexdigest()
    return "f-" + h[:10]


def _git(repo, *args):
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True,
                       errors="replace")
    return r.stdout if r.returncode == 0 else ""


_SIZE_CACHE: dict = {}


def _sizes(repo, shas):
    """Cached wrapper: each (repo, sha) is measured once per process."""
    if repo is None or not Path(repo).is_dir():
        return {}
    key = str(repo)
    need = [s for s in dict.fromkeys(shas) if (key, s) not in _SIZE_CACHE]
    for sha, n in _measure(repo, need).items():
        _SIZE_CACHE[(key, sha)] = n
    return {s: _SIZE_CACHE[(key, s)] for s in shas if (key, s) in _SIZE_CACHE}


def _measure(repo, shas):
    """{sha-as-given: changed lines} from one batched numstat call; {} without a repo."""
    out = {}
    if repo is None or not Path(repo).is_dir() or not shas:
        return out
    cur = None
    for ln in _git(repo, "show", "--no-walk=unsorted", "--numstat", "--no-renames", "--format=@@%H", *dict.fromkeys(shas)).splitlines():
        if ln.startswith("@@"):
            cur = ln[2:]
            full = cur
            for sha in shas:
                if full.startswith(sha):
                    out.setdefault(sha, 0)
                    cur = sha
            continue
        a, _, rest = ln.partition("\t")
        b = rest.partition("\t")[0]
        if cur in out:
            out[cur] += (int(a) if a.isdigit() else 0) + (int(b) if b.isdigit() else 0)
    return out


def _top_commits(commits, repo):
    sizes = _sizes(repo, [c["sha"] for c in commits])
    ranked = sorted(commits, key=lambda c: -sizes.get(c["sha"], 0))  # stable: keeps log order on ties
    top = []
    for c in ranked[:MAX_COMMITS]:
        d = dict(c)
        if c["sha"] in sizes:
            d["lines"] = sizes[c["sha"]]
        top.append(d)
    return top, max(len(commits) - MAX_COMMITS, 0)


def _debug_section(text: str) -> list[str]:
    lines = text.splitlines()
    try:
        i = lines.index("## Debug")
    except ValueError:
        return []
    out = []
    for ln in lines[i + 1:]:
        if ln.startswith("## "):
            break
        out.append(ln)
    return out


def parse_debug(text: str):
    """-> (stale [{doc,last_edit,commits}], candidates [{claim,doc:{..},code:{..}}])."""
    stale, cands, cur = [], [], None
    for ln in _debug_section(text):
        if m := _STALE_RE.match(ln):
            cur = {"doc": m.group(1), "last_edit": m.group(2), "commits": []}
            stale.append(cur)
        elif (m := _COMMIT_RE.match(ln)) and cur is not None:
            cur["commits"].append({"sha": m.group(1), "date": m.group(2), "subject": m.group(3)})
        elif m := _CAND_RE.match(ln):
            cur = None
            cands.append({"claim": m.group(1)})
        elif (m := _QUOTE_RE.match(ln)) and cands:
            cands[-1][m.group(1)] = {"quote": m.group(2), "file": m.group(3), "line": int(m.group(4))}
    return stale, [c for c in cands if "doc" in c and "code" in c]


def _plural(n, word):
    return f"{n} {word}" + ("" if n == 1 else "s")


def _stale_finding(feature, s, repo):
    n = len(s["commits"])
    top, more = _top_commits(s["commits"], repo)
    return {
        "id": make_id("Doc out of date", feature, s["doc"]),
        "kind": "Doc out of date",
        "title": f'{s["doc"]} is {_plural(n, "commit")} behind the code',
        "detail": f'Last edited {s["last_edit"]}; the {feature} code has changed since.',
        "feature": feature, "since": s["last_edit"],
        "commits": top, "more_commits": more,
        "oldest_sha": min(s["commits"], key=lambda c: c["date"])["sha"] if s["commits"] else "",
        "links": [{"file": s["doc"], "line": 1}],
        "verify": None,
    }


def _verify_command(quote: str, path: str) -> str:
    """Shell-safe fixed-string search for a substring of the original quote.

    The needle is the longest run of the first non-blank line free of quote characters and
    repeated whitespace, so it matches the original text literally and survives the prompt
    export (which rewrites double quotes and collapses whitespace) unchanged.
    """
    line = next((l for l in quote.splitlines() if l.strip()), quote)
    parts = re.split(r"[\"']|\s{2,}|\t", line)
    needle = max((p.strip() for p in parts), key=len, default="")
    return f"grep -n -F -e {shlex.quote(needle)} {shlex.quote(path)}"


def _contradiction_finding(feature, c, repo):
    quote = c["code"]["quote"]
    return {
        "id": make_id("Code contradicts doc", feature, f'{c["doc"]["file"]}|{c["claim"]}'),
        "kind": "Code contradicts doc",
        "title": (f'{Path(c["doc"]["file"]).name}: comment and code disagree'
                  if Path(c["doc"]["file"]).name == Path(c["code"]["file"]).name
                  else f'{Path(c["doc"]["file"]).name} and {Path(c["code"]["file"]).name} disagree'),
        "detail": c["claim"],
        "feature": feature, "since": "",
        "commits": [], "more_commits": 0,
        "links": [{"file": c["doc"]["file"], "line": c["doc"]["line"]},
                  {"file": c["code"]["file"], "line": c["code"]["line"]}],
        "verify": _verify_command(quote, c["code"]["file"]),
    }


_DRIFT_KIND = {"todo still open": "Possible bug"}


def parse_drift(text: str):
    flags, cur = [], None
    for ln in text.splitlines():
        if m := _FLAG_RE.match(ln):
            cur = {"signal": m.group(1).strip()}
            flags.append(cur)
        elif cur is not None and ln.startswith("**Claim:**"):
            cur["claim"] = ln[len("**Claim:**"):].strip()
        elif cur is not None and ln.startswith("**Evidence:**"):
            cur["evidence"] = ln[len("**Evidence:**"):].strip()
        elif cur is not None and ln.startswith("**Suggested fix:**"):
            cur["fix"] = ln[len("**Suggested fix:**"):].strip()
    return [f for f in flags if f.get("claim")]


def _drift_finding(f, since=""):
    kind = _DRIFT_KIND.get(f["signal"].lower(), "Code contradicts doc")
    path = (f.get("evidence") or "").split()[0] if f.get("evidence") else ""
    return {
        "id": make_id(kind, "", f["signal"] + "|" + f["claim"]),
        "kind": kind,
        "title": f["claim"][:100],
        "detail": f.get("fix") or f.get("evidence") or f["signal"],
        "feature": "drift", "since": since, "commits": [], "more_commits": 0,
        "links": [{"file": path, "line": 1}] if path and "/" in path or path.endswith(".md") else [],
        "verify": None,
    }


# ---- page problems (issue #289) -------------------------------------------------------
# Detected from the crawl (vault/projects/<p>/screens/crawl.json), kept in
# vault/projects/<p>/page-findings.json. One finding per problem, however many pages show it.
# A finding closes after CLEAN_RUNS_TO_CLOSE clean runs and reopens if the problem returns.

CLEAN_RUNS_TO_CLOSE = 2
PAGE_KIND = "Page problem"
LOADING_LIMIT_MS = 15000
_PROBLEM_TITLE = {
    "error_status": "Page answers with an error",
    "dead_menu_link": "Menu link leads nowhere",
    "still_loading": "Page still loading after 15 seconds",
    "console_error": "Browser console error",
    "sideways_scroll": "Page scrolls sideways at 390 px",
    "unauthorised_page": "Page open to users who should not see it",
}


def page_findings_path(vault, project) -> Path:
    return Path(vault) / "projects" / project / "page-findings.json"


def detect_page_problems(crawl: dict, restricted=()) -> list[dict]:
    """-> [{key, problem, detail, pages[]}] from one crawl; same problem on many pages is one."""
    found: dict = {}

    def add(problem, ident, detail, path):
        k = f"{problem}|{ident}"
        f = found.setdefault(k, {"key": k, "problem": problem, "detail": detail, "pages": []})
        if path not in f["pages"]:
            f["pages"].append(path)

    restricted = set(restricted or ())
    for p in (crawl or {}).get("pages") or []:
        path, st = p["path"], p.get("status") or 0
        how = p.get("how") or ""
        if st >= 400:
            if how.startswith("menu"):
                add("dead_menu_link", path, f"{how} answers {st}", path)
            else:
                add("error_status", str(st), f"Answers with status {st}", path)
        if p.get("result") == "still loading" or (p.get("load_ms") or 0) > LOADING_LIMIT_MS:
            add("still_loading", "", "Not finished loading after 15 seconds", path)
        for m in p.get("console_errors") or []:
            add("console_error", m, f"Console error: {m}", path)
        if p.get("overflow_390"):
            add("sideways_scroll", "", "Content is wider than a 390 px phone screen", path)
        if path in restricted and 0 < st < 400:
            add("unauthorised_page", path, "Opens for a user who may not open it", path)
    return list(found.values())


def _route_source(route, uat, index):
    """Likely source file for a route, from the code index, else ''."""
    import capture
    for s in (index or {}).get("screens") or []:
        r = capture._screen_route(s["screen"], (uat or {}).get("pages_root", ""))
        if route in (r, re.sub(r"(/index)?\.\w+$", "", r) or "/"):
            return s["screen"]
    return ""


def _shot_for(vault, project, route):
    try:
        import screens_page
        cap = screens_page.latest_capture(vault, project)
    except Exception:
        return ""
    if not cap:
        return ""
    _, cdir, entries = cap
    for e in entries:
        if e.get("route") == route and e.get("viewport") == "desktop" and e.get("screen"):
            return (cdir / e["screen"]).relative_to(Path(vault)).as_posix()
    return ""


def load_page_findings(vault, project) -> dict:
    try:
        d = json.loads(page_findings_path(vault, project).read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def record_page_problems(vault, project, crawl, today=None, restricted=(), uat=None, index=None) -> dict:
    """Apply one crawl run to the stored page findings (create, refresh, count clean runs,
    close, reopen). Returns the stored dict."""
    today = today or datetime.date.today().isoformat()
    store = load_page_findings(vault, project)
    seen = {d["key"]: d for d in detect_page_problems(crawl, restricted)}
    for k, d in seen.items():
        fid = make_id(PAGE_KIND, "", k)
        rec = store.get(fid)
        first = d["pages"][0]
        src = next((x for x in (_route_source(pg, uat, index) for pg in d["pages"]) if x), "")
        shot = next((x for x in (_shot_for(vault, project, pg) for pg in d["pages"]) if x), "")
        if rec is None:
            rec = store[fid] = {"id": fid, "first_seen": today, "reopened": 0, "status": "open"}
        elif rec["status"] == "closed":
            rec["status"] = "open"
            rec["reopened"] = rec.get("reopened", 0) + 1
        rec.update(key=k, problem=d["problem"], detail=d["detail"], pages=d["pages"], page=first,
                   screenshot=shot or rec.get("screenshot", ""), source_file=src or rec.get("source_file", ""),
                   last_seen=today, clean_runs=0)
    for fid, rec in store.items():
        if rec["key"] not in seen and rec["status"] == "open":
            rec["clean_runs"] = rec.get("clean_runs", 0) + 1
            if rec["clean_runs"] >= CLEAN_RUNS_TO_CLOSE:
                rec["status"] = "closed"
    p = page_findings_path(vault, project)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(store, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return store


def _page_finding(rec) -> dict:
    n = len(rec["pages"])
    title = _PROBLEM_TITLE.get(rec["problem"], "Page problem")
    where = rec["page"] + (f" and {n - 1} more page{'s' * (n > 2)}" if n > 1 else "")
    return {
        "id": rec["id"], "kind": PAGE_KIND, "title": f"{title}: {where}", "detail": rec["detail"],
        "feature": "pages", "since": rec["first_seen"], "commits": [], "more_commits": 0,
        "links": [{"file": rec["source_file"], "line": 1}] if rec.get("source_file") else [],
        "verify": None, "page": rec["page"], "pages": rec["pages"], "screenshot": rec.get("screenshot", ""),
        "first_seen": rec["first_seen"], "last_seen": rec["last_seen"],
        "source_file": rec.get("source_file", ""), "problem": rec["problem"],
        "reopened": rec.get("reopened", 0),
    }


def open_page_findings(vault, project) -> list[dict]:
    """Open page problems, most pages affected first, then most recently seen."""
    recs = [r for r in load_page_findings(vault, project).values() if r.get("status") == "open"]
    recs.sort(key=lambda r: (-len(r["pages"]), r["last_seen"], r["id"]), reverse=False)
    recs.sort(key=lambda r: r["last_seen"], reverse=True)
    recs.sort(key=lambda r: -len(r["pages"]))
    return [_page_finding(r) for r in recs]


def purpose_conflict_findings(vault, project) -> list[dict]:
    """PRODUCT.md and README.md disagree about what the project is (issue #293)."""
    try:
        import overview_brief
        why = overview_brief.purpose(Path(vault), project)["conflict"]
    except Exception:
        return []
    if not why:
        return []
    return [{
        "id": make_id("Code contradicts doc", "", "purpose-conflict"),
        "kind": "Code contradicts doc", "title": "PRODUCT.md and README.md disagree about the purpose",
        "detail": why + " Overview uses PRODUCT.md.", "feature": "purpose", "since": "",
        "commits": [], "more_commits": 0, "links": [{"file": "PRODUCT.md", "line": 1}], "verify": None,
    }]


def build(vault, project, repo=None) -> list[dict]:
    """All findings for a project (no review state), deterministic order."""
    pdir = Path(vault) / "projects" / project
    out, seen = [], set()

    def add(f):
        if f["id"] not in seen:
            seen.add(f["id"])
            out.append(f)

    for wiki in sorted((pdir / "wiki").glob("*.md")):
        stale, cands = parse_debug(wiki.read_text(encoding="utf-8", errors="replace"))
        for s in stale:
            add(_stale_finding(wiki.stem, s, repo))
        for c in cands:
            add(_contradiction_finding(wiki.stem, c, repo))
    drift = pdir / "drift.md"
    if drift.is_file():
        since = datetime.date.fromtimestamp(drift.stat().st_mtime).isoformat()
        for f in parse_drift(drift.read_text(encoding="utf-8", errors="replace")):
            add(_drift_finding(f, since))
    for f in open_page_findings(vault, project):
        add(f)
    for f in purpose_conflict_findings(vault, project):
        add(f)
    return out


# ---- review state ---------------------------------------------------------------------

def review_path(vault, project) -> Path:
    return Path(vault) / "projects" / project / "findings-review.yaml"


def load_review(vault, project) -> dict:
    p = review_path(vault, project)
    out = {}
    if p.is_file():
        for ln in p.read_text(encoding="utf-8").splitlines():
            m = re.match(r"^(f-[0-9a-f]{10}):\s*(confirmed|dismissed)\s*(#.*)?$", ln)
            if m:
                out[m.group(1)] = m.group(2)
    return out


def review(vault, project, fid, action, repo=None) -> str:
    """Record confirm/dismiss for one finding: one line, replaced in place if present."""
    if action not in ACTIONS:
        raise FindingError("unknown action", 404)
    if not _ID_RE.match(fid or ""):
        raise FindingError("bad finding id", 400)
    if fid not in {f["id"] for f in build(vault, project, repo)}:
        raise FindingError("unknown finding", 404)
    p = review_path(vault, project)
    lines = p.read_text(encoding="utf-8").splitlines() if p.is_file() else []
    new = f"{fid}: {ACTIONS[action]}"
    for i, ln in enumerate(lines):
        if ln.startswith(fid + ":"):
            lines[i] = new
            break
    else:
        lines.append(new)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return ACTIONS[action]


def load(vault, project, repo=None) -> list[dict]:
    """Findings with `status`: new | confirmed | dismissed (dismissed are never 'new')."""
    rev = load_review(vault, project)
    out = []
    for f in build(vault, project, repo):
        f["status"] = rev.get(f["id"], "new")
        out.append(f)
    return out


# ---- new since the previous resync (#314) ----------------------------------------------

def seen_path(vault, project) -> Path:
    return Path(vault) / "projects" / project / "findings-seen.json"


def _load_seen(vault, project) -> dict:
    try:
        d = json.loads(seen_path(vault, project).read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def record_resync(vault, project, repo=None) -> None:
    """Call once per resync: what was current becomes 'previous'; today's findings become current."""
    seen = _load_seen(vault, project)
    ids = sorted(f["id"] for f in build(vault, project, repo))
    p = seen_path(vault, project)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"previous": seen.get("current", []), "current": ids}, indent=1) + "\n",
                 encoding="utf-8")


def new_since_resync(vault, project, repo=None, found=None) -> list[dict]:
    """Findings still to triage that were not in the previous resync's findings.
    With no earlier resync recorded, every finding to triage counts as new."""
    prev = set(_load_seen(vault, project).get("previous", []))
    found = load(vault, project, repo) if found is None else found
    return [f for f in found if f.get("status") == "new" and f["id"] not in prev]


# ---- export ---------------------------------------------------------------------------

def _clean(text) -> str:
    """Prompts sit inside one code block: no double quotes, no fences, one line."""
    return " ".join(str(text).split()).replace('"', "'").replace("```", "'").rstrip()


def finding_prompt(f: dict) -> str:
    parts = [_clean(f'Fix: {f["title"]}.'), _clean(f["detail"])]
    if f.get("feature"):
        parts.append(_clean(f'Feature: {f["feature"]}.'))
    refs = ", ".join(f'{l["file"]}:{l["line"]}' for l in f.get("links", []) if l.get("file"))
    if refs:
        parts.append(_clean(f"See {refs}."))
    if f.get("verify"):
        parts.append(_clean(f'Verify with: {f["verify"]}'))
    parts.append("AC: the finding no longer reproduces and a test covers it.")
    return _clean(" ".join(p for p in parts if p))


def export_markdown(project: str, findings: list, today=None) -> str:
    """docs/bulk-create style file: one prompt per confirmed finding, separated by ---."""
    today = today or datetime.date.today().isoformat()
    conf = [f for f in findings if f["status"] == "confirmed"]
    prompts = "\n---\n".join(finding_prompt(f) for f in conf) or "(no confirmed findings)"
    return (f"# {_clean(project)} confirmed findings\n\n"
            f"**Date:** {today}\n**Sprint label:** NEW\n**Default labels:** {_clean(project)}, findings\n"
            f"**Status:** drafted\n\n## Prompts\n\n```\n{prompts}\n```\n\n"
            "## Posted issues\n\n| # | Title | Size |\n|---|-------|------|\n")


def export_confirmed(vault, project, repo=None, today=None) -> tuple[Path, str]:
    """Write the export into vault/inbox/ and return (path, markdown)."""
    today = today or datetime.date.today().isoformat()
    md = export_markdown(project, load(vault, project, repo), today)
    p = Path(vault) / "inbox" / f"{today}-{project}-findings.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(md, encoding="utf-8")
    return p, md


# ---- page -----------------------------------------------------------------------------

_KIND_CLASS = {"Possible bug": "kind-bug", "Doc out of date": "kind-doc",
               "Code contradicts doc": "kind-contradiction", "Page problem": "kind-bug"}


def _gh(github, file, line=None):
    if not github or not file:
        return ""
    return f"https://github.com/{github}/blob/HEAD/{file}" + (f"#L{line}" if line else "")


_STATUS_LABEL = {"confirmed": "Confirmed", "dismissed": "Dismissed"}


def _short_date(iso):
    try:
        d = datetime.date.fromisoformat(iso)
    except (TypeError, ValueError):
        return ""
    return f"{d.day} {d.strftime('%b')}" + ("" if d.year == datetime.date.today().year else f" {d.year}")


def _row(project, f, github, linked=()):
    e = escape
    fid = e(f["id"])
    act = f"/findings/{e(project)}/{fid}"
    commits = "".join(
        f'<li><code>{e(c["sha"])}</code> <span class="mono-label">{e(c["date"])}</span> {e(c["subject"])}</li>'
        for c in f["commits"])
    links = []
    for l in f["links"]:
        u = _gh(github, l["file"], l["line"])
        links.append(f'<a href="{e(u)}">Open {e(l["file"])}</a>' if u else f'<code>{e(l["file"])}</code>')
    if f["commits"] and github:
        old = f.get("oldest_sha") or min(f["commits"], key=lambda c: c["date"])["sha"]
        cmp_u = f"https://github.com/{github}/compare/{old}...HEAD"
        if f["more_commits"]:
            commits += f'<li><a href="{e(cmp_u)}">Show {f["more_commits"]} more</a></li>'
        links.append(f'<a href="{e(cmp_u)}">Compare</a>')
    elif f["more_commits"]:
        commits += f'<li class="mono-label">{f["more_commits"]} more</li>'
    verify = f'<pre class="verify"><code>{e(f["verify"])}</code></pre>' if f.get("verify") else ""
    buttons = "".join(
        f'<form method="post" action="{act}/{a}" data-finding-action="{a}">'
        '<input type="hidden" name="redirect" value="1">'
        f'<button class="btn {"btn-primary" if a == "confirm" else "btn-secondary"}" type="submit">'
        f'{a.title()}</button></form>' for a in ("confirm", "dismiss"))
    clist = (f'<p class="finding-subhead">Biggest changes since the doc was edited</p>'
             f'<ul class="finding-commits">{commits}</ul>') if commits else ""
    feat = e(f["feature"])
    if f["feature"] in linked:
        feat = f'<a href="../trace/{feat}.html">{feat}</a>'
    since = _short_date(f["since"])
    since_html = (f'<time class="mono-label" datetime="{e(f["since"])}">{e(since)}</time>' if since
                  else '<span class="finding-nodate">No date</span>')
    st = f["status"]
    badge = (f'<span class="badge badge-{e(st)}" data-status-badge{"" if st in _STATUS_LABEL else " hidden"}>'
             f'{_STATUS_LABEL.get(st, "")}</span>')
    return (f'<article class="finding-row" id="{fid}" data-status="{e(f["status"])}" '
            f'data-kind="{e(f["kind"])}" data-feature="{e(f["feature"])}">'
            '<div class="finding-head">'
            f'<span class="kind {_KIND_CLASS.get(f["kind"], "")}">{e(f["kind"])}</span>'
            '<span class="finding-main"><button type="button" class="finding-toggle" data-finding-toggle '
            f'aria-expanded="true" aria-controls="{fid}-more"><b>{e(f["title"])}</b>'
            '<span class="finding-caret" aria-hidden="true"></span></button>'
            f'<span class="finding-detail">{e(f["detail"])}</span></span>'
            f'<span class="finding-feature">{feat}</span>{since_html}'
            f'<span class="finding-actions">{badge}{buttons}</span></div>'
            '<p class="finding-error" role="alert" hidden></p>'
            f'<div class="finding-more" id="{fid}-more">{clist}{verify}<p class="finding-links">{" · ".join(links)}</p></div>'
            '</article>')


def render_page(project: str, findings: list, github: str = "", notes_html: str = "", linked=()) -> str:
    e = escape
    new = sum(1 for f in findings if f["status"] == "new")
    conf = sum(1 for f in findings if f["status"] == "confirmed")
    feats = sorted({f["feature"] for f in findings if f["feature"]})
    chips = '<span class="chip-group" role="group" aria-label="Status">' + "".join(
        f'<button type="button" class="filter-chip{" filter-chip--active" if v == "new" else ""}" '
        f'aria-pressed="{"true" if v == "new" else "false"}" data-filter-status="{v}">{t}</button>'
        for v, t in (("new", "To triage"), ("confirmed", "Confirmed"), ("dismissed", "Dismissed"))) + '</span>'
    chips += ('<span class="chip-sep" aria-hidden="true"></span>'
              '<span class="chip-group" role="group" aria-label="Kind">' + "".join(
        f'<button type="button" class="filter-chip" aria-pressed="false" data-filter-kind="{e(k)}">{e(k)}</button>'
        for k in KINDS) + '</span>')
    opts = '<option value="">All features</option>' + "".join(
        f'<option value="{e(s)}">{e(s)}</option>' for s in feats)
    rows = "".join(_row(project, f, github, linked) for f in findings) or \
        '<p class="empty-state">No findings recorded.</p>'
    return (
        f'<section class="findings-page" data-findings-page data-project="{e(project)}">'
        '<div class="findings-top"><div><h1 class="page-title">Findings</h1>'
        '<p>Things that look wrong. Confirm the real ones, dismiss the rest; dismissed ones never come back.</p></div>'
        f'<div class="findings-counts"><div class="card"><b data-count="new">{new}</b><span>to triage</span></div>'
        f'<div class="card"><b data-count="confirmed">{conf}</b><span>confirmed</span></div></div></div>'
        f'<div class="findings-filters" aria-label="Filters">{chips}'
        f'<label class="findings-feature">Feature <select data-filter-feature>{opts}</select></label></div>'
        '<div class="findings-table"><div class="finding-head finding-cols">'
        '<span>Kind</span><span>Finding</span><span>Feature</span><span>Since</span><span>Action</span></div>'
        f'{rows}</div>'
        '<div class="findings-foot">'
        f'<span data-showing aria-live="polite">Showing {len(findings)} of {len(findings)}.</span>'
        '<span>Confirmed findings can be sent to Commander as a fix sprint.</span>'
        f'<form method="post" action="/findings/{e(project)}/export" class="findings-export">'
        '<button class="btn btn-secondary" type="submit">Export confirmed as bulk-create file</button></form>'
        '</div>'
        + (f'<details class="findings-notes"><summary>Wiki debug notes</summary>{notes_html.replace('<h1>', '<h2>').replace('</h1>', '</h2>')}</details>'
           if notes_html else "")
        + '</section>')


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("project")
    ap.add_argument("--vault", default=str(REPO_ROOT / "vault"))
    ap.add_argument("--repo")
    a = ap.parse_args(argv)
    fs = load(a.vault, a.project, Path(a.repo).expanduser() if a.repo else None)
    p = Path(a.vault) / "projects" / a.project / "findings.json"
    p.write_text(json.dumps(fs, indent=2) + "\n", encoding="utf-8")
    print(p)
    return 0


if __name__ == "__main__":
    sys.exit(main())
