"""wiki_page.py — the logic-wiki page layout (issue #129).

Turns vault/projects/<t>/wiki/<feature>.md into a page body: a left "On this
page" list, the generated sections, calculation steps that each own an anchored
detail panel, and a History and decisions section built from history.json
(#124) and the decision log / candidates (#125).

Everything is plain HTML that is complete with JS off: step details are always
in the page (steps are anchors to them) and every history entry is listed
(the filter links are anchors). lookout.js only hides/shows what is already there.
Confirm/dismiss buttons are rendered disabled; serve_site.py enables them.
"""
import html
from project_urls import show_diagrams
import json
import re
from pathlib import Path

ESC = html.escape
DISABLED = ' disabled data-needs-server="1"'
_STEP_RE = re.compile(r"^(\d+)\.\s+\*\*(.+?)\*\*\s+—\s+`(.*)`\s+\(([^()]+):(\d+)\)(?:\s+—\s+reads\s+(.*))?$")


def is_wiki_note(note) -> bool:
    p = note.rel.parts
    return len(p) == 4 and p[0] == "projects" and p[2] == "wiki"


def _read_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def split_sections(text: str):
    """(preamble, [(heading, body)]) split on level-2 headings; frontmatter dropped."""
    text = re.sub(r"\A---\n.*?\n---\n", "", text, flags=re.S)
    parts = re.split(r"^## (.+)$", text, flags=re.M)
    return parts[0], list(zip(parts[1::2], parts[2::2]))


def render_steps(body: str, render_md) -> str:
    """Numbered steps as an <ol> of anchors, each followed by its detail panel."""
    steps, rest = [], []
    for line in body.splitlines():
        m = _STEP_RE.match(line.strip())
        (steps if m else rest).append(m or line)
    if not steps:
        return render_md(body)
    items, panels = [], []
    for m in steps:
        n, title, formula, file, ln, reads = m.groups()
        items.append(f'<li><a class="step-link" href="#step-{n}">{ESC(title)}</a></li>')
        panels.append(
            f'<div class="step-detail" id="step-{n}"><h3>{n}. {ESC(title)}</h3>'
            f'<pre><code>{ESC(formula)}</code></pre>'
            f'<p class="step-cite"><code>{ESC(file)}:{ln}</code></p>'
            + (f'<p class="step-reads">Reads {ESC(reads)}</p>' if reads else "") + "</div>")
    return (render_md("\n".join(rest)) + '<div class="calc-steps"><ol class="step-list">'
            + "".join(items) + "</ol>" + "".join(panels) + "</div>")


def _chip(kind: str, text: str, href: str = "") -> str:
    inner = f'<a href="{ESC(href)}">{ESC(text)}</a>' if href else ESC(text)
    return f'<span class="chip chip-{kind}">{inner}</span>'


def log_decisions(vault: Path, project: str, slug: str) -> list:
    """Confirmed decisions in the human log that name this feature."""
    p = vault / "projects" / project / "decisions.md"
    try:
        text = p.read_text(encoding="utf-8")
    except OSError:
        return []
    out = []
    for blk in re.split(r"^## ", text, flags=re.M)[1:]:
        head, _, rest = blk.partition("\n")
        m = re.match(r"(\S+)\s+—\s+(.*)", head.strip())
        fm = re.search(r"^feature:\s*(\S+)", rest, re.M)
        if not m or not fm or fm.group(1) != slug:
            continue
        q = re.search(r"^>\s*(.+)$", rest, re.M)
        src = re.search(r"^confirmed_from:\s*(\w+)\s+(\S+)", rest, re.M)
        out.append({"id": m.group(1), "title": m.group(2), "quote": q.group(1) if q else "",
                    "source": src.groups() if src else None, "status": "confirmed"})
    return out


def pending_candidates(vault: Path, project: str, slug: str) -> list:
    d = _read_json(vault / "projects" / project / "decisions_candidates.json", {})
    return [c for c in (d.get("candidates") or []) if isinstance(c, dict)
            and c.get("status") == "pending" and c.get("feature") == slug]


def _event_li(ev: dict, known: dict) -> str:
    chips = []
    if ev.get("sprint"):
        chips.append(_chip("sprint", ev["sprint"]))
    chips += [_chip("issue", f"#{n}") for n in ev.get("issues") or []]
    if ev.get("pr"):
        chips.append(_chip("pr", f"PR #{ev['pr']}"))
    sup = []
    for s in ev.get("supersedes") or []:
        tgt = known.get(s.get("commit") or "")
        label = f"supersedes #{s['issue']}" if s.get("issue") else "supersedes"
        sup.append(f'<a class="supersedes" href="#ev-{ESC(tgt)}">{ESC(label)}</a>' if tgt
                   else f'<span class="supersedes">{ESC(label)}</span>')
    return (f'<li class="h-ev" id="ev-{ESC(ev.get("commit", ""))}" data-kind="change">'
            f'<span class="h-date">{ESC(ev.get("date", ""))}</span> {ESC(ev.get("title", ""))} '
            + "".join(chips) + "".join(sup) + "</li>")


def _question_li(project: str, slug: str, q: str) -> str:
    hid = lambda n, v: f'<input type="hidden" name="{n}" value="{ESC(v)}">'  # noqa: E731
    return (f'<li class="q-item">{ESC(q)}<details class="q-answer"><summary>Answer and record decision</summary>'
            f'<form class="rv" method="post" action="/questions/{ESC(project)}/answer">'
            f'{hid("feature", slug)}{hid("question", q)}'
            '<label>Answer <textarea name="answer" required rows="3"></textarea></label>'
            '<label>Supersedes (optional decision id) <input type="text" name="supersedes"></label>'
            f'<button type="submit"{DISABLED}>Record decision</button></form></details></li>')


def _decision_li(project: str, d: dict, pending: bool) -> str:
    chips = _chip("decision", d["id"] if not pending else "candidate")
    if d.get("source"):
        kind, sid = d["source"]
        chips += _chip("pr" if kind == "pr" else "issue", f"{kind} {sid}")
    quote = f'<blockquote>{ESC(d.get("quote", ""))}</blockquote>' if d.get("quote") else ""
    btns = ""
    if pending:
        form = lambda act, label: (  # noqa: E731
            f'<form class="rv" method="post" action="/decisions/{ESC(project)}/{act}">'
            f'<input type="hidden" name="id" value="{ESC(d["id"])}">'
            f'<button type="submit"{DISABLED}>{label}</button></form>')
        btns = f'<div class="rq-actions">{form("confirm", "Confirm")}{form("dismiss", "Dismiss")}</div>'
    return (f'<li class="h-ev" id="dec-{ESC(d["id"])}" data-kind="decision">'
            f'<strong>{ESC(d.get("title") or d.get("quote", ""))}</strong> {chips}{quote}{btns}</li>')


def render_history(vault: Path, project: str, slug: str) -> str:
    hist = _read_json(vault / "projects" / project / "history.json", {})
    events = list((hist.get("features") or {}).get(slug) or [])
    events.sort(key=lambda e: (e.get("timestamp", ""), e.get("commit", "")), reverse=True)
    known = {e["commit"]: e["commit"] for e in events if e.get("commit")}
    decs = log_decisions(vault, project, slug)
    pend = pending_candidates(vault, project, slug)
    dec_lis = ([_decision_li(project, d, False) for d in decs]
               + [_decision_li(project, c, True) for c in pend])
    ev_lis = [_event_li(e, known) for e in events]
    body = ('<p class="hist-filter" aria-label="History filter">'
            '<a href="#history" data-hist-filter="all">All changes</a> · '
            '<a href="#history-decisions" data-hist-filter="decisions">Decisions only</a></p>')
    if not dec_lis and not ev_lis:
        return body + "<p>No history recorded for this feature yet. Decisions you record under Open questions land here.</p>"
    if dec_lis:
        body += ('<h3 id="history-decisions">Decisions</h3><ul class="history" data-hist-group="decisions">'
                 + "".join(dec_lis) + "</ul>")
    body += ('<h3 id="history-changes">Changes</h3><ul class="history" data-hist-group="changes">'
             + "".join(ev_lis) + "</ul>")
    return body


# ---- Wiki.dc.html layout (issue #182) ---------------------------------------------------

_LLM_RE = re.compile(r"\b(llm|claude|anthropic|openai|gpt)\b", re.I)
_RUNTIME_RE = re.compile(r"\(runtime:\s*([^)]+)\)")
_GENERATED_RE = re.compile(r"^_Generated by .*$", re.M)
_NONE = {"none", "- none", "n/a"}
_GENERATED_SECTIONS = ("where you see it", "tunables", "how it is calculated", "open questions", "debug")


def _catalog(vault: Path, project: str) -> list:
    try:
        return __import__("features_page").load(vault, project)
    except Exception:
        return []


def _graph(vault: Path, project: str, slug: str) -> dict:
    g = _read_json(vault / "projects" / project / "features" / f"{slug}.json", {})
    if g:
        import feature_words
        g["title"] = feature_words.display_name(vault, project, slug, g.get("title") or "")
    return g


def _gh(github: str, file: str, line="") -> str:
    if not github or not file:
        return ""
    return f"https://github.com/{github}/blob/HEAD/{file}" + (f"#L{line}" if line else "")


def _table_rows(body: str) -> list:
    rows = []
    for ln in body.splitlines():
        ln = ln.strip()
        if ln.startswith("|") and not re.match(r"^\|[\s:|-]+\|?$", ln):
            rows.append([c.strip().strip("`") for c in ln.strip("|").split("|")])
    return rows[1:]  # header dropped


def _bullets(body: str) -> list:
    out = [ln.strip()[2:].strip() for ln in body.splitlines() if ln.strip().startswith("- ")]
    return [b for b in out if b.lower() not in _NONE]


def _parse_steps(body: str) -> list:
    steps = []
    for line in body.splitlines():
        m = _STEP_RE.match(line.strip())
        if m:
            n, title, formula, file, ln, reads = m.groups()
            steps.append({"n": int(n), "title": title, "formula": formula, "file": file,
                          "line": int(ln), "reads": reads or ""})
    return steps


def _step_for_finding(steps: list, f: dict):
    """The step a 'Code contradicts doc' finding is about: its code location's file, at the
    step whose cited line is the closest at or before the finding's line."""
    code = (f.get("links") or [{}])[-1]
    cands = [s for s in steps if s["file"] == code.get("file")]
    if not cands:
        return None
    before = [s for s in cands if s["line"] <= (code.get("line") or 0)]
    return max(before, key=lambda s: s["line"]) if before else None


def _step_card(s: dict, finding, github: str, prefix: str, project: str = "") -> str:
    bad = finding is not None
    cite = f'{s["file"]}:{s["line"]}'
    url = _gh(github, s["file"], s["line"])
    code = f'<a class="step-code" href="{ESC(url)}">{ESC(cite)}</a>' if url else f'<code class="step-code">{ESC(cite)}</code>'
    why = f'<span class="step-plain">Reads {ESC(s["reads"])}.</span>' if s["reads"] else ""
    link = (f' · <a href="{ESC(prefix)}{ESC(project)}/findings/index.html#{ESC(finding["id"])}">See finding</a>' if bad else "")
    badge = ('<span class="badge-step badge-disagree">Docs disagree</span>' if bad
             else '<span class="badge-step badge-verified">Verified</span>')
    return (f'<li class="step-card{" step-bad" if bad else ""}" id="step-{s["n"]}">'
            f'<a class="step-num" href="#step-{s["n"]}" aria-label="Step {s["n"]}">{s["n"]}</a><span class="step-body"><b>{ESC(s["title"])}</b>{why}'
            f'<code class="step-formula">{ESC(s["formula"])}</code>'
            f'<span class="step-meta">{code}{link}</span></span>{badge}</li>')


def _fold_columns(m) -> str:
    """Long column lists fold into a details; the names stay in the DOM without JS."""
    cols = re.findall(r"<code>.*?</code>", m.group(2), flags=re.S)
    if len(cols) <= 8:
        return m.group(0)
    return (f'{m.group(1)} {" ".join(cols[:8])} <details class="cols-more"><summary>{len(cols) - 8} more columns</summary>'
            f'{" ".join(cols[8:])}</details>{m.group(3)}')


def _setting_rows(rows: list, steps: list, github: str) -> str:
    out = []
    for r in rows:
        if len(r) < 3:
            continue
        name, value, loc = r[0], r[1], r[2]
        file, _, ln = loc.partition(":")
        used = next((s for s in steps if re.search(rf"\b{re.escape(name)}\b", s["formula"] + " " + s["reads"])), None)
        near = used or next((s for s in steps if s["file"] == file), None)
        if used:
            what = f'Step {used["n"]}: {used["title"]}'
        elif near:
            what = f'Near step {near["n"]}: {near["title"]}'
        else:
            what = f"Defined in {Path(file).name}"
        url = _gh(github, file, ln)
        where = f'<a href="{ESC(url)}">{ESC(loc)}</a>' if url else f"<code>{ESC(loc)}</code>"
        out.append(f'<tr><td><code>{ESC(name)}</code></td><td>{ESC(value)}</td><td>{ESC(what)}</td><td>{where}</td></tr>')
    return "".join(out)


def _settings_section(rows_html: str) -> str:
    body = ('<div class="table-wrap"><table class="settings-table"><thead><tr><th>Name</th><th>Value</th>'
            '<th>What it changes</th><th>Where</th></tr></thead><tbody>' + rows_html + "</tbody></table></div>"
            if rows_html else "<p>This feature has no tunable settings.</p>")
    return f'<section class="wiki-section" id="settings" aria-labelledby="settings-h"><h2 id="settings-h">Settings</h2>{body}</section>'


def _history_rows(vault: Path, project: str, slug: str) -> str:
    hist = _read_json(vault / "projects" / project / "history.json", {})
    events = list((hist.get("features") or {}).get(slug) or [])
    known = {e["commit"] for e in events if e.get("commit")}
    replaced = {s.get("commit") for e in events for s in e.get("supersedes") or []}
    decs = log_decisions(vault, project, slug)
    used = set()

    def decision_for(ev):
        for d in decs:
            if d["source"] and ((d["source"][0] == "pr" and str(ev.get("pr")) == d["source"][1])
                                or d["source"][1] in (ev.get("commit"), str(ev.get("commit", ""))[:8])):
                used.add(d["id"])
                return d
        return None

    groups = {}
    for ev in events:
        groups.setdefault(ev.get("sprint") or ev.get("date", ""), []).append(ev)
    rows = []
    for label, evs in sorted(groups.items(), key=lambda kv: max(e.get("timestamp", "") for e in kv[1]), reverse=True):
        evs.sort(key=lambda e: (e.get("timestamp", ""), e.get("commit", "")), reverse=True)
        gone = all(e.get("commit") in replaced for e in evs)
        parts = []
        for ev in evs:
            d = decision_for(ev)
            title = ESC(ev.get("title", ""))
            if ev.get("commit") in replaced:
                title = f"<s>{title}</s>"
            elif d:
                title = f"<b>{title}</b>"
            dec = f' <b>Decision:</b> {ESC(d["title"])}.' if d else ""
            refs = "".join(f' <span class="chip chip-issue">#{ESC(str(n))}</span>' for n in ev.get("issues") or [])
            if ev.get("pr"):
                refs += f' <span class="chip chip-pr">PR #{ESC(str(ev["pr"]))}</span>'
            rep = ""
            for s in ev.get("supersedes") or []:
                label_s = f'replaces #{s["issue"]}' if s.get("issue") else "replaces an earlier change"
                tgt = s.get("commit")
                rep += (f' <a class="chip chip-replaces" href="#ev-{ESC(tgt)}">{ESC(label_s)}</a>' if tgt in known
                        else f' <span class="chip chip-replaces">{ESC(label_s)}</span>')
            parts.append(f'<div class="h-ev" id="ev-{ESC(ev.get("commit", ""))}">{title}{dec}{refs}{rep}</div>')
        rows.append(f'<div class="h-row{" superseded" if gone else ""}"><span class="h-label">{ESC(label)}</span>'
                    f'<span class="h-text">{"".join(parts)}</span></div>')
    for d in decs:
        if d["id"] not in used:
            rows.append(f'<div class="h-row" id="dec-{ESC(d["id"])}"><span class="h-label">decision</span>'
                        f'<span class="h-text"><b>Decision:</b> {ESC(d["title"])}</span></div>')
    for c in pending_candidates(vault, project, slug):
        li = _decision_li(project, c, True)
        rows.append(f'<div class="h-row"><span class="h-label">candidate</span><span class="h-text">'
                    f'{re.sub(r"^<li[^>]*>|</li>$", "", li)}</span></div>')
    return "".join(rows)


def _summary(pre: str) -> str:
    pre = _GENERATED_RE.sub("", re.sub(r"^# .*$", "", pre, flags=re.M)).strip()
    return pre.split("\n\n")[0].strip()


def _nav(vault, project, slug, cat, counts) -> str:
    items = [("calc", "How it is calculated"), ("settings", "Settings"), ("api", "API and data"),
             ("history", "History and decisions"),
             ("questions", f'Open questions · {counts["questions"]}'),
             ("issues", f'Known issues · {counts["issues"]}')]
    return ('<nav class="on-this-page" aria-label="On this page">'
            + '<div class="nav-label">On this page</div>'
            + "".join(f'<a href="#{i}">{ESC(t)}</a>' for i, t in items) + "</nav>")


def is_written(vault: Path, project: str, fid: str) -> bool:
    return (Path(vault) / "projects" / project / "wiki" / f"{fid}.md").is_file()


def confirmed_features(vault: Path, project: str) -> list:
    feats = [f for f in _catalog(Path(vault), project) if f.get("status") == "confirmed" and not f.get("merged_into")]
    return sorted(feats, key=lambda f: str(f.get("label") or f["id"]).lower())


def suggested_topics(vault: Path, project: str) -> list:
    """docs/calculations topics that are not confirmed features (still review items on the Features page)."""
    out = []
    for f in _catalog(Path(vault), project):
        if f.get("status") in ("confirmed", "dismissed") or f.get("merged_into"):
            continue
        if any(str(e).startswith("docs/calculations/") for e in f.get("evidence") or []):
            out.append(f)
    return sorted(out, key=lambda f: str(f.get("label") or f["id"]).lower())


def _doc_text(project: str, f: dict, targets_yaml=None) -> tuple:
    """(doc path, text) of the first docs/calculations evidence file readable in the project's local repo."""
    try:
        local = __import__("project_home")._target(project, targets_yaml).get("local")
    except Exception:
        local = None
    for e in f.get("evidence") or []:
        rel = str(e).split(":", 1)[0].strip()
        if not rel.startswith("docs/calculations/"):
            continue
        if local and ".." not in rel.split("/"):
            try:
                return rel, (Path(str(local)).expanduser() / rel).read_text(encoding="utf-8", errors="replace")
            except OSError:
                pass
        return rel, ""
    return "", ""


def _add_heading_ids(html: str) -> tuple:
    """Give every <h2> an id; return (html, [(id, text)])."""
    heads, seen = [], set()

    def sub(m):
        text = re.sub(r"<[^>]+>", "", m.group(2)).strip()
        base = _slug(text) or "section"
        i, n = base, 2
        while i in seen:
            i, n = f"{base}-{n}", n + 1
        seen.add(i)
        heads.append((i, text))
        return f'<h2 id="{i}"{m.group(1)}>{m.group(2)}</h2>'
    return re.sub(r"<h2([^>]*)>(.*?)</h2>", sub, html, flags=re.S), heads


def render_draft(vault: Path, project: str, f: dict, render_md, targets_yaml=None) -> str:
    """Draft page for a suggested docs/calculations topic: the doc itself, unchecked, with Confirm / Dismiss."""
    path, text = _doc_text(project, f, targets_yaml)
    title = str(f.get("label") or f["id"])
    body = render_md(text) if text.strip() else (
        f'<p class="muted">The doc {ESC(path or "for this topic")} could not be read from the local repo.</p>')
    body = re.sub(r"<h1[^>]*>.*?</h1>", "", body, count=1, flags=re.S)
    # links in the doc are relative to its repo folder and would 404 here: keep the text, drop the link
    body = re.sub(r'<a [^>]*href="(?!https?://|#|mailto:)[^"]*"[^>]*>(.*?)</a>', r"\1", body, flags=re.S)
    body, heads = _add_heading_ids(body)
    fid = ESC(f["id"])

    def form(action, label, cls):
        return (f'<form class="rv" method="post" action="/features/{ESC(project)}/{action}">'
                f'<input type="hidden" name="id" value="{fid}"><button type="submit" class="btn {cls}" '
                f'data-draft-action="{action}" disabled data-needs-server="1">{label}</button></form>')
    nav = ""
    if heads:
        nav = ('<nav class="on-this-page" aria-label="On this page"><div class="nav-label">On this page</div>'
               + "".join(f'<a href="#{i}">{ESC(t)}</a>' for i, t in heads) + "</nav>")
    return (f'<div class="wiki-layout">{nav}<main class="wiki-main"><header class="wiki-head"><div class="wiki-head-main">'
            f'<div class="wiki-kind">Draft · suggested topic</div><h1 class="wiki-title">{ESC(title)}</h1>'
            f'<p class="wiki-summary draft-note">From your docs, not checked against code.'
            f'{" Source: " + ESC(path) if path else ""}</p>'
            f'<div class="draft-actions">{form("confirm", "Confirm as feature", "btn-primary")}'
            f'{form("dismiss", "Dismiss", "btn-secondary")}</div></div></header>'
            f'<section class="wiki-section draft-body">{body}</section></main></div>')


def render_index(vault: Path, project: str) -> str:
    """<project>/wiki/index.html: every confirmed feature, with its page when one is written."""
    vault = Path(vault)
    feats = [f for f in _catalog(vault, project) if f.get("status") == "confirmed" and not f.get("merged_into")]
    if not feats:
        return (f'<h1>Wiki — {ESC(project)}</h1><div class="empty-state">No confirmed features for '
                f'<strong>{ESC(project)}</strong> yet, so there is nothing to document. Confirm features on the '
                f'Features page, then run <code>python3 wiki_sections.py {ESC(project)}</code>.</div>')
    written = sum(1 for f in feats if is_written(vault, project, f["id"]))
    todo = len(feats) - written
    note = f" {todo} not written yet; use Write it in the Features list." if todo else ""
    feats = sorted(feats, key=lambda f: str(f.get("label") or f["id"]).lower())
    items = []
    for f in feats:
        label = ESC(str(f.get("label") or f["id"]))
        if is_written(vault, project, f["id"]):
            items.append(f'<li><a href="{ESC(str(f["id"]))}.html">{label}</a></li>')
        else:
            items.append(f'<li>{label} <span class="muted">(not written yet)</span></li>')
    return (f'<h1>Wiki — {ESC(project)}</h1><p>{len(feats)} confirmed features, {written} written.{note} '
            f'Pick a feature below; each page explains how one feature works.</p>'
            f'<ul class="wiki-feature-list">{"".join(items)}</ul>')


def render_page(vault: Path, note, render_md, github: str = "") -> str:
    project, slug = note.rel.parts[1], note.rel.stem
    vault = Path(vault)
    prefix = "../" * (len(note.out_rel.parts) - 1)
    text = note.path.read_text(encoding="utf-8", errors="replace")
    pre, sections = split_sections(text)
    by = {h.strip().lower(): b for h, b in sections}
    graph = _graph(vault, project, slug)
    cat = _catalog(vault, project)
    me = next((f for f in cat if f["id"] == slug), {})

    steps = _parse_steps(next((b for h, b in sections if h.strip().lower().startswith("how it is calculated")), ""))
    try:
        findings = [f for f in __import__("findings").load(vault, project) if f["feature"] == slug
                    and f["status"] != "dismissed"]
    except Exception:
        findings = []
    flagged = {}
    for f in findings:
        if f["kind"] == "Code contradicts doc":
            s = _step_for_finding(steps, f)
            if s and s["n"] not in flagged:
                flagged[s["n"]] = f
    questions = _bullets(by.get("open questions", ""))
    try:
        done = __import__("decision_candidates").answered_questions(vault, project, slug)
    except Exception:
        done = set()
    questions = [q for q in questions if " ".join(q.split()) not in done]
    counts = {"questions": len(questions), "issues": len(findings)}

    # header
    title = graph.get("title") or me.get("label") or note.title
    summary = _summary(pre) or graph.get("summary", "")
    rt = _RUNTIME_RE.search(by.get("where you see it", ""))
    runtimes = [r.strip() for r in rt.group(1).split(",")] if rt else []
    uses_llm = bool(_LLM_RE.search(" ".join(
        [s["title"] + " " + s["formula"] for s in steps]
        + [f'{n.get("type", "")} {n.get("title", "")} {n.get("summary", "")}' for n in graph.get("nodes") or []])))
    callers = len(_table_rows(by.get("api reference", "")))
    chips = []
    if runtimes:
        chips.append("Runs on " + ", ".join(runtimes))
    chips.append("Uses an LLM" if uses_llm else "No LLM")
    chips.append(f"Used by {callers} caller{'' if callers == 1 else 's'}")
    kind = f'Feature · {me.get("status", "confirmed")} · {me.get("area") or "uncategorised"}'
    screen = str((me.get("screens") or [""])[0])
    shot = None
    if screen:
        try:
            shot = __import__("features_page").screen_capture(vault, project, screen)
        except Exception:
            shot = None
    if shot:
        slot = (f'<img class="shot" src="{ESC(prefix + shot)}" alt="Screenshot of the {ESC(screen)} screen" '
                f'loading="lazy">')
    elif screen:
        slot = f'<div class="screen-card"><b>{ESC(screen)}</b><span>screen</span></div>'
    else:
        slot = '<div class="screen-card"><span>No screen links to this feature, so there is no capture to show. Screens that use it appear here once the capture config names it.</span></div>'
    head = (
        '<header class="wiki-head"><div class="wiki-head-main">'
        f'<div class="wiki-kind">{ESC(kind)}</div><h1 class="wiki-title">{ESC(title)}</h1>'
        f'<p class="wiki-summary">{ESC(summary)}</p>'
        '<div class="wiki-chips">' + "".join(f'<span class="chip">{ESC(c)}</span>' for c in chips) + "</div>"
        '<div class="wiki-links">'
        f'<a href="{prefix}{ESC(project)}/map/{ESC(slug)}.html">Map</a>'
        + (f'<a href="{prefix}{ESC(project)}/diagrams/index.html">Diagram</a>' if show_diagrams() else "") +
        f'<a href="{prefix}{ESC(project)}/trace/{ESC(slug)}.html">Trace</a></div></div>'
        f'<div class="wiki-where"><div class="wiki-where-cap">Where it shows · {ESC(screen or "no screen")}</div>{slot}</div>'
        "</header>")

    parts = sorted(str(f.get("label") or f["id"]) for f in cat if f.get("merged_into") == slug)
    parts_sec = ('<section class="wiki-section" id="parts" data-ref="sort.parts" aria-labelledby="parts-h">'
                 '<h2 id="parts-h">Names that are part of this feature</h2><ul class="parts-list">'
                 + "".join(f"<li>{ESC(n)}</li>" for n in parts) + "</ul></section>") if parts else ""
    nbad = len(flagged)
    bad_note = (f'{nbad} of {len(steps)} steps disagree with the docs. ' if nbad else '')
    calc = "".join(_step_card(s, flagged.get(s["n"]), github, prefix, project) for s in steps) \
        or "<li>No calculation steps recorded yet.</li>"
    calc_sec = ('<section class="wiki-section" id="calc" aria-labelledby="calc-h"><h2 id="calc-h">How it is calculated</h2>'
                f'<p class="muted">Each step was checked against the code. {bad_note}A step that couldn\'t be checked becomes an open question.</p>'
                f'<ol class="calc-steps">{calc}</ol></section>')
    settings = _settings_section(_setting_rows(_table_rows(by.get("tunables", "")), steps, github))
    api_md = "\n\n".join(f"## {h}\n\n{b}" for h, b in sections if h.strip().lower() not in _GENERATED_SECTIONS)
    api_md = re.sub(r"^## ", "### ", api_md, flags=re.M)
    api_sec = ('<section class="wiki-section" id="api" aria-labelledby="api-h"><h2 id="api-h">API and data</h2>'
               + re.sub(r"(<p>Access: [^<]*Columns:)(.*?)(</p>)", _fold_columns, render_md(api_md), flags=re.S)
               + "</section>")
    hist_rows = _history_rows(vault, project, slug) or "<p>No history recorded for this feature yet. Decisions you record under Open questions land here.</p>"
    hist_sec = ('<section class="wiki-section" id="history" data-history aria-labelledby="hist-h">'
                f'<h2 id="hist-h">History and decisions</h2><div class="history-table">{hist_rows}</div></section>')
    q_body = f'<ul class="q-list">{"".join(_question_li(project, slug, q) for q in questions)}</ul>' \
        if questions else "<p>No open questions. Every step was checked against the code.</p>"
    q_sec = f'<section class="wiki-section wiki-questions" id="questions" aria-labelledby="q-h"><h2 id="q-h">Open questions</h2>{q_body}</section>'
    issues = "".join(
        f'<li><span class="kind-tag">{ESC(f["kind"])}</span> <b>{ESC(f["title"])}</b><br>'
        f'<span class="muted">{ESC(f["detail"])}</span> '
        f'<a href="{ESC(prefix)}{ESC(project)}/findings/index.html#{ESC(f["id"])}">Open the finding</a></li>' for f in findings)
    i_sec = ('<section class="wiki-section" id="issues" aria-labelledby="i-h"><h2 id="i-h">Known issues</h2>'
             + (f'<ul class="issue-list">{issues}</ul>' if issues else "<p>No known issues for this feature.</p>") + "</section>")
    return (f'<div class="wiki-layout">{_nav(vault, project, slug, cat, counts)}'
            f'<div class="wiki-main">{head}{parts_sec}{calc_sec}{settings}{api_sec}{hist_sec}{q_sec}{i_sec}</div></div>')


CSS = """
.wiki-layout { display: flex; flex-wrap: wrap; gap: 28px; align-items: flex-start; }
.on-this-page { flex: 1 1 200px; max-width: 220px; display: flex; flex-direction: column; gap: 4px;
  font-size: 14px; position: sticky; top: .5rem; }
.on-this-page a, .on-this-page .nav-off { padding: 6px 12px; border-radius: 6px; text-decoration: none; color: var(--text); }
.on-this-page .nav-off { color: var(--text-muted); }
.on-this-page a.nav-current { background: var(--text); color: var(--bg); font-weight: 500; }
.nav-label { font: 500 12px var(--mono); color: var(--text-muted); text-transform: uppercase; margin-bottom: 6px; }
.nav-label-gap { margin-top: 16px; }
.wiki-main { flex: 999 1 600px; min-width: 0; display: flex; flex-direction: column; gap: 28px; }
.wiki-head { display: flex; flex-wrap: wrap; gap: 24px; align-items: flex-start; }
.wiki-head-main { flex: 1 1 360px; display: flex; flex-direction: column; gap: 10px; }
.wiki-kind { font: 500 12px var(--mono); color: var(--text-muted); text-transform: uppercase; }
.wiki-title { margin: 0; line-height: 1.05; }
.wiki-summary { margin: 0; font-size: 18px; line-height: 1.5; }
.wiki-chips { display: flex; flex-wrap: wrap; gap: 8px; font-size: 13px; }
.wiki-chips .chip { margin: 0; padding: 5px 10px; background: var(--paper-2); }
.wiki-links { display: flex; gap: 16px; font-size: 14px; }
.wiki-where { flex: 0 1 380px; min-width: 280px; }
.wiki-where-cap { font: 500 12px var(--mono); color: var(--text-muted); margin-bottom: 6px; }
.wiki-where .shot { max-width: 100%; border: 1px solid var(--border); border-radius: 10px; }
.screen-card { display: flex; flex-direction: column; gap: 4px; padding: 28px 20px; background: var(--surface);
  border: 1px solid var(--border); border-radius: 10px; }
.screen-card span { color: var(--text-muted); font-size: 13px; }
.wiki-section { display: flex; flex-direction: column; gap: 12px; }
.wiki-section h2 { margin: 0; font-size: 22px; }
.muted { color: var(--text-muted); font-size: 14px; margin: 0; }
.calc-steps { margin: 0; padding: 0; list-style: none; display: flex; flex-direction: column; gap: 10px; }
.step-card { display: flex; gap: 16px; background: var(--bg); border: 1px solid var(--border); border-radius: 10px; padding: 16px; }
.step-card.step-bad { border: 1.5px solid #bf4520; }
.step-card:target { background: var(--accent-tint); }
.step-num { text-decoration: none; font: 400 30px/1 var(--serif, serif); color: var(--text-muted); width: 24px; flex: none; }
.step-bad .step-num { color: #bf4520; }
.step-body { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 6px; }
.step-plain { font-size: 14px; line-height: 1.5; }
.step-formula { font-size: 12px; white-space: pre-wrap; overflow-wrap: anywhere; color: var(--text-muted); }
.step-meta { font-size: 13px; font-family: var(--mono); }
.badge-step { align-self: flex-start; padding: 4px 10px; border-radius: 999px; font-size: 12px; font-weight: 500; }
.badge-verified { background: #e6f2ea; color: #1f6b3d; }
.badge-disagree { background: #fbeee8; color: #a63a19; }
.table-wrap { background: var(--bg); border: 1px solid var(--border); border-radius: 10px; overflow-x: auto; }
.settings-table { width: 100%; border-collapse: collapse; font-size: 14px; }
.settings-table th { text-align: left; font: 500 12px var(--mono); color: var(--text-muted); text-transform: uppercase; }
.settings-table th, .settings-table td { padding: 12px 16px; border-bottom: 1px solid var(--border); }
.history-table { background: var(--bg); border: 1px solid var(--border); border-radius: 10px; padding: 8px 20px; }
.h-row { display: flex; flex-wrap: wrap; gap: 16px; padding: 14px 0; border-bottom: 1px solid var(--border); }
.h-row:last-child { border-bottom: 0; }
.h-row.superseded { color: var(--text-muted); }
.h-label { width: 92px; flex: none; font: 500 13px var(--mono); }
.h-text { flex: 1 1 300px; font-size: 14px; line-height: 1.5; }
.h-ev { padding: 2px 0; }
.chip[class*="chip-"] { display: inline-block; min-height: 0; margin-left: .3rem; padding: 0 .4rem; font-size: 12px;
  border: 1px solid var(--border); border-radius: 999px; }
.chip-replaces { background: var(--surface); color: var(--accent); }
.q-answer { margin-top: 6px; }
.q-answer summary { cursor: pointer; color: #bf4520; }
.q-answer label { display: block; margin: 6px 0; }
.wiki-questions { background: var(--bg); border: 1px dashed #bf4520; border-radius: 10px; padding: 16px 20px; }
.issue-list { padding-left: 1.2rem; }
.kind-tag { font: 500 12px var(--mono); color: var(--text-muted); }
.draft-actions { display: flex; gap: 12px; }
.draft-actions form { margin: 0; }
@media (max-width: 720px) { .on-this-page { position: static; max-width: none; } }
"""
