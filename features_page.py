"""features_page.py — the Features home page (site/features/index.html).

Reads vault/projects/<target>/features.yaml and renders: header counts, the
4-step discovery strip, a feature tree, per-feature detail cards and a review
queue. Review buttons are rendered `disabled`; serve_site.py strips that marker
when it serves the page, so a static file:// copy is read-only.
"""
import html
from pathlib import Path

import atlas_map
import feature_catalog

DISABLED = ' disabled data-needs-server="1"'
ESC = html.escape


def load(vault: Path, project: str) -> list:
    p = Path(vault) / "projects" / project / "features.yaml"
    if not p.is_file():
        return []
    try:
        return feature_catalog.parse_catalog(p)
    except Exception:
        return []


def visible(feats: list) -> list:
    return [f for f in feats if f.get("status") != "dismissed" and not f.get("merged_into")]


def catalog_entries(vault: Path, project: str) -> list:
    """Tree entries (slug/title/area/screen/status) for the sidebar tree."""
    return [{"slug": f["id"], "title": f.get("label") or f["id"], "area": f.get("area") or "",
             "screen": (f.get("screens") or [""])[0], "screens": list(f.get("screens") or []),
             "status": f.get("status", "candidate")}
            for f in visible(load(vault, project))]


def found_by(f: dict) -> str:
    ev = f.get("evidence") or []
    if any(e.startswith("llm:") for e in ev):
        return "llm"
    if any(e.startswith(("README.md", "PRODUCT.md")) or "topic document" in e for e in ev):
        return "docs"
    return "code"


def counts(feats: list) -> dict:
    vis = visible(feats)
    c = {"docs": 0, "code": 0, "llm": 0, "confirmed": 0}
    for f in vis:
        c[found_by(f)] += 1
        if f.get("status") == "confirmed":
            c["confirmed"] += 1
    c["features"] = len(vis)
    c["areas"] = len({f.get("area") for f in vis if f.get("area")})
    return c


def _form(project, fid, action, label, extra=""):
    return (f'<form class="rv" method="post" action="/features/{ESC(project)}/{action}">'
            f'<input type="hidden" name="id" value="{ESC(fid)}">{extra}'
            f'<button type="submit"{DISABLED}>{label}</button></form>')


def _queue_item(project, f, others):
    fid = f["id"]
    opts = "".join(f'<option value="{ESC(o)}">{ESC(o)}</option>' for o in others if o != fid)
    merge = _form(project, fid, "merge", "Merge into",
                  f'<select name="into" aria-label="Merge {ESC(fid)} into"{DISABLED}>{opts}</select>')
    rename = _form(project, fid, "rename", "Rename",
                   f'<input name="label" value="{ESC(f.get("label") or fid)}" '
                   f'aria-label="New name for {ESC(fid)}"{DISABLED}>')
    return (f'<li class="rq-item"><a href="#d-{ESC(project)}-{ESC(fid)}">{ESC(f.get("label") or fid)}</a> '
            f'<span class="rq-by">found by {found_by(f)}</span>'
            f'<div class="rq-actions">{_form(project, fid, "confirm", "Confirm")}{merge}{rename}'
            f'{_form(project, fid, "dismiss", "Dismiss")}</div></li>')


def _detail(project, f, by_rel, atlas_map=None):
    fid = f["id"]
    base = f"projects/{project}"
    wiki = by_rel.get(f"{base}/atlas/{fid}.md")
    diagram = None
    if wiki is not None:
        try:
            if "```mermaid" in wiki.path.read_text(encoding="utf-8", errors="replace"):
                diagram = wiki
        except OSError:
            pass
    tiles = []
    for label, note in (("Wiki", wiki), ("Diagram", diagram),
                        ("Logic wiki", by_rel.get(f"{base}/wiki/{fid}.md")),
                        ("Trace", by_rel.get(f"{base}/trace/{fid}.md")),
                        ("Map", by_rel.get(f"{base}/map/{fid}.md"))):
        if note is not None:
            tiles.append(f'<a class="tile" href="../{ESC(note.out_rel.as_posix())}">{label}</a>')
        else:
            tiles.append(f'<span class="tile off" aria-disabled="true">{label}</span>')

    def ul(items):
        return ("<ul>" + "".join(f"<li><code>{ESC(str(i))}</code></li>" for i in items) + "</ul>"
                if items else "<p class=\"none\">none recorded</p>")

    notes = (atlas_map or {}).get(fid) or []
    notes_html = ""
    if notes:
        notes_html = ("<h4>Atlas notes</h4><ul class=\"atlas-notes\">" + "".join(
            f'<li><code>{ESC(n["note"])}</code> {ESC(n.get("title") or "")}</li>'
            for n in notes) + "</ul>")
    status = f.get("status", "candidate")
    return (
        f'<article class="detail" id="d-{ESC(project)}-{ESC(fid)}">'
        f'<h3>{ESC(f.get("label") or fid)}</h3>'
        f'<p><span class="status {ESC(status)}">{ESC(status)}</span> · area: '
        f'{ESC(f.get("area") or "—")}</p>'
        f'<h4>Found by</h4>{ul(f.get("evidence") or [])}'
        f'<h4>Screens</h4>{ul(f.get("screens") or [])}'
        f'<h4>Key files</h4>{ul(f.get("files") or [])}{notes_html}'
        f'<div class="tiles">{"".join(tiles)}</div></article>')


def _tree(project, feats):
    groups: dict = {}
    for f in feats:
        groups.setdefault(f.get("area") or "Uncategorized", []).append(f)
    out = []
    for area in sorted(groups):
        leaves = "".join(
            f'<li class="ft-leaf" data-id="{ESC(f["id"])}"><span class="ft-dot'
            f'{"" if f.get("status") == "confirmed" else " candidate"}" '
            f'title="{ESC(f.get("status", ""))}"></span>'
            f'<a href="#d-{ESC(project)}-{ESC(f["id"])}">{ESC(f.get("label") or f["id"])}</a></li>'
            for f in groups[area])
        out.append(f'<details open><summary>{ESC(area)} <span class="count">{len(groups[area])}'
                   f'</span></summary><ul>{leaves}</ul></details>')
    return '<nav class="feature-tree" aria-label="Features">' + "".join(out) + "</nav>"


def render_body(vault: Path, projects: list, notes: list) -> str:
    by_rel = {n.rel.as_posix(): n for n in notes}
    sections = []
    total = {"features": 0, "areas": 0}
    for project in projects:
        feats = load(vault, project)
        if not feats:
            continue
        vis = visible(feats)
        c = counts(feats)
        total["features"] += c["features"]
        total["areas"] += c["areas"]
        cands = [f for f in vis if f.get("status") == "candidate"]
        ids = [f["id"] for f in vis]
        loaded = atlas_map.load_map(vault, project)
        amap = loaded.get("mapped") or {}
        unm = loaded.get("unmapped") or []
        unm_html = ("<h3>Unmapped atlas notes <span class=\"count\">%d</span></h3><ul class=\"unmapped\">" % len(unm)
                    + "".join(f'<li><code>{ESC(u["note"])}</code> {ESC(u.get("title") or "")}</li>'
                              for u in unm) + "</ul>") if unm else ""
        strip = (
            '<ol class="strip">'
            f'<li><b>{c["docs"]}</b> Your docs</li>'
            f'<li><b>{c["code"]}</b> Code signals</li>'
            f'<li><b>{c["llm"]}</b> LLM names and groups</li>'
            f'<li><b>{c["confirmed"]}</b> You confirm</li></ol>')
        queue = ("<ul class=\"queue\">" + "".join(_queue_item(project, f, ids) for f in cands) + "</ul>"
                 if cands else "<p class=\"none\">Nothing waiting for review.</p>")
        sections.append(
            f'<section class="fp" id="p-{ESC(project)}"><h2>{ESC(project)}</h2>{strip}'
            f'<div class="fp-cols"><div>{_tree(project, vis)}</div>'
            f'<div class="details">{"".join(_detail(project, f, by_rel, amap) for f in vis)}</div></div>'
            f'<h3>Review queue <span class="count">{len(cands)}</span></h3>{queue}{unm_html}</section>')
    if not sections:
        sections.append("<p>No feature catalog yet. Run <code>python3 catalog_seed.py &lt;target&gt;</code>.</p>")
    return (f"<h1>Features</h1><p class=\"fp-counts\">{total['features']} features · "
            f"{total['areas']} areas</p>"
            '<p class="fp-note">Review buttons work only while <code>serve_site.py</code> is running.</p>'
            + "".join(sections))


CSS = """\
.strip { display: flex; gap: 1rem; list-style: none; padding: 0; margin: .5rem 0 1rem; }
.strip li { border: 1px solid var(--border); border-radius: 4px; padding: .4rem .8rem; }
.strip b { font-size: 1.2em; margin-right: .3rem; }
.fp-cols { display: grid; grid-template-columns: 16rem 1fr; gap: 1.5rem; align-items: start; }
.fp .feature-tree ul { list-style: none; padding-left: .8rem; margin: 0; }
.fp .ft-leaf { display: flex; gap: .4rem; align-items: center; }
.fp .ft-dot { width: .6rem; height: .6rem; border-radius: 50%; background: var(--accent); flex: none; }
.fp .ft-dot.candidate { background: transparent; border: 1.5px solid var(--accent); }
.detail { border: 1px solid var(--border); border-radius: 4px; padding: .6rem 1rem; margin-bottom: .8rem; }
.detail:target { outline: 2px solid var(--accent); }
.tiles { display: flex; gap: .5rem; }
.tile { border: 1px solid var(--border); border-radius: 3px; padding: .2rem .7rem; text-decoration: none; }
.tile.off { opacity: .45; }
.queue { list-style: none; padding: 0; }
.rq-item { border-bottom: 1px solid var(--border); padding: .5rem 0; }
.rq-actions { display: flex; gap: .6rem; flex-wrap: wrap; margin-top: .3rem; }
.rv { display: inline-flex; gap: .3rem; }
.none, .fp-note { color: var(--muted, #666); }
"""
