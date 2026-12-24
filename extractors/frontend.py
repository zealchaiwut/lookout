"""Frontend adapter: pages -> scripts -> /api fetch calls, joined to backend routes."""
import os
import re
from pathlib import Path

from extractors import js_urls as ju
from extractors.base import Adapter
from extractors.profile import _SKIP_DIRS, is_skipped_dir

_SCRIPT_SRC = re.compile(r"<script\b[^>]*\bsrc\s*=\s*[\"']([^\"']+)[\"']", re.I)
_INLINE = re.compile(r"<script\b(?![^>]*\bsrc\s*=)[^>]*>(.*?)</script>", re.I | re.S)
_FETCH = re.compile(r"""\bfetch\s*\(\s*(?:`([^`]*)`|"([^"]*)"|'([^']*)')""")
_FUNC_DEFS = [
    re.compile(r"\bfunction\s*\*?\s*([A-Za-z_$][\w$]*)\s*\("),
    re.compile(r"\b(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*(?:async\s*)?"
               r"(?:function\b|\([^)]*\)\s*=>|[A-Za-z_$][\w$]*\s*=>)"),
    re.compile(r"^\s*(?:async\s+)?([A-Za-z_$][\w$]*)\s*\([^)]*\)\s*\{", re.M),
]
_NOT_FUNCS = {"if", "for", "while", "switch", "catch", "function", "return"}
_METHOD = re.compile(r"""method\s*:\s*[`"']([A-Za-z]+)[`"']""")
_PARAM = re.compile(r"\$\{[^}]*\}|\{[^}]*\}|:[A-Za-z_]\w*|<[^>]*>")


def _is_mockup(name: str) -> bool:
    """Old design mockups are not screens of the live app (#288)."""
    return bool(re.search(r"mock-?ups?\b|\bwireframes?\b", name.lower()))


def norm_path(p: str) -> str:
    p = p.split("?")[0].split("#")[0]
    i = p.find("/api")
    if i > 0:
        p = p[i:]
    p = _PARAM.sub("{}", p)
    if len(p) > 1:
        p = p.rstrip("/")
    return p


def _enclosing(text, pos):
    best, best_pos = None, -1
    for rx in _FUNC_DEFS:
        for m in rx.finditer(text, 0, pos):
            if m.group(1) not in _NOT_FUNCS and m.start() > best_pos:
                best, best_pos = m.group(1), m.start()
    return best


def fetch_calls(text):
    out = []
    for m in _FETCH.finditer(text):
        url = next(g for g in m.groups() if g is not None)
        if "/api" not in url:
            continue
        window = text[m.end():m.end() + 200]
        close = window.find(")")
        mm = _METHOD.search(window if close < 0 else window[:close + 1]) \
            or _METHOD.search(window[:120])
        out.append({"url": url, "path": norm_path(url),
                    "method": mm.group(1).upper() if mm else "GET",
                    "function": _enclosing(text, m.start()) or "<top-level>",
                    "line": text.count("\n", 0, m.start()) + 1})
    return out


def _method_of(text, close_from, close_to):
    mm = ju._METHOD_OPT.search(text[close_from:close_to])
    return mm.group(2).upper() if mm and mm.group(2) else None


def _is_passthrough(scope, wrappers, pos, expr):
    """True for the fetch inside a wrapper that sends on one of its own
    parameters, when the wrapper adds no address of its own: the calls to the
    wrapper are what link to a route. A wrapper with a fixed `/api/...` prefix
    (``fetch("/api/x/" + id)``) is a call in its own right and is kept."""
    f = next((f for f in sorted(scope.funcs, key=lambda f: -f.start)
              if f.start <= pos <= f.end and f.name), None)
    if not f or f.name not in wrappers or "/api" in wrappers[f.name].prefix:
        return False
    names = set(re.findall(r"[A-Za-z_$][\w$]*", expr))
    return any(p and p in names for p in f.params)


def script_calls(text, scope, wrappers):
    """API calls in one script: direct fetch calls and calls through a wrapper.

    Each call has path/method/function/line; `via` names the wrapper; `unsure`
    gives the reason when the address could not be worked out. Nothing is
    guessed: an address that stays unknown is returned marked, not dropped.
    """
    out = []

    def add(pos, close, expr, method, via=None, prefix=""):
        url, unknown = ju.evaluate(expr, scope, pos)
        url = prefix + url
        base = {"function": ju.enclosing_name(scope.funcs, pos) or _enclosing(text, pos) or "<top-level>",
                "line": ju.line_of(text, pos), "method": method}
        if via:
            base["via"] = via
        if "/api" in url:
            out.append({**base, "url": url, "path": norm_path(url)})
        elif re.match(r"^(https?:)?//", url) or (url.strip("{}/") and not unknown):
            return  # a plain non-API address (external or a static file)
        else:
            what = ", ".join(sorted({u or "an empty argument" for u in unknown}))
            out.append({**base, "url": url, "path": "",
                        "unsure": f"address not known from the script: {what}"})

    for pos, args, close in ju.fetch_sites(text):
        expr = text[args[0][0]:args[0][1]]
        if _is_passthrough(scope, wrappers, pos, expr):
            continue
        add(pos, close, expr, _method_of(text, args[0][1], close + 1) or "GET")
    for w, pos, args, close in ju.wrapper_calls(text, scope, wrappers):
        if len(args) <= w.url_param:
            continue
        method = w.method
        if w.method_param is not None and len(args) > w.method_param:
            lit = text[args[w.method_param][0]:args[w.method_param][1]].strip()
            if len(lit) > 2 and lit[0] in "'\"`" and lit[-1] == lit[0] and lit[1:-1].isalpha():
                method = lit[1:-1].upper()
        method = _method_of(text, pos, close + 1) or method
        if _is_passthrough(scope, wrappers, pos, text[args[w.url_param][0]:args[w.url_param][1]]):
            continue  # a wrapper calling another wrapper with its own parameter
        add(pos, close, text[args[w.url_param][0]:args[w.url_param][1]], method, w.name, w.prefix)
    out.sort(key=lambda c: c["line"])
    return out


class FrontendAdapter(Adapter):
    name = "frontend"
    uses_index = True

    def detect(self, repo_path):
        repo = Path(repo_path)
        return any(True for _ in self._pages(repo)) or any(True for _ in self._py_pages(repo))

    @staticmethod
    def _pages(repo):
        for root, dirs, files in os.walk(repo):
            dirs[:] = sorted(d for d in dirs if not is_skipped_dir(d))
            if any(_is_mockup(d) for d in Path(root).relative_to(repo).parts):
                continue
            for f in sorted(files):
                if f.endswith((".html", ".htm")) and not _is_mockup(f):
                    yield Path(root) / f

    @staticmethod
    def _py_pages(repo):
        for root, dirs, files in os.walk(repo):
            dirs[:] = sorted(d for d in dirs if not is_skipped_dir(d))
            if any(d in ("tests", "test") or _is_mockup(d) for d in Path(root).relative_to(repo).parts):
                continue
            for f in sorted(files):
                if f.endswith(".py") and not f.startswith("test_") and f != "conftest.py":
                    p = Path(root) / f
                    try:
                        if "<script" in p.read_text(errors="replace"):
                            yield p
                    except OSError:
                        continue

    @staticmethod
    def _resolve(repo, page, src):
        if re.match(r"^(https?:)?//", src):
            return None
        src = src.split("?")[0]
        cand = (repo / src.lstrip("/")) if src.startswith("/") else (page.parent / src)
        if not cand.is_file():
            # root-relative ("/js/x.js") or served-from-another-dir ("js/x.js"
            # in frontend/pages/ but the file lives in frontend/js/): match by suffix
            tail = src.lstrip("/")
            cand = next((c for c in sorted(repo.rglob(Path(src).name))
                         if c.is_file() and not any(is_skipped_dir(x) for x in c.parts)
                         and c.as_posix().endswith("/" + tail)), cand)
        try:
            return cand.relative_to(repo).as_posix() if cand.is_file() else None
        except ValueError:
            return None

    def extract(self, repo_path, index=None):
        repo = Path(repo_path)
        routes = ((index or {}).get("python") or {}).get("routes") or []
        by_path = {}
        for r in routes:
            by_path.setdefault(norm_path(r["path"]), []).append(r)

        parsed = {}  # rel -> (masked text, Scope); a script shared by pages is read once

        def load(rel, text):
            if rel not in parsed:
                m = ju.mask_comments(text)
                parsed[rel] = (m, ju.Scope(m))
            return parsed[rel]

        screens, unmatched, unsure = [], [], []

        def build(prel, script_rels, inline, extra=None):
            sources, scripts = [], []
            for src, rel in script_rels:
                scripts.append(rel or src)
                if rel:
                    sources.append((rel, *load(rel, (repo / rel).read_text(errors="replace"))))
            for i, body in enumerate(inline):
                sources.append((prel, *load(f"{prel}#{i}", body)))
            wrappers = ju.find_wrappers(sources)
            calls, api_routes, handlers = [], [], []
            for rel, text, scope in sources:
                for c in script_calls(text, scope, wrappers):
                    c["file"] = rel
                    entry = {"path": c["path"], "method": c["method"],
                             "function": c["function"], "file": rel, "line": c["line"]}
                    if c.get("via"):
                        entry["via"] = c["via"]
                    if c.get("unsure"):
                        entry["unsure"] = c["unsure"]
                        entry["route"] = None
                        calls.append(entry)
                        unsure.append({**entry, "screen": prel})
                        continue
                    matches = by_path.get(c["path"], [])
                    exact = [r for r in matches if r["method"] in (c["method"], "ANY")]
                    hit = (exact or matches)[:1]
                    if hit:
                        r = hit[0]
                        entry["route"] = {"method": r["method"], "path": r["path"],
                                          "handler": r["handler"], "file": r["file"]}
                        if c["path"] not in api_routes:
                            api_routes.append(c["path"])
                        h = f'{r["file"]}::{r["handler"]}'
                        if h not in handlers:
                            handlers.append(h)
                        calls.append(entry)
                    else:
                        unmatched.append({**entry, "screen": prel})
                        calls.append({**entry, "route": None})
            screen = {"screen": prel, "scripts": scripts, "api_calls": calls,
                      "api_routes": api_routes, "handlers": handlers}
            screen.update(extra or {})
            return screen

        served = set()
        for page in self._pages(repo):
            prel = page.relative_to(repo).as_posix()
            html = page.read_text(errors="replace")
            srcs = [(src, self._resolve(repo, page, src)) for src in _SCRIPT_SRC.findall(html)]
            served.update(rel for _, rel in srcs if rel)
            screens.append(build(prel, srcs, _INLINE.findall(html)))

        # Pages rendered by Python (a string with <script src=...>), when no .html
        # page loads the script: one screen per script that calls the API.
        for pyfile in self._py_pages(repo):
            prel = pyfile.relative_to(repo).as_posix()
            text = pyfile.read_text(errors="replace")
            for m in _SCRIPT_SRC.finditer(text):
                rel = self._resolve(repo, pyfile, m.group(1))
                if not rel or rel in served or not rel.endswith(".js"):
                    continue
                served.add(rel)
                sc = build(rel, [(m.group(1), rel)], [],
                           {"rendered_by": prel, "rendered_line": text.count("\n", 0, m.start()) + 1})
                if sc["api_calls"]:
                    screens.append(sc)
        return {"screens": screens, "unmatched_calls": unmatched,
                "unsure_calls": unsure}
