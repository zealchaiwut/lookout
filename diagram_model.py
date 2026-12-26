"""diagram_model.py — the diagram model behind Map and Trace (option 6, #262).

`build_diagram_model(graph, runtimes)` turns one feature graph
(schemas/feature_graph.schema.json) into a plain, deterministic dict that
every later diagram ticket draws from. Pure: no I/O, no clock, no LLM.

Shape::

    {"slug", "title",
     "layers":  [{"id","name","runtime","runtime_desc","items":[...]}],   # fixed order, empty dropped
     "modules": [{"id","file","name","entry","functions":[{"id","name","file","line"}]}],
     "relations": [{"kind":"calls|writes|reads","from","to","by"}]}

Layer items carry ``id`` and ``kind`` (screen, route, module, table, job).
Relations record ``by``: the function (node id) that causes them.
"""
import re

LAYER_ORDER = ("Screen", "API", "Backend", "Database", "Worker")
_ROUTE_RE = re.compile(r"^(GET|POST|PUT|PATCH|DELETE|HEAD|OPTIONS)\s+(/\S*)")
_LANG = {".py": "Python", ".js": "JavaScript", ".ts": "TypeScript", ".go": "Go", ".rb": "Ruby"}


def _label(key: str) -> str:
    return " ".join(w.capitalize() for w in re.split(r"[-_\s]+", key or "") if w)


def _route(n: dict):
    m = _ROUTE_RE.match(n.get("title") or "")
    return (m.group(1), m.group(2)) if m else None


def _kind(n: dict) -> str | None:
    """screen | route | function | job, or None for nodes outside the 5 layers."""
    t = n.get("type")
    if t == "ui":
        return "screen"
    if t == "job":
        return "job"
    if t == "external":
        return None
    if _route(n) or (t == "api" and n.get("title")):
        return "route"
    return "function"


def _line(n: dict):
    return n.get("line_start")


def build_diagram_model(graph: dict, runtimes=None) -> dict:
    runtimes = runtimes or {}
    nodes = [n for n in graph.get("nodes") or [] if n.get("id")]
    byid = {n["id"]: n for n in nodes}
    kinds = {n["id"]: _kind(n) for n in nodes}
    order = {n["id"]: i for i, n in enumerate(nodes)}

    def rt_desc(key):
        return runtimes.get(key) or ""

    # --- module / function grouping (Backend) ---
    by_file = {}
    for n in nodes:
        if kinds[n["id"]] == "function" and n.get("file"):
            by_file.setdefault(n.get("file") or "", []).append(n)
    modules = []
    for f in sorted(by_file):
        fns = sorted(by_file[f], key=lambda n: (_line(n) or 10**9, n["id"]))
        modules.append({
            "id": "mod:" + f,
            "file": f,
            "name": f.rsplit("/", 1)[-1] or "(unknown)",
            "entry": None,
            "functions": [{"id": n["id"], "name": n.get("symbol") or n.get("title") or n["id"],
                           "file": f, "line": _line(n)} for n in fns],
        })
    mod_of = {fn["id"]: m for m in modules for fn in m["functions"]}

    # --- relations ---
    rels, seen = [], set()

    def add(kind, a, b, by):
        k = (kind, a, b, by)
        if k not in seen:
            seen.add(k)
            rels.append({"kind": kind, "from": a, "to": b, "by": by})

    tables = set()
    for e in graph.get("edges") or []:
        a, b = e.get("from"), e.get("to")
        if a not in byid or b not in byid or a == b:
            continue
        if e.get("kind") in ("calls", "triggers", "renders"):
            add("calls", a, b, a)
            if kinds[a] in ("route", "job") and b in mod_of and not mod_of[b]["entry"]:
                mod_of[b]["entry"] = b
    for n in nodes:
        if kinds[n["id"]] is None:
            continue
        for kind in ("writes", "reads"):
            for t in n.get(kind) or []:
                tables.add(t)
                add(kind, n["id"], "table:" + t, n["id"])
    # route -> module relations (route calls into a module's entry service)
    for r in list(rels):
        if r["kind"] == "calls" and kinds.get(r["from"]) in ("route", "job") and r["to"] in mod_of:
            add("calls", r["from"], mod_of[r["to"]]["id"], r["from"])

    rels.sort(key=lambda r: (r["kind"], order.get(r["by"], 0), r["from"], r["to"]))

    # --- layers ---
    def item(n, kind):
        d = {"id": n["id"], "kind": kind, "title": n.get("title") or n["id"],
             "file": n.get("file"), "line": _line(n)}
        if kind == "route":
            d["method"], d["path"] = _route(n) or ("", n.get("title") or "")
        return d

    def first_rt(kind):
        for n in nodes:
            if kinds[n["id"]] == kind:
                return n.get("runtime") or ""
        return ""

    screens = [item(n, "screen") for n in nodes if kinds[n["id"]] == "screen"]
    routes = [item(n, "route") for n in nodes if kinds[n["id"]] == "route"]
    jobs = [item(n, "job") for n in nodes if kinds[n["id"]] == "job"]
    mod_items = [{"id": m["id"], "kind": "module", "title": m["name"], "file": m["file"]} for m in modules]
    # tables ordered by first writer, then first reader, then name
    first = {}
    for i, r in enumerate(rels):
        if r["kind"] in ("writes", "reads"):
            first.setdefault(r["to"], (r["kind"] != "writes", i))
    table_items = [{"id": "table:" + t, "kind": "table", "title": t}
                   for t in sorted(tables, key=lambda t: (first["table:" + t], t))]

    exts = {m["file"].rsplit(".", 1)[-1] for m in modules if "." in m["file"]}
    lang = next((_LANG["." + x] for x in sorted(exts) if "." + x in _LANG), "")
    db_key = "neon" if "neon" in runtimes else ""
    layers_raw = {
        "Screen": (screens, "Browser" if screens else "", first_rt("screen")),
        "API": (routes, _label(first_rt("route")), first_rt("route")),
        "Backend": (mod_items, lang, ""),
        "Database": (table_items, _label(db_key) if db_key else ("Database" if table_items else ""), db_key),
        "Worker": (jobs, _label(first_rt("job")), first_rt("job")),
    }
    layers = [{"id": name.lower(), "name": name, "runtime": rt, "runtime_desc": rt_desc(key), "items": items}
              for name in LAYER_ORDER
              for items, rt, key in [layers_raw[name]] if items]

    return {"slug": graph.get("slug"), "title": graph.get("title"),
            "layers": layers, "modules": modules, "relations": rels}
