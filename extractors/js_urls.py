"""Small string-aware JavaScript scanner for the frontend adapter (LK-13, #292).

Regex and bracket matching only: the scripts are never run. It does three
things the old single regex could not:

* resolve an address that is joined from literals, template strings and
  constants declared in the same script;
* find wrappers around fetch by what they do (a function whose parameter flows
  into the address of a fetch call), not by name;
* give every piece a position, so callers can report a line.
"""
import re

_IDENT = re.compile(r"^[A-Za-z_$][\w$]*$")
_NUM = re.compile(r"^\d+(\.\d+)?$")
OPEN, CLOSE = "([{", ")]}"
_NOT_FUNCS = {"if", "for", "while", "switch", "catch", "function", "return", "with"}


_STR_END = {q: re.compile(r"[\\\n" + q + r"]") for q in "'\""}


def string_end(text: str, i: int) -> int:
    """Index just past the string/template literal that opens at text[i]."""
    q = text[i]
    n = len(text)
    if q != "`":
        rx, j = _STR_END[q], i + 1
        while True:
            m = rx.search(text, j)
            if not m:
                return n
            c = m.group(0)
            if c == "\\":
                j = m.start() + 2
            elif c == "\n":
                return m.start()  # unterminated: stop at the line end
            else:
                return m.end()
    j = i + 1
    while j < n:
        c = text[j]
        if c == "\\":
            j += 2
            continue
        if c == "$" and text.startswith("${", j):
            j = match_close(text, j + 1) + 1
            if j <= 0:
                return n
            continue
        if c == q:
            return j + 1
        j += 1
    return n


_TOKEN = re.compile(r"""//[^\n]*|/\*.*?\*/|["'`]""", re.S)


def mask_comments(text: str) -> str:
    """Blank out comments, keeping every offset and newline in place."""
    out, last, i, n = [], 0, 0, len(text)
    while True:
        m = _TOKEN.search(text, i)
        if not m:
            break
        tok = m.group(0)
        if tok in "'\"`":
            i = string_end(text, m.start())
            continue
        out.append(text[last:m.start()])
        out.append(re.sub(r"[^\n]", " ", tok))
        last = i = m.end()
    out.append(text[last:])
    return "".join(out)


_BRACKET = re.compile(r"""[()\[\]{}"'`]""")


def match_close(text: str, i: int) -> int:
    """Index of the bracket closing the one at text[i]; -1 if unbalanced."""
    depth, j = 0, i
    search = _BRACKET.search
    while True:
        m = search(text, j)
        if not m:
            return -1
        c = m.group(0)
        if c in "'\"`":
            j = string_end(text, m.start())
            continue
        if c in OPEN:
            depth += 1
        else:
            depth -= 1
            if depth == 0:
                return m.start()
        j = m.end()


def split_top(text: str, sep: str) -> list:
    """[(start, end)] of the pieces of text split on top-level `sep`."""
    out, depth, start, j, n = [], 0, 0, 0, len(text)
    while j < n:
        c = text[j]
        if c in "'\"`":
            j = string_end(text, j)
            continue
        if c in OPEN:
            depth += 1
        elif c in CLOSE:
            depth -= 1
        elif c == sep and depth == 0:
            out.append((start, j))
            start = j + 1
        j += 1
    out.append((start, n))
    return out


def call_args(text: str, open_idx: int):
    """Arguments of the call whose '(' is text[open_idx]: ([(start, end)], close)."""
    close = match_close(text, open_idx)
    if close < 0:
        return [], -1
    inner = text[open_idx + 1:close]
    if not inner.strip():
        return [], close
    return [(open_idx + 1 + a, open_idx + 1 + b) for a, b in split_top(inner, ",")], close


def line_of(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


# ---------------------------------------------------------------- functions

class Func:
    __slots__ = ("name", "params", "start", "end")

    def __init__(self, name, params, start, end):
        self.name, self.params, self.start, self.end = name, params, start, end


def _params(text: str) -> list:
    out = []
    for a, b in split_top(text, ","):
        p = text[a:b].strip()
        p = p.split("=", 1)[0].strip().lstrip(".").strip()
        out.append(p if _IDENT.match(p) else "")
    return out


_FUNC_A = re.compile(r"\bfunction\b\s*\*?\s*([A-Za-z_$][\w$]*)?\s*\(")
_ASSIGNED = re.compile(r"([A-Za-z_$][\w$.]*)\s*[=:]\s*(?:async\s+)?$")
_ARROW = re.compile(r"\b(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*(?:async\s*)?"
                    r"(?:\(([^()]*)\)|([A-Za-z_$][\w$]*))\s*=>")
_METHOD = re.compile(r"^[ \t]*(?:async\s+)?([A-Za-z_$][\w$]*)\s*\(([^()]*)\)\s*\{", re.M)


def find_functions(text: str) -> list:
    """Named and anonymous functions with their parameter names and body span."""
    found, seen = [], set()

    def add(name, params, body_start, body_end):
        if body_start in seen or body_end < 0:
            return
        seen.add(body_start)
        found.append(Func(name or "", params, body_start, body_end))

    for m in _FUNC_A.finditer(text):
        po = m.end() - 1
        pc = match_close(text, po)
        if pc < 0:
            continue
        k = pc + 1
        while k < len(text) and text[k] in " \t\r\n":
            k += 1
        if k < len(text) and text[k] == "{":
            name = m.group(1)
            if not name:  # `name = function(`, `obj.name: function(`
                am = _ASSIGNED.search(text, max(0, m.start() - 80), m.start())
                name = am.group(1).split(".")[-1] if am else ""
            add(name, _params(text[po + 1:pc]), k, match_close(text, k))
    for m in _ARROW.finditer(text):
        params = _params(m.group(2)) if m.group(2) is not None else [m.group(3)]
        k = m.end()
        while k < len(text) and text[k] in " \t\r\n":
            k += 1
        if k < len(text) and text[k] == "{":
            add(m.group(1), params, k, match_close(text, k))
        else:  # expression body: runs to the end of the statement
            e = k
            while e < len(text) and text[e] not in ";\n":
                if text[e] in OPEN:
                    c = match_close(text, e)
                    e = c if c > 0 else len(text)
                elif text[e] in "'\"`":
                    e = string_end(text, e) - 1
                e += 1
            add(m.group(1), params, k, e)
    for m in _METHOD.finditer(text):
        if m.group(1) in _NOT_FUNCS:
            continue
        k = m.end() - 1
        add(m.group(1), _params(m.group(2)), k, match_close(text, k))
    found.sort(key=lambda f: f.start)
    return found


def enclosing_name(funcs: list, pos: int) -> str:
    """Name of the innermost named function whose body holds `pos`."""
    best = None
    for f in funcs:
        if f.start <= pos <= f.end and f.name and (best is None or f.start >= best.start):
            best = f
    return best.name if best else ""


# ------------------------------------------------------- constants and values

class Decl:
    __slots__ = ("name", "pos", "expr")

    def __init__(self, name, pos, expr):
        self.name, self.pos, self.expr = name, pos, expr


_DECL = re.compile(r"\b(?:const|let|var)\s+")
_DECLARATOR = re.compile(r"\s*([A-Za-z_$][\w$]*)\s*=(?!=)")


def find_decls(text: str) -> list:
    """Every `const|let|var a = expr, b = expr` declarator in the script."""
    out = []
    for m in _DECL.finditer(text):
        j, n = m.end(), len(text)
        while j < n:
            dm = _DECLARATOR.match(text, j)
            if not dm:
                break
            e, depth = dm.end(), 0
            while e < n:
                c = text[e]
                if c in "'\"`":
                    e = string_end(text, e)
                    continue
                if c in OPEN:
                    depth += 1
                elif c in CLOSE:
                    if depth == 0:
                        break
                    depth -= 1
                elif depth == 0 and c in ",;":
                    break
                elif depth == 0 and c == "\n":
                    k = e
                    while k < n and text[k] in " \t\r\n":
                        k += 1
                    if not (k < n and text[k] in "+.?:|&,"):
                        break
                e += 1
            out.append(Decl(dm.group(1), dm.start(1), text[dm.end():e].strip()))
            if e < n and text[e] == ",":
                j = e + 1
            else:
                break
    return out


class Scope:
    """Constants and function spans of one script, for resolving a name at a position."""

    def __init__(self, text: str):
        self.text = text
        self.funcs = find_functions(text)
        self.decls = find_decls(text)
        self._by_name = {}
        for d in self.decls:
            self._by_name.setdefault(d.name, []).append(d)
        self._inner_cache = {}

    def _inner(self, pos):
        """Functions whose body holds `pos`, innermost first (cached per position)."""
        hit = self._inner_cache.get(pos)
        if hit is None:
            hit = sorted((f for f in self.funcs if f.start <= pos <= f.end),
                         key=lambda f: -f.start)
            if len(self._inner_cache) < 50000:
                self._inner_cache[pos] = hit
        return hit

    def lookup(self, name: str, pos: int):
        cands = self._by_name.get(name)
        if not cands:
            return None
        chain = self._inner(pos)
        best = None
        for d in cands:
            if d.pos >= pos:
                break
            sc = self._inner(d.pos)
            sc = sc[0] if sc else None
            if sc is not None and not (sc.start <= pos <= sc.end):
                continue
            if any(name in f.params for f in chain if sc is None or f.start > sc.start):
                continue  # a parameter of an inner function shadows it
            best = d
        return best

    def is_param(self, name: str, pos: int) -> int:
        """Parameter index of `name` in the innermost function that declares it, else -1."""
        for f in self._inner(pos):
            if name in f.params:
                return f.params.index(name)
        return -1


def _unquote(lit: str) -> str:
    return re.sub(r"\\(.)", r"\1", lit[1:-1])


def evaluate(expr: str, scope: Scope, pos: int, depth: int = 0):
    """Join an address expression. Returns (text, unknown) where every piece the
    script does not define is written as `{}` and listed in `unknown`."""
    expr = expr.strip()
    unknown = []
    if not expr:
        return "{}", [""]
    parts = []
    for a, b in split_top(expr, "+"):
        term = expr[a:b].strip()
        if not term:
            continue
        if term[0] in "'\"" and string_end(term, 0) == len(term):
            parts.append(_unquote(term))
        elif term[0] == "`" and string_end(term, 0) == len(term):
            parts.append(_template(term, scope, pos, depth, unknown))
        elif term[0] == "(" and match_close(term, 0) == len(term) - 1:
            t, u = evaluate(term[1:-1], scope, pos, depth + 1)
            parts.append(t)
            unknown += u
        elif _NUM.match(term):
            parts.append(term)
        elif _IDENT.match(term) and depth < 6 and scope.lookup(term, pos):
            d = scope.lookup(term, pos)
            t, u = evaluate(d.expr, scope, d.pos, depth + 1)
            parts.append(t)
            unknown += u
        else:
            parts.append("{}")
            unknown.append(term)
    return "".join(parts), unknown


def _template(term: str, scope: Scope, pos: int, depth: int, unknown: list) -> str:
    out, j, n = [], 1, len(term) - 1
    while j < n:
        if term.startswith("${", j):
            c = match_close(term, j + 1)
            if c < 0:
                break
            t, u = evaluate(term[j + 2:c], scope, pos, depth + 1)
            out.append(t)
            unknown += u
            j = c + 1
        elif term[j] == "\\" and j + 1 < n:
            out.append(term[j + 1])
            j += 2
        else:
            out.append(term[j])
            j += 1
    return "".join(out)


# ------------------------------------------------------------------ wrappers

_CALL = re.compile(r"(?<![\w$.])([A-Za-z_$][\w$]*)\s*\(")
_METHOD_OPT = re.compile(r"""\bmethod\s*:\s*(?:([`"'])([A-Za-z]+)\1|([A-Za-z_$][\w$]*))""")


class Wrapper:
    """A function that passes one of its parameters on as the address of a fetch."""
    __slots__ = ("name", "url_param", "prefix", "method", "method_param")

    def __init__(self, name, url_param, prefix, method, method_param):
        self.name, self.url_param, self.prefix = name, url_param, prefix
        self.method, self.method_param = method, method_param


def _flows(expr: str, scope: Scope, pos: int, func: Func):
    """If `expr` is `prefix + <param> + ...`, return (param index, prefix text)."""
    prefix, idx = "", None
    for a, b in split_top(expr, "+"):
        term = expr[a:b].strip()
        if idx is None and term in func.params and term and scope.lookup(term, pos) is None:
            idx = func.params.index(term)
        elif idx is None:
            t, _ = evaluate(term, scope, pos)
            prefix += t
    return (idx, prefix) if idx is not None else None


def find_wrappers(sources: list, known=None) -> dict:
    """{name: Wrapper} over [(rel, masked_text, Scope)], found from what the
    function does. Wrappers of wrappers are followed a few rounds."""
    wrappers = dict(known or {})
    for _ in range(4):
        grew = False
        for rel, text, scope in sources:
            for f in scope.funcs:
                if not f.name or f.name in wrappers or not any(f.params):
                    continue
                names = ["fetch"] + sorted(wrappers)
                rx = re.compile(r"(?<![\w$.])(?:[A-Za-z_$][\w$]*\s*\.\s*)?(" + "|".join(map(re.escape, names)) + r")\s*\(")
                for m in rx.finditer(text, f.start, f.end):
                    callee = m.group(1)
                    open_idx = m.end() - 1
                    base = wrappers.get(callee)
                    ui = base.url_param if base else 0
                    args, close = call_args(text, open_idx)
                    if close < 0 or len(args) <= ui:
                        continue
                    flow = _flows(text[args[ui][0]:args[ui][1]], scope, open_idx, f)
                    if not flow:
                        continue
                    prefix = (base.prefix if base else "") + flow[1]
                    method = base.method if base else "GET"
                    mparam = base.method_param if base else None
                    mm = _METHOD_OPT.search(text[open_idx:close + 1])
                    if mm and mm.group(2):
                        method = mm.group(2).upper()
                    elif mm and mm.group(3) in f.params:
                        mparam = f.params.index(mm.group(3))
                    wrappers[f.name] = Wrapper(f.name, flow[0], prefix, method, mparam)
                    grew = True
                    break
        if not grew:
            break
    return wrappers


def wrapper_calls(text: str, scope: Scope, wrappers: dict):
    """Yield (wrapper, call_pos, args[(start, end)], close) for calls to a wrapper."""
    if not wrappers:
        return
    for m in _CALL.finditer(text):
        w = wrappers.get(m.group(1))
        if not w:
            continue
        before = text[max(0, m.start() - 9):m.start()]
        if re.search(r"\bfunction\s*\*?\s*$", before):
            continue  # the definition itself
        args, close = call_args(text, m.end() - 1)
        if close < 0:
            continue
        yield w, m.start(), args, close


def fetch_sites(text: str):
    """Yield (pos, args, close) for direct `fetch(` calls."""
    # `fetch(` and `win.fetch(` / `window.fetch(` / `self.fetch(`: a receiver that is
    # just an identifier still goes to the network (the old extractor matched it too)
    for m in re.finditer(r"(?<![\w$])(?:[A-Za-z_$][\w$]*\s*\.\s*)?fetch\s*\(", text):
        args, close = call_args(text, m.end() - 1)
        if close >= 0 and args:
            yield m.start(), args, close
