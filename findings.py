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
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).parent
KINDS = ("Possible bug", "Doc out of date", "Code contradicts doc")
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


def _sizes(repo, shas):
    """{sha-prefix: changed lines} via one numstat call per commit; {} without a repo."""
    out = {}
    if repo is None or not Path(repo).is_dir():
        return out
    for sha in shas:
        total = 0
        for ln in _git(repo, "show", "--numstat", "--format=", sha).splitlines():
            a, _, rest = ln.partition("\t")
            b = rest.partition("\t")[0]
            total += (int(a) if a.isdigit() else 0) + (int(b) if b.isdigit() else 0)
        out[sha] = total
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
        "links": [{"file": s["doc"], "line": 1}],
        "verify": None,
    }


def _contradiction_finding(feature, c, repo):
    quote = c["code"]["quote"]
    return {
        "id": make_id("Code contradicts doc", feature, f'{c["doc"]["file"]}|{c["claim"]}'),
        "kind": "Code contradicts doc",
        "title": f'{c["doc"]["file"]} says something the code does not do',
        "detail": c["claim"],
        "feature": feature, "since": "",
        "commits": [], "more_commits": 0,
        "links": [{"file": c["doc"]["file"], "line": c["doc"]["line"]},
                  {"file": c["code"]["file"], "line": c["code"]["line"]}],
        "verify": f'grep -n -F {json.dumps(quote)} {c["code"]["file"]}',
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


def _drift_finding(f):
    kind = _DRIFT_KIND.get(f["signal"].lower(), "Code contradicts doc")
    path = (f.get("evidence") or "").split()[0] if f.get("evidence") else ""
    return {
        "id": make_id(kind, "", f["signal"] + "|" + f["claim"]),
        "kind": kind,
        "title": f["claim"][:100],
        "detail": f.get("fix") or f.get("evidence") or f["signal"],
        "feature": "", "since": "", "commits": [], "more_commits": 0,
        "links": [{"file": path, "line": 1}] if path and "/" in path or path.endswith(".md") else [],
        "verify": None,
    }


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
        for f in parse_drift(drift.read_text(encoding="utf-8", errors="replace")):
            add(_drift_finding(f))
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
