"""Frontend adapter: pages -> scripts -> /api fetch calls, joined to backend routes."""
import os
import re
from pathlib import Path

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


class FrontendAdapter(Adapter):
    name = "frontend"
    uses_index = True

    def detect(self, repo_path):
        return any(True for _ in self._pages(Path(repo_path)))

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

        screens, unmatched = [], []
        for page in self._pages(repo):
            prel = page.relative_to(repo).as_posix()
            html = page.read_text(errors="replace")
            sources = []  # (rel, text)
            scripts = []
            for src in _SCRIPT_SRC.findall(html):
                rel = self._resolve(repo, page, src)
                scripts.append(rel or src)
                if rel:
                    sources.append((rel, (repo / rel).read_text(errors="replace")))
            for body in _INLINE.findall(html):
                sources.append((prel, body))
            calls, api_routes, handlers = [], [], []
            for rel, text in sources:
                for c in fetch_calls(text):
                    c["file"] = rel
                    matches = by_path.get(c["path"], [])
                    exact = [r for r in matches if r["method"] in (c["method"], "ANY")]
                    hit = (exact or matches)[:1]
                    entry = {"path": c["path"], "method": c["method"],
                             "function": c["function"], "file": rel, "line": c["line"]}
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
            screens.append({"screen": prel, "scripts": scripts,
                            "api_calls": calls, "api_routes": api_routes,
                            "handlers": handlers})
        return {"screens": screens, "unmatched_calls": unmatched}
