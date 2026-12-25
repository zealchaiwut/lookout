"""trace_graph.py — LLM-traced feature graph seeded from catalog entry points.

Usage: python3 trace_graph.py <target> <feature-id> [--vault <dir>]
           [--repo <path>] [--targets-yaml <file>] [--budget CHARS]

Seeds are the feature's catalog `entry_points`; if it has none, code-index
matches on the feature label (tests are used only if nothing else matches).
The call path is walked through the code index's resolved calls, and the
source of only those files (bounded by --budget characters) goes to llm.ask()
with a request for a graph in schemas/feature_graph.schema.json, a summary per
node, and open_questions for anything unconfirmed. The reply is checked with
verify_graph; on failure the failures are fed back once. If it still fails,
nothing is written to features/<id>.json and the reason is recorded in
features/<id>.trace-failed.json.

With LOOKOUT_LLM unset the command exits 0 having done nothing.

Batch mode: python3 trace_graph.py <target> --all-stale [--batch-size N]
traces up to N (default 3) confirmed features whose graph is missing or stale.
Stale = a mapped file's content differs from when the graph was traced (a
features/<id>.files.json sidecar of file hashes; else `git diff` against the
graph's commit_sha; else file mtime vs traced_at). Each traced feature's atlas
note (atlas/<id>.md) is regenerated from its graph, so both list the same files.
"""
import argparse
import datetime
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

import classify_graph
import feature_catalog
import llm
import verify_graph

REPO_ROOT = Path(__file__).parent
DEFAULT_BUDGET = 60000
MAX_DEPTH = 3
_TEST_RE = re.compile(r"(^|/)(tests?|migrations|alembic)/|(^|/)test_|_test\.py$")


def _tokens(label: str) -> list:
    return [t for t in re.split(r"[^a-z0-9]+", label.lower()) if len(t) > 2]


def seed_files(feature: dict, index: dict) -> tuple:
    """Return (seed_files, how). Seeds: entry points, then label matches."""
    py = (index or {}).get("python") or {}
    modules = py.get("modules") or {}
    files = []
    for ep in feature.get("entry_points") or []:
        for r in py.get("routes") or []:
            if ep in (f'{r["method"]} {r["path"]}', r["path"],
                      f'{r["file"]}::{r["handler"]}'):
                files.append(r["file"])
        if "::" in ep and ep.split("::")[0] in modules:
            files.append(ep.split("::")[0])
        for j in (index or {}).get("jobs") or []:
            if j.get("name") == ep:
                files += [j[k] for k in ("file", "target")
                          if isinstance(j.get(k), str) and j[k] in modules]
    if files:
        return sorted(set(files)), "entry_points"
    toks = _tokens(feature.get("label") or feature.get("id") or "")
    hits = []
    for rel, m in modules.items():
        names = " ".join([rel.lower()] + [f["name"].lower() for f in m.get("functions") or []])
        base = rel.rsplit("/", 1)[-1].lower()
        # a module named for the feature (training_load.py) outranks a big file
        # that merely has matching function names (main.py)
        score = sum(1 for t in toks if t in names) + 3 * sum(1 for t in toks if t in base)
        if score:
            hits.append((score, rel))
    hits.sort(key=lambda x: (-x[0], x[1]))
    non_test = [r for _, r in hits if not _TEST_RE.search(r)]
    if non_test:
        return non_test[:6], "label"
    if hits:
        return [r for _, r in hits][:6], "tests"
    return [], "none"


def seed_symbols(feature: dict, index: dict) -> dict:
    """{file: {symbol, ...}} for entry points that name a handler or function.
    Lets an oversized seed file (e.g. a monolithic main.py) be sent as just
    those functions instead of being dropped whole."""
    py = (index or {}).get("python") or {}
    out = {}
    for ep in feature.get("entry_points") or []:
        for r in py.get("routes") or []:
            if ep in (f'{r["method"]} {r["path"]}', r["path"],
                      f'{r["file"]}::{r["handler"]}'):
                out.setdefault(r["file"], set()).add(r["handler"])
        if "::" in ep:
            f, s = ep.split("::", 1)
            out.setdefault(f, set()).add(s)
    return out


def _focused_calls(mod: dict, symbols) -> list:
    """Calls made inside the named functions only."""
    spans = [(f["line"], f.get("end_line") or f["line"]) for f in mod.get("functions") or []
             if f["name"] in symbols]
    return [c for c in mod.get("calls") or []
            if any(a <= (c.get("line") or 0) <= b for a, b in spans)]


def call_path(index: dict, seeds: list, focus=None) -> list:
    """Seed files plus files reached through resolved calls, nearest first.
    With `focus` ({file: symbols}) a seed file contributes only the calls made
    inside those functions, so a monolithic module does not drag in the app."""
    focus = focus or {}
    modules = ((index or {}).get("python") or {}).get("modules") or {}
    order, seen, frontier = list(seeds), set(seeds), list(seeds)
    for _ in range(MAX_DEPTH):
        count = {}
        for rel in frontier:
            mod = modules.get(rel) or {}
            calls = _focused_calls(mod, focus[rel]) if focus.get(rel) else mod.get("calls") or []
            # a function passed as a value (`_call(ib.list_items, ...)`) is reached too (#292)
            refs = [c for c in mod.get("refs") or []
                    if not focus.get(rel) or _focused_calls({"functions": mod.get("functions"),
                                                              "calls": [c]}, focus[rel])]
            for c in list(calls) + refs:
                tgt = (c.get("resolved") or "").split("::")[0]
                if tgt and tgt in modules and tgt not in seen and not _TEST_RE.search(tgt):
                    count[tgt] = count.get(tgt, 0) + 1
        # most-called first, so the budget keeps the heavily used callees
        nxt = sorted(count, key=lambda t: (-count[t], t))
        seen.update(nxt)
        order += nxt
        frontier = nxt
    return order


def _slice(index: dict, files: list) -> dict:
    py = index.get("python") or {}
    mods = py.get("modules") or {}
    keep = set(files)
    return {"modules": {f: mods[f] for f in files if f in mods},
            "routes": [r for r in py.get("routes") or [] if r["file"] in keep],
            "models": [m for m in py.get("models") or [] if m["file"] in keep],
            # function -> table (read/write) and functions passed as values (#292)
            "table_links": [l for l in py.get("table_links") or [] if l["file"] in keep],
            "table_unsure": [l for l in py.get("table_unsure") or [] if l["file"] in keep]}


def _focus_text(text: str, index: dict, rel: str, symbols) -> str:
    """Only the named functions of an oversized file; blank lines elsewhere keep
    the original line numbers."""
    funcs = (((index or {}).get("python") or {}).get("modules") or {}).get(rel, {}) \
        .get("functions") or []
    lines = text.splitlines()
    keep = set()
    for fn in funcs:
        if fn["name"] in symbols:
            keep.update(range(fn["line"], (fn.get("end_line") or fn["line"]) + 1))
    return "\n".join(l if i in keep else "" for i, l in enumerate(lines, 1)).rstrip()


def _sources(root: Path, files: list, budget: int, focus=None, index=None) -> tuple:
    out, used, skipped = {}, 0, []
    for f in files:
        p = root / f
        if not p.is_file():
            continue
        text = p.read_text(encoding="utf-8", errors="replace")
        if used + len(text) > budget and (focus or {}).get(f):
            text = _focus_text(text, index, f, focus[f])
        cost = len(text.replace("\n\n", "\n"))
        if used + cost > budget:
            skipped.append(f)
            continue
        out[f] = text
        used += cost
    return out, skipped


def build_prompt(feature, seeds, files, index, sources, skipped, schema_text) -> str:
    src = "\n\n".join(f"=== {f} ===\n" + "\n".join(
        f"{i}: {l}" for i, l in enumerate(t.splitlines(), 1) if l.strip())
        for f, t in sources.items())
    return (
        "You are tracing one feature of a code base into an execution graph.\n"
        f"Feature: {feature.get('label') or feature.get('id')} (id {feature.get('id')}).\n"
        "Seed files: " + ", ".join(seeds) + "\n"
        "Reply with ONLY a JSON object with keys: title, summary, entry_points "
        "(node ids), nodes, edges, open_questions. Nodes/edges follow these JSON "
        "schema definitions:\n" + schema_text + "\n"
        "All source you need is inline below; do not try to read files or use tools. "
        "Show only the focused functions if a file is partial. "
        "Rules: every node needs a short one-sentence summary; `file` must be one "
        "of the provided files and `symbol` must be defined there; line numbers "
        "come from the numbered source below. Do NOT invent nodes. Anything you "
        "cannot confirm from the source goes into open_questions instead.\n"
        + (f"Files omitted for size: {', '.join(skipped)}\n" if skipped else "")
        + "\nCode index slice:\n" + json.dumps(_slice(index, files), indent=1)[:20000]
        + "\n\nSource:\n" + src)


def _parse(text: str):
    m = re.search(r"\{.*\}", text or "", re.DOTALL)
    if not m:
        return None
    try:
        d = json.loads(m.group(0))
    except ValueError:
        return None
    return d if isinstance(d, dict) else None


def _commit(root: Path) -> str:
    try:
        r = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"],
                           capture_output=True, text=True, timeout=10)
        return r.stdout.strip() if r.returncode == 0 else ""
    except Exception:
        return ""


def _assemble(d, target, slug, feature, now) -> dict:
    return {
        "schema_version": "1", "target": target, "slug": slug,
        "title": str(d.get("title") or feature.get("label") or slug),
        "summary": str(d.get("summary") or ""),
        "traced_at": now, "commit_sha": "",
        "entry_points": [e for e in d.get("entry_points") or [] if isinstance(e, str)],
        "nodes": d.get("nodes") or [], "edges": d.get("edges") or [],
        "open_questions": [str(q) for q in d.get("open_questions") or []],
    }


def _problems(graph, root, schema) -> list:
    from jsonschema import Draft7Validator
    probs = [{"node_id": "-", "reason": "schema: " + e.message}
             for e in Draft7Validator(schema).iter_errors(graph)]
    if probs:
        return probs
    return verify_graph.verify_graph(graph, root, commit_sha=None)


def graph_files(graph: dict) -> list:
    return sorted({n["file"] for n in graph.get("nodes") or []
                   if isinstance(n.get("file"), str) and n["file"]})


def _hash(root: Path, rel: str) -> str:
    p = root / rel
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else ""


def _write_hashes(out_dir: Path, fid: str, graph: dict, root: Path) -> None:
    (out_dir / f"{fid}.files.json").write_text(json.dumps(
        {rel: _hash(root, rel) for rel in graph_files(graph)}, indent=2, sort_keys=True))


def is_stale(vault, target, fid, root) -> bool:
    """No graph yet, or a file the graph maps has changed since it was traced."""
    d = Path(vault) / "projects" / target / "features"
    gp = d / f"{fid}.json"
    if not gp.is_file():
        return True
    try:
        g = json.loads(gp.read_text())
    except ValueError:
        return True
    files, root = graph_files(g), Path(root)
    side = d / f"{fid}.files.json"
    if side.is_file():
        try:
            old = json.loads(side.read_text())
        except ValueError:
            return True
        return set(old) != set(files) or any(_hash(root, f) != old[f] for f in files)
    sha = g.get("commit_sha") or ""
    if sha:
        r = subprocess.run(["git", "-C", str(root), "diff", "--name-only", sha, "--"],
                           capture_output=True, text=True, timeout=30)
        if r.returncode == 0:
            return bool(set(r.stdout.split()) & set(files))
    try:
        t = datetime.datetime.strptime(g["traced_at"], "%Y-%m-%dT%H:%M:%SZ").replace(
            tzinfo=datetime.timezone.utc).timestamp()
    except (KeyError, ValueError):
        return True
    return any((root / f).is_file() and (root / f).stat().st_mtime > t for f in files)


def stale_features(target, vault, root) -> list:
    """Confirmed features needing a (re)trace: never-traced first, then oldest."""
    cat = Path(vault) / "projects" / target / "features.yaml"
    feats = feature_catalog.parse_catalog(cat) if cat.is_file() else []
    out = []
    for f in feats:
        if f.get("status") != "confirmed" or not f.get("id"):
            continue
        if is_stale(vault, target, f["id"], root):
            gp = Path(vault) / "projects" / target / "features" / f"{f['id']}.json"
            when = ""
            if gp.is_file():
                try:
                    when = json.loads(gp.read_text()).get("traced_at") or ""
                except ValueError:
                    pass
            out.append((when, f["id"]))
    return [i for _, i in sorted(out)]


def trace_all_stale(target, vault, root, batch_size=3, **kw) -> list:
    """Trace up to batch_size stale confirmed features and regenerate their
    atlas notes from the graphs. Returns [(feature_id, result), ...]."""
    import atlas_trace
    if not llm.enabled():
        return []
    results = []
    for fid in stale_features(target, vault, root)[:max(0, batch_size)]:
        r = trace(target, fid, vault, root, **kw)
        if r["status"] in ("written", "open"):
            atlas_trace.write_note_from_graph(vault, target, r["graph"], fid)
        results.append((fid, r))
    return results


def trace(target, feature_id, vault, root, budget=DEFAULT_BUDGET, now=None, log=None,
          runtimes=None) -> dict:
    """Returns {status: skipped|written|open|failed, path, reason, graph}."""
    log = log or (lambda m: print(m, file=sys.stderr))
    if not llm.enabled():
        log("trace_graph: LOOKOUT_LLM not set — trace skipped")
        return {"status": "skipped", "reason": "LOOKOUT_LLM not set", "path": None}
    vault, root = Path(vault), Path(root)
    cat = vault / "projects" / target / "features.yaml"
    feats = feature_catalog.parse_catalog(cat) if cat.is_file() else []
    feature = next((f for f in feats if f.get("id") == feature_id), None)
    if feature is None:
        return {"status": "failed", "reason": f"feature {feature_id!r} not in catalog",
                "path": None}
    index = feature_catalog.latest_code_index(vault, target)
    if index is None:
        from extractors.registry import run_adapters
        index = run_adapters(root)
    seeds, how = seed_files(feature, index)
    out_dir = vault / "projects" / target / "features"
    out = out_dir / f"{feature_id}.json"
    err = out_dir / f"{feature_id}.trace-failed.json"
    now = now or datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    commit = _commit(root)
    out_dir.mkdir(parents=True, exist_ok=True)

    if not seeds:
        g = _assemble({"summary": "No code could be tied to this feature.",
                       "open_questions": [
                           f"No entry points or code-index matches for "
                           f"{feature.get('label') or feature_id!r}; which code implements it?"]},
                      target, feature_id, feature, now)
        g["commit_sha"] = commit
        out.write_text(json.dumps(g, indent=2))
        _write_hashes(out_dir, feature_id, g, root)
        return {"status": "open", "path": out, "graph": g, "reason": "no seeds"}

    focus = seed_symbols(feature, index)
    files = call_path(index, seeds, focus)
    sources, skipped = _sources(root, files, budget, focus, index)
    schema = json.loads((REPO_ROOT / "schemas" / "feature_graph.schema.json").read_text())
    schema_text = json.dumps({"node": schema["$defs"]["node"],
                              "edge": schema["$defs"]["edge"],
                              "llm_config": schema["$defs"]["llm_config"]})
    prompt = build_prompt(feature, seeds, files, index, sources, skipped, schema_text)
    history, reason = [], ""
    for attempt in (1, 2):
        d = _parse(llm.ask(prompt, fallback="", purpose="trace-graph"))
        if d is None:
            reason = "no usable JSON reply from the model"
            history.append(reason)
            continue
        g = _assemble(d, target, feature_id, feature, now)
        g["commit_sha"] = commit
        classify_graph.classify(g, index, runtimes)
        probs = _problems(g, root, schema)
        if not probs:
            out.write_text(json.dumps(g, indent=2))
            _write_hashes(out_dir, feature_id, g, root)
            if err.exists():
                err.unlink()
            return {"status": "written", "path": out, "graph": g, "seeds": seeds,
                    "seed_source": how, "attempts": attempt}
        reason = "; ".join(f"[{p['node_id']}] {p['reason']}" for p in probs)
        history.append(reason)
        prompt += ("\n\nYour previous graph failed verification:\n"
                   + "\n".join(f"- [{p['node_id']}] {p['reason']}" for p in probs)
                   + "\nReply again with a corrected JSON object only; drop what "
                   "you cannot confirm and list it in open_questions.")
    err.write_text(json.dumps({"feature": feature_id, "failed_at": now,
                               "attempts": history}, indent=2))
    log(f"trace_graph: verification failed twice; nothing written ({reason})")
    return {"status": "failed", "path": None, "reason": reason}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("target")
    ap.add_argument("feature_id", nargs="?")
    ap.add_argument("--all-stale", action="store_true")
    ap.add_argument("--batch-size", type=int, default=3)
    ap.add_argument("--vault", default=str(REPO_ROOT / "vault"))
    ap.add_argument("--repo")
    ap.add_argument("--targets-yaml", default=str(REPO_ROOT / "targets.yaml"))
    ap.add_argument("--budget", type=int, default=DEFAULT_BUDGET)
    a = ap.parse_args(argv)
    if not llm.enabled():
        print("trace_graph: LOOKOUT_LLM not set — trace skipped")
        return 0
    root = (Path(a.repo).expanduser() if a.repo
            else verify_graph._load_source_root(a.target, Path(a.targets_yaml)))
    runtimes = classify_graph.load_runtimes(a.target, Path(a.targets_yaml))
    if a.all_stale:
        res = trace_all_stale(a.target, a.vault, root, a.batch_size,
                              budget=a.budget, runtimes=runtimes)
        for fid, r in res:
            print(f"{fid}: {r['status']}")
        if not res:
            print("No stale features to trace.")
        return 1 if any(r["status"] == "failed" for _, r in res) else 0
    if not a.feature_id:
        print("trace_graph: feature_id required (or --all-stale)", file=sys.stderr)
        return 2
    r = trace(a.target, a.feature_id, a.vault, root, a.budget,
              runtimes=classify_graph.load_runtimes(a.target, Path(a.targets_yaml)))
    print(f"{r['status']}: {r.get('path') or r.get('reason')}")
    return 1 if r["status"] == "failed" else 0


if __name__ == "__main__":
    sys.exit(main())
