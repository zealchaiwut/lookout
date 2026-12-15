"""features_page.py — the Features home page (site/features/index.html).

Reads vault/projects/<target>/features.yaml and renders: header counts, the
4-step discovery strip, a feature tree, per-feature detail cards and a review
queue. Review buttons are rendered `disabled`; serve_site.py strips that marker
when it serves the page, so a static file:// copy is read-only.
"""
import difflib
import html
import json
import re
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


def _area(f) -> str:
    """Area name from features.yaml; Unsorted when it is missing or only punctuation (a bare dot)."""
    a = str(f.get("area") or "").strip()
    return a if re.search(r"[A-Za-z0-9]", a) else "Unsorted"


def is_source(area: str) -> bool:
    """True when the area is a doc folder/file (README.md, docs/features, PRODUCT.md) rather than a real area."""
    a = str(area).strip()
    return a.lower().endswith(".md") or a.lower().startswith(("docs/", "doc/")) or a.lower() in ("docs", "doc")


def _code_area(f) -> str:
    """Code area for Group by: top folder of the first file, else the feature's own area."""
    for p in f.get("files") or []:
        p = str(p).strip("./")
        if "/" in p:
            return p.split("/")[0]
    return "Unsorted" if not (f.get("files") or []) and is_source(_area(f)) else _area(f)


def _entry(f):
    return ((f.get("entry_points") or [""])[0]) or ((f.get("files") or [""])[0])


def _summary(f):
    if f.get("summary"):
        return str(f["summary"])
    ev = (f.get("evidence") or [""])[0]
    return str(ev)


def _graph(vault, project, fid):
    if vault is None:
        return {}
    p = Path(vault) / "projects" / project / "features" / f"{fid}.json"
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _files(vault, project, f) -> set:
    fs = set(f.get("files") or [])
    if vault is not None and not fs:
        p = Path(vault) / "projects" / project / "features" / f"{f['id']}.files.json"
        try:
            fs = set(json.loads(p.read_text(encoding="utf-8")))
        except (OSError, ValueError, TypeError):
            pass
    return fs


def _symbol(ep: str) -> str:
    return str(ep).split("::")[-1].strip()


def _norm_label(s) -> str:
    return " ".join(re.sub(r"[^a-z0-9]+", " ", str(s).lower()).split())


def _label_close(a: str, b: str) -> bool:
    """difflib ratio >= 0.9, with the cheap upper bounds checked first (same result, far faster)."""
    sm = difflib.SequenceMatcher(None, a, b)
    return sm.real_quick_ratio() >= 0.9 and sm.quick_ratio() >= 0.9 and sm.ratio() >= 0.9


def hints(feats: list, vault=None, project=None) -> dict:
    """id -> {"into", "kind", "reason"}: the strongest hint that a candidate is part of another feature.

    Signals, strongest first: shares 2+ files; the candidate's entry point is called by the other
    feature's graph; a near-duplicate label. Files and graphs come from the feature yaml and, when a
    vault is given, vault/projects/<project>/features/<id>.{files.json,json}.
    """
    live = [f for f in feats if not f.get("merged_into")]
    files = {f["id"]: _files(vault, project, f) for f in live}
    graphs = {}
    out = {}
    for f in live:
        if f.get("status") != "candidate":
            continue
        best = None  # (rank, strength, into, kind, reason)
        lab = _norm_label(f.get("label") or f["id"])
        syms = {_symbol(e) for e in f.get("entry_points") or [] if e}
        for o in live:
            if o["id"] == f["id"] or o.get("status") == "dismissed":
                continue
            conf = 1 if o.get("status") == "confirmed" else 0
            shared = sorted(files[f["id"]] & files[o["id"]])
            if len(shared) >= 2:
                cand = (3, conf, len(shared), o["id"], "files",
                        f"shares {len(shared)} files with {o.get('label') or o['id']}: {', '.join(shared[:3])}")
            else:
                cand = None
                if syms and vault is not None:
                    g = graphs.setdefault(o["id"], _graph(vault, project, o["id"]))
                    called = {n.get("symbol") for n in g.get("nodes") or []} - \
                        {_symbol(e) for e in o.get("entry_points") or []}
                    called |= {e.get("to") for e in g.get("edges") or []}
                    hit = sorted(x for x in syms & called if x)
                    if hit:
                        cand = (2, conf, 1, o["id"], "called",
                                f"{hit[0]} is called by the entry point of {o.get('label') or o['id']}")
                if cand is None:
                    ol = _norm_label(o.get("label") or o["id"])
                    if ol == lab or (len(lab) > 8 and _label_close(lab, ol)):
                        cand = (1, conf, 1, o["id"], "label",
                                f"its name is nearly the same as {o.get('label') or o['id']}")
            if cand and (best is None or cand[:3] > best[:3]):
                best = cand
        if best:
            out[f["id"]] = {"into": best[3], "kind": best[4], "reason": best[5]}
    return out


def duplicates(feats: list, vault=None, project=None) -> dict:
    """id -> id of the feature a candidate likely duplicates (one of its hints)."""
    return {k: v["into"] for k, v in hints(feats, vault, project).items()}


def _route_key(route):
    r = re.sub(r"\.[a-z0-9]+$", "", str(route).strip("/"))
    return re.sub(r"[^a-z0-9]+", "-", r.lower()).strip("-")


def screen_capture(vault, project, screen):
    """Path (relative to vault) of the latest desktop capture of a screen, or None.

    Matches desktop/<slug>.png and, for captures written by capture.py, the route in screens.json."""
    root = Path(vault) / "projects" / project / "screens"
    if not root.is_dir():
        return None
    slug = _slug(Path(str(screen)).stem if "/" in str(screen) else screen)
    for d in sorted((p for p in root.iterdir() if p.is_dir()), reverse=True):
        for cand in (d / "desktop" / f"{slug}.png", d / f"{slug}.png"):
            if cand.is_file():
                return cand.relative_to(vault).as_posix()
        try:
            entries = json.loads((d / "screens.json").read_text())
        except (OSError, ValueError):
            continue
        for e in entries if isinstance(entries, list) else []:
            k = _route_key(e.get("route", ""))
            if e.get("viewport") == "desktop" and e.get("screen") and (d / e["screen"]).is_file() \
                    and slug in (k, k.rsplit("-", 1)[-1]):
                return (d / e["screen"]).relative_to(vault).as_posix()
    return None


def _where(vault, project, f):
    screens = f.get("screens") or []
    if not screens:
        return ""
    name = str(screens[0])
    shot = screen_capture(vault, project, name) if vault is not None else None
    if shot:
        body = (f'<img class="shot" src="../../{ESC(shot)}" alt="Screenshot of the {ESC(name)} screen" loading="lazy">'
                f'<span class="shot-cap">{ESC(name)}</span>')
    else:
        body = f'<div class="screen-card"><b>{ESC(name)}</b><span>screen</span></div>'
    return f'<div class="where"><h4>Where you see it</h4>{body}</div>'


def _slug(s):
    return re.sub(r"[^a-z0-9]+", "-", str(s).lower()).strip("-") or "uncategorized"


def _form(project, fid, action, label, extra="", primary=False):
    cls = ' class="btn btn-primary"' if primary else ' class="btn btn-secondary"'
    return (f'<form class="rv" method="post" action="/features/{ESC(project)}/{action}">'
            f'<input type="hidden" name="id" value="{ESC(fid)}">{extra}'
            f'<button type="submit"{cls}{DISABLED}>{label}</button></form>')


def _actions(project, f, confirmed_ids, pre=None):
    fid = f["id"]
    has_targets = any(o != fid for o in confirmed_ids)
    pv = f' value="{ESC(pre)}"' if pre else ""
    # One shared <datalist id="merge-targets-<project>"> per page keeps the page small (#202).
    merge = (_form(project, fid, "merge", "Merge into",
                   f'<input name="into" list="merge-targets-{ESC(project)}"{pv} aria-label="Merge into">')
             if has_targets else "")
    rename = _form(project, fid, "rename", "Rename",
                   f'<input name="label" value="{ESC(f.get("label") or fid)}" '
                   f'aria-label="New name">')
    return (f'<div class="rq-actions">{_form(project, fid, "confirm", "Confirm", primary=True)}{merge}{rename}'
            f'{_form(project, fid, "dismiss", "Dismiss")}</div>')


def _evidence_block(title, items, ul) -> str:
    """An evidence group; empty groups are left out so a per-project page stays small (#202)."""
    return f"<h5>{title}</h5>{ul(items)}" if items else ""


def _detail(project, f, by_rel, atlas_map=None, confirmed_ids=None, hint=None, where=""):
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
    tiles, missing = [], []
    for label, note in (("Wiki", wiki), ("Diagram", diagram),
                        ("Logic wiki", by_rel.get(f"{base}/wiki/{fid}.md")),
                        ("Trace", by_rel.get(f"{base}/trace/{fid}.md")),
                        ("Map", by_rel.get(f"{base}/map/{fid}.md"))):
        if note is not None and label == "Diagram" and wiki is not None and note is wiki:
            tiles[-1] = tiles[-1].replace(">Wiki</a>", ">Wiki + diagram</a>")  # same page: one tile (#202)
        elif note is not None:
            tiles.append(f'<a class="tile" href="../../{ESC(note.out_rel.as_posix())}">{label}</a>')
        else:
            missing.append(label)
    if missing:  # one grey tile, not one per gap: keeps a 150-feature page small
        tiles.append(f'<span class="tile off" aria-disabled="true">No {ESC(" / ".join(missing))}</span>')

    def ul(items):
        return ("<ul>" + "".join(f"<li><code>{ESC(str(i))}</code></li>" for i in items) + "</ul>"
                if items else "<p class=\"none\">none recorded</p>")

    notes = [n for n in ((atlas_map or {}).get(fid) or [])
             if n.get("note") != fid and (n.get("title") or "") != (f.get("label") or "")]  # the Wiki tile already says it
    notes_html = ""
    if notes:
        notes_html = ("<h4>Atlas notes</h4><ul class=\"atlas-notes\">" + "".join(
            f'<li><code>{ESC(n["note"])}</code> {ESC(n.get("title") or "")}</li>'
            for n in notes) + "</ul>")
    status = f.get("status", "candidate")
    kind = "Suggested" if status == "candidate" else status.capitalize()
    area = _area(f)
    summ = full_summ = _summary(f)
    if summ and "feature table entry" in summ and (f.get("label") or fid) in summ:
        summ = ""  # restates the label; keeps a 150-feature page small
    eps = f.get("entry_points") or []
    dup = (f'<div class="hint" data-hint="{ESC(hint["kind"])}"><b>Looks like part of {ESC(hint["into"])}.</b> '
           f'<span class="why">{ESC(hint["reason"])}</span></div>' if hint else "")
    actions = (_actions(project, f, confirmed_ids or [], hint["into"] if hint else None)
               if status == "candidate" else "")
    return (
        f'<article class="detail" id="d-{ESC(project)}-{ESC(fid)}" data-id="{ESC(fid)}" data-status="{ESC(status)}">'
        f'<div class="kind">{ESC(kind)} · {"Source" if is_source(area) else "Area"}: {ESC(area)}</div>'
        f'<h3>{ESC(f.get("label") or fid)} <span class="status {ESC(status)}">{ESC(status)}</span></h3>'
        + (f'<p class="summary">{ESC(summ)}</p>' if summ else "") + dup + actions + where +
        '<div class="evidence"><h4>Evidence</h4>'
        + _evidence_block("Entry point", eps[:1], ul) + _evidence_block("Files", f.get("files"), ul)
        + f'<h5>Found by</h5><p>{ESC(found_by(f))}</p>'
        + _evidence_block("Evidence", [e for e in (f.get("evidence") or []) if e != full_summ], ul) + _evidence_block("Screens", f.get("screens"), ul)
        + (f'<h5>Linked to code</h5><div class="tiles">{"".join(tiles)}</div>' if tiles else "")
        + f'{notes_html}</div></article>')


def _stub(project, f):
    """Light detail for suggestions outside the review queue: enough to open from a link (#207)."""
    fid = f["id"]
    status = f.get("status", "candidate")
    summ = _summary(f)
    return (f'<article class="detail stub" id="d-{ESC(project)}-{ESC(fid)}" data-id="{ESC(fid)}" '
            f'data-status="{ESC(status)}" data-lazy="1">'
            f'<div class="kind">{ESC(status.capitalize())} · {ESC(_area(f))}</div>'
            f'<h3>{ESC(f.get("label") or fid)} <span class="status {ESC(status)}">{ESC(status)}</span></h3>'
            + (f'<p class="summary">{ESC(summ)}</p>' if summ else "")
            + (f'<h5>Entry point</h5><p><code>{ESC(_entry(f))}</code></p>' if _entry(f) else "")
            + f'<h5>Found by</h5><p>{ESC(found_by(f))}</p></article>')


def _row(project, f, dup, selected):
    fid = f["id"]
    status = f.get("status", "candidate")
    label = {"confirmed": "Confirmed", "dismissed": "Dismissed"}.get(status, "To review")
    flags = ((" has-screen" if f.get("screens") else "")
             + (" linked" if (f.get("files") or f.get("entry_points")) else "") + (" dup" if fid in dup else ""))
    return (f'<li class="fp-row{" sel" if selected else ""}{flags}" data-id="{ESC(fid)}" data-status="{ESC(status)}" '
            f'data-code="{ESC(_code_area(f))}">'
            f'<a href="#d-{ESC(project)}-{ESC(fid)}"><span class="rl"><b>{ESC(f.get("label") or fid)}</b>' +
            (f'<span class="entry">{ESC(_entry(f))}</span>' if _entry(f) else "") + '</span>' +
            f'<span class="badge {ESC(status)}">{label}</span></a></li>')


def default_area(feats: list) -> str:
    areas = sorted({_area(f) for f in feats})
    if "Racing" in areas:
        return "Racing"
    for a in areas:
        if any((_area(f)) == a and f.get("status") == "candidate" for f in feats):
            return a
    return areas[0] if areas else ""


def _tree(project, feats):
    groups: dict = {}
    for f in feats:
        groups.setdefault(_area(f), []).append(f)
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


def page_counts(allf: list, vault=None, project=None) -> dict:
    live = [f for f in allf if not f.get("merged_into")]
    dismissed = [f for f in allf if f.get("status") == "dismissed" or f.get("merged_into")]
    confirmed = [f for f in live if f.get("status") == "confirmed"]
    pending = [f for f in live if f.get("status") == "candidate"]
    dup = duplicates(allf, vault, project)
    return {"total": len(allf), "pending": len(pending), "confirmed": len(confirmed),
            "dismissed": len(dismissed), "reviewed": len(confirmed) + len(dismissed),
            "screen": sum(1 for f in live if f.get("screens")),
            "dups": sum(1 for f in pending if f["id"] in dup)}


def _project_section(project, feats, by_rel, amap, vault=None):
    allf = feats
    live = [f for f in allf if not f.get("merged_into")]
    c = page_counts(allf, vault, project)
    hnt = hints(allf, vault, project)
    dup = {k: v["into"] for k, v in hnt.items()}
    confirmed_ids = [f["id"] for f in live if f.get("status") == "confirmed"]
    dflt = default_area(live)
    areas = sorted({_area(f) for f in live})
    sel_id = None
    for f in live:
        if (_area(f)) == dflt and f.get("status") == "candidate":
            sel_id = f["id"]
            break
    if sel_id is None and dflt:
        sel_id = next(f["id"] for f in live if (_area(f)) == dflt)
    pct = round(100 * c["reviewed"] / c["total"]) if c["total"] else 0
    head = (f'<div class="fp-head"><div><p class="fp-lead">Lookout found these in the code. Confirm the real '
            f'features, merge pieces of the same one, dismiss the rest.</p></div>'
            f'<div class="fp-progress"><div class="pl"><b data-c="reviewed-line">{c["reviewed"]} of {c["total"]} reviewed</b>'
            f'<span data-c="confirmed-line">{c["confirmed"]} confirmed</span></div>'
            f'<div class="bar" role="progressbar" aria-valuenow="{pct}" aria-valuemin="0" aria-valuemax="100">'
            f'<div style="width:{pct}%"></div></div></div></div>')
    chips = [("all", "total", "All", len(live)), ("linked", "linked", "Linked to code", sum(1 for f in live if f.get("files") or f.get("entry_points"))),
             ("dup", "dups", "Likely duplicates", c["dups"]),
             ("candidate", "pending", "To review", c["pending"]), ("confirmed", "confirmed", "Confirmed", c["confirmed"]),
             ("dismissed", "dismissed", "Dismissed", c["dismissed"]), ("screen", "screen", "Has a screen", c["screen"])]
    chip_html = "".join(f'<a class="chip{" on" if k == "candidate" else ""}" data-filter="{k}" '
                        f'href="#p-{ESC(project)}" data-c="{ck}">{ESC(t)} · {n}</a>'
                        for k, ck, t, n in chips)
    # One list of every suggestion, grouped by Source (default), each group collapsible with its count (#247).
    area_html = []
    for a in areas:
        fs = [f for f in live if (_area(f)) == a]
        rows = "".join(_row(project, f, dup, f["id"] == sel_id) for f in fs)
        noun = "Source" if is_source(a) else "Area"
        area_html.append(
            f'<details class="fp-area" open id="area-{ESC(project)}-{_slug(a)}" data-area="{ESC(a)}">'
            f'<summary class="fp-areahead"><input type="checkbox" class="fp-checkgroup" aria-label="Select all in {ESC(a)}">'
            f'<span>{noun}: <b>{ESC(a)}</b></span>'
            f'<span class="count" data-n="{len(fs)}">{len(fs)}</span></summary><ul class="fp-rows">{rows}</ul></details>')
    tools = ('<div class="fp-tools"><input type="search" class="fp-filter" placeholder="Filter suggestions" '
             'aria-label="Filter suggestions" autocomplete="off">'
             '<label class="fp-group">Group by <select class="fp-groupby" aria-label="Group by">'
             '<option value="source" selected>Source</option><option value="code">Code area</option>'
             '<option value="none">None</option></select></label></div>')
    nav = ('<div class="fp-nav" aria-label="Move through suggestions" hidden>'
           '<button type="button" class="btn btn-secondary fp-prev">← Previous</button>'
           '<span class="fp-pos" aria-live="polite"></span>'
           '<button type="button" class="btn btn-secondary fp-next">Next →</button></div>')
    bulk = ('<div class="fp-bulk" role="toolbar" aria-label="Bulk actions" hidden>'
            '<b class="fp-bulkn">0 selected</b>'
            '<button type="button" class="fp-bulk-dismiss" data-bulk="dismiss">Dismiss</button>'
            f'<input class="fp-bulk-into" list="merge-targets-{ESC(project)}" placeholder="Merge into…" aria-label="Merge into">'
            '<button type="button" class="fp-bulk-merge" data-bulk="merge">Merge into</button>'
            '<button type="button" class="fp-bulk-confirm" data-bulk="confirm">Confirm</button></div>')

    def _one(f):
        if f["id"] != sel_id and f.get("status") != "candidate":
            return _stub(project, f)
        return _detail(project, f, by_rel, amap, confirmed_ids, hnt.get(f["id"]), _where(vault, project, f))

    details = "".join(
        _one(f).replace('class="detail"', 'class="detail sel"' if f["id"] == sel_id else 'class="detail"', 1)
        .replace('class="detail stub"', 'class="detail stub sel"' if f["id"] == sel_id else 'class="detail stub"', 1)
        for f in live)
    cs = counts(allf)
    strip = (f'<p class="fp-foundby">Found by: {cs["docs"]} from your docs · {cs["code"]} from code signals · '
             f'{cs["llm"]} from LLM names and groups</p>')
    dl = (f'<datalist id="merge-targets-{ESC(project)}">'
          + "".join(f'<option value="{ESC(i)}">' for i in confirmed_ids) + "</datalist>")
    return (f'<section class="fp" id="p-{ESC(project)}" data-project="{ESC(project)}"><h2>{ESC(project)}</h2>{head}{strip}{dl}'
            f'<div class="chips" aria-label="Filters">{chip_html}</div>'
            f'<h3 class="rq-h">Review queue <span class="count" data-c="pending">{c["pending"]}</span></h3>'
            f'{tools}<div class="fp-cols"><div class="fp-listwrap">{nav}<div class="fp-list">{"".join(area_html)}</div>{bulk}</div>'
            f'<div class="details">{details}</div></div>'
            f'<details class="fp-all"><summary>All features by area</summary>{_tree(project, [f for f in live if f.get("status") == "confirmed"])}</details>')


def render_body(vault: Path, projects: list, notes: list) -> str:
    """The Features page for the given projects (one project per page since #202)."""
    by_rel = {n.rel.as_posix(): n for n in notes}
    sections = []
    total = {"features": 0, "areas": 0}
    for project in projects:
        feats = load(vault, project)
        if not feats:
            continue
        c = counts(feats)
        total["features"] += c["features"]
        total["areas"] += c["areas"]
        loaded = atlas_map.load_map(vault, project)
        amap = loaded.get("mapped") or {}
        unm = loaded.get("unmapped") or []
        unm_html = ("<h3>Unmapped atlas notes <span class=\"count\">%d</span></h3><ul class=\"unmapped\">" % len(unm)
                    + "".join(f'<li><code>{ESC(u["note"])}</code> {ESC(u.get("title") or "")}</li>'
                              for u in unm) + "</ul>") if unm else ""
        sections.append(_project_section(project, feats, by_rel, amap, vault) + unm_html + "</section>")
    if not sections:
        who = ESC(projects[0]) if len(projects) == 1 else "any project"
        return ("<h1>Features</h1><div class=\"empty-state\">No feature catalog for "
                f"<strong>{who}</strong> yet. Run <code>python3 catalog_seed.py "
                f"{ESC(projects[0]) if len(projects) == 1 else '&lt;target&gt;'}</code> to suggest features.</div>")
    return (f"<h1>Features</h1><p class=\"fp-counts\">{total['features']} features · "
            f"{total['areas']} areas</p>"
            '<p class="fp-note">Review buttons work only while <code>serve_site.py</code> is running.</p>'
            + "".join(sections))


CSS = """\
.fp-foundby { color: var(--muted, #666); font-size: .85rem; margin: .5rem 0 1rem; }
.fp-cols { display: grid; grid-template-columns: minmax(18rem, 30rem) 1fr; gap: 1.5rem; align-items: start; }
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
.fp-head { display: flex; flex-wrap: wrap; gap: 1.5rem; align-items: flex-end; justify-content: space-between; }
.fp-progress { flex: 0 1 24rem; }
.fp-progress .pl { display: flex; justify-content: space-between; }
.fp-progress .bar { height: 8px; border-radius: 4px; background: var(--border); overflow: hidden; }
.fp-progress .bar div { height: 8px; background: var(--text); }
.chips { display: flex; flex-wrap: wrap; gap: .5rem; margin: .8rem 0; }
.chip { min-height: 2.2rem; display: inline-flex; align-items: center; padding: 0 .9rem; border-radius: 999px;
  border: 1px solid var(--border); text-decoration: none; color: var(--text); }
.chip.on { background: var(--text); color: var(--bg); border-color: var(--text); }
.fp-list { border: 1px solid var(--border); border-radius: 8px; overflow: hidden; }
.fp-areahead { display: flex; justify-content: space-between; padding: .6rem 1rem; border-bottom: 1px solid var(--border); }
.fp-rows { list-style: none; margin: 0; padding: 0; }
.fp-row[hidden] { display: none; }
.fp-row a { display: flex; justify-content: space-between; align-items: center; gap: .8rem; min-height: 3.4rem;
  padding: .5rem 1rem; border-bottom: 1px solid var(--border); text-decoration: none; color: var(--text); }
.fp-row.sel a { background: var(--surface); box-shadow: inset 3px 0 0 var(--accent); }
.fp-row .rl { display: flex; flex-direction: column; min-width: 0; }
.fp-row .entry { font-family: var(--mono, monospace); font-size: .8rem; color: var(--text-muted, #666);
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.badge { flex: none; padding: .15rem .6rem; border-radius: 999px; font-size: .8rem; border: 1px solid var(--border); }
.badge.confirmed { color: #1f6b3d; } .badge.candidate { color: #a63a19; }
.detail .kind { font-family: var(--mono, monospace); font-size: .8rem; text-transform: uppercase; color: var(--text-muted, #666); }
.hint { border: 1px solid var(--accent); border-radius: 6px; padding: .5rem .8rem; margin: .5rem 0; }
.hint .why { color: var(--text-muted, #666); }
.where { margin: .6rem 0; }
.where .shot { max-width: 100%; border: 1px solid var(--border); border-radius: 6px; }
.where .shot-cap { display: block; font-size: .8rem; color: var(--text-muted, #666); }
.screen-card { display: inline-flex; flex-direction: column; border: 1px dashed var(--border); border-radius: 6px; padding: .6rem 1rem; }
.screen-card span { font-size: .8rem; color: var(--text-muted, #666); }
.detail[data-status]:not([data-status="candidate"]) .rq-actions { display: none; }
.rv-toast { position: fixed; bottom: 1rem; left: 50%; transform: translateX(-50%); background: var(--text); color: var(--bg);
  padding: .5rem 1rem; border-radius: 6px; display: flex; gap: .8rem; align-items: center; z-index: 50; }
.rv-toast button { background: transparent; color: inherit; border: 1px solid currentColor; border-radius: 4px; cursor: pointer; }
.fp-area > summary { cursor: pointer; list-style: none; }
.fp-tools { display: flex; flex-wrap: wrap; gap: 1rem; align-items: center; margin: .4rem 0; }
.fp-filter { min-height: 2.2rem; flex: 1 1 14rem; max-width: 26rem; padding: 0 .7rem; }
.fp-bulk { position: sticky; bottom: 1rem; display: flex; gap: .6rem; align-items: center; margin-top: .8rem;
  padding: .6rem 1rem; background: #1b1b1f; color: #fff; border-radius: 8px; }
.fp-bulk[hidden] { display: none; }
.fp-bulk button { min-height: 2.2rem; background: transparent; color: inherit; border: 1px solid currentColor; border-radius: 4px; cursor: pointer; padding: 0 .8rem; }
.fp-bulk input { min-height: 2.2rem; max-width: 12rem; }
.fp-row .fp-check, .fp-areahead .fp-checkgroup { margin: 0 .5rem; }
.fp-row { display: flex; align-items: center; } .fp-row a { flex: 1; }
.fp-nav { display: flex; gap: .8rem; align-items: center; margin-bottom: .5rem; }
.fp-nav[hidden] { display: none; }
.fp-nav .fp-pos { font-variant-numeric: tabular-nums; color: var(--text-muted, #666); }
.fp-list.flat .fp-areahead { display: none; }
.js .detail:not(.sel) { display: none; }
.js .detail:target { display: block; }
.rv .btn { min-height: 36px; }
@media (max-width: 800px) { .fp-cols { grid-template-columns: 1fr; } }
"""
