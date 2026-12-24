"""Python adapter: static ``ast`` analysis only; target code is never imported."""
import ast
import os
import re
import sys
from pathlib import Path

from extractors.base import Adapter
from extractors.profile import _SKIP_DIRS, is_skipped_dir

_HTTP_METHODS = {"get", "post", "put", "delete", "patch", "options", "head"}
_LLM_PACKAGES = {"anthropic", "openai", "groq", "cerebras"}
_LLM_HOSTS = ("api.anthropic.com", "api.openai.com", "api.groq.com",
              "api.cerebras.ai", "generativelanguage.googleapis.com",
              "openrouter.ai", "api.mistral.ai")
_LLM_WRAPPERS = {"complete_structured", "get_or_generate"}
_STDLIB = set(getattr(sys, "stdlib_module_names", ()))


def _is_test(rel: str) -> bool:
    p = Path(rel)
    return ("tests" in p.parts or "test" in p.parts
            or p.name.startswith("test_") or p.name.endswith("_test.py")
            or p.name == "conftest.py")


def _dotted(node):
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Call):
        return _dotted_call(node, parts)
    if isinstance(node, ast.Name):
        parts.append(node.id)
        return ".".join(reversed(parts))
    return None


def _dotted_call(call, parts):
    """Continue a dotted chain through a call: ``a.B().c.d`` -> ``a.B.c.d``."""
    inner = _dotted(call.func)
    if inner is None:
        return None
    return ".".join([inner] + list(reversed(parts)))


def _jsonable(v):
    """Make a literal JSON-safe: sets sorted, tuples/bytes/keys stringified."""
    if isinstance(v, dict):
        return {k if isinstance(k, str) else str(k): _jsonable(x)
                for k, x in v.items()}
    if isinstance(v, (set, frozenset)):
        return sorted((_jsonable(x) for x in v), key=repr)
    if isinstance(v, (list, tuple)):
        return [_jsonable(x) for x in v]
    if isinstance(v, bytes):
        return v.decode("utf-8", "replace")
    if isinstance(v, complex):
        return str(v)
    return v


def _literal(node):
    try:
        return _jsonable(ast.literal_eval(node))
    except Exception:
        return None


# A statement, not a sentence: each verb must be followed by the word that real SQL puts next.
_SQL_START = re.compile(
    r"^\s*\(?\s*(?:select\s+(?:distinct\s+)?(?:[\w.*\"`(]|\{\})[^;]*?\bfrom\s+[\w\"`\[{]"
    r"|insert\s+(?:or\s+\w+\s+)?into\s+[\w\"`\[{]"
    r"|update\s+[\w\"`\[{][^;]*?\bset\b"
    r"|delete\s+from\s+[\w\"`\[{]"
    r"|replace\s+into\s+[\w\"`\[{]"
    r"|with\s+\w+(?:\s*\([^)]*\))?\s+as\s*\("
    r"|merge\s+into\s+[\w\"`\[{])", re.I | re.S)
_SQL_TABLE = re.compile(
    r"(?<![\w.])(delete\s+from|insert\s+(?:or\s+\w+\s+)?into|replace\s+into|merge\s+into"
    r"|(?<!for\s)update|from|join)\s+(\{\}|[\"`\[]?[A-Za-z_][\w.]*[\"`\]]?)", re.I)
_SQL_NOT_TABLE = {"set", "select", "values", "where", "lateral", "only", "unnest", "generate_series",
                  "json_each", "json_each_text", "jsonb_array_elements", "dual", "excluded",
                  "the", "a", "an", "this", "that", "it", "each", "every", "any", "all", "your", "our"}
_WRITE_VERBS = ("insert", "replace", "merge", "update", "delete")
_ORM_WRITE_CALLS = {"add", "add_all", "merge", "insert", "update", "delete", "bulk_save_objects",
                    "bulk_insert_mappings", "bulk_update_mappings"}
_ORM_WRITE_CHAIN = {"delete", "update"}
_ORM_READ_CALLS = {"query", "select", "get", "scalar", "scalars", "execute", "filter", "filter_by",
                   "join", "outerjoin", "count", "first", "all"}


def _sql_text(node):
    """The text of a string constant or f-string; every `{...}` becomes `{}`."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr):
        return "".join(v.value if isinstance(v, ast.Constant) and isinstance(v.value, str) else "{}"
                       for v in node.values)
    return None


def sql_tables(text: str):
    """[(table or None, access)] named in one SQL text; None = built at run time."""
    if not _SQL_START.match(text):
        return []
    out = []
    for m in _SQL_TABLE.finditer(text):
        verb, name = m.group(1).lower(), m.group(2)
        if name == "{}":
            tbl = None
        else:
            tbl = name.strip("\"`[]").split(".")[-1]
            if tbl.lower() in _SQL_NOT_TABLE:
                continue
        access = "write" if verb.split()[0] in _WRITE_VERBS else "read"
        out.append((tbl, access))
    return out


def _sql_link(put, unsure, rel, fn, line, tbl, access):
    if tbl is None:
        unsure.append({"function": f"{rel}::{fn}", "file": rel, "line": line, "access": access,
                       "reason": "table name is built at run time"})
    else:
        put(rel, fn, line, tbl, access, "sql")


def _strings(node):
    for n in ast.walk(node):
        if isinstance(n, ast.Constant) and isinstance(n.value, str):
            yield n.value


class PythonAdapter(Adapter):
    name = "python"

    def detect(self, repo_path):
        return any(True for _ in self._files(Path(repo_path)))

    @staticmethod
    def _files(repo):
        for root, dirs, files in os.walk(repo):
            dirs[:] = sorted(d for d in dirs if not is_skipped_dir(d))
            for f in sorted(files):
                if f.endswith(".py"):
                    yield Path(root) / f

    def extract(self, repo_path):
        repo = Path(repo_path)
        trees = {}
        for f in self._files(repo):
            rel = f.relative_to(repo).as_posix()
            try:
                trees[rel] = ast.parse(f.read_text(errors="replace"))
            except (SyntaxError, ValueError):
                continue
        modmap = {}  # dotted module name -> rel path
        for rel in trees:
            parts = list(Path(rel).with_suffix("").parts)
            if parts[-1] == "__init__":
                parts = parts[:-1]
            if parts:
                modmap[".".join(parts)] = rel
        self._modmap = modmap
        self._resolve_memo = {}
        self._defs = {rel: self._top_defs(t) for rel, t in trees.items()}

        modules, routes, models, consts, llm = {}, [], [], [], []
        fan = {}
        for rel, tree in trees.items():
            info = self._module(rel, tree)
            modules[rel] = info["module"]
            routes += info["routes"]
            models += info["models"]
            consts += info["constants"]
            llm += info["llm"]
            for sym in {c["resolved"] for c in info["module"]["calls"]
                        if c.get("resolved")}:
                tgt = sym.split("::")[0]
                if tgt != rel and not _is_test(rel):
                    fan.setdefault(sym, set()).add(rel)
        fan_in = {k: len(v) for k, v in sorted(fan.items())}
        ref_fan = {}
        for rel, info in modules.items():
            for r in info.get("refs") or []:
                tgt = r["resolved"].split("::")[0]
                if tgt != rel and not _is_test(rel):
                    ref_fan.setdefault(r["resolved"], set()).add(rel)
        for info in modules.values():
            for fn in info["functions"]:
                ref = f'{info["path"]}::{fn["name"]}'
                fn["fan_in"] = fan_in.get(ref, 0)
                if ref in ref_fan:
                    fn["ref_in"] = len(ref_fan[ref])
        links, unsure = self._table_links(trees, models)
        return {"python": {
            "modules": modules, "routes": routes, "models": models,
            "constants": consts, "llm_call_sites": llm, "fan_in": fan_in,
            "ref_fan_in": {k: len(v) for k, v in sorted(ref_fan.items())},
            "table_links": links, "table_unsure": unsure,
        }}

    @staticmethod
    def _table_links(trees, models):
        """Function -> table links from SQL strings and ORM models.

        Every link has file and line and says read or write. A table name that
        is built at run time is returned in `unsure` with the reason; it is
        never guessed and never dropped.
        """
        by_class = {}
        for m in models:
            by_class.setdefault(m["class"], set()).add(m["table"])
        links, unsure, seen = [], [], set()

        def put(rel, fn, line, table, access, via):
            key = (rel, fn, table, access, via)
            if key in seen:
                return
            seen.add(key)
            links.append({"function": f"{rel}::{fn}", "table": table, "access": access,
                          "via": via, "file": rel, "line": line})

        for rel, tree in trees.items():
            sql_consts = {}
            for n in tree.body:
                if isinstance(n, ast.Assign) and len(n.targets) == 1 \
                        and isinstance(n.targets[0], ast.Name):
                    t = _sql_text(n.value)
                    if t is not None and _SQL_START.match(t):
                        sql_consts[n.targets[0].id] = t
            for fnode in tree.body:
                if not isinstance(fnode, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    continue
                fn = fnode.name
                first, writes, queried = {}, set(), set()
                for n in ast.walk(fnode):  # one pass per function
                    if isinstance(n, ast.Name):
                        first.setdefault(n.id, n.lineno)
                        if n.id in sql_consts:
                            for tbl, access in sql_tables(sql_consts[n.id]):
                                _sql_link(put, unsure, rel, fn, n.lineno, tbl, access)
                    elif isinstance(n, (ast.Constant, ast.JoinedStr)):
                        text = _sql_text(n)
                        if text:
                            for tbl, access in sql_tables(text):
                                _sql_link(put, unsure, rel, fn, n.lineno, tbl, access)
                    elif isinstance(n, ast.Call):
                        tail = (_dotted(n.func) or "").split(".")[-1].lstrip("_")
                        names = {x.id for a in n.args for x in ast.walk(a) if isinstance(x, ast.Name)}
                        if tail in _ORM_WRITE_CALLS or tail.endswith("_insert"):
                            writes |= names
                        elif tail in _ORM_READ_CALLS:
                            queried |= names
                        if isinstance(n.func, ast.Attribute) and n.func.attr in _ORM_WRITE_CHAIN:
                            writes |= {x.id for x in ast.walk(n.func.value) if isinstance(x, ast.Name)}
                        if isinstance(n.func, ast.Name) and n.func.id in by_class:
                            writes.add(n.func.id)  # Model(...) builds a row
                    elif isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) \
                            and n.attr not in ("__table__", "__tablename__"):
                        queried.add(n.value.id)  # Model.column in a filter or select
                for cls in sorted(set(first) & set(by_class)):
                    tbls = sorted(by_class[cls])
                    for acc in (("write",) if cls in writes else ()) + (("read",) if cls in queried else ()):
                        if len(tbls) == 1:
                            put(rel, fn, first[cls], tbls[0], acc, "orm")
                        else:
                            unsure.append({"function": f"{rel}::{fn}", "file": rel, "line": first[cls],
                                           "access": acc,
                                           "reason": f"model {cls} is defined for more than one table: "
                                                     + ", ".join(tbls)})
        links.sort(key=lambda l: (l["function"], l["table"], l["access"], l["line"]))
        return links, unsure

    @staticmethod
    def _top_defs(tree):
        return {n.name for n in tree.body
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef,
                                  ast.ClassDef))}

    def _resolve_module(self, name):
        """Map an imported dotted name to an in-repo module path (suffix match).
        Memoised per extract() run: the module map does not change within it."""
        memo = self._resolve_memo
        if name not in memo:
            memo[name] = self._resolve_module_uncached(name)
        return memo[name]

    def _resolve_module_uncached(self, name):
        if name in self._modmap:
            return self._modmap[name]
        best = None
        for mod, rel in self._modmap.items():
            if mod.endswith("." + name) or name.endswith("." + mod):
                if best is None or len(mod) > len(best[0]):
                    best = (mod, rel)
        return best[1] if best else None

    def _module(self, rel, tree):
        # import tables
        names = {}   # local name -> ("sym", rel, symbol) | ("mod", rel) | ("ext", pkg)
        pkg_parts = list(Path(rel).parent.parts)
        for n in ast.walk(tree):
            if isinstance(n, ast.Import):
                for a in n.names:
                    local = a.asname or a.name.split(".")[0]
                    full = a.name if a.asname else a.name.split(".")[0]
                    r = self._resolve_module(full)
                    names[local] = ("mod", r) if r else ("ext", a.name.split(".")[0])
            elif isinstance(n, ast.ImportFrom):
                base = n.module or ""
                if n.level:
                    up = pkg_parts[:len(pkg_parts) - (n.level - 1)] if n.level > 1 else pkg_parts
                    base = ".".join(up + ([base] if base else []))
                r = self._resolve_module(base) if base else None
                for a in n.names:
                    local = a.asname or a.name
                    if r and a.name in self._defs.get(r, ()):
                        names[local] = ("sym", r, a.name)
                    elif self._resolve_module(f"{base}.{a.name}" if base else a.name):
                        names[local] = ("mod", self._resolve_module(
                            f"{base}.{a.name}" if base else a.name))
                    elif r:
                        names[local] = ("mod", r)
                    elif not n.level:
                        names[local] = ("ext", base.split(".")[0])
        local_defs = self._defs[rel]

        functions, classes, calls = [], [], []
        routes, models, consts, llm = [], [], [], []

        def end(n):
            return getattr(n, "end_lineno", n.lineno)

        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                functions.append({"name": node.name, "line": node.lineno,
                                  "end_line": end(node)})
                routes += self._routes(rel, node)
            elif isinstance(node, ast.ClassDef):
                classes.append({"name": node.name, "line": node.lineno,
                                "end_line": end(node)})
                m = self._model(rel, node)
                if m:
                    models.append(m)
            elif isinstance(node, (ast.Assign, ast.AnnAssign)):
                targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                for t in targets:
                    if isinstance(t, ast.Name) and node.value is not None:
                        v = _literal(node.value)
                        if v is not None or isinstance(node.value, ast.Constant):
                            consts.append({"name": t.id, "value": v,
                                           "file": rel, "line": node.lineno})

        refs = self._refs(tree, names, local_defs, rel)
        seen = set()
        for n in ast.walk(tree):
            if not isinstance(n, ast.Call):
                continue
            d = _dotted(n.func)
            if not d:
                continue
            head, _, rest = d.partition(".")
            rec = {"name": d, "line": n.lineno}
            ent = names.get(head)
            if ent and ent[0] == "ext":
                rec["external"] = ent[1]
            elif ent and ent[0] == "sym" and not rest:
                rec["resolved"] = f"{ent[1]}::{ent[2]}"
            elif ent and ent[0] == "mod" and rest and "." not in rest:
                if rest in self._defs.get(ent[1], ()):
                    rec["resolved"] = f"{ent[1]}::{rest}"
            elif not ent and not rest and head in local_defs:
                rec["resolved"] = f"{rel}::{head}"
            if "resolved" in rec or "external" in rec:
                key = (d, n.lineno)
                if key not in seen:
                    seen.add(key)
                    calls.append(rec)
            site = self._llm_site(rel, n, d, head, names)
            if site:
                llm.append(site)
        return {"module": {"path": rel, "functions": functions,
                           "classes": classes, "calls": calls, "refs": refs},
                "routes": routes, "models": models, "constants": consts,
                "llm": llm}

    def _refs(self, tree, names, local_defs, rel):
        """Functions passed as a value (``_call(ib.list_items, ...)``): recorded as
        references, apart from direct calls. Only a function defined in the
        repo counts; a bare name that is rebound locally is skipped."""
        called, decorators, calls = set(), set(), []
        for n in ast.walk(tree):
            if isinstance(n, ast.Call):
                called.add(id(n.func))
                calls.append(n)
            elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                decorators.update(id(d) for d in n.decorator_list)
        refs, seen = [], set()
        for n in calls:
            for a in list(n.args) + [k.value for k in n.keywords]:
                if isinstance(a, ast.Starred):
                    a = a.value
                if id(a) in called or id(a) in decorators:
                    continue
                d = _dotted(a) if isinstance(a, (ast.Name, ast.Attribute)) else None
                if not d:
                    continue
                head, _, rest = d.partition(".")
                ent = names.get(head)
                resolved = None
                if ent and ent[0] == "sym" and not rest:
                    resolved = f"{ent[1]}::{ent[2]}"
                elif ent and ent[0] == "mod" and rest and "." not in rest \
                        and rest in self._defs.get(ent[1], ()):
                    resolved = f"{ent[1]}::{rest}"
                elif not ent and not rest and head in local_defs:
                    resolved = f"{rel}::{head}"
                if resolved and (d, a.lineno) not in seen:
                    seen.add((d, a.lineno))
                    refs.append({"name": d, "line": a.lineno, "resolved": resolved,
                                 "kind": "reference"})
        return refs

    @staticmethod
    def _routes(rel, fn):
        out = []
        for dec in fn.decorator_list:
            if not isinstance(dec, ast.Call) or not isinstance(dec.func, ast.Attribute):
                continue
            method = dec.func.attr
            if method not in _HTTP_METHODS and method != "api_route":
                continue
            path = _literal(dec.args[0]) if dec.args else None
            if path is None:
                for kw in dec.keywords:
                    if kw.arg == "path":
                        path = _literal(kw.value)
            if not isinstance(path, str):
                continue
            out.append({"method": method.upper() if method != "api_route" else "ANY",
                        "path": path, "handler": fn.name, "file": rel,
                        "line": fn.lineno,
                        "router": _dotted(dec.func.value)})
        return out

    @staticmethod
    def _model(rel, cls):
        table, cols = None, []
        for n in cls.body:
            if isinstance(n, ast.Assign) and len(n.targets) == 1 \
                    and isinstance(n.targets[0], ast.Name):
                tname = n.targets[0].id
                if tname == "__tablename__":
                    table = _literal(n.value)
                elif isinstance(n.value, ast.Call) and (_dotted(n.value.func) or "").split(".")[-1] in ("Column", "mapped_column"):
                    cols.append(tname)
            elif isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name) \
                    and isinstance(n.value, ast.Call) \
                    and (_dotted(n.value.func) or "").split(".")[-1] in ("Column", "mapped_column"):
                cols.append(n.target.id)
        if table is None:
            return None
        out = {"class": cls.name, "table": table, "columns": cols,
               "file": rel, "line": cls.lineno}
        cons = PythonAdapter._constraints(cls)
        if cons:
            out["constraints"] = cons
        return out

    @staticmethod
    def _constraints(cls):
        """Unique/check constraints declared in ``__table_args__``."""
        out = []
        for n in cls.body:
            if isinstance(n, ast.Assign) and any(
                    isinstance(t, ast.Name) and t.id == "__table_args__" for t in n.targets) \
                    and isinstance(n.value, (ast.Tuple, ast.List)):
                for el in n.value.elts:
                    if not isinstance(el, ast.Call):
                        continue
                    kind = (_dotted(el.func) or "").split(".")[-1]
                    if kind not in ("UniqueConstraint", "PrimaryKeyConstraint"):
                        continue
                    name = next((_literal(k.value) for k in el.keywords if k.arg == "name"), None)
                    cols = [a.value for a in el.args
                            if isinstance(a, ast.Constant) and isinstance(a.value, str)]
                    out.append({"kind": "unique" if kind == "UniqueConstraint" else "primary key",
                                "name": name or "", "columns": cols, "line": el.lineno})
        return out

    @staticmethod
    def _llm_site(rel, call, d, head, names):
        ent = names.get(head)
        kind = None
        if ent and ent[0] == "ext" and ent[1] in _LLM_PACKAGES:
            kind = ent[1]
        elif d.endswith(("messages.create", "completions.create",
                         "messages.stream")):
            kind = "sdk"
        elif d.split(".")[-1] in _LLM_WRAPPERS:
            kind = "wrapper"
        else:
            tail = d.split(".")[-1]
            if tail in ("post", "request", "stream") and ent and ent[0] == "ext" \
                    and ent[1] in ("httpx", "requests", "aiohttp"):
                if any(h in s for s in _strings(call) for h in _LLM_HOSTS):
                    kind = "http"
        if not kind:
            return None
        model = None
        for kw in call.keywords:
            if kw.arg == "model":
                v = _literal(kw.value)
                if isinstance(v, str):
                    model = v
        return {"file": rel, "line": call.lineno, "call": d, "kind": kind,
                "model": model}
