"""wiki_sections.py — deterministic wiki sections per confirmed feature (issue #126).

Writes vault/projects/<target>/wiki/<feature-id>.md from the feature graph, the
code index (extractors) and the target source. No LLM. Sections:
  Where you see it · API reference · Schema · Tunables · Unavailable reasons.
Every `path:line` cited comes from the source tree and is checked in tests.

Usage: python3 wiki_sections.py <target> [<feature-id>] [--vault D] [--repo R]
"""
import argparse
import ast
import json
import sys
import textwrap
from pathlib import Path

import feature_catalog
import verify_graph

REPO_ROOT = Path(__file__).parent


def _fns(index):
    mods = (index.get("python") or {}).get("modules") or {}
    return mods


def _func(mods, ref):
    p, n = ref.split("::")
    for f in (mods.get(p) or {}).get("functions") or []:
        if f["name"] == n:
            return f
    return None


def _callees(mods, ref):
    p, _ = ref.split("::")
    f = _func(mods, ref)
    if not f:
        return set()
    return {c["resolved"] for c in list(mods[p]["calls"]) + list(mods[p].get("refs") or [])
            if f["line"] <= c["line"] <= f["end_line"] and c.get("resolved")}


def seeds(graph, mods):
    out = []
    for n in graph.get("nodes") or []:
        if n.get("file") and n.get("symbol"):
            ref = f'{n["file"]}::{n["symbol"].split(".")[-1]}'
            if _func(mods, ref):
                out.append(ref)
    return out


def entry_refs(graph, mods):
    nodes = {n["id"]: n for n in graph.get("nodes") or []}
    out = []
    for e in graph.get("entry_points") or []:
        n = nodes.get(e)
        if n and n.get("file") and n.get("symbol"):
            out.append(f'{n["file"]}::{n["symbol"].split(".")[-1]}')
    return out


TUNABLE_HOPS = 2


def closure(mods, roots, hops=TUNABLE_HOPS):
    """Functions within `hops` resolved calls of the roots (roots are hop 0)."""
    seen, frontier = set(roots), set(roots)
    for _ in range(hops):
        frontier = {c for t in frontier for c in _callees(mods, t)} - seen
        seen |= frontier
    return seen


def endpoints_for(index, roots):
    """Routes whose handler reaches a root. The walk stops at a route handler, so
    an alias route that merely calls another route is not listed."""
    py = index.get("python") or {}
    mods = py.get("modules") or {}
    callers = {}
    for p, m in mods.items():
        for fn in m["functions"]:
            for c in m["calls"]:
                if fn["line"] <= c["line"] <= fn["end_line"] and c.get("resolved"):
                    callers.setdefault(c["resolved"], set()).add(f'{p}::{fn["name"]}')
    routes = {}
    for r in py.get("routes") or []:
        routes.setdefault((r["file"], r["handler"]), []).append(r)
    seen, stack, found = set(), list(roots), []
    while stack:
        t = stack.pop()
        if t in seen:
            continue
        seen.add(t)
        p, n = t.split("::")
        if (p, n) in routes:  # a root that is itself a route handler is listed too
            found += routes[(p, n)]
            continue
        stack += callers.get(t, ())
    return sorted(found, key=lambda r: (r["path"], r["method"]))


def _src(repo, rel, cache):
    if rel not in cache:
        try:
            cache[rel] = (repo / rel).read_text(errors="replace")
        except OSError:
            cache[rel] = ""
    return cache[rel]


def _fn_node(repo, rel, f, cache):
    lines = _src(repo, rel, cache).splitlines()
    chunk = textwrap.dedent("\n".join(lines[f["line"] - 1:f["end_line"]]))
    try:
        tree = ast.parse(chunk)
    except SyntaxError:
        return None
    return tree.body[0] if tree.body else None


def _dict_keys(d):
    return [k.value for k in d.keys if isinstance(k, ast.Constant) and isinstance(k.value, str)]


def return_fields(repo, mods, ref, cache):
    """Keys of dict literals returned (directly or via JSONResponse/jsonify) by a function."""
    p, _ = ref.split("::")
    f = _func(mods, ref)
    node = f and _fn_node(repo, p, f, cache)
    keys = []
    if node is None:
        return keys
    for r in ast.walk(node):
        if not isinstance(r, ast.Return) or r.value is None:
            continue
        v = r.value
        if isinstance(v, ast.Call) and v.args:
            v = v.args[0]
        if isinstance(v, ast.Dict):
            for k in _dict_keys(v):
                if k not in keys:
                    keys.append(k)
    return keys


def pydantic_fields(repo, rel, cls_name, cache):
    try:
        tree = ast.parse(_src(repo, rel, cache))
    except SyntaxError:
        return []
    for n in tree.body:
        if isinstance(n, ast.ClassDef) and n.name == cls_name and any(
                getattr(b, "id", getattr(b, "attr", "")) == "BaseModel" for b in n.bases):
            return [s.target.id for s in n.body
                    if isinstance(s, ast.AnnAssign) and isinstance(s.target, ast.Name)]
    return []


def response_model(repo, route, cache):
    try:
        tree = ast.parse(_src(repo, route["file"], cache))
    except SyntaxError:
        return None
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.lineno == route["line"]:
            for d in n.decorator_list:
                if isinstance(d, ast.Call):
                    for kw in d.keywords:
                        if kw.arg == "response_model" and isinstance(kw.value, ast.Name):
                            return kw.value.id
            if isinstance(n.returns, ast.Name):
                return n.returns.id
    return None


def unavailable_reasons(repo, mods, rel, cache):
    """String literals returned as `reason` by dict literals in the file's functions."""
    try:
        tree = ast.parse(_src(repo, rel, cache))
    except SyntaxError:
        return []
    out = []
    for r in ast.walk(tree):
        if isinstance(r, ast.Return) and isinstance(r.value, ast.Dict):
            for k, v in zip(r.value.keys, r.value.values):
                if isinstance(k, ast.Constant) and k.value == "reason" \
                        and isinstance(v, ast.Constant) and isinstance(v.value, str) \
                        and v.value.strip():
                    out.append({"reason": v.value, "file": rel, "line": r.lineno})
    return sorted(out, key=lambda x: x["line"])


def tunables(repo, index, fns, cache):
    py = index.get("python") or {}
    mods = py.get("modules") or {}
    consts = {(c["file"], c["name"]): c for c in py.get("constants") or []}
    used = {}
    for ref in fns:
        p, _ = ref.split("::")
        f = _func(mods, ref)
        node = f and _fn_node(repo, p, f, cache)
        if node is None:
            continue
        for x in ast.walk(node):
            if isinstance(x, ast.Name) and (p, x.id) in consts:
                used[(p, x.id)] = consts[(p, x.id)]
    return sorted(used.values(), key=lambda c: (c["file"], c["line"]))


def schema(index, graph):
    models = (index.get("python") or {}).get("models") or []
    names = set()
    for n in graph.get("nodes") or []:
        names |= set(n.get("reads") or []) | set(n.get("writes") or [])
    out = []
    for m in models:
        if m["class"] in names or m["table"] in names:
            access = []
            for n in graph.get("nodes") or []:
                if m["class"] in (n.get("reads") or []) or m["table"] in (n.get("reads") or []):
                    access.append("read")
                if m["class"] in (n.get("writes") or []) or m["table"] in (n.get("writes") or []):
                    access.append("write")
            out.append({**m, "access": sorted(set(access))})
    return sorted(out, key=lambda m: m["table"])


def build(index, graph, repo, screens_key="screens"):
    repo = Path(repo)
    cache = {}
    mods = _fns(index)
    roots = entry_refs(graph, mods) or seeds(graph, mods)
    fns = closure(mods, set(roots))
    eps = endpoints_for(index, set(roots))
    api = []
    for r in eps:
        ref = f'{r["file"]}::{r["handler"]}'
        rm = response_model(repo, r, cache)
        api.append({**r, "response_model": rm,
                    "fields": (pydantic_fields(repo, r["file"], rm, cache) if rm else [])
                    or return_fields(repo, mods, ref, cache)})
    main_fields = []
    for ref in roots:
        main_fields += [k for k in return_fields(repo, mods, ref, cache) if k not in main_fields]
    route_set = {(r["path"]) for r in eps}
    screens = [s for s in index.get(screens_key) or []
               if route_set & set(s.get("api_routes") or [])]
    files = {n["file"] for n in graph.get("nodes") or [] if n.get("file")}
    reasons = []
    for ref in roots:
        reasons += unavailable_reasons(repo, mods, ref.split("::")[0], cache)
    seen_r, uniq = set(), []
    for r in reasons:
        if r["reason"] not in seen_r:
            seen_r.add(r["reason"])
            uniq.append(r)
    return {"endpoints": api, "screens": screens, "main_fields": main_fields,
            "schema": schema(index, graph), "tunables": tunables(repo, index, fns, cache),
            "reasons": uniq, "files": sorted(files), "routes": roots}


def render(feature_id, title, graph, data) -> str:
    L = [f"---\ntitle: {title} — logic wiki\nowner: machine\nfeature: {feature_id}\n---\n",
         f"# {title}\n", graph.get("summary") or "", "",
         "_Generated by `wiki_sections.py` from the code index and source. Do not edit by hand._\n",
         "## Where you see it\n"]
    if data["screens"]:
        L += ["| Screen | API call | Handler | Runtime |", "|---|---|---|---|"]
        rt = {n["file"]: n["runtime"] for n in graph.get("nodes") or [] if n.get("file")}
        for s in data["screens"]:
            for c in s["api_calls"]:
                r = c.get("route")
                if r and r["path"] in {e["path"] for e in data["endpoints"]}:
                    L.append(f'| `{s["screen"]}` | `{c["method"]} {c["path"]}` ({c["file"]}:{c["line"]}) '
                             f'| `{r["handler"]}` ({r["file"]}) | {rt.get(r["file"], "render")} |')
    else:
        L.append("No screen in the screens map calls these endpoints directly.")
    runtimes = sorted({n["runtime"] for n in graph.get("nodes") or [] if n.get("runtime")}) or ["unknown"]
    L += ["", "Call path: " + " → ".join(
        [f'`{e["method"]} {e["path"]}`' for e in data["endpoints"][:1]]
        + [f'`{n.get("symbol") or n["id"]}`' for n in graph.get("nodes") or [] if n["id"] in (graph.get("entry_points") or [])])
        + f' (runtime: {", ".join(runtimes)})', "", "## API reference\n"]
    if data["endpoints"]:
        L += ["| Endpoint | Handler | Response fields |", "|---|---|---|"]
        for e in data["endpoints"]:
            f = ", ".join(f"`{k}`" for k in e["fields"]) or "—"
            if e["response_model"]:
                f = f'`{e["response_model"]}`: {f}'
            L.append(f'| `{e["method"]} {e["path"]}` | `{e["handler"]}` — {e["file"]}:{e["line"]} | {f} |')
    else:
        L.append("No endpoint reaches this feature.")
    if data["main_fields"]:
        L += ["", "Main function result fields: " + ", ".join(f"`{k}`" for k in data["main_fields"])]
    L += ["", "## Schema\n"]
    if data["schema"]:
        for m in data["schema"]:
            L += [f'### `{m["table"]}` ({m["class"]}) — {m["file"]}:{m["line"]}',
                  f'Access: {", ".join(m["access"]) or "—"}. Columns: '
                  + ", ".join(f"`{c}`" for c in m["columns"])]
            for c in m.get("constraints") or []:
                L.append(f'- {c["kind"]} constraint `{c["name"]}` on '
                         f'({", ".join(c["columns"])}) — {m["file"]}:{c["line"]}')
            L.append("")
    else:
        L.append("The graph reads or writes no modelled tables.\n")
    L += ["## Tunables\n", "| Constant | Value | Location |", "|---|---|---|"]
    for c in data["tunables"]:
        L.append(f'| `{c["name"]}` | `{c["value"]}` | {c["file"]}:{c["line"]} |')
    L += ["", "## Unavailable reasons\n"]
    if data["reasons"]:
        for r in data["reasons"]:
            L.append(f'- "{r["reason"]}" — {r["file"]}:{r["line"]}')
    else:
        L.append("None returned by the main function.")
    return "\n".join(L).rstrip() + "\n"


def generate(target, feature_id, vault, repo, index=None) -> Path:
    vault = Path(vault)
    gp = vault / "projects" / target / "features" / f"{feature_id}.json"
    graph = json.loads(gp.read_text())
    if index is None:
        index = feature_catalog.latest_code_index(vault, target)
    if index is None:
        from extractors.registry import run_adapters
        index = run_adapters(repo)
    data = build(index, graph, repo)
    out = vault / "projects" / target / "wiki" / f"{feature_id}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(feature_id, graph.get("title") or feature_id, graph, data))
    return out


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
    from extractors.registry import run_adapters
    index = feature_catalog.latest_code_index(Path(a.vault), a.target) or run_adapters(repo)
    for fid in ids:
        print(generate(a.target, fid, a.vault, repo, index))
    return 0


if __name__ == "__main__":
    sys.exit(main())
