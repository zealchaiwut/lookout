"""trace_view.py — Trace and Findings views (#134).

Trace: symptom search over feature labels, node titles, symbols, files and
table names (deterministic fuzzy match), plus a backward walk from each UI
(or terminal) node to its sources, with runtime badges.

Findings: stale-doc, hypothesis and confirmed findings per target, parsed from
the wiki Debug sections (wiki_drift.py) and drift.md (drift.py), each with a
stable id, evidence, a verify snippet when the graph knows the tables, and a
link back to its wiki section.

Static HTML: the full index and every finding are in the markup; lookout.js
only filters the index list as you type.
"""
import difflib
import hashlib
import json
import re
import sys
from html import escape
from pathlib import Path
from project_urls import project_url

import map_view

W_LABEL, W_TITLE, W_SYMBOL, W_FILE, W_TABLE, W_SUMMARY = 5, 4, 3, 2, 4, 1


def tokens(s: str) -> list:
    return re.findall(r"[a-z0-9]+", (s or "").lower().replace("_", " "))


def _tok_score(q: str, words: set, text: str) -> float:
    """1.0 for substring hit, else fuzzy ratio when close enough (typos)."""
    if q in text or (q.endswith("s") and q[:-1] in text):
        return 1.0
    best = max((difflib.SequenceMatcher(None, q, w).ratio() for w in words), default=0)
    return best if best >= 0.8 and len(q) > 3 else 0.0


def wiki_oneliner(vault, project: str, slug: str) -> str:
    """First prose paragraph under the wiki page's H1 ('' when there is no wiki page)."""
    p = Path(vault) / "projects" / project / "wiki" / f"{slug}.md"
    try:
        text = p.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""
    text = re.sub(r"\A---\n.*?\n---\n", "", text, flags=re.S)
    for para in re.split(r"\n\s*\n", text):
        para = para.strip()
        if para and not para.startswith(("#", "_", "|", "-", "`")):
            return " ".join(para.split())
    return ""


def search_extras(vault, project: str, graphs: dict) -> dict:
    """{slug: {"wiki": one-liner, "findings": [titles]}} so the symptom index can match them."""
    extras = {s: {"wiki": wiki_oneliner(vault, project, s), "findings": []} for s in graphs}
    try:
        for f in collect_findings(vault, project, graphs):
            if f.get("feature") in extras:
                extras[f["feature"]]["findings"].append(f["title"])
    except Exception:
        pass
    return extras


def build_index(graphs: dict, extras: dict = None) -> list:
    """One entry per feature, node and table: {kind,id,feature,label,fields}."""
    entries, tables = [], {}
    extras = extras or {}
    for slug, g in sorted(graphs.items()):
        ex = extras.get(slug) or {}
        entries.append({"kind": "feature", "id": slug, "feature": slug, "label": g.get("title") or slug,
                        "fields": [(W_LABEL, g.get("title") or slug), (W_SUMMARY, g.get("summary") or ""),
                                   (W_SUMMARY, ex.get("wiki") or "")]
                                  + [(W_SUMMARY, t) for t in ex.get("findings") or []]})
        for n in g["nodes"]:
            entries.append({"kind": "node", "id": f"{slug}--{n['id']}", "feature": slug, "node": n["id"],
                            "label": n["title"],
                            "fields": [(W_TITLE, n["title"]), (W_SYMBOL, n.get("symbol") or ""),
                                       (W_FILE, n.get("file") or ""), (W_SUMMARY, n.get("summary") or "")]})
            for t in (n.get("reads") or []) + (n.get("writes") or []):
                tb = tables.setdefault(t, {"features": set(), "nodes": set(), "written": set()})
                tb["features"].add(slug)
                tb["nodes"].add(f"{slug}--{n['id']}")
                if t in (n.get("writes") or []):
                    tb["written"].add(f"{slug}--{n['id']}")
    for t, tb in sorted(tables.items()):
        entries.append({"kind": "table", "id": f"table:{t}", "feature": sorted(tb["features"])[0],
                        "features": sorted(tb["features"]), "label": t,
                        "nodes": sorted(tb["nodes"]), "written": sorted(tb["written"]),
                        "fields": [(W_TABLE, t)]})
    return entries


def search(entries: list, query: str, limit: int = 20) -> list:
    """Ranked entries for a symptom query. Deterministic: score desc, then kind, then id.

    Every query token must be accounted for somewhere to score at all counts;
    an entry's score is the sum over tokens of the best weighted field hit, so
    entries matching more of the symptom words rank higher. A feature also
    inherits a share of its nodes' scores, so the feature whose nodes explain
    the symptom outranks a single node.
    """
    qs = list(dict.fromkeys(tokens(query)))
    if not qs:
        return []
    score = {}
    for e in entries:
        s = 0.0
        for q in qs:
            best = 0.0
            for w, text in e["fields"]:
                lt = (text or "").lower().replace("_", " ")
                hit = w * _tok_score(q, set(tokens(text)), lt)
                if hit and q == lt.strip():
                    hit *= 4  # the whole field is the query: an exact name beats inherited scores
                best = max(best, hit)
            s += best
        score[e["id"]] = s
    for e in entries:
        if e["kind"] == "feature":
            score[e["id"]] += 0.5 * sum(score[n["id"]] for n in entries
                                        if n["kind"] == "node" and n["feature"] == e["id"])
    # A table inherits from the nodes that touch it; a symptom such as
    # duplicates lands where rows are written, so writers count in full and
    # readers at a quarter.
    for e in entries:
        if e["kind"] == "table":
            score[e["id"]] += sum((1.0 if n in e["written"] else 0.25) * score.get(n, 0)
                                  for n in e["nodes"])
    order = {"feature": 0, "table": 1, "node": 2}
    hits = [e for e in entries if score[e["id"]] > 0]
    hits.sort(key=lambda e: (-score[e["id"]], order[e["kind"]], e["id"]))
    return [dict(e, score=round(score[e["id"]], 3)) for e in hits[:limit]]


def trace_back(g: dict, node_id: str) -> list:
    """Every path from a source down to node_id, as lists of node ids (source first)."""
    inn = {}
    for e in g.get("edges") or []:
        inn.setdefault(e["to"], []).append(e["from"])
    paths = []

    def walk(i, tail):
        ups = [u for u in inn.get(i, []) if u not in tail]
        if not ups:
            paths.append([i] + tail)
            return
        for u in sorted(ups):
            walk(u, [i] + tail)
    walk(node_id, [])
    return sorted(paths)


def start_nodes(g: dict) -> list:
    ui = [n["id"] for n in g["nodes"] if n.get("type") == "ui"]
    if ui:
        return ui
    has_out = {e["from"] for e in g.get("edges") or []}
    return [n["id"] for n in g["nodes"] if n["id"] not in has_out]


# ---------------------------------------------------------------- findings

def anchor_slug(name: str) -> str:
    """URL-fragment-safe slug for table names ('x' if nothing usable remains)."""
    return re.sub(r"[^a-z0-9]+", "-", str(name).lower()).strip("-") or "x"


def _table_anchors(names) -> dict:
    """name -> unique 'table-<slug>' id (collisions get -2, -3 in sorted order)."""
    used, out = set(), {}
    for n in sorted(set(names)):
        base = cand = "table-" + anchor_slug(n)
        k = 2
        while cand in used:
            cand, k = f"{base}-{k}", k + 1
        used.add(cand)
        out[n] = cand
    return out


def _fid(*parts) -> str:
    return "F-" + hashlib.sha1("|".join(parts).encode()).hexdigest()[:6]


def _debug(text: str) -> str:
    m = re.search(r"^## Debug\s*$(.*)", text, re.M | re.S)
    return m.group(1) if m else ""


def parse_wiki_findings(slug: str, text: str) -> list:
    dbg = _debug(text)
    stale_part, _, cand_part = dbg.partition("### Contradiction candidates")
    out = []
    for m in re.finditer(r"^- `([^`]+)` — last edited ([\d-]+); (\d+) later commit\(s\)[^\n]*\n((?:  - [^\n]*\n?)*)",
                         stale_part, re.M):
        doc, when, n, commits = m.groups()
        out.append({"id": _fid(slug, "stale", doc), "feature": slug, "kind": "stale doc",
                    "title": f"{doc} is older than the code it describes",
                    "evidence": [f"last edited {when}; {n} later commit(s) touched this feature's files"]
                                + [c.strip()[2:].strip() for c in commits.splitlines() if c.strip()],
                    "code_file": None})
    for m in re.finditer(r"^- Candidate: ([^\n]+)\n  - doc: ([^\n]+)\n  - code: ([^\n]+)", cand_part, re.M):
        claim, doc, code = m.groups()
        cf = re.search(r"— (\S+?):\d+\s*$", code)
        out.append({"id": _fid(slug, "hyp", claim), "feature": slug, "kind": "hypothesis",
                    "title": claim, "evidence": ["doc " + doc, "code " + code],
                    "code_file": cf.group(1) if cf else None})
    return out


def parse_drift_flags(text: str) -> list:
    out = []
    for m in re.finditer(r"^## Flag \d+: ([^\n]+)\n\n\*\*Claim:\*\* ([^\n]+)\n\n\*\*Evidence:\*\* ([^\n]+)"
                         r"(?:\n\n\*\*Suggested fix:\*\* ([^\n]+))?", text, re.M):
        sig, claim, ev, fix = m.groups()
        out.append({"id": _fid("drift", sig, claim), "feature": None, "kind": "confirmed in code",
                    "title": claim, "evidence": [f"{sig}: {ev}"] + ([f"suggested fix: {fix}"] if fix else []),
                    "code_file": None})
    return out


def _tables_for_file(graphs: dict, slug: str, rel) -> list:
    g = graphs.get(slug) or {}
    out = []
    for n in g.get("nodes", []):
        if rel and n.get("file") == rel:
            out += (n.get("writes") or []) + (n.get("reads") or [])
    return list(dict.fromkeys(out))


def collect_findings(vault, project: str, graphs: dict) -> list:
    base = Path(vault) / "projects" / project
    found = []
    wdir = base / "wiki"
    for p in sorted(wdir.glob("*.md")) if wdir.is_dir() else []:
        f = parse_wiki_findings(p.stem, p.read_text(encoding="utf-8", errors="replace"))
        for x in f:
            x["wiki"] = f"wiki/{p.stem}"
            x["anchor"] = "debug"
            tabs = _tables_for_file(graphs, p.stem, x["code_file"])
            if tabs:
                x["verify"] = "\n".join(f'SELECT * FROM "{t}" LIMIT 20;' for t in tabs)
        found += f
    d = base / "drift.md"
    if d.exists():
        for x in parse_drift_flags(d.read_text(encoding="utf-8", errors="replace")):
            x["wiki"], x["anchor"] = "drift", ""
            found.append(x)
    return found


# -------------------------------------------------------------------- HTML

def _wiki_href(f: dict, project: str) -> str:
    tail = f"#{f['anchor']}" if f.get("anchor") else ""
    if f["wiki"].startswith("wiki/"):  # wiki pages live in the project folder (#202)
        return project_url(project, "wiki", f["wiki"][len("wiki/"):], rel_to=f"{project}/findings/index.html") + tail
    return f"../../notes/projects/{project}/{f['wiki']}.html{tail}"


def render_findings_html(project: str, findings: list) -> str:
    out = [f'<section class="findings-view"><h1>Findings — {escape(project)}</h1>',
           '<p class="legend">Kinds: confirmed in code, hypothesis (unconfirmed), stale doc.</p>']
    if not findings:
        out.append("<p>No findings recorded.</p>")
    out.append('<ul class="finding-list">')
    for f in findings:
        out.append(f'<li class="finding" id="{escape(f["id"])}" data-kind="{escape(f["kind"])}">'
                   f'<strong><code>{escape(f["id"])}</code> <span class="tag">{escape(f["kind"])}</span> '
                   f'{escape(f["title"])}</strong><ul class="evidence">'
                   + "".join(f"<li>{escape(e)}</li>" for e in f["evidence"]) + "</ul>")
        if f.get("verify"):
            out.append(f'<pre class="verify"><code>{escape(f["verify"])}</code></pre>')
        out.append(f'<a class="wiki-link" href="{escape(_wiki_href(f, project))}">'
                   f'Wiki section: {escape(f["wiki"].split("/")[-1])}</a></li>')
    out.append("</ul></section>")
    return "\n".join(out)


def _badge(n: dict) -> str:
    return f'<span class="runtime">{escape(n.get("runtime") or "unknown")}</span>'


def most_traced(graphs: dict, n: int = 5) -> list:
    """Slugs of the n features with the most traced nodes (ties by slug)."""
    return sorted(graphs, key=lambda s: (-len(graphs[s]["nodes"]), s))[:n]


def render_trace_results(graphs: dict, query: str, extras: dict = None) -> str:
    """Server-side answer to a symptom: matching-feature chips and the best match, or the empty state."""
    q = (query or "").strip()
    if not q:
        return ""
    hits = [r for r in search(build_index(graphs, extras), q, limit=100)]
    feats = list(dict.fromkeys(r["feature"] for r in hits))
    if not feats:
        links = "".join(f'<li><a href="{escape(s)}.html">{escape(graphs[s].get("title") or s)}</a></li>'
                        for s in most_traced(graphs))
        return (f'<div class="trace-results empty" data-trace-results role="status"><p>No trace matches '
                f'&ldquo;{escape(q)}&rdquo;. Try a feature, route, function or table name. '
                f'The five most traced features:</p><ul class="trace-top">{links}</ul></div>')
    chips = "".join(f'<a class="chip{" best" if i == 0 else ""}" href="{escape(s)}.html">'
                    f'{escape(graphs[s].get("title") or s)}</a>' for i, s in enumerate(feats[:8]))
    best = feats[0]
    return (f'<div class="trace-results" data-trace-results data-best="{escape(best)}" role="status">'
            f'<p>Best match: <a class="trace-best" href="{escape(best)}.html">'
            f'{escape(graphs[best].get("title") or best)}</a></p><div class="chips">{chips}</div></div>')


def _search_form(query: str) -> str:
    return ('<form class="trace-search" role="search" action="index.html" method="get">'
            f'<label class="trace-field"><span>Symptom</span><input type="search" name="q" value="{escape(query)}" data-trace-search '
            'placeholder="Describe a symptom, e.g. duplicate activity after sync" aria-label="Symptom search"></label>'
            '<button class="btn btn-primary" type="submit">Trace</button></form>')


def _trace_context(project, graphs, vault):
    findings, hist = [], {}
    if vault is not None:
        try:
            findings = collect_findings(vault, project, graphs)
            hist = (json.loads((Path(vault) / "projects" / project / "history.json").read_text())
                    .get("nodes") or {})
        except Exception:
            pass
    return findings, hist


def _feature_section(project, slug, g, vault, findings, hist, heading="h2", graphs=None) -> str:
    nodes = {n["id"]: n for n in g["nodes"]}
    g = dict(g, slug=slug)
    ctx = _ctx(project, vault, g)
    out = [f'<section class="trace-feature" id="trace-{escape(slug)}">'
           f'<div class="fv-head"><{heading}>{escape(g.get("title") or slug)}</{heading}>'
           f'{map_view.view_switch(project, slug, vault, "trace")}</div>']
    try:
        out.append(_actions_view(project, slug, g, vault, ctx, findings, hist, graphs))
    except Exception as exc:  # the text list below still renders
        print(f"trace_view: diagram skipped for {slug}: {exc}", file=sys.stderr)
    out.append("</section>")
    return "\n".join(out)


def _copy_text(g: dict, slug: str, nodes: dict) -> str:
    """The 'From X' text list, kept only as copy-to-clipboard text (no list on the page)."""
    lines = []
    for st in start_nodes(g):
        lines.append(f'From {nodes[st]["title"]} ({nodes[st].get("runtime") or "unknown"})')
        for path in trace_back(g, st):
            lines.append("  " + " → ".join(f'{nodes[i]["title"]} ({nodes[i].get("runtime") or "unknown"})' for i in path))
    return (f'<p class="trace-copy"><button type="button" class="btn" data-copy-text="trace-copy-{escape(slug)}">Copy as text</button></p>'
            f'<textarea class="trace-copy-src" id="trace-copy-{escape(slug)}" readonly hidden>{escape(chr(10).join(lines))}</textarea>')


# ----------------------------------------------- one action at a time (#329)

SCREEN_BOX = "step:screen"
OTHER_FILE = "(steps without a file)"


def _plain_name(a: dict) -> str:
    name = (a.get("name") or "").strip()
    for suf in (" route", " job"):
        if name.lower().endswith(suf) and len(name) > len(suf) + 2:
            name = name[:-len(suf)]
    return (name[:1].upper() + name[1:]) or a.get("route") or a["id"]


def _load_actions(project, slug, g, vault) -> list:
    import action_trace
    import feature_catalog
    got = action_trace.load(vault, project, slug) if vault is not None else None
    if got is not None:
        return got
    index = (feature_catalog.latest_code_index(Path(vault), project) if vault is not None else None) or {}
    return action_trace.actions_for(g, index)


def _routed_graph(g: dict, vault, project) -> dict:
    """The feature graph with its real routes added; computed once per feature, not per action."""
    import route_trace
    index = (map_view._code_index(vault, project) if vault is not None else None) or {}
    return route_trace.with_routes(g, index) if index else g


def _action_graph(gx: dict, a: dict) -> dict:
    """The routed graph plus what this action needs drawn: its route, its screen, and a file for each step box."""
    ids = {st["node"] for st in a["steps"] if st.get("node")}
    nodes = []
    for n in gx.get("nodes") or []:
        if n["id"] in ids and n.get("type") not in ("api", "job", "ui") and not n.get("file"):
            n = dict(n, file=OTHER_FILE, symbol=n.get("symbol") or n.get("title"))
        nodes.append(n)
    have = {n["id"] for n in nodes}
    for st in a["steps"]:
        if st["kind"] == "route" and st.get("node") not in have:
            nodes.append({"id": st["node"], "type": "api", "title": st["title"], "file": st.get("file"),
                          "line_start": st.get("line"), "runtime": "render", "reads": [], "writes": []})
    if any(st["kind"] == "screen" for st in a["steps"]):
        sc = next(st for st in a["steps"] if st["kind"] == "screen")
        nodes.append({"id": SCREEN_BOX, "type": "ui", "title": sc["title"], "runtime": "render",
                      "file": sc.get("file"), "reads": [], "writes": []})
    return dict(gx, nodes=nodes)


def _focus(a: dict) -> dict:
    numbers, used, tables = {}, set(), set()
    for st in a["steps"]:
        nid = SCREEN_BOX if st["kind"] == "screen" else st.get("node")
        if nid:
            numbers[nid] = st["n"]
            used.add(nid)
        tables.update(st.get("writes") or [])
    return {"numbers": numbers, "used": used, "tables": tables,
            "screen": SCREEN_BOX if SCREEN_BOX in used else None}


def _action_svg(gx, a, labels) -> str:
    import diagram_model
    import diagram_render
    gx = _action_graph(gx, a)
    model = diagram_model.build_diagram_model(gx, labels)
    svg = diagram_render.render_layers_svg(model, f"{a.get('name') or 'Action'} — trace", cols=2, focus=_focus(a))
    return map_view.page_svg(svg)


def _mono(st: dict) -> str:
    if st["kind"] == "screen":
        return f'{st.get("file") or ""}:{st["line"]}' if st.get("file") and st.get("line") else (st.get("symbol") or "")
    if st["kind"] == "route":
        return st["title"]
    if st.get("writes"):
        return f'{st.get("symbol") or st["title"]} \u2192 {", ".join(st["writes"])}'
    return st.get("symbol") or st["title"]


def _step_title(st: dict) -> str:
    if st["kind"] == "screen":
        return f'Press the control on {st["title"]}'
    if st["kind"] == "route":
        return "The app sends the request"
    return (st.get("symbol") or st["title"]).replace("_", " ").capitalize()


def _copy_steps(a: dict) -> str:
    lines = [_plain_name(a)]
    for st in a["steps"]:
        loc = f' ({st["file"]}:{st["line"]})' if st.get("file") and st.get("line") else ""
        lines.append(f'{st["n"]}. {st["sentence"]} [{_mono(st)}]{loc}')
    return "\n".join(lines)


def _step_panel(a, st, ai, ctx, g, total) -> str:
    esc = escape
    n = st["n"]
    steps = a["steps"]
    edges = {(e["from"], e["to"]) for e in g.get("edges") or []}
    by_node = {s["node"]: s for s in steps if s.get("node")}

    def link(s):
        return f'<a href="#" data-step-go="{s["n"]}">{esc(s.get("symbol") or s["title"])}</a>'
    called_by = [steps[n - 2]] if n > 1 and (st["kind"] != "function" or not any((o["node"], st["node"]) in edges for o in steps if o.get("node"))) else \
        [o for o in steps if o.get("node") and (o["node"], st.get("node")) in edges]
    calls = [o for o in steps if o["n"] > n and st.get("node") and (st["node"], o.get("node")) in edges]
    rows = [("Called by", ", ".join(link(s) for s in called_by) or "\u2014"),
            ("Calls", ", ".join(link(s) for s in calls) or "\u2014")]
    node = next((x for x in g.get("nodes") or [] if x["id"] == st.get("node")), {})
    rows.append(("Runs on", esc(str(node.get("runtime") or "browser" if st["kind"] == "screen" else node.get("runtime") or "server").capitalize())))
    if st.get("reads"):
        rows.append(("Reads", esc(", ".join(st["reads"]))))
    saves = ", ".join(st.get("writes") or [])
    later = next((s for s in steps if s["n"] > n and s.get("writes")), None)
    rows.append(("Saves", esc(saves) if saves else ("Nothing itself." + (f' Step {later["n"]} saves.' if later else ""))))
    code = ""
    if ctx.get("github") and st.get("file"):
        ln = f'#L{st["line"]}' if st.get("line") else ""
        url = f'https://github.com/{ctx["github"]}/blob/{ctx["sha"]}/{st["file"]}{ln}'
        code = f'<a class="btn btn-primary tp-btn" data-act="code" href="{esc(url)}">Open code on GitHub</a>'
    wiki = _page_href(ctx, g.get("slug") or "") or f'../../notes/projects/{ctx["project"]}/discovery.html'
    title = (g.get("title") or "").strip()
    loc = f'{st["file"]}:{st["line"]}' if st.get("file") and st.get("line") else (st.get("file") or "")
    return (f'<div class="tp-panel" data-action-panel="{ai}" data-step-panel="{n}" hidden>'
            f'<div class="tp-kicker">Step {n} of {total}</div><b>{esc(_step_title(st))}</b>'
            f'<div class="tp-code">{esc(st.get("symbol") or "")}{" \u00b7 " if st.get("symbol") and loc else ""}{esc(loc)}</div>'
            f'<p>{esc(st["sentence"])}</p><dl>' + "".join(f"<dt>{k}</dt><dd>{v}</dd>" for k, v in rows) + '</dl>'
            f'<div class="tp-links">{code}<a class="btn btn-secondary tp-btn" data-act="wiki" href="{esc(wiki)}">'
            f'Read about {esc(title) if title else "it"}</a></div></div>')


def _actions_view(project, slug, g, vault, ctx, findings=None, hist=None, graphs=None) -> str:
    esc = escape
    actions = [a for a in _load_actions(project, slug, g, vault) if a.get("steps")]
    actions.sort(key=lambda a: (not a.get("screen"), a.get("starts") != "route", -len(a["steps"])))   # a page control first
    if not actions:   # nothing traced yet: the whole diagram with its box panel and the plain-text copy
        nodes = {n["id"]: n for n in g["nodes"]}
        extra = {"findings": findings or [], "history": (hist or {}).get(slug, {}), "graphs": graphs or {}}
        svg = render_trace_svg(g, "", ctx, layouts=True)
        return ('<div class="trace-layout"><section class="trace-diagram-panel" aria-label="Trace diagram" data-ref="trace.viewer">'
                '<p class="trace-meta"><span>' + f'{len(g["nodes"])} nodes</span>'
                '<span class="trace-hint">No action is traced for this feature yet, so the whole diagram is shown. '
                'Click a box to open it.</span></p>'
                f'<div class="dg" data-dg>{render_trace_svg(g, "", ctx, outline=True)}'
                f'<figure class="trace-diagram" data-diagram="trace-{esc(slug)}" tabindex="0">{svg}</figure></div>'
                '</section>' + render_trace_panel(g, "", ctx, extra) + '</div>' + _copy_text(g, slug, nodes))
    opts = "".join(f'<option value="{i}">{esc(_plain_name(a))}</option>' for i, a in enumerate(actions))
    count = len(actions)
    lists, panels, templates, copies = [], [], [], []
    first_svg = ""
    gx = _routed_graph(g, vault, project)
    try:
        labels = map_view._runtime_labels(project, None)[0]
    except Exception:
        labels = {}
    for i, a in enumerate(actions):
        svg = _action_svg(gx, a, labels)
        if i == 0:
            first_svg = svg
        else:
            templates.append(f'<template data-action-diagram="{i}">{svg}</template>')
        items = "".join(
            f'<li><button type="button" class="ts-step" data-step="{st["n"]}"><span class="ts-num">{st["n"]}</span>'
            f'<span class="ts-body"><span class="ts-text">{esc(st["sentence"])}</span>'
            f'<code class="ts-code">{esc(_mono(st))}</code></span></button></li>' for st in a["steps"])
        lists.append(f'<section class="ts-list" data-action-steps="{i}"><h3>{esc(_plain_name(a))}</h3><ol>{items}</ol></section>')
        panels += [_step_panel(a, st, i, ctx, g, len(a["steps"])) for st in a["steps"]]
        copies.append(f'<textarea class="trace-copy-src" id="trace-copy-{esc(slug)}-{i}" readonly hidden>{esc(_copy_steps(a))}</textarea>')
    return (f'<div class="trace-actions" data-trace-actions data-slug="{esc(slug)}">'
            '<nav class="ts" data-ref="trace.steps" aria-label="Steps">'
            '<label class="ts-pick">What did you do in the app?'
            f'<select data-action-pick>{opts}</select></label>'
            f'<p class="ts-count">{count} action{"" if count == 1 else "s"} use{"s" if count == 1 else ""} {esc(g.get("title") or slug)}</p>'
            + "".join(lists) +
            f'<p class="trace-copy"><button type="button" class="btn-link" data-copy-steps>Copy steps as text</button></p>'
            + "".join(copies) + '</nav>'
            '<section class="trace-viewer" data-ref="trace.viewer" aria-label="Trace diagram">'
            f'<div class="tv-dg"><figure class="trace-diagram" data-diagram="trace-{esc(slug)}" tabindex="0">{first_svg}</figure></div>'
            + "".join(templates) + '</section>'
            '<aside class="tp" aria-label="Selected step">' + "".join(panels) +
            '<div class="tp-nav"><button type="button" class="btn" data-step-prev>Previous step</button>'
            '<button type="button" class="btn" data-step-next>Next step</button></div></aside></div>')


CHIPS = {"route": "API", "service": "SVC", "function": "FN"}


def chip_label(n: dict) -> str:
    """API only on a real route (#328); a start that is only a function is tagged FN."""
    if n.get("runtime") == "route" and n.get("type") != "api":
        return "FN"
    return CHIPS.get(n["runtime"], n["runtime"])


def render_trace_empty(project: str) -> str:
    return (f'<section class="trace-view"><h1>Trace</h1><div class="empty-state">'
            f'No traces for <strong>{escape(project)}</strong> yet. Traces are built from the feature graphs, '
            f'so confirm features, then run <code>python3 trace_graph.py {escape(project)} &lt;feature-id&gt;</code> '
            f'or Resync {escape(project)}.</div></section>')


def render_trace_html(project: str, graphs: dict, vault=None, query: str = "") -> str:
    """The per-project Trace index (#210): the symptom field first, matching feature chips, and the
    five most traced features. Each feature's diagram lives on <project>/trace/<feature-id>.html."""
    extras = search_extras(vault, project, graphs) if vault is not None else {}
    entries = build_index(graphs, extras)
    top = "".join(f'<li><a href="{escape(s)}.html">{escape(graphs[s].get("title") or s)}</a>'
                  f' <span class="trace-count">{len(graphs[s]["nodes"])} nodes</span></li>'
                  for s in most_traced(graphs))
    out = [f'<section class="trace-view trace-index-page"><h1>Trace</h1>',
           '<p class="legend">Start from what you saw on screen; follow it back to the code and the data.</p>',
           _search_form(query), render_trace_results(graphs, query, extras),
           f'<section class="trace-top5"><h2>Most traced features</h2><ol class="trace-top">{top}</ol></section>',
           '<section class="trace-features"><h2>All features</h2><ul class="trace-index chips">']
    for e in entries:
        if e["kind"] != "feature":
            continue
        out.append(f'<li data-index="{escape(" ".join(tokens(e["label"] + " " + " ".join(t for _, t in e["fields"]))))}" '
                   f'data-kind="feature"><a class="chip" href="{escape(e["feature"])}.html">{escape(e["label"])}</a></li>')
    out.append("</ul></section>")
    out.append("</section>")
    return "\n".join(out)


def render_trace_feature(project: str, slug: str, graphs: dict, vault=None) -> str:
    """One feature's trace page: only that feature, plus the tables it touches."""
    g = graphs[slug]
    findings, hist = _trace_context(project, graphs, vault)
    anchors = _table_anchors(t for n in g["nodes"] for t in (n.get("reads") or []) + (n.get("writes") or []))
    out = [f'<section class="trace-view"><p><a href="index.html">&larr; Trace</a></p>',
           _feature_section(project, slug, g, vault, findings, hist, "h1", graphs)]
    tables = sorted({t for n in g["nodes"] for t in (n.get("reads") or []) + (n.get("writes") or [])})
    if tables:
        out.append('<section class="trace-tables"><h2>Tables</h2><ul>' + "".join(
            f'<li id="{anchors[t]}"><code>{escape(t)}</code></li>' for t in tables) + "</ul></section>")
    out.append("</section>")
    return "\n".join(out)


# ----------------------------------------------------------- trace diagram (#177)

STAGES = [("screen", "Screen"), ("route", "API route"), ("service", "Service"),
          ("function", "Called functions"), ("table", "Tables")]


def _focal_service(g: dict, services: list, symptom: str, kids: dict):
    """The service that matches the symptom; else the one with the widest fan-out."""
    nodes = {n["id"]: n for n in g["nodes"]}
    qs = set(tokens(symptom))
    best, best_s = None, (0, 0)
    for sid in services:
        n = nodes[sid]
        hit = len(qs & set(tokens(" ".join([n["title"], n.get("symbol") or "", n.get("summary") or ""]))))
        sc = (hit, len(kids.get(sid, [])))
        if best is None or sc > best_s:
            best, best_s = sid, sc
    return best


def build_trace_graph(g: dict, symptom: str = "") -> dict:
    """Stage-column graph for diagram_render: screen -> route -> service -> functions -> tables.

    Columns are stages (the renderer's zone key); each box carries its runtime as a badge.
    Children of one caller that share a column are one fan-out (edge `fan`).
    """
    nodes = {n["id"]: n for n in g["nodes"]}
    out = {}
    for e in g.get("edges") or []:
        if e["from"] in nodes and e["to"] in nodes and e["from"] != e["to"]:
            out.setdefault(e["from"], []).append(e["to"])
    screens = [n["id"] for n in g["nodes"] if n.get("type") == "ui"]
    entries = [i for i in (g.get("entry_points") or []) if i in nodes and i not in screens] or \
        [i for i in start_nodes(g) if i not in screens]
    depth, frontier = {i: 0 for i in entries}, list(entries)
    while frontier:
        nxt = []
        for i in frontier:
            for c in out.get(i, []):
                if c not in depth and c not in screens:
                    depth[c] = depth[i] + 1
                    nxt.append(c)
        frontier = nxt
    stage = {i: ("route", "service", "function")[min(d, 2)] for i, d in depth.items()}
    for sc in screens:
        stage[sc] = "screen"
    services = [i for i, v in stage.items() if v == "service"]
    kids = {i: [c for c in out.get(i, []) if stage.get(c) == "function"] for i in services}
    focal = _focal_service(g, services, symptom, kids) if services else None

    def mk(i, st):
        n = nodes[i]
        return {"id": i, "type": n.get("type") or "python", "title": n["title"], "runtime": st,
                "badge": n.get("runtime") or "unknown", "summary": n.get("summary") or n["title"],
                "focal": i == focal}
    order = {"screen": 0, "route": 1, "service": 2, "function": 3}
    outn = [mk(i, stage[i]) for i in sorted(stage, key=lambda i: (order[stage[i]], depth.get(i, 0)))]
    edges = []
    for a, cs in out.items():
        if a not in stage:
            continue
        for c in cs:
            if c in stage and c != a:
                edges.append({"from": a, "to": c, "label": "starts" if a in screens else "calls"})
    by_src = {}
    for e in edges:
        by_src.setdefault((e["from"], stage[e["to"]]), []).append(e)
    for (src, st), es in by_src.items():
        if len(es) > 1:
            for e in es:
                e["fan"] = f"{src}>{st}"
    tabs = {}
    for i in stage:
        for t in nodes[i].get("writes") or []:
            tabs.setdefault(t, []).append(i)
    for t, ws in sorted(tabs.items()):
        outn.append({"id": f"tbl:{t}", "type": "db", "title": t, "runtime": "table",
                     "badge": nodes[ws[0]].get("runtime") or "database", "summary": f"Table {t}"})
        for w in ws:
            edges.append({"from": w, "to": f"tbl:{t}", "label": "writes"})
    return {"title": f"{g.get('title') or g.get('slug') or 'Trace'} — trace",
            "natural_size": True,
            "entry_points": screens or entries, "zone_order": [k for k, _ in STAGES], "nodes": outn, "edges": edges}


def _ctx(project, vault, g) -> dict:
    """Link and panel context: github repo, snapshot sha, wiki pages, history, findings."""
    c = {"project": project, "github": "", "sha": g.get("commit_sha") or "HEAD", "vault": vault}
    try:
        c["github"] = map_view._runtime_labels(project, None)[2]
    except Exception:
        pass
    return c


def _page_href(ctx, slug, tail="") -> str:
    """Wiki (else atlas) page for a feature, else the project discovery page."""
    project, vault = ctx["project"], ctx.get("vault")
    for sub in ("wiki", "atlas"):
        if vault is not None and (Path(vault) / "projects" / project / sub / f"{slug}.md").is_file():
            if sub == "wiki":
                return project_url(project, "wiki", slug, rel_to=f"{project}/trace/{slug}.html") + tail
            return f"../../notes/projects/{project}/{sub}/{slug}.html"
    return ""


def _link(ctx, g, n) -> dict:
    """{href, kind, code, wiki}: where a box goes, plus its code and wiki buttons."""
    project, slug = ctx["project"], g.get("slug") or ""
    disc = f"../../notes/projects/{project}/discovery.html"
    code = ""
    src = next((x for x in g.get("nodes", []) if x["id"] == n["id"]), {})
    if ctx["github"] and src.get("file"):
        ln = f'#L{src["line_start"]}' if src.get("line_start") else ""
        code = f'https://github.com/{ctx["github"]}/blob/{ctx["sha"]}/{src["file"]}{ln}'
    wiki = _page_href(ctx, slug) or disc
    if n["runtime"] == "screen":
        href = _page_href(ctx, slug, "#where-you-see-it") or disc
    elif n["runtime"] == "table":
        href = _page_href(ctx, slug, "#schema") or disc + "#module-map"
    elif n["runtime"] == "route":
        href = _page_href(ctx, slug, "#api-reference") or disc + "#api-map"
    else:
        href = code or wiki
    return {"href": href or f"#trace-{slug}", "code": code, "wiki": wiki}


def _panel_html(tg: dict, g: dict, ctx: dict, extra: dict) -> str:
    esc = escape
    nodes = {n["id"]: n for n in tg["nodes"]}
    title = lambda i: nodes[i]["title"]
    src = {n["id"]: n for n in g["nodes"]}
    out = []
    for n in tg["nodes"]:
        i = n["id"]
        callers = [e["from"] for e in tg["edges"] if e["to"] == i and e["label"] != "writes"]
        callees = [e["to"] for e in tg["edges"] if e["from"] == i and e["label"] != "writes"]
        writes = [e["to"] for e in tg["edges"] if e["from"] == i and e["label"] == "writes"]
        writers = [e["from"] for e in tg["edges"] if e["to"] == i and e["label"] == "writes"]
        orig = src.get(i, {})
        lst = lambda ids: ", ".join(f'<a href="#" data-pick-node="{esc(x)}">{esc(title(x))}</a>' for x in ids) or "—"
        kind = {"screen": "Screen", "route": "API route", "service": "Service",
                "function": "Function", "table": "Table"}.get(n["runtime"], n["runtime"])
        if n["runtime"] == "route" and n.get("type") != "api":
            kind = "Function"   # only a real route is an API route (#328)
        file = orig.get("file") or ""
        fnd = [f for f in extra.get("findings", [])
               if f.get("feature") == g.get("slug") and (not f.get("code_file") or f["code_file"] == file)]
        hist = len((extra.get("history") or {}).get(i) or [])
        settings = orig.get("settings") or []
        links = n["links"]
        wtitle = (g.get("title") or "").strip()
        btn = (f'<a class="btn btn-primary tp-btn" data-act="code" href="{esc(links["code"])}">Open code on GitHub</a>' if links["code"] else "") + \
              f'<a class="btn btn-secondary tp-btn" data-act="wiki" href="{esc(links["wiki"])}">Read about {esc(wtitle) if wtitle else "it"}</a>'
        runs = esc(str(n["badge"]).capitalize())
        others = sorted(k for k, og in (extra.get("graphs") or {}).items() if k != g.get("slug") and any(
            (x.get("file"), x.get("symbol") or x.get("title")) == (orig.get("file"), orig.get("symbol") or orig.get("title"))
            for x in og.get("nodes", []))) if orig.get("file") else []
        sharedrow = (", ".join(f'<a href="{esc(o)}.html">{esc((extra["graphs"][o].get("title") or o))}</a>' for o in others)
                     or "No other feature")
        rows = [("Runs on", runs), ("File", f"<code>{esc(file)}</code>" if file else ""),
                ("Called by", lst(callers) if callers else ""), ("Calls", lst(callees) if callees else ""),
                ("Writes" if n["runtime"] != "table" else "Written by", lst(writes or writers) if (writes or writers) else ""),
                ("Related settings", ", ".join(esc(x) for x in settings)),
                ("Findings", f"{len(fnd)} open" if fnd else ""),
                ("History", (f"{hist} change" + ("" if hist == 1 else "s")) if hist else ""),
                ("Shared with", sharedrow)]
        rows = [r for r in rows if r[1]]
        shot = ""
        if n["runtime"] == "screen" and ctx.get("vault") is not None:
            try:
                import features_page
                sp = features_page.screen_capture(ctx["vault"], ctx["project"], orig.get("file") or n["title"])
            except Exception:
                sp = None
            if sp:
                shot = f'<img class="tp-shot" src="../../{esc(sp)}" alt="Screenshot of {esc(n["title"])}" loading="lazy">'
        out.append(f'<div class="tp-panel" data-panel-node="{esc(i)}"{"" if n.get("focal") or (i == tg["_default"]) else " hidden"}>'
                   f'<div class="tp-kicker">Selected &middot; {esc(kind.lower())}</div><b>{esc(n["title"])}</b>'
                   + (f'<div class="tp-code">{esc(orig.get("symbol") or "")} · {esc(file)}'
                      + (f':{orig["line_start"]}' if orig.get("line_start") else "") + '</div>' if file else "") +
                   f'{shot}<p>{esc(n["summary"])}</p><dl>'
                   + "".join(f"<dt>{k}</dt><dd>{v}</dd>" for k, v in rows)
                   + f'</dl><div class="tp-links">{btn}</div></div>')
    return f'<aside class="tp" aria-label="Selected box">{"".join(out)}</aside>'


def render_trace_svg(g: dict, symptom: str = "", ctx: dict = None, outline: bool = False, layouts: bool = False) -> str:
    """The option 6 diagram (#266): file boxes with their functions in tinted layer bands."""
    import diagram_model
    import diagram_render
    ctx = ctx or {}
    labels = {}
    if ctx.get("project"):
        try:
            labels = map_view._runtime_labels(ctx["project"], None)[0]
        except Exception:
            labels = {}
    model = diagram_model.build_diagram_model(g, labels)
    if outline:
        return diagram_render.render_outline_html(model)
    title = f"{g.get('title') or g.get('slug') or 'Trace'} — trace"
    if layouts:   # the page: tall drawing plus the wide one for lookout.js (#320)
        return map_view.page_svg(diagram_render.render_layout_pair(model, title))
    return map_view.page_svg(diagram_render.render_layers_svg(model, title))


def render_trace_panel(g: dict, symptom: str = "", ctx: dict = None, extra: dict = None) -> str:
    tg = build_trace_graph(g, symptom)
    for n in tg["nodes"]:
        n["links"] = _link(ctx, g, n)
    foc = [n["id"] for n in tg["nodes"] if n.get("focal")]
    tg["_default"] = foc[0] if foc else tg["nodes"][0]["id"]
    return _panel_html(tg, g, ctx, extra or {})


def main(argv=None) -> int:
    a = sys.argv[1:] if argv is None else argv
    vault = a[1] if len(a) > 1 else "vault"
    graphs = map_view.load_graphs(vault, a[0])
    for r in search(build_index(graphs), " ".join(a[2:]))[:10]:
        print(r["score"], r["kind"], r["label"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
