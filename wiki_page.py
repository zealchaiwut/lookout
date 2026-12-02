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
        return body + "<p>No history recorded for this feature yet.</p>"
    if dec_lis:
        body += ('<h3 id="history-decisions">Decisions</h3><ul class="history" data-hist-group="decisions">'
                 + "".join(dec_lis) + "</ul>")
    body += ('<h3 id="history-changes">Changes</h3><ul class="history" data-hist-group="changes">'
             + "".join(ev_lis) + "</ul>")
    return body


def render_page(vault: Path, note, render_md) -> str:
    project, slug = note.rel.parts[1], note.rel.stem
    vault = Path(vault)
    _, sections = split_sections(note.path.read_text(encoding="utf-8", errors="replace"))
    pre = split_sections(note.path.read_text(encoding="utf-8", errors="replace"))[0]
    pre = re.sub(r"^# .*$", "", pre, flags=re.M)  # page <h1> already carries the title
    out = [render_md(pre)]
    toc = []
    for head, body in sections:
        sid = _slug(head)
        toc.append((sid, head))
        inner = render_steps(body, render_md) if head.strip().lower().startswith("how it is calculated") \
            else render_md(body)
        out.append(f'<section class="wiki-section" id="{sid}"><h2>{ESC(head)}</h2>{inner}</section>')
    toc.append(("history-and-decisions", "History and decisions"))
    out.append('<section class="wiki-section" id="history-and-decisions" data-history>'
               '<h2 id="history">History and decisions</h2>'
               + render_history(vault, project, slug) + "</section>")
    nav = ('<nav class="on-this-page" aria-label="On this page"><h2>On this page</h2><ul>'
           + "".join(f'<li><a href="#{s}">{ESC(h)}</a></li>' for s, h in toc) + "</ul></nav>")
    return f'<div class="wiki-layout">{nav}<div class="wiki-main">{"".join(out)}</div></div>'


CSS = """
.wiki-layout { display: grid; grid-template-columns: 12rem minmax(0, 1fr); gap: 1.5rem; }
.on-this-page { position: sticky; top: .5rem; align-self: start; font-size: 13px; }
.on-this-page h2 { font-size: 12px; text-transform: uppercase; color: var(--text-muted); margin: 0 0 .4rem; }
.on-this-page ul { list-style: none; margin: 0; padding: 0; }
.on-this-page a { display: block; padding: .15rem 0; text-decoration: none; }
.step-list { padding-left: 1.2rem; }
.step-detail { border-left: 3px solid var(--border); padding: .1rem .8rem; margin: .6rem 0; }
.step-detail:target { border-left-color: var(--accent); background: var(--accent-tint); }
.calc-steps.js .step-detail { display: none; }
.calc-steps.js .step-detail.open, .calc-steps.js .step-detail:target { display: block; }
.history { list-style: none; padding: 0; }
.h-ev { padding: .4rem 0; border-bottom: 1px solid var(--border); }
.h-date { font-family: var(--mono); color: var(--text-muted); margin-right: .4rem; }
.chip { display: inline-block; margin-left: .3rem; padding: 0 .4rem; font-size: 12px;
  border: 1px solid var(--border); border-radius: 999px; }
.chip-decision { border-color: var(--accent); }
.supersedes { margin-left: .4rem; font-size: 12px; }
@media (max-width: 720px) { .wiki-layout { grid-template-columns: minmax(0, 1fr); }
  .on-this-page { position: static; } }
"""
