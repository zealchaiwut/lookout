"""wiki_drift.py — drift checks for a feature wiki's Debug section (issue #128).

1. Stale docs (deterministic): a hand-written doc mapped to the feature is stale when
   commits touched the feature's files after the doc's last change. Mapping comes from
   catalog evidence (features.yaml): any .md cited as evidence that is the feature's own
   evidence or that names one of the feature's files / entry symbols.
2. Contradiction candidates (LLM, verified): docstring/doc claims that the code does not
   follow. Each needs both quoted spans found verbatim in the cited files; the line is
   resolved from the quote. Always shown as *candidates*, never as confirmed findings.

Written into vault/projects/<t>/wiki/<id>.md under "## Debug" (idempotent).

Usage: python3 wiki_drift.py <target> [<feature-id>] [--vault D] [--repo R]
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

import feature_catalog
import llm
import verify_graph
import wiki_narrative
import wiki_sections as ws

REPO_ROOT = Path(__file__).parent
DEBUG = "## Debug"
MAX_CANDIDATES = 10
LINE_TOLERANCE = 5


def _git(repo, *args):
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ""


def feature_files(graph, index, repo):
    """Source files of the feature: graph nodes plus the entry closure."""
    mods = ws._fns(index)
    roots = ws.entry_refs(graph, mods) or ws.seeds(graph, mods)
    files = {n["file"] for n in graph.get("nodes") or [] if n.get("file")}
    files |= {ref.split("::")[0] for ref in ws.closure(mods, set(roots))}
    return sorted(files), roots


def mapped_docs(features, feature_id, files, roots, repo):
    """Docs (existing .md files) cited as catalog evidence that belong to the feature."""
    own = next((f for f in features if f.get("id") == feature_id), {})
    symbols = {r.split("::")[1] for r in roots}
    out = []
    for f in features:
        for ev in f.get("evidence") or []:
            path = str(ev).split(":", 1)[0].strip()
            if not path.endswith(".md") or path in out or not (Path(repo) / path).is_file():
                continue
            text = (Path(repo) / path).read_text(errors="replace")
            if (f is own or any(p in text for p in files) or any(s in text for s in symbols)):
                out.append(path)
    return sorted(out)


def stale_docs(repo, docs, files):
    out = []
    for d in docs:
        last = _git(repo, "log", "-1", "--format=%H|%cs", "--", d)
        if not last:
            continue
        sha, date = last.split("|")
        log = _git(repo, "log", "--format=%h|%cs|%s", f"{sha}..HEAD", "--", *files)
        later = [dict(zip(("sha", "date", "subject"), ln.split("|", 2))) for ln in log.splitlines() if ln]
        if later:
            out.append({"doc": d, "last_edit": date, "commits": later})
    return out


# ---- LLM-assisted contradiction candidates -------------------------------------------

def build_prompt(graph, files, repo):
    parts, cache = [], {}
    for rel in files:
        src = ws._src(Path(repo), rel, cache)
        if src:
            parts.append(f"### {rel}\n" + "\n".join(f"{i}: {l}" for i, l in enumerate(src.splitlines(), 1)))
    return (
        "Find places where a docstring or comment in these files states something about "
        "behaviour that the code does not follow. Prioritise stated precedence / preference / "
        "ordering claims (e.g. 'Preference order: 1. X 2. Y'): read the control flow of the "
        "function the docstring describes and check each branch, including conditions that skip "
        "or override a listed option (staleness windows, unavailable fallbacks). when a module or function docstring lists an order, doc_quote must be that docstring line (e.g. the numbered item), not a later comment. code_quote must be "
        "the code line that deviates (the condition or return), not a loosely related line.\n"
        "Reply with JSON only: a list (max 5) of objects "
        '{"claim","doc_file","doc_line","doc_quote","code_file","code_line","code_quote"}. '
        "doc_quote and code_quote must be copied verbatim from the source below (one line or a "
        "short span); line numbers are those shown. Report only real mismatches; an empty list is fine.\n\n"
        f"Feature: {graph.get('title')}\n\n" + "\n\n".join(parts) + "\n")


def _norm(s):
    return re.sub(r"\s+", " ", str(s)).strip()


def locate(repo, rel, quote, line, cache):
    """Line where `quote` starts in rel, within tolerance of the cited line, else None."""
    src = ws._src(Path(repo), rel, cache) if isinstance(rel, str) else ""
    q = _norm(quote or "")
    try:
        want = int(re.match(r"\s*(\d+)", str(line)).group(1))
    except (AttributeError, ValueError):
        return None
    if not src or not q:
        return None
    lines = src.splitlines()
    first = _norm(str(quote).strip().splitlines()[0]) if str(quote).strip() else ""
    for i, l in enumerate(lines, 1):
        if first and first in _norm(l) and abs(i - want) <= LINE_TOLERANCE:
            window = _norm(" ".join(lines[i - 1:i - 1 + len(str(quote).splitlines()) + 1]))
            if q in window:
                return i
    return None


def parse(text):
    m = re.search(r"\[.*\]", text or "", re.S)
    if not m:
        return []
    try:
        data = json.loads(m.group(0))
    except ValueError:
        return []
    return [d for d in data if isinstance(d, dict)][:MAX_CANDIDATES]


def candidates(graph, files, repo):
    return raise_candidates(graph, files, repo)[0]


def raise_candidates(graph, files, repo):
    """Return (candidates, failed). `failed` is True when the LLM call produced no
    reply at all (llm.ask returned the empty fallback), as opposed to a reply with
    no verified candidates."""
    repo = Path(repo)
    reply = llm.ask(build_prompt(graph, files, repo), fallback="", purpose="wiki-drift")
    failed = not (reply or "").strip()
    out, cache = [], {}
    for c in parse(reply):
        dl = locate(repo, c.get("doc_file"), c.get("doc_quote"), c.get("doc_line"), cache)
        cl = locate(repo, c.get("code_file"), c.get("code_quote"), c.get("code_line"), cache)
        if dl and cl and c.get("claim"):
            out.append({"claim": str(c["claim"]),
                        "doc_file": c["doc_file"], "doc_line": dl, "doc_quote": _norm(c["doc_quote"]),
                        "code_file": c["code_file"], "code_line": cl, "code_quote": _norm(c["code_quote"])})
    return out, failed


def render(stale, cands, failed=False):
    L = [DEBUG, "", "### Stale docs", ""]
    if stale:
        for s in stale:
            L.append(f'- `{s["doc"]}` — last edited {s["last_edit"]}; '
                     f'{len(s["commits"])} later commit(s) touched this feature\'s files:')
            L += [f'  - `{c["sha"]}` {c["date"]} {c["subject"]}' for c in s["commits"]]
    else:
        L.append("No mapped doc is older than the feature's code.")
    L += ["", "### Contradiction candidates (unconfirmed)", "",
          "_LLM-raised; each quote was found verbatim at the cited line. These are candidates "
          "for a human to check, not confirmed findings._", ""]
    for c in cands:
        L += [f'- Candidate: {c["claim"]}',
              f'  - doc: "{c["doc_quote"]}" — {c["doc_file"]}:{c["doc_line"]}',
              f'  - code: "{c["code_quote"]}" — {c["code_file"]}:{c["code_line"]}']
    if failed:
        L.append("LLM call failed: no candidate check was performed (this is not a clean result).")
    elif not cands:
        L.append("None raised.")
    return "\n".join(L) + "\n"


def generate(target, feature_id, vault, repo, index=None):
    vault, repo = Path(vault), Path(repo)
    graph = json.loads((vault / "projects" / target / "features" / f"{feature_id}.json").read_text())
    if index is None:
        index = feature_catalog.latest_code_index(vault, target)
    if index is None:
        from extractors.registry import run_adapters
        index = run_adapters(repo)
    wiki = vault / "projects" / target / "wiki" / f"{feature_id}.md"
    if not wiki.exists():
        ws.generate(target, feature_id, vault, repo, index)
    files, roots = feature_files(graph, index, repo)
    cat = vault / "projects" / target / "features.yaml"
    features = feature_catalog.parse_catalog(cat) if cat.exists() else []
    stale = stale_docs(repo, mapped_docs(features, feature_id, files, roots, repo), files)
    cands, failed = raise_candidates(graph, files, repo) if llm.enabled() else ([], False)
    wiki.write_text(wiki_narrative._strip_debug(wiki.read_text()) + "\n" + render(stale, cands, failed))
    return wiki


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("target")
    ap.add_argument("feature_id", nargs="?")
    ap.add_argument("--vault", default=str(REPO_ROOT / "vault"))
    ap.add_argument("--repo")
    ap.add_argument("--targets-yaml", default=str(REPO_ROOT / "targets.yaml"))
    a = ap.parse_args(argv)
    repo = (Path(a.repo).expanduser() if a.repo
            else verify_graph._load_source_root(a.target, Path(a.targets_yaml)))
    fdir = Path(a.vault) / "projects" / a.target / "features"
    ids = [a.feature_id] if a.feature_id else sorted(
        p.stem for p in fdir.glob("*.json") if not p.name.endswith((".files.json", ".trace-failed.json")))
    for fid in ids:
        print(generate(a.target, fid, a.vault, repo))
    return 0


if __name__ == "__main__":
    sys.exit(main())
