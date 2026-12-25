"""search_index.py — per-project search index and the search.html fallback page (issue #165).

Index entries are {"k": kind, "t": title, "s": detail, "h": href-from-site-root}.
JS (lookout.js) queries the JSON; search.html lists the same entries without JS.
"""
import html
import json
import re
from pathlib import Path
from project_urls import project_url

KINDS = [("features", "Features"), ("pages", "Pages"), ("glossary", "Glossary"), ("wiki", "Wiki"),
         ("findings", "Findings"), ("apis", "APIs"), ("files", "Files")]
PAGE_TABS = [("overview", "Overview"), ("features", "Features"), ("screens", "Screens"), ("wiki", "Wiki"),
             ("map", "Map"), ("trace", "Trace"), ("findings", "Findings")]
ESC = html.escape


def build_index(vault: Path, project: str) -> list:
    import feature_catalog
    import features_page
    import trace_view
    base = Path(vault) / "projects" / project
    out = []
    for tab, label in PAGE_TABS:
        out.append({"k": "pages", "t": label, "s": f"{project} {label.lower()} page", "h": project_url(project, tab)})
    out.append({"k": "pages", "t": "Glossary", "s": f"{project} glossary page", "h": f"{project}/glossary.html"})
    for f in features_page.visible(features_page.load(vault, project)):
        eps = [str(e) for e in f.get("entry_points") or []]
        sub = " · ".join(x for x in [f.get("area") or "", f.get("status") or ""] if x)
        out.append({"k": "features", "t": f.get("label") or f["id"],
                    "s": (sub + " — " if sub else "") + ", ".join(eps), "h": project_url(project, "features", frag=f["id"])})
    try:
        idx = feature_catalog.latest_code_index(vault, project) or {}
    except Exception:
        idx = {}
    py = idx.get("python") or {}
    for r in py.get("routes") or []:
        if r.get("path"):
            out.append({"k": "apis", "t": f"{r.get('method', '')} {r['path']}".strip(),
                        "s": f"{r.get('handler', '')} {r.get('file', '')}".strip(), "h": ""})
    paths = set((py.get("modules") or {}))
    for s in idx.get("screens") or []:
        if s.get("screen"):
            paths.add(str(s["screen"]))
    for p in sorted(paths):
        out.append({"k": "files", "t": p, "s": "", "h": ""})
    wdir = base / "wiki"
    for p in sorted(wdir.glob("*.md")) if wdir.is_dir() else []:
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            m = re.match(r"^(#{1,3})\s+(.*\S)", line)
            if m:
                head = m.group(2).strip("` ")
                slug = re.sub(r"[^a-z0-9]+", "-", head.lower()).strip("-")
                out.append({"k": "wiki", "t": head, "s": p.stem,
                            "h": project_url(project, "wiki", p.stem, frag=slug)})
    try:
        graphs = trace_view.map_view.load_graphs(vault, project)
        for f in trace_view.collect_findings(vault, project, graphs):
            out.append({"k": "findings", "t": f"{f['id']} {f['title']}", "s": f.get("kind", ""),
                        "h": project_url(project, "findings", frag=f["id"])})
    except Exception:
        pass
    try:
        import glossary
        for t in glossary.visible(glossary.build(vault, project)):
            out.append({"k": "glossary", "t": t["term"], "s": t["definition"] + glossary.label(t),
                        "h": f"{project}/glossary.html#{t['slug']}"})
    except Exception:
        pass
    return out


def _words(text: str) -> list:
    return re.findall(r"[a-z0-9]+", (text or "").lower())


def score(entry: dict, query: str) -> int:
    """Match quality of one entry for a query; 0 = not a match. Every query word must match
    (as a word prefix or substring) in title or detail. lookout.js mirrors this function."""
    qw = _words(query)
    if not qw:
        return 0
    title, detail = _words(entry["t"]), _words(entry.get("s", ""))
    tl, dl = entry["t"].lower(), entry.get("s", "").lower()
    total = 0
    for w in qw:
        if any(t == w for t in title):
            total += 50
        elif any(t.startswith(w) for t in title):
            total += 40
        elif w in tl:
            total += 25
        elif any(t.startswith(w) for t in detail):
            total += 10
        elif w in dl:
            total += 5
        else:
            return 0
    if " ".join(qw) in " ".join(title):
        total += 60  # the words appear in the title together, in order
    if title and title[0] == qw[0]:
        total += 5
    return total


def search(entries: list, query: str, limit: int = 8) -> list:
    """Groups {kind, label, count, hits} in KINDS order; hits ranked best first; non-matches dropped."""
    groups = []
    for k, label in KINDS:
        hit = sorted(((score(e, query), n, e) for n, e in enumerate(entries) if e["k"] == k),
                     key=lambda x: (-x[0], x[1]))
        hit = [h for h in hit if h[0] > 0]
        if hit:
            groups.append({"kind": k, "label": label, "count": len(hit), "hits": [h[2] for h in hit[:limit]]})
    return groups


def write_index(vault: Path, out_dir: Path, project: str) -> list:
    entries = build_index(vault, project)
    dest = Path(out_dir) / project / "search-index.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(entries, separators=(",", ":")), encoding="utf-8")
    return entries


def render_search_body(indexes: dict) -> str:
    """All entries of every project's index grouped by kind; anchor links filter by kind."""
    esc = ESC
    nav = "".join(f'<a href="#kind-{k}">{label}</a> ' for k, label in KINDS)
    body = [f'<h1>Search</h1><p class="search-filter">Jump to: {nav}</p>']
    for k, label in KINDS:
        rows = []
        for proj, entries in indexes.items():
            for e in entries:
                if e["k"] != k:
                    continue
                t = esc(e["t"])
                t = f'<a href="{esc(e["h"])}">{t}</a>' if e["h"] else f"<code>{t}</code>"
                rows.append(f'<li data-project="{esc(proj)}">{t} <span class="muted">{esc(e["s"])} · {esc(proj)}</span></li>')
        body.append(f'<section id="kind-{k}"><h2>{label} ({len(rows)})</h2><ul>{"".join(rows)}</ul></section>')
    return "".join(body)
