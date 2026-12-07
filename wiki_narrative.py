"""wiki_narrative.py — LLM calculation narrative for a feature wiki, verified (issue #127).

Asks the model (via llm.ask, capped) for ordered calculation steps built only from
the feature graph's nodes and their source. Each step is then verified against the
source tree: the cited file:line must exist and every numeric constant in the
formula must appear in that file. Failing steps are dropped and recorded as open
questions. The result is written into vault/projects/<t>/wiki/<id>.md under
"## How it is calculated" and "## Open questions".

Usage: python3 wiki_narrative.py <target> [<feature-id>] [--vault D] [--repo R]
"""
import argparse
import json
import re
import sys
from pathlib import Path

import feature_catalog
import llm
import verify_graph
import wiki_sections as ws

REPO_ROOT = Path(__file__).parent
MAX_STEPS = 30          # cap on steps accepted from one reply
MAX_FUNCS = 24          # cap on functions whose source is sent
MAX_CHARS = 48000       # cap on source characters sent
SECTION = "## How it is calculated"
OPEN_Q = "## Open questions"
_NUM = re.compile(r"(?<![\w.])\d+(?:\.\d+)?(?![\w])")


def _source_pack(repo, graph, index):
    mods = ws._fns(index)
    roots = ws.entry_refs(graph, mods) or ws.seeds(graph, mods)
    order = list(roots) + sorted(ws.closure(mods, set(roots)) - set(roots))
    parts, used, cache = [], 0, {}
    for ref in order[:MAX_FUNCS]:
        f = ws._func(mods, ref)
        if not f:
            continue
        rel = ref.split("::")[0]
        lines = ws._src(repo, rel, cache).splitlines()
        body = "\n".join(f"{i}: {lines[i - 1]}" for i in range(f["line"], min(f["end_line"], len(lines)) + 1))
        if used + len(body) > MAX_CHARS:
            break
        used += len(body)
        parts.append(f"### {rel} :: {f['name']}\n{body}")
    return "\n\n".join(parts)


def build_prompt(graph, pack):
    nodes = [{k: n.get(k) for k in ("id", "file", "symbol", "reads", "writes")}
             for n in graph.get("nodes") or []]
    return (
        "Explain how this feature computes its result as ordered calculation steps.\n"
        "Use ONLY the graph nodes and source below. Reply with JSON only: a list of objects "
        '{"title","formula","file","line","reads"}. "formula" is a rule or formula in plain text '
        "quoting constants exactly as written in the source; \"file\" and \"line\" cite the line "
        "(as numbered below) where the step happens; \"reads\" is a short string of what it reads. "
        "Do not invent constants. Cite code lines (the line that executes the rule), never docstring or comment lines. Cite the file and the single line number where each rule or "
        "constant is defined or applied; \"line\" must be one integer. Every number in a formula must "
        "appear in the cited file, so when a stage calls a helper in another file (speed weight, VDOT "
        "conversion, Riegel projection and floor, confidence band) make it its own step citing that "
        "helper's file; a formula's exponent or constant must be cited in the file that defines it (e.g. the Riegel exponent in riegel.py), and the step that applies the floor must not repeat that constant. Never put a window length such as a day count in a formula; state windows in the title only. Cover every stage in order, from load history through projection, score "
        "blending, form factor, VDOT conversion, calibration, Riegel floor and band, using at most 18 "
        "steps (merge lookups and per-day updates).\n\n"
        f"Feature: {graph.get('title')}\nGraph nodes: {json.dumps(nodes)}\n\nSource:\n{pack}\n")


def parse_steps(text):
    m = re.search(r"\[.*\]", text or "", re.S)
    if not m:
        return []
    try:
        data = json.loads(m.group(0))
    except ValueError:
        return []
    return [s for s in data if isinstance(s, dict)][:MAX_STEPS]


def verify_step(step, repo, cache):
    """Return None if the step is sound, else the reason it was dropped."""
    f, ln = step.get("file"), step.get("line")
    if not (isinstance(f, str) and step.get("title") and step.get("formula")):
        return "missing title, formula or file"
    try:
        ln = int(re.match(r"\s*(\d+)", str(ln)).group(1))  # "130-134" -> 130
    except (AttributeError, ValueError):
        return "line is not a number"
    src = ws._src(Path(repo), f, cache)
    lines = src.splitlines()
    if not src or not (1 <= ln <= len(lines)):
        return f"cited line {f}:{ln} does not exist"
    present = set(_NUM.findall(src))
    missing = [c for c in _NUM.findall(str(step["formula"])) if c not in present]
    if missing:
        return f"constant {missing[0]} not found in {f}"
    return None


def narrate(graph, index, repo):
    """Return {"steps": [...], "open_questions": [...]}."""
    repo = Path(repo)
    reply = llm.ask(build_prompt(graph, _source_pack(repo, graph, index)),
                    fallback="", purpose="wiki-narrative")
    steps, questions, cache = [], [], {}
    for s in parse_steps(reply):
        why = verify_step(s, repo, cache)
        if why:
            questions.append(f'Step "{s.get("title", "?")}" dropped: {why}.')
        else:
            steps.append({"title": str(s["title"]), "formula": str(s["formula"]),
                          "file": s["file"], "line": int(s["line"]),
                          "reads": str(s.get("reads") or "")})
    return {"steps": steps, "open_questions": questions}


def render(result) -> str:
    L = [SECTION, "", "_LLM-written, verified against source: every citation exists and every "
         "constant appears in the cited file._", ""]
    for i, s in enumerate(result["steps"], 1):
        L += [f'{i}. **{s["title"]}** — `{s["formula"]}` ({s["file"]}:{s["line"]})'
              + (f' — reads {s["reads"]}' if s["reads"] else "")]
    if not result["steps"]:
        L.append("No verified steps.")
    if result["open_questions"]:
        L += ["", OPEN_Q, ""] + [f"- {q}" for q in result["open_questions"]]
    return "\n".join(L) + "\n"


def _split_debug(text):
    head, sep, tail = text.partition("\n## Debug")
    return head, (sep + tail if sep else "")


def _strip_debug(text):
    return _split_debug(text)[0].rstrip() + "\n"


def _strip(text):
    return re.split(r"\n## How it is calculated", _split_debug(text)[0], 1)[0].rstrip() + "\n"


def generate(target, feature_id, vault, repo, index=None):
    """Append the verified narrative to the feature's wiki file (idempotent)."""
    vault = Path(vault)
    graph = json.loads((vault / "projects" / target / "features" / f"{feature_id}.json").read_text())
    if index is None:
        index = feature_catalog.latest_code_index(vault, target)
    if index is None:
        from extractors.registry import run_adapters
        index = run_adapters(repo)
    wiki = vault / "projects" / target / "wiki" / f"{feature_id}.md"
    if not wiki.exists():
        ws.generate(target, feature_id, vault, repo, index)
    result = narrate(graph, index, repo)
    if not llm.enabled() and not result["steps"]:
        return wiki  # LLM off: leave the deterministic wiki untouched
    debug = _split_debug(wiki.read_text())[1]  # Debug section (#128) survives regeneration
    wiki.write_text(_strip(wiki.read_text()) + "\n" + render(result) + (debug.rstrip() + "\n" if debug else ""))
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
