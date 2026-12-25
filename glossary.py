"""glossary.py — per-project glossary (issue #294).

Terms come from the project's docs (spec pack and wiki pages), feature labels and headings.
Abbreviations and words used on several pages come first. A definition is taken from the docs
with a link to its source; when no doc defines a term, a sentence from the docs that uses it is
offered as a suggestion marked "not confirmed". The owner can confirm, edit or hide a term; that
choice is kept in vault/projects/<p>/glossary-state.json and survives a rebuild.

Pure and offline: reads vault files only. No model, GitHub or HTTP call.
"""
from __future__ import annotations

import json
import posixpath
import re
from pathlib import Path

from project_urls import project_url

STATE_NAME = "glossary-state.json"
ACTIONS = ("confirm", "edit", "hide", "show")
MAX_DEF = 280
NOT_CONFIRMED = "not confirmed"

_ABBR_STOP = set("""OK TODO FIXME README API URL URLS HTTP HTTPS JSON YAML HTML CSS SQL ID IDS UI UX
MD PR PRS CLI AND OR NOT THE FOR TBD NA N A I II III IV NOTE NOTES LLM MCP GET POST PUT DELETE
EOF PDF PNG JPG SVG UTF USA US UK AM PM""".split())
_ABBR = re.compile(r"\b[A-Z][A-Z0-9]{1,5}\b")
_BOLD = re.compile(r"^\s*(?:[-*+]|\d+\.)?\s*(?:\*\*|__)([^*_\n]{2,40}?)(?:\*\*|__)\s*[:—–-]+\s*(.{8,})$")
_ITEM = re.compile(r"^\s*[-*+]\s+`?([A-Za-z][\w ./-]{1,28}?)`?\s*(?::|—|–| - )\s+(.{8,})$")
_ROW = re.compile(r"^\|\s*`?([A-Za-z][\w ./-]{1,28}?)`?\s*\|\s*([^|]{8,}?)\s*\|")
_EXPAND = re.compile(r"\b([A-Z][A-Z0-9]{1,5})s?\s*\(([A-Za-z][^()]{3,60})\)")
_HEAD = re.compile(r"^(#{1,4})\s+(.*\S)")


def _slug(term: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", term.lower()).strip("-")


def _clean(text: str) -> str:
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"[`*_]", "", text).strip()
    if len(text) > MAX_DEF:
        text = text[:MAX_DEF].rsplit(" ", 1)[0] + "…"
    return text


def _sentence(text: str) -> str:
    text = _clean(text)
    m = re.match(r"(.+?[.!?])(\s|$)", text)
    return (m.group(1) if m else text)[:MAX_DEF]


def sources(vault: Path, project: str) -> list:
    """[(label, kind, text, href)] — docs, wiki pages and feature labels, in a stable order."""
    base = Path(vault) / "projects" / project
    out = []
    for sub, kind in (("spec", "spec"), ("wiki", "wiki")):
        d = base / sub
        for p in sorted(d.glob("*.md")) if d.is_dir() else []:
            try:
                text = p.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            href = project_url(project, "wiki", p.stem) if kind == "wiki" else ""
            out.append((f"{p.name}" if kind == "spec" else f"wiki/{p.stem}", kind, text, href))
    try:
        import features_page
        labels = [f.get("label") or f["id"] for f in features_page.visible(features_page.load(vault, project))]
    except Exception:
        labels = []
    if labels:
        out.append(("feature labels", "labels", "\n".join(f"- {x}" for x in labels), project_url(project, "features")))
    return out


def _scan_defs(label: str, kind: str, text: str, href: str, repo_url: str) -> list:
    """Definitions a doc states itself: (term, definition, source label, link)."""
    link = href or (f"{repo_url}/blob/HEAD/{label}" if repo_url and kind == "spec" else "")
    found = []
    in_fence = False
    heading, para = None, []

    def flush():
        if heading and para and len(heading.split()) <= 3:
            sent = _sentence(" ".join(para))
            own = re.match(re.escape(heading) + r"\s+(is|are|means|stands for)\b", sent, re.I)
            found.append((heading, sent, "defined" if own else "heading"))

    for line in text.splitlines():
        if line.strip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        h = _HEAD.match(line)
        if h:
            flush()
            heading, para = h.group(2).strip("` *"), []
            continue
        if not line.strip():
            if para:
                flush()
                heading = None
                para = []
            continue
        if heading and not line.lstrip().startswith(("|", "-", "*", ">", "#")):
            para.append(line.strip())
        for rx in (_BOLD, _ITEM, _ROW):
            m = rx.match(line)
            if m and not set(m.group(1)) <= set("-: "):
                found.append((_clean(m.group(1)), _sentence(m.group(2)), "defined"))
                break
        for m in _EXPAND.finditer(line):
            found.append((m.group(1), _clean(m.group(2)), "expansion"))
    flush()
    return [(t, d, label, link, how) for t, d, how in found if t and _prose(d)]


def _prose(text: str) -> bool:
    """A sentence a reader can use: at least 3 words, no type name, no commit line."""
    words = text.split()
    return (len(words) >= 3 and not text.startswith(("-", "|", "#")) and not re.search(r"\b[0-9a-f]{7,8}\b", text)
            and not re.fullmatch(r"[A-Z ()0-9,]+", text) and re.search(r"[a-z]{3}", text) is not None)


def _is_abbr(term: str) -> bool:
    return bool(re.fullmatch(r"[A-Z][A-Z0-9]{1,5}", term)) and term not in _ABBR_STOP


def load_state(vault: Path, project: str) -> dict:
    p = Path(vault) / "projects" / project / STATE_NAME
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def review(vault: Path, project: str, term: str, action: str, definition: str = "") -> dict:
    """Owner action on one term (confirm, edit, hide, show). Returns the term's saved state."""
    if action not in ACTIONS:
        raise ValueError(f"unknown action {action!r}")
    key = _slug(term)
    if not key:
        raise ValueError("empty term")
    state = load_state(vault, project)
    cur = dict(state.get(key) or {})
    definition = definition.strip()[:1000]
    if action == "edit":
        if not definition:
            raise ValueError("an edit needs a definition")
        cur.update(status="confirmed", definition=definition, hidden=False)
    elif action == "confirm":
        cur.update(status="confirmed", hidden=False)
    elif action == "hide":
        cur["hidden"] = True
    else:
        cur["hidden"] = False
    cur["term"] = term.strip()
    state[key] = cur
    dest = Path(vault) / "projects" / project / STATE_NAME
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=1, sort_keys=True), encoding="utf-8")
    tmp.replace(dest)
    return cur


def build(vault: Path, project: str, repo_url: str = "") -> list:
    """All terms, abbreviations and multi-page words first. Each term:
    {term, slug, definition, status (confirmed|documented|suggested), source, href, abbr, pages, hidden}."""
    srcs = sources(vault, project)
    defs: dict = {}
    for label, kind, text, href, in [(s[0], s[1], s[2], s[3]) for s in srcs]:
        for term, d, src, link, how in _scan_defs(label, kind, text, href, repo_url):
            rank = {"defined": 0, "expansion": 1, "heading": 2}[how]
            k = _slug(term)
            if k and (k not in defs or rank < defs[k][0]):
                defs[k] = (rank, term, d, src, link)
    cand: dict = {}  # slug -> display term
    for k, (_, term, *_rest) in defs.items():
        cand[k] = term
    for label, kind, text, href in srcs:
        for m in _ABBR.finditer(text):
            if _is_abbr(m.group(0)):
                cand.setdefault(_slug(m.group(0)), m.group(0))
    state = load_state(vault, project)
    out = []
    for k, term in cand.items():
        rx = re.compile(r"(?<![\w-])" + re.escape(term) + r"(?![\w-])", re.I if not _is_abbr(term) else 0)
        used = [s for s in srcs if rx.search(s[2])]
        pages = len(used)
        abbr = _is_abbr(term)
        d = defs.get(k)
        status, definition, source, href = "suggested", "", "", ""
        if d and (d[0] < 2 or pages >= 2):
            status = "documented"
            _, _, definition, source, href = d
        else:
            for label, kind, text, h in used:
                for sent in re.split(r"(?<=[.!?])\s+|\n", text):
                    if rx.search(sent) and _prose(sent) and len(sent.split()) >= 5:
                        definition, source, href = _sentence(sent), label, h
                        break
                if definition:
                    break
        if not (abbr or pages >= 2 or status == "documented"):
            continue
        if status == "documented" and d[0] == 2 and not abbr and pages < 2:
            continue
        st = state.get(k) or {}
        if st.get("definition"):
            definition, status = st["definition"], "confirmed"
        elif st.get("status") == "confirmed" and definition:
            status = "confirmed"
        if not definition:
            continue
        out.append({"term": term, "slug": k, "definition": definition, "status": status,
                    "source": source, "href": href, "abbr": abbr, "pages": pages,
                    "hidden": bool(st.get("hidden"))})
    out.sort(key=lambda e: (not e["abbr"], -e["pages"], e["term"].lower()))
    return out


def visible(terms: list) -> list:
    return [t for t in terms if not t["hidden"]]


def label(t: dict) -> str:
    return "" if t["status"] in ("confirmed", "documented") else f" ({NOT_CONFIRMED})"


def write_json(vault: Path, out_dir: Path, project: str, repo_url: str = "") -> list:
    """<out>/<project>/glossary.json: the visible terms the page script underlines."""
    terms = visible(build(vault, project, repo_url))
    dest = Path(out_dir) / project / "glossary.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps([{"t": t["term"], "d": t["definition"], "s": t["status"],
                                 "src": t["source"], "h": t["href"]} for t in terms],
                               separators=(",", ":")), encoding="utf-8")
    return terms


def render_page(vault: Path, project: str, repo_url: str = "") -> str:
    esc = __import__("html").escape
    rows = []
    for t in build(vault, project, repo_url):
        src = esc(t["source"])
        if t["href"] and t["source"]:  # the page sits in <project>/, so link relative to that folder
            src = f'<a href="{esc(posixpath.relpath(t["href"], project))}">{src}</a>'
        flag = "" if t["status"] != "suggested" else ' <span class="muted gl-flag">not confirmed</span>'
        forms = "".join(
            f'<form method="post" action="/glossary/{esc(project)}/{a}" class="gl-form">'
            f'<input type="hidden" name="term" value="{esc(t["term"])}">'
            + ('<input type="text" name="definition" aria-label="Definition" value="%s">' % esc(t["definition"]) if a == "edit" else "")
            + f'<button type="submit">{lab}</button></form>'
            for a, lab in ([("confirm", "Confirm")] if t["status"] == "suggested" else [])
            + [("edit", "Save edit"), ("show" if t["hidden"] else "hide", "Show" if t["hidden"] else "Hide")])
        cls = ' class="gl-hidden"' if t["hidden"] else ""
        rows.append(f'<li id="{esc(t["slug"])}"{cls}><strong>{esc(t["term"])}</strong>{flag}'
                    f'{" <span class=muted>(hidden)</span>" if t["hidden"] else ""}<p>{esc(t["definition"])}</p>'
                    f'<p class="muted">Source: {src or "none"}</p><div class="gl-actions">{forms}</div></li>')
    body = "".join(rows) or '<div class="empty-state">No terms found in the docs yet.</div>'
    return f'<h1>Glossary — {esc(project)}</h1><ul class="gl-list">{body}</ul>'
