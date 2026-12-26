"""features_page.py — the Features home page (site/features/index.html).

Reads vault/projects/<target>/features.yaml and renders: header counts, the
4-step discovery strip, a feature tree, per-feature detail cards and a review
queue. Review buttons are rendered `disabled`; serve_site.py strips that marker
when it serves the page, so a static file:// copy is read-only.
"""
import difflib
import html
from project_urls import show_diagrams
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
        feats = feature_catalog.parse_catalog(p)
    except Exception:
        return []
    import feature_words
    words = feature_words.load(vault, project)
    for f in feats:
        n = (words.get(f.get("id")) or {}).get("name")
        if n:
            f["label"] = n  # screen only: features.yaml itself is never rewritten here
    return feats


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


_STATUS_LABEL = {"candidate": "To review", "confirmed": "Confirmed", "dismissed": "Dismissed"}


def _repo_info(project: str, targets_yaml=None):
    """(local repo path or None, github slug or "") for a project, from targets.yaml."""
    try:
        import yaml  # noqa: PLC0415
        path = Path(targets_yaml) if targets_yaml else Path(__file__).parent / "targets.yaml"
        t = ((yaml.safe_load(path.read_text(encoding="utf-8")) or {}).get("targets") or {}).get(project) or {}
    except Exception:
        return None, ""
    local = t.get("local")
    return (Path(str(local)).expanduser() if local else None), str(t.get("github") or "")


def _plain(t):
    """Strip markdown marks so doc text reads as words."""
    t = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", t)
    t = re.sub(r"`([^`]*)`", r"\1", t)
    t = re.sub(r"(\*\*|__)(.+?)\1", r"\2", t)
    t = re.sub(r"(?<![\w*])[*_]([^*_\n]+)[*_](?![\w*])", r"\1", t)
    t = re.sub(r"^\s*(?:[-*+]|\d+\.|>)\s+", "", t)
    t = t.replace("**", "").replace("`", "")
    return re.sub(r"\s+", " ", t).strip()


def _clip(t, n=280):
    """Plain text that ends on a full sentence (cut back to the last full stop if too long)."""
    t = _plain(t)
    if len(t) > n:
        cut = t[:n]
        ends = [m.end() for m in re.finditer(r"[.!?](?=\s|$)", cut)]
        t = cut[:ends[-1]] if ends else cut.rsplit(" ", 1)[0].rstrip(",;:- ") + "."
    elif t and t[-1] not in ".!?":
        t = t.rstrip(":;,- ") + "."
    return t


def _first_para(lines, start):
    out = []
    for ln in lines[start:]:
        if ln.lstrip().startswith("#"):
            if out:
                break
            continue
        if not ln.strip():
            if out:
                break
            continue
        out.append(ln.strip())
    return _clip(" ".join(out))


def doc_paragraph(f, repo):
    """(doc path, line, paragraph) for the heading that produced the suggestion, or None."""
    if repo is None:
        return None
    want = _norm_label(f.get("label") or f.get("id"))
    for ev in f.get("evidence") or []:
        m = re.match(r"([^\s:]+\.(?:md|markdown|rst|txt)):", str(ev))
        if not m:
            continue
        try:
            lines = (Path(repo) / m.group(1)).read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        for i, ln in enumerate(lines):
            if ln.lstrip().startswith("#") and want and want in _norm_label(ln):
                return m.group(1), i + 1, _first_para(lines, i + 1)
        for i, ln in enumerate(lines):  # a table row or list item naming it (README feature tables)
            if want and want in _norm_label(ln):
                return m.group(1), i + 1, _clip(ln.strip().strip("|").strip())
        if "topic document" not in str(ev):
            continue
        for i, ln in enumerate(lines):  # a topic document: its first heading
            if ln.lstrip().startswith("#"):
                return m.group(1), i + 1, _first_para(lines, i + 1)
    return None


def code_matches(f, index) -> list:
    """Deterministic name matches against the code index: [(kind, text, reason)]."""
    if not index:
        return []
    stop = {"the", "and", "for", "with", "api", "app", "new", "all", "ui", "page", "view", "feature", "features",
            "notes", "guide", "reference", "overview", "guidance", "docs", "readme"}
    names = set()
    for n in (_norm_label(f.get("label") or ""), _norm_label(f.get("id") or "")):
        if len(n) >= 3:
            names.add(n)
            names |= {w for w in n.split() if len(w) >= 3 and w not in stop}
    if not names:
        return []

    def hit(raw):
        n = _norm_label(raw)
        return bool(n) and any(f" {x} " in f" {n} " for x in names)

    def skip(path):
        p = str(path).replace("\\", "/")
        parts = p.split("/")
        return ("alembic/versions" in p or "migrations" in parts or "tests" in parts or "test" in parts
                or parts[-1].startswith("test_") or parts[-1].endswith("_test.py") or parts[-1] == "conftest.py")

    exact = {n.replace(" ", "") for n in names} | {n.replace(" ", "_") for n in names}
    py = index.get("python") or {}
    out = []  # (rank, kind, text, reason, path, line)
    for path, mod in sorted((py.get("modules") or {}).items()):
        if skip(path):
            continue
        stem = _norm_label(Path(path).stem)
        if stem.replace(" ", "") in exact:
            out.append((0, "file", path, "file name match", path, 1))
        elif hit(Path(path).stem):
            out.append((1, "file", path, "file name match", path, 1))
        for fn in mod.get("functions") or []:
            if hit(fn["name"]):
                out.append((3, "function", f"{path}::{fn['name']}", "function name match", path, fn.get("line") or 1))
    for r in py.get("routes") or []:
        if r.get("file") and skip(r["file"]):
            continue
        if hit(str(r.get("path", "")).replace("/", " ")):
            out.append((2, "route", f"{r.get('method', '')} {r.get('path', '')}".strip(), "route match",
                        r.get("file") or "", r.get("line") or 1))
    for m in py.get("models") or []:
        if m.get("file") and skip(m["file"]):
            continue
        if m.get("table") and hit(m["table"]):
            out.append((4, "table", str(m["table"]), "table name match", m.get("file") or "", m.get("line") or 1))
    out.sort(key=lambda o: o[0])  # stable: alphabetical inside a rank
    return [o[1:] for o in out]


def _code_link(github, text, path, line):
    if github and path:
        href = f"https://github.com/{github}/blob/HEAD/{path}#L{line}"
        return f'<a href="{ESC(href)}"><code>{ESC(text)}</code></a>'
    return f"<code>{ESC(text)}</code>"


def _evidence_panel(f, repo, github, index) -> str:
    dp = doc_paragraph(f, repo)
    if dp:
        path, line, para = dp
        href = f"https://github.com/{github}/blob/HEAD/{path}#L{line}" if github else ""
        ref = (f'<a href="{ESC(href)}"><code>{ESC(path)}:{line}</code></a>' if href
               else f'<code>{ESC(path)}:{line}</code>')
        doc = (f'<h4>What your docs say</h4><p class="doc-para">{ESC(para)}</p>'
               f'<p class="doc-src">{ref}</p>') if para else ""
    else:
        doc = ""
    ms = code_matches(f, index)
    if ms:
        code = ('<h4>Code it points to</h4><ul class="code-matches">' + "".join(
            f'<li data-kind="{k}">{_code_link(github, t, pth, ln)} <span class="why">{ESC(r)}</span></li>'
            for k, t, r, pth, ln in ms[:5]) + "</ul>")
    else:
        code = ('<h4>Code it points to</h4><p class="none code-none">No code matched this name. '
                'It may be a doc section rather than a feature.</p>')
    return f'<div class="evidence-panel" data-ref="sort.evidence">{doc}{code}</div>'


def _slug(s):
    return re.sub(r"[^a-z0-9]+", "-", str(s).lower()).strip("-") or "uncategorized"


def _form(project, fid, action, label, extra="", primary=False):
    cls = ' class="btn btn-primary"' if primary else ' class="btn btn-secondary"'
    return (f'<form class="rv" method="post" action="/features/{ESC(project)}/{action}">'
            f'<input type="hidden" name="id" value="{ESC(fid)}">{extra}'
            f'<button type="submit"{cls}{DISABLED}>{label}</button></form>')


def _actions(project, f, confirmed, pre=None):
    fid = f["id"]
    opts = [(i, l) for i, l in confirmed if i != fid]
    merge = ""
    if opts:
        o = '<option value="">Merge into…</option>' + "".join(
            f'<option value="{ESC(i)}"{" selected" if i == pre else ""}>{ESC(l)}</option>' for i, l in opts)
        merge = _form(project, fid, "merge", "Merge into",
                      f'<select class="field" name="into" aria-label="Merge into">{o}</select>')
    rename = _form(project, fid, "rename", "Rename",
                   f'<input class="field" name="label" value="{ESC(f.get("label") or fid)}" '
                   f'aria-label="New name">')
    return (f'<div class="rq-actions">{_form(project, fid, "confirm", "Confirm", primary=True)}{merge}{rename}'
            f'{_form(project, fid, "dismiss", "Dismiss")}</div>')


def _evidence_block(title, items, ul) -> str:
    """An evidence group; empty groups are left out so a per-project page stays small (#202)."""
    return f"<h5>{title}</h5>{ul(items)}" if items else ""


def _detail(project, f, by_rel, atlas_map=None, confirmed_ids=None, hint=None, where="", panel=""):
    fid = f["id"]
    def ul(items):
        return ("<ul>" + "".join(f"<li><code>{ESC(str(i))}</code></li>" for i in items) + "</ul>"
                if items else "<p class=\"none\">none recorded</p>")

    notes = [n for n in ((atlas_map or {}).get(fid) or [])
             if n.get("note") != fid and (n.get("title") or "") != (f.get("label") or "")]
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
        + (f'<p class="summary">{ESC(summ)}</p>' if summ else "") + dup + actions + panel + where +
        '<div class="evidence"><h4>Evidence</h4>'
        + _evidence_block("Entry point", eps[:1], ul) + _evidence_block("Files", f.get("files"), ul)
        + f'<h5>Found by</h5><p>{ESC(found_by(f))}</p>'
        + _evidence_block("Evidence", [e for e in (f.get("evidence") or []) if e != full_summ], ul) + _evidence_block("Screens", f.get("screens"), ul)
        + f'{notes_html}</div></article>')


def _stub(project, f):
    """Light detail for suggestions outside the review queue: enough to open from a link (#207)."""
    fid = f["id"]
    status = f.get("status", "candidate")
    summ = _summary(f)
    return (f'<article class="detail stub" id="d-{ESC(project)}-{ESC(fid)}" data-id="{ESC(fid)}" '
            f'data-status="{ESC(status)}" data-lazy="1">'
            f'<div class="kind">{ESC(status.capitalize())} · {ESC(_area(f))}</div>'
            f'<h3>{ESC(f.get("label") or fid)} <span class="status {ESC(status)}">{ESC(_STATUS_LABEL.get(status, "To review"))}</span></h3>'
            + (f'<p class="summary">{ESC(summ)}</p>' if summ else "")
            + (f'<h5>Entry point</h5><p><code>{ESC(_entry(f))}</code></p>' if _entry(f) else "")
            + f'<h5>Found by</h5><p>{ESC(found_by(f))}</p></article>')


def _row(project, f, dup, selected, rk=None):
    fid = f["id"]
    status = f.get("status", "candidate")
    label = {"confirmed": "Confirmed", "dismissed": "Dismissed"}.get(status, "To review")
    flags = ((" has-screen" if f.get("screens") else "")
             + (" linked" if (f.get("files") or f.get("entry_points")) else "") + (" dup" if fid in dup else ""))
    return (f'<li class="fp-row{" sel" if selected else ""}{flags}" data-id="{ESC(fid)}" data-status="{ESC(status)}" '
            f'data-code="{ESC(_code_area(f))}">'
            f'<a href="#d-{ESC(project)}-{ESC(fid)}"><span class="rl"><b>{ESC(f.get("label") or fid)}</b>' +
            (f'<span class="entry">{ESC(_entry(f))}</span>' if _entry(f) else "") + '</span>' +
            (f'<span class="reason" data-rank="{ESC(rk["group"])}">{ESC(rk["reason"])}</span>' if rk else "") +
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
            "dismissed": len(dismissed), "hidden": sum(1 for f in dismissed if not f.get("merged_into")), "reviewed": len(confirmed) + len(dismissed),
            "screen": sum(1 for f in live if f.get("screens")),
            "dups": sum(1 for f in pending if f["id"] in dup)}


def _project_section(project, feats, by_rel, amap, vault=None, repo=None, github=""):
    allf = feats
    live = [f for f in allf if not f.get("merged_into")]
    c = page_counts(allf, vault, project)
    hnt = hints(allf, vault, project)
    dup = {k: v["into"] for k, v in hnt.items()}
    confirmed_ids = [f["id"] for f in live if f.get("status") == "confirmed"]
    confirmed = [(f["id"], f.get("label") or f["id"]) for f in live if f.get("status") == "confirmed"]
    try:
        import feature_catalog as _fc  # noqa: PLC0415
        cindex = _fc.latest_code_index(vault, project) if vault is not None else None
    except Exception:
        cindex = None
    try:
        import catalog_rank  # noqa: PLC0415
        ranks = catalog_rank.rank(live, *catalog_rank.context(vault, project, repo)) if vault is not None else {}
    except Exception:
        ranks = {}
    nf = [f for f in live if ranks.get(f["id"], {}).get("group") == "not_feature"]
    nf_ids = {f["id"] for f in nf}
    live_main = [f for f in live if f["id"] not in nf_ids]
    live_main.sort(key=lambda f: -ranks[f["id"]]["score"] if f["id"] in ranks else 1)  # stable
    dflt = default_area(live_main)
    areas = sorted({_area(f) for f in live_main})
    if ranks:
        best = {a: max([ranks[f["id"]]["score"] for f in live_main if _area(f) == a and f["id"] in ranks] or [-1])
                for a in areas}
        areas.sort(key=lambda a: -best[a])
        top = next((f for f in live_main if f["id"] in ranks), None)
        if top is not None:
            dflt = _area(top)
    sel_id = None
    for f in live_main:
        if (_area(f)) == dflt and f.get("status") == "candidate":
            sel_id = f["id"]
            break
    if sel_id is None and dflt:
        sel_id = next(f["id"] for f in live_main if (_area(f)) == dflt)
    src = {"docs": "your docs", "code": "code signals", "llm": "LLM names and groups"}
    cs = counts(allf)
    top = max(src, key=lambda k: cs[k])
    sentence = (f'Lookout found <b data-c="total">{c["total"]}</b> possible features in {ESC(project)}.'
                + (f' Most came from {src[top]}.' if cs[top] else ""))
    switch = '<div class="fp-seg" role="group" aria-label="Review status">' + "".join(
        f'<a class="chip seg{" on" if k == "candidate" else ""}" data-filter="{k}" href="#p-{ESC(project)}" '
        f'data-c="{ck}">{t} · {c[ck]}</a>'
        for k, ck, t in (("candidate", "pending", "To review"), ("confirmed", "confirmed", "Confirmed"),
                         ("dismissed", "dismissed", "Dismissed"))) + '</div>'
    head = (f'<div class="fp-head"><p class="fp-lead" data-c="summary">{sentence}</p>{switch}</div>')
    chips = [("all", "total", "All", len(live)), ("linked", "linked", "Linked to code", sum(1 for f in live if f.get("files") or f.get("entry_points"))),
             ("dup", "dups", "Likely duplicates", c["dups"]),
             ("screen", "screen", "Has a screen", c["screen"])]
    chip_html = "".join(f'<a class="chip{" on" if k == "candidate" else ""}" data-filter="{k}" '
                        f'href="#p-{ESC(project)}" data-c="{ck}">{ESC(t)} · {n}</a>'
                        for k, ck, t, n in chips)
    # One list of every suggestion, grouped by Source (default), each group collapsible with its count (#247).
    area_html = []
    for a in areas:
        fs = [f for f in live_main if (_area(f)) == a]
        rows = "".join(_row(project, f, dup, f["id"] == sel_id, ranks.get(f["id"])) for f in fs)
        noun = "Source" if is_source(a) else "Area"
        area_html.append(
            f'<details class="fp-area" open id="area-{ESC(project)}-{_slug(a)}" data-area="{ESC(a)}">'
            f'<summary class="fp-areahead"><input type="checkbox" class="fp-checkgroup" aria-label="Select all in {ESC(a)}">'
            f'<span>{noun}: <b>{ESC(a)}</b></span>'
            f'<span class="count" data-n="{len(fs)}">{len(fs)}</span></summary><ul class="fp-rows">{rows}</ul></details>')
    if nf:
        rows = "".join(_row(project, f, dup, False, ranks.get(f["id"])) for f in nf)
        area_html.append(
            f'<details class="fp-area fp-notfeature" id="area-{ESC(project)}-not-a-feature" data-area="Not a feature">'
            f'<summary class="fp-areahead"><input type="checkbox" class="fp-checkgroup" aria-label="Select all in Not a feature">'
            f'<span><b>Not a feature</b> <small>headings and terms with no page, route or job</small></span>'
            f'<span class="count" data-n="{len(nf)}">{len(nf)}</span></summary><ul class="fp-rows">{rows}</ul></details>')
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
        return _detail(project, f, by_rel, amap, confirmed, hnt.get(f["id"]), _where(vault, project, f),
                       _evidence_panel(f, repo, github, cindex))

    details = "".join(
        _one(f).replace('class="detail"', 'class="detail sel"' if f["id"] == sel_id else 'class="detail"', 1)
        .replace('class="detail stub"', 'class="detail stub sel"' if f["id"] == sel_id else 'class="detail stub"', 1)
        for f in live_main + nf)
    dl = (f'<datalist id="merge-targets-{ESC(project)}">'
          + "".join(f'<option value="{ESC(i)}">' for i in confirmed_ids) + "</datalist>")
    return (f'<section class="fp" id="p-{ESC(project)}" data-project="{ESC(project)}"><h2>{ESC(project)}</h2>{head}{dl}'
            f'<div class="chips" aria-label="Filters">{chip_html}</div>'
            f'<h3 class="rq-h">Review queue <span class="count" data-c="pending">{c["pending"]}</span></h3>'
            f'{tools}<div class="fp-cols"><div class="fp-listwrap">{nav}<div class="fp-list">{"".join(area_html)}</div>{bulk}</div>'
            f'<div class="details">{details}</div></div>'
            f'<details class="fp-all"><summary>All features by area</summary>{_tree(project, [f for f in live if f.get("status") == "confirmed"])}</details>')


def render_body(vault: Path, projects: list, notes: list, targets_yaml=None) -> str:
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
        sections.append(_project_section(project, feats, by_rel, amap, vault, *_repo_info(project, targets_yaml)) + unm_html + "</section>")
    if not sections:
        who = ESC(projects[0]) if len(projects) == 1 else "any project"
        return ("<h1>Features</h1><div class=\"empty-state\">No feature catalog for "
                f"<strong>{who}</strong> yet. Run <code>python3 catalog_seed.py "
                f"{ESC(projects[0]) if len(projects) == 1 else '&lt;target&gt;'}</code> to suggest features.</div>")
    return (f"<h1>Features</h1><p class=\"fp-counts\">{total['features']} features · "
            f"{total['areas']} areas</p>"
            + "".join(sections))


CSS = """\
.fp .reason { display: block; font-size: 12px; opacity: .75; }
.fp .fp-notfeature { opacity: .85; }
.fp-cols { display: grid; grid-template-columns: minmax(18rem, 30rem) 1fr; gap: 1.5rem; align-items: start; }
.fp .feature-tree ul { list-style: none; padding-left: .8rem; margin: 0; }
.fp .ft-leaf { display: flex; gap: .4rem; align-items: center; }
.fp .ft-dot { width: .6rem; height: .6rem; border-radius: 50%; background: var(--accent); flex: none; }
.fp .ft-dot.candidate { background: transparent; border: 1.5px solid var(--accent); }
.detail { border: 1px solid var(--border); border-radius: 4px; padding: .6rem 1rem; margin-bottom: .8rem; }
.detail:target { outline: 2px solid var(--accent); }
.queue { list-style: none; padding: 0; }
.rq-item { border-bottom: 1px solid var(--border); padding: .5rem 0; }
.rq-actions { display: flex; gap: .6rem; flex-wrap: wrap; margin-top: .3rem; }
.rv { display: inline-flex; gap: .3rem; }
.none, .fp-note { color: var(--muted, #666); }
.fp-head { display: flex; flex-wrap: wrap; gap: 1.5rem; align-items: flex-end; justify-content: space-between; }
.fp-seg { display: inline-flex; gap: 2px; padding: 3px; border-radius: 999px; background: var(--border); }
.fp-seg .chip { border: 0; color: var(--text-muted, #666); }
.fp-seg .chip.on { color: var(--bg); }
.chips { display: flex; flex-wrap: wrap; gap: .5rem; margin: .8rem 0; }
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
.badge.confirmed { color: var(--ok); } .badge.candidate { color: var(--kind-bug); }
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
.details { min-width: 0; position: sticky; top: 1rem; max-height: calc(100vh - 2rem); overflow-y: auto; align-self: start; }
.evidence-panel { margin: .6rem 0; }
.doc-para { margin: .2rem 0; } .doc-src, .code-matches .why { color: var(--text-muted, #666); font-size: .85rem; }
.code-matches { list-style: none; padding: 0; margin: .2rem 0; }
.js .detail:not(.sel) { display: none; }
.js .detail:target { display: block; }
.rv .btn { min-height: 36px; }
@media (max-width: 800px) { .fp-cols { grid-template-columns: 1fr; } }
"""


# ---- #324: Features home = what the app does (confirmed features only) ----------------------

def confirmed(feats: list) -> list:
    """The one set every page lists: confirmed, not merged away or dismissed."""
    return [f for f in feats if f.get("status") == "confirmed" and not f.get("merged_into")]


def parts_of(feats: list, fid: str) -> list:
    """Names that were answered 'Part of another feature' with this feature (merged_into)."""
    return sorted(str(f.get("label") or f["id"]) for f in feats if f.get("merged_into") == fid)


def hidden_names(feats: list) -> list:
    """Names answered 'Not a feature': dismissed and not merged into anything."""
    return [f for f in feats if f.get("status") == "dismissed" and not f.get("merged_into")]


def _cards_for(vault, project, feats):
    import feature_words
    words = feature_words.load(vault, project)
    root = Path(vault) / "projects" / project
    out = []
    rank = {fid: i for i, fid in enumerate(words)}  # reader order = order in feature_words.yaml
    for f in sorted(confirmed(feats), key=lambda f: rank.get(f["id"], len(rank))):
        fid = f["id"]
        w = words.get(fid) or {}
        graph = (root / "features" / f"{fid}.json").is_file()
        sent = w.get("sentence")
        if not sent:
            try:
                import project_home
                sent = project_home._feature_summary(Path(vault), project, fid, f.get("label") or fid)
            except Exception:
                sent = ""
        screens = [str(s) for s in f.get("screens") or [] if str(s).strip()]
        out.append({"id": fid, "name": w.get("name") or f.get("label") or fid, "sentence": sent or "",
                    "group": w.get("group") or "More features", "screens": screens,
                    "wiki": (root / "wiki" / f"{fid}.md").is_file(), "graph": graph})
    return out


def render_home(vault: Path, project: str, notes=None, targets_yaml=None) -> str:
    """site/<project>/features/index.html: confirmed features as cards by reader group, then the sort banner."""
    feats = load(vault, project)
    cards = _cards_for(vault, project, feats)
    pending = sum(1 for f in feats if f.get("status") == "candidate" and not f.get("merged_into"))
    n = len(cards)
    head = (f'<div data-ref="ft.title" class="ft-title-block"><h1 class="page-title">What {ESC(project)} does</h1>'
            f'<p class="ft-count">{n} feature{"" if n == 1 else "s"} you have confirmed</p></div>')
    groups, order = {}, []
    for c in cards:
        if c["group"] not in groups:
            groups[c["group"]] = []
            order.append(c["group"])
        groups[c["group"]].append(c)

    def card(c):
        read = (f'<a href="../wiki/{ESC(c["id"])}.html">Read about it</a>' if c["wiki"] else "")
        links = (read + (f'<a href="../map/{ESC(c["id"])}.html">Map</a><a href="../trace/{ESC(c["id"])}.html">Trace</a>'
                         if c["graph"] else "")
                 + ("" if c["wiki"] else '<span class="ft-muted">Page not written yet</span>'))
        see = ", ".join(c["screens"]) if c["screens"] else "Screen not linked yet"
        names = parts_of(feats, c["id"])
        parts = (f'<span class="ft-parts" data-ref="sort.parts">Includes: {ESC(", ".join(names))}</span>' if names else "")
        return (f'<article class="ft-card" data-feature="{ESC(c["id"])}"><b class="ft-name">{ESC(c["name"])}</b>'
                f'<span class="ft-sentence">{ESC(c["sentence"])}</span>'
                f'<span class="ft-see">You see it: {ESC(see)}</span>{parts}<span class="ft-links">{links}</span></article>')

    body = "".join(
        f'<section class="ft-group" style="--n:{len(groups[g])}"><h2>{ESC(g)}</h2>'
        f'<div class="ft-cards">{"".join(card(c) for c in groups[g])}</div></section>' for g in order)
    sort_href = "sort/"
    if cards:
        msg = (f'<b>{pending} more name{"" if pending == 1 else "s"} {"was" if pending == 1 else "were"} found in your docs.</b> '
               'Some are features, some are parts of one, some are just headings. '
               'Sort them and Lookout can explain more of the app.')
    else:
        msg = (f'<b>No features are confirmed for {ESC(project)} yet.</b> '
               f'Lookout found {pending} name{"" if pending == 1 else "s"} in your docs. Some are features, some are parts of one, '
               'some are just headings. Sort them and this page will say what the app does.')
    banner = (f'<div data-ref="ft.sort-banner" class="ft-banner"><span>{msg}</span>'
              f'<a class="btn ft-sort" href="{sort_href}">Sort names</a></div>') if pending or not cards else ""
    return head + (f'<div class="ft-groups">{body}</div>' if cards else "") + banner


CSS += """\
.ft-title-block { margin-bottom: 1.2rem; } .ft-count { margin: .25rem 0 0; color: var(--text-muted, #4f5d75); }
.ft-groups { display: flex; flex-wrap: wrap; gap: 1.4rem 1rem; margin-bottom: 1.4rem; }
.ft-group { flex: var(--n) 1 calc(var(--n) * 16rem); min-width: min(100%, 16rem); display: flex; flex-direction: column; gap: .7rem; }
.ft-group h2 { margin: 0; font-size: 1.15rem; }
.ft-cards { display: flex; gap: 1rem; flex: 1; flex-wrap: wrap; }
.ft-card { flex: 1 1 15rem; min-width: 0; display: flex; flex-direction: column; gap: .5rem; padding: 1.1rem;
  background: #fff; border: 1px solid var(--border, #d9dce3); border-radius: 12px; line-height: 1.45; }
.ft-name { font-size: 1.07rem; } .ft-see, .ft-muted { font-size: .9rem; color: var(--text-muted, #4f5d75); }
.ft-links { display: flex; flex-wrap: wrap; align-items: center; gap: .4rem 1rem; margin-top: auto; padding-top: .3rem; }
.ft-links a { display: inline-flex; align-items: center; min-height: 44px; }
.ft-banner { display: flex; align-items: center; justify-content: space-between; gap: 1.5rem; padding: 1.1rem 1.25rem;
  border-radius: 12px; background: #fdf6f3; border: 1px solid #f0cdbf; }
.ft-sort { flex: none; display: inline-flex; align-items: center; min-height: 44px; padding: 0 1.1rem; border-radius: 8px;
  background: #2d3142; color: #fff; font-weight: 600; text-decoration: none; }
@media (max-width: 640px) { .ft-banner { flex-direction: column; align-items: stretch; } .ft-sort { justify-content: center; } }
"""


import sort_page  # noqa: E402  (page for features/sort/; shares this module's helpers)
CSS += sort_page.CSS
