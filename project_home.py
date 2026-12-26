"""Project home page (issue #166): site/<project>/index.html, the Overview target."""
from __future__ import annotations

import html
import json
import re
from pathlib import Path

import yaml

from project_urls import project_url, show_diagrams


def _HOME(project: str) -> str:
    """Site path of the page these links are written on: the project home."""
    return f"{project}/index.html"

REPO_ROOT = Path(__file__).parent
_LOG_LINE_RE = re.compile(r"^([0-9a-f]{7,})\s+")


def _target(project: str, targets_yaml: Path | None) -> dict:
    try:
        data = yaml.safe_load((targets_yaml or REPO_ROOT / "targets.yaml").read_text(encoding="utf-8")) or {}
        return data.get("targets", {}).get(project) or {}
    except Exception:
        return {}


def first_paragraph(text: str) -> str:
    """First prose paragraph under the first heading (headings, lists, tables, fences skipped)."""
    seen_heading = False
    para: list[str] = []
    in_fence = False
    for line in text.splitlines() + [""]:
        s = line.strip()
        if s.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        if s.startswith("#"):
            seen_heading = True
            if para:
                break
            continue
        if not seen_heading:
            continue
        if not s:
            if para:
                break
            continue
        if para or not re.match(r"^([-*+>|]|\d+[.)])\s?", s):
            para.append(s)
    return " ".join(para)


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def description(vault_dir: Path, project: str, targets_yaml: Path | None = None) -> tuple[str, str]:
    """(text, source label): PRODUCT.md, then README.md, then the capability one-liner."""
    pdir = vault_dir / "projects" / project
    import overview_brief  # one purpose text for every page (#293)
    pur = overview_brief.purpose(vault_dir, project, targets_yaml)
    if pur["text"]:
        return pur["text"], pur["source"]
    try:
        import capability_card
        body = capability_card._extract_what_it_is(_read(pdir / "capability.md"))
    except Exception:
        body = ""
    if body:
        return " ".join(body.split()), "capability card"
    return f"{project} is a Lookout-tracked project.", "no PRODUCT.md or README.md found"


def runtime_chips(project: str, targets_yaml: Path | None = None) -> list[str]:
    rt = _target(project, targets_yaml).get("runtimes") or {}
    return [str(v) for k, v in rt.items() if "*" not in str(k) and "/" not in str(k) and isinstance(v, str)]


def last_change(vault_dir: Path, project: str, targets_yaml: Path | None = None) -> tuple[str, str, str]:
    """(date, short sha, commit url) of the newest commit in the latest gather; empty strings when unknown.

    gitlog.txt carries a "=== head ===" line ("<sha> <commit date>") written by the gather; older
    snapshots without it fall back to the first log line and the snapshot timestamp.
    """
    raw = vault_dir / "projects" / project / "raw"
    snaps = sorted((d for d in raw.iterdir() if d.is_dir()), reverse=True) if raw.is_dir() else []
    slug = str(_target(project, targets_yaml).get("github") or "")
    for snap in snaps:
        text = _read(snap / "gitlog.txt")
        sha = date = ""
        m = re.search(r"^=== head ===\n([0-9a-f]{7,})\s+(\d{4}-\d{2}-\d{2})", text, re.M)
        if m:
            sha, date = m.group(1), m.group(2)
        else:
            for line in text.splitlines():
                m = _LOG_LINE_RE.match(line)
                if m:
                    sha = m.group(1)
                    break
            ts = re.search(r'"timestamp"\s*:\s*"([^"]*)"', _read(snap / "manifest.json"))
            date = ts.group(1)[:10] if ts else ""
        if sha or date:
            url = f"https://github.com/{slug}/commit/{sha[:7]}" if slug and sha else ""
            return date, sha[:7], url
    return "", "", ""


def _count_flags(text: str) -> int:
    return len(re.findall(r"^## Flag \d+", text, re.M))


def _open_question_pages(wiki_dir: Path) -> list[str]:
    """Slugs of wiki pages with at least one open-question bullet or an 'unverified' marker."""
    out = []
    for f in sorted(wiki_dir.glob("*.md")) if wiki_dir.is_dir() else []:
        text = _read(f)
        m = re.search(r"^## Open questions\s*\n(.*?)(?=^## |\Z)", text, re.M | re.S)
        if (m and re.search(r"^\s*[-*]\s+\S", m.group(1), re.M)) or re.search(r"\bunverified\b", text, re.I):
            out.append(f.stem)
    return out


def _missing_sources(vault_dir: Path, project: str) -> int:
    raw = vault_dir / "projects" / project / "raw"
    snaps = sorted((d for d in raw.iterdir() if d.is_dir()), reverse=True) if raw.is_dir() else []
    for snap in snaps:
        try:
            srcs = json.loads(_read(snap / "manifest.json")).get("sources") or {}
        except ValueError:
            continue
        if isinstance(srcs, dict) and srcs:
            return sum(1 for v in srcs.values() if not isinstance(v, dict) or v.get("status") != "ok")
    return 0


def next_actions(vault_dir: Path, project: str) -> list[dict]:
    """Up to four pending actions, in priority order, computed from the vault files."""
    pdir = vault_dir / "projects" / project
    acts: list[dict] = []
    try:
        feats = (yaml.safe_load(_read(pdir / "features.yaml")) or {}).get("features") or []
    except Exception:
        feats = []
    n = sum(1 for f in feats if isinstance(f, dict) and f.get("status") == "candidate" and not f.get("merged_into"))
    if n:
        acts.append({"n": n, "text": f"Review {n} suggested feature{'s' * (n != 1)}",
                     "href": project_url(project, "features", rel_to=_HOME(project))})
    n = _count_flags(_read(pdir / "drift.md"))
    if n:
        acts.append({"n": n, "text": f"Triage {n} finding{'s' * (n != 1)}",
                     "href": f"../notes/projects/{project}/drift.html"})
    pages = _open_question_pages(pdir / "wiki")
    if pages:
        n = len(pages)
        acts.append({"n": n, "text": f"Check {n} wiki page{'s' * (n != 1)} with unverified steps or open questions",
                     "sub": "Opens " + str(pages[0]).replace("-", " ").replace("_", " "),
                     "href": project_url(project, "wiki", pages[0], rel_to=_HOME(project))})
    n = _missing_sources(vault_dir, project)
    if n:
        acts.append({"n": n, "text": f"Fix {n} missing source{'s' * (n != 1)}",
                     "href": f"../notes/projects/{project}/situation.html"})
    return acts[:4]


def _screens_changed(vault_dir: Path, project: str) -> str:
    """Start here card body for screens that changed in the latest capture (with a thumbnail)."""
    try:
        import screens_page
        ch = screens_page.changed_screens(vault_dir, project)
    except Exception:
        return ""
    if not ch:
        return ""
    shot = next((s for _, s in ch if s), None)
    img = (f'<img class="ph-shot" src="../{html.escape(shot)}" alt="Screenshot of {html.escape(ch[0][0])}" '
           f'loading="lazy">' if shot else "")
    n = len(ch)
    return (f'<li class="ph-card ph-screens"><a href="{project_url(project, "screens", rel_to=_HOME(project))}">{img}'
            f'<span class="ph-text">{n} screen{"s" * (n != 1)} changed since the last capture</span></a></li>')


def render_start_here(vault_dir: Path, project: str) -> str:
    acts = next_actions(vault_dir, project)
    extra = _screens_changed(vault_dir, project)
    if not acts and extra:
        return f'<section class="ph-start"><h2>Start here</h2><ol class="ph-cards">{extra}</ol></section>'
    if not acts:
        return '<p class="ph-clear">All clear — nothing is waiting on you.</p>'
    cards = "".join(
        f'<li class="ph-card{" accent" if i == 0 else ""}"><a href="{html.escape(a["href"])}">'
        f'<span class="ph-num">{i + 1}</span><span class="ph-text"><b>{html.escape(a["text"])}</b>'
        + (f'<small>{html.escape(a["sub"])}</small>' if a.get("sub") else "") + '</span></a></li>'
        for i, a in enumerate(acts))
    return f'<section class="ph-start"><h2>Start here</h2><ol class="ph-cards">{cards}{extra}</ol></section>'


def render_known_issues(vault_dir: Path, project: str, limit: int = 5) -> str:
    """Top page problems found by the crawler (issue #289); '' when there are none."""
    try:
        import findings
        fs = findings.open_page_findings(vault_dir, project)
    except Exception:
        return ""
    if not fs:
        return ""
    esc = html.escape
    lis = []
    for f in fs[:limit]:
        img = (f'<img class="ph-shot" src="../{esc(f["screenshot"])}" alt="Screenshot of {esc(f["page"])}" loading="lazy">'
               if f["screenshot"] else "")
        src = f' · <code>{esc(f["source_file"])}</code>' if f["source_file"] else ""
        lis.append(f'<li class="ph-issue">{img}<span class="ph-text"><b>{esc(f["title"])}</b>'
                   f'<small>{esc(f["detail"])} · first seen {esc(f["first_seen"])}, last seen {esc(f["last_seen"])}{src}</small></span></li>')
    more = len(fs) - limit
    tail = f'<p class="ph-hidden">{more} more on the Findings page.</p>' if more > 0 else ""
    return f'<section class="ph-issues"><h2>Known issues</h2><ul class="ph-cards">{"".join(lis)}</ul>{tail}</section>'


_KIND_ORDER = ("browser", "web", "database", "worker")
_KIND_TITLE = {"browser": "Browser", "web": "Web service", "database": "Database", "worker": "Background jobs"}
_KIND_DESC = {"browser": "Pages the user opens and the scripts behind them.",
              "web": "The API that serves the pages and runs the logic.",
              "database": "Where the data is stored.",
              "worker": "Scheduled jobs that run without a user."}


def _kind_of(key: str, desc: str) -> str | None:
    t = f"{key} {desc}".lower()
    if "browser" in t:
        return "browser"
    if re.search(r"postgres|database|\bdb\b|sqlite|neon|sql", t):
        return "database"
    if re.search(r"launchd|\bjobs?\b|worker|cron|scheduler", t):
        return "worker"
    if re.search(r"web|render|api|server|backend", t):
        return "web"
    return None


def _code_index(vault_dir: Path, project: str) -> dict:
    try:
        import feature_catalog
        return feature_catalog.latest_code_index(vault_dir, project) or {}
    except Exception:
        return {}


def _more(names: list[str], limit: int = 6) -> str:
    names = [n for n in dict.fromkeys(names) if n]
    shown = ", ".join(names[:limit])
    return shown + (f" +{len(names) - limit} more" if len(names) > limit else "")


def _api_group(path: str) -> str:
    parts = [p for p in str(path).split("/") if p and p != "api" and not p.startswith("{")]
    return parts[0] if parts else "root"


def runtime_boxes(vault_dir: Path, project: str, targets_yaml: Path | None = None) -> list[dict]:
    """Runtime boxes (browser, web, database, worker) with what lives there from the code index."""
    rt = _target(project, targets_yaml).get("runtimes") or {}
    idx = _code_index(vault_dir, project)
    py = idx.get("python") or {}
    kinds: dict[str, str] = {}
    if isinstance(rt, dict):
        for k, v in rt.items():
            if not isinstance(v, str):
                continue
            if "*" in str(k) or "/" in str(k):
                if v == "browser":
                    kinds.setdefault("browser", "")
                continue
            kind = _kind_of(str(k), v)
            if kind and kind not in kinds:
                kinds[kind] = v
    screens = [str(s["screen"]).rsplit("/", 1)[-1] for s in idx.get("screens") or [] if s.get("screen")]
    routes = py.get("routes") or []
    files = [m for m in (py.get("modules") or {}) if "service" in m.lower()]
    tables = [m.get("table") for m in py.get("models") or [] if m.get("table")]
    jobs = [j.get("name") for j in idx.get("jobs") or [] if j.get("name")]
    if not kinds:
        for kind, found in (("browser", screens), ("web", routes), ("database", tables), ("worker", jobs)):
            if found:
                kinds[kind] = ""
    out = []
    for kind in _KIND_ORDER:
        if kind not in kinds:
            continue
        if kind == "browser":
            lives = f"{len(screens)} screens: {_more(screens)}" if screens else ""
        elif kind == "web":
            n = len({_api_group(r.get("path", "")) for r in routes})
            lives = (f"{n} API group{'s' * (n != 1)} · {len(files)} service file{'s' * (len(files) != 1)}"
                     if routes or files else "")
        elif kind == "database":
            lives = f"{len(set(tables))} tables: {_more(tables)}" if tables else ""
        else:
            lives = f"{len(set(jobs))} jobs: {_more(jobs)}" if jobs else ""
        out.append({"kind": kind, "title": _KIND_TITLE[kind], "desc": kinds[kind] or _KIND_DESC[kind],
                    "lives": lives})
    return out


def render_how_it_runs(vault_dir: Path, project: str, targets_yaml: Path | None = None,
                       diagrams_href: str | None = None) -> str:
    boxes = runtime_boxes(vault_dir, project, targets_yaml)
    if not boxes:
        return ""
    if diagrams_href is None:
        diagrams_href = project_url(project, "diagrams", frag="system", rel_to=_HOME(project))
    esc = html.escape
    sys_link = ""
    try:
        import system_diagram
        if system_diagram.build_graph(vault_dir, project, targets_yaml)["graph"]["nodes"]:
            sys_link = (f' · <a href="{project_url(project, "diagrams", "system", rel_to=_HOME(project))}">'
                        'How it runs diagram</a>')
    except Exception:
        pass
    items = [
        f'<li class="ph-rt" data-runtime="{b["kind"]}"><b>{esc(b["title"])}</b>'
        f'<span>{esc(b["desc"])}</span>' + (f'<em>{esc(b["lives"])}</em>' if b["lives"] else "") + "</li>"
        for b in boxes]
    link = f'<p><a href="{esc(diagrams_href)}">Open system diagram</a>{sys_link}</p>' if show_diagrams() else ""
    return ('<section class="ph-runs"><h2>How it runs</h2><ol class="ph-strip">'
            + '<li class="ph-arrow" aria-hidden="true">→</li>'.join(items)
            + f'</ol>{link}</section>')


def _feature_summary(vault_dir: Path, project: str, fid: str, label: str) -> str:
    para = first_paragraph(_read(vault_dir / "projects" / project / "wiki" / f"{fid}.md"))
    if para:
        m = re.match(r"(.+?[.!?])(\s|$)", para)
        return m.group(1) if m else para
    return label


def feature_cards(vault_dir: Path, project: str, trace_page: bool = True) -> list[dict]:
    """One card per confirmed feature; only links whose targets exist are included."""
    pdir = vault_dir / "projects" / project
    try:
        feats = (yaml.safe_load(_read(pdir / "features.yaml")) or {}).get("features") or []
    except Exception:
        feats = []
    cards = []
    for f in feats:
        if not isinstance(f, dict) or f.get("status") != "confirmed" or f.get("merged_into") or not f.get("id"):
            continue
        fid = str(f["id"])
        import feature_words
        label = feature_words.name(vault_dir, project, fid, str(f.get("label") or fid))
        links = []
        wiki = pdir / "wiki" / f"{fid}.md"
        atlas = pdir / "atlas" / f"{fid}.md"
        page = wiki if wiki.is_file() else (atlas if atlas.is_file() else None)
        if page is not None:
            sub = "wiki" if page is wiki else "atlas"
            href = project_url(project, "wiki", fid, rel_to=_HOME(project)) if sub == "wiki" else f"../notes/projects/{project}/{sub}/{fid}.html"
            links.append(("Wiki", href))
            if show_diagrams() and "```mermaid" in _read(page):
                links.append(("Diagram", href))
        if (pdir / "map" / f"{fid}.md").is_file():
            links.append(("Map", project_url(project, "map", fid, rel_to=_HOME(project))))
        if trace_page and (pdir / "features" / f"{fid}.json").is_file():
            links.append(("Trace", project_url(project, "trace", fid, rel_to=_HOME(project))))
        import feature_words
        summary = feature_words.sentence(vault_dir, project, fid) or _feature_summary(vault_dir, project, fid, label)
        cards.append({"id": fid, "label": label, "summary": summary,
                      "links": links})
    return cards


def render_main_features(vault_dir: Path, project: str, trace_page: bool = True) -> str:
    cards = feature_cards(vault_dir, project, trace_page)
    if not cards:
        return ""
    esc = html.escape
    lis = "".join(
        f'<li class="ph-feat" data-feature="{esc(c["id"])}"><h3>{esc(c["label"])}</h3>'
        + (f'<p>{esc(c["summary"])}</p>' if c["summary"] != c["label"] else "")
        + "".join(f'<a href="{esc(h)}">{n}</a> ' for n, h in c["links"]) + "</li>"
        for c in cards)
    return f'<section class="ph-features"><h2>Main features</h2><ul class="ph-feat-grid">{lis}</ul></section>'


_SRC_ORDER = (
    ("code_index", "Code index"), ("spec", "Spec pack"), ("commander", "Commander"),
    ("brief", "Brief"), ("sprints_history", "Sprint history"), ("journal", "Journal"))
_SRC_FIX = {
    "commander": ("Commander is not reachable at the configured URL.",
                  "Start Commander, then Resync."),
    "brief": ("brief.json was not found.", "Health shows unknown until Hermes writes it."),
    "sprints_history": ("Sprint history could not be read from Commander.",
                        "Start Commander, then Resync."),
    "code_index": ("No code index has been built for this project.", "Run the nightly sweep, then Resync."),
    "spec": ("No spec pack was collected.", "Run Resync to collect it."),
    "journal": ("No journal entries were found.", "Add a journal entry that mentions this project."),
}


def _latest_snap(vault_dir: Path, project: str) -> Path | None:
    raw = vault_dir / "projects" / project / "raw"
    snaps = sorted((d for d in raw.iterdir() if d.is_dir()), reverse=True) if raw.is_dir() else []
    return snaps[0] if snaps else None


_RESYNC_KEYS = {"code_index": "code_index"}


def _resync_failure(snap, key):
    """(cause, fix) when the last Resync recorded a failed step for this source, else None."""
    if not snap or key not in _RESYNC_KEYS:
        return None
    try:
        rs = json.loads(_read(snap / "manifest.json")).get("resync") or {}
    except ValueError:
        return None
    f = rs.get(_RESYNC_KEYS[key]) if isinstance(rs, dict) else None
    if isinstance(f, dict) and f.get("status") == "failed":
        return str(f.get("error") or "A Resync step failed."), str(f.get("fix") or "Resync again.")
    return None


def data_sources(vault_dir: Path, project: str) -> list[dict]:
    """One entry per expected source: {key, label, ok, cause, fix}."""
    snap = _latest_snap(vault_dir, project)
    try:
        srcs = json.loads(_read(snap / "manifest.json")).get("sources") or {} if snap else {}
    except ValueError:
        srcs = {}
    if not isinstance(srcs, dict):
        srcs = {}
    pdir = vault_dir / "projects" / project
    out = []
    for key, label in _SRC_ORDER:
        err = ""
        if key == "code_index":
            ok = bool(snap and (snap / "code_index.json").is_file())
        elif key == "spec":
            ok = False
            spec = {}
            if snap and (snap / "spec.json").is_file():
                try:
                    spec = json.loads(_read(snap / "spec.json"))
                except ValueError:
                    spec = {}
            files = spec.get("files") if isinstance(spec, dict) else None
            ok = bool(files)
            missing = [k for k, v in (files or {}).items() if not (v or {}).get("present")]
            if ok and missing:
                ok = False
                err = "Spec pack is missing " + ", ".join(missing) + "."
        elif key == "journal":
            ok = bool(snap and (snap / "journal_delta.json").is_file()) or \
                (pdir / "journal").is_dir() or bool(srcs.get("journal", {}).get("status") == "ok")
        else:
            v = srcs.get(key)
            ok = isinstance(v, dict) and v.get("status") == "ok"
            if isinstance(v, dict) and not ok:
                err = str(v.get("error") or "")
            if key == "brief" and not ok and snap and (snap / "brief.json").is_file() and v is None:
                ok = True
        cause, fix = _SRC_FIX[key]
        rsync = _resync_failure(snap, key)
        if rsync:
            ok, cause, fix = False, rsync[0], rsync[1]
        if key == "spec" and err:
            cause, fix = err, "Add the missing file, or link to create it."
        elif key in ("commander", "sprints_history", "brief") and not ok \
                and isinstance(srcs.get(key), dict) and srcs[key].get("status") not in (None, "ok"):
            import source_status
            cause, fix = source_status.reason_and_next(label, srcs[key])
        out.append({"key": key, "label": label, "ok": ok, "cause": "" if ok else cause,
                    "fix": "" if ok else fix})
    try:
        rs = json.loads(_read(snap / "manifest.json")).get("resync") or {} if snap else {}
    except ValueError:
        rs = {}
    labels = {"pull": "Pull latest code", "features": "Features and graphs", "capture": "Screen capture",
              "diagrams": "Diagrams", "wiki": "Wiki and findings", "build": "Site build"}
    for key, f in (rs.items() if isinstance(rs, dict) else []):
        if key in labels and isinstance(f, dict) and f.get("status") == "failed":
            out.append({"key": key, "label": labels[key], "ok": False,
                        "cause": str(f.get("error") or "This Resync step failed."),
                        "fix": str(f.get("fix") or "Resync again.")})
    return out


def _commander_entry(entries: list[dict]) -> None:
    by = {e["key"]: e for e in entries}
    h, b = by["sprints_history"], by["brief"]
    c = by["commander"]
    c["ok"] = h["ok"]
    if b["ok"] is False and not h["ok"]:
        b["cause"], b["fix"] = "Commander is down, so the brief could not be fetched.", "Start Commander, then Resync."
    if c["ok"]:
        c["cause"] = c["fix"] = ""


def _fix_link(fix: str) -> str:
    """Fix text with the first word Resync linked to the Resync page (works without JS)."""
    t = html.escape(fix)
    return t + (' <a class="ph-act" href="../resync.html">Open Resync</a>' if "Resync" in t else "")


def render_data_sources(vault_dir: Path, project: str) -> str:
    entries = data_sources(vault_dir, project)
    _commander_entry(entries)
    esc = html.escape
    lis = []
    for e in entries:
        if e["ok"]:
            lis.append(f'<li class="ph-src ok"><span class="ph-dot" aria-hidden="true"></span>'
                       f'<b>{esc(e["label"])}</b> <span class="ph-state">read</span></li>')
        else:
            lis.append(f'<li class="ph-src missing"><span class="ph-sq" aria-hidden="true"></span>'
                       f'<b>{esc(e["label"])}</b> <span class="ph-state">missing</span>'
                       f'<span class="ph-cause">{esc(e["cause"])} {_fix_link(e["fix"])}</span></li>')
    return f'<section class="ph-sources"><h2>Data sources</h2><ul class="ph-src-list">{"".join(lis)}</ul></section>'


def recent_changes(vault_dir: Path, project: str, limit: int = 5) -> list[dict]:
    try:
        data = json.loads(_read(vault_dir / "projects" / project / "history.json"))
        events = data.get("project") or []
    except (ValueError, AttributeError):
        events = []
    events = [e for e in events if isinstance(e, dict) and e.get("title")]
    events.sort(key=lambda e: (str(e.get("timestamp") or e.get("date") or ""), str(e.get("commit") or "")),
                reverse=True)
    return events[:limit]


def render_recent_changes(vault_dir: Path, project: str, targets_yaml: Path | None = None) -> str:
    events = recent_changes(vault_dir, project)
    if not events:
        return ""
    esc = html.escape
    slug = str(_target(project, targets_yaml).get("github") or "")
    lis = []
    for e in events:
        refs = []
        for n in e.get("issues") or []:
            refs.append(f'<a href="https://github.com/{esc(slug)}/issues/{int(n)}">#{int(n)}</a>' if slug
                        else f"#{int(n)}")
        pr = e.get("pr")
        if pr:
            prs = pr if isinstance(pr, list) else [pr]
            nums = [str(x).lstrip("#") for x in prs if str(x).lstrip("#").isdigit()]
            if nums:
                label = f"PR #{nums[0]}" if len(nums) == 1 else f"PR #{nums[0]}–#{nums[-1]}"
                refs.append(f'<a href="https://github.com/{esc(slug)}/pull/{nums[0]}">{label}</a>' if slug
                            else label)
        lis.append(f'<li class="ph-change"><time>{esc(str(e.get("date") or ""))}</time> '
                   f'<span>{esc(str(e["title"]))}</span>'
                   + (f' <span class="ph-refs">{" ".join(refs)}</span>' if refs else "") + "</li>")
    return ('<section class="ph-changes"><h2>Recent changes</h2><ul class="ph-change-list">' + "".join(lis)
            + f'</ul><p><a href="../notes/projects/{esc(project)}/changelog.html">Full history</a></p></section>')


def _state_block(vault_dir: Path, project: str) -> str:
    try:
        import state_checks
        return state_checks.render(vault_dir, project)
    except Exception:
        return ""


def _brief_block(vault_dir: Path, project: str, targets_yaml: Path | None = None) -> str:
    try:
        import overview_brief
        return overview_brief.render_brief(vault_dir, project, targets_yaml) \
            + likely_features_block(vault_dir, project, targets_yaml)
    except Exception:
        return ""


def likely_features_block(vault_dir: Path, project: str, targets_yaml: Path | None = None) -> str:
    """Strong suggestions on the Overview, marked as not confirmed (#295)."""
    try:
        import catalog_rank
        import features_page
        repo, _ = features_page._repo_info(project, targets_yaml)
        items = catalog_rank.likely(vault_dir, project, repo)
    except Exception:
        return ""
    if not items:
        return ""
    esc = html.escape
    lis = "".join(f'<li><b>{esc(i["label"])}</b> <span class="badge candidate">Not confirmed</span> '
                  f'<small>{esc(i["reason"])}</small></li>' for i in items)
    return ('<section class="ob-likely" data-ob="likely"><h3>Likely features</h3>'
            '<p><small>Suggested from evidence. Not confirmed by the owner.</small></p>'
            f'<ul>{lis}</ul></section>')


def render_body(vault_dir: Path, project: str, situation_href: str | None = None,
                targets_yaml: Path | None = None, trace_page: bool = True) -> str:
    esc = html.escape
    text, source = description(vault_dir, project, targets_yaml)
    slug = str(_target(project, targets_yaml).get("github") or "")
    label = f"Project · {slug}" if slug else f"Project · {project}"
    chips = [f'<span class="ph-chip">{esc(c)}</span>' for c in runtime_chips(project, targets_yaml)]
    date, sha, url = last_change(vault_dir, project, targets_yaml)
    if date or sha:
        link = (f'<a href="{esc(url)}">{esc(sha)}</a>' if url else esc(sha))
        parts = " · ".join(p for p in (esc(date), link) if p)
        chips.append(f'<span class="ph-chip">Last change {parts}</span>')
    origin = f"From {source}" if source.endswith(".md") else (
        "From the capability card" if source == "capability card" else f"Fallback: {source}")
    side = (("Recent changes", render_recent_changes(vault_dir, project, targets_yaml)),
            ("Data sources", render_data_sources(vault_dir, project)))
    main = (("How it runs", render_how_it_runs(vault_dir, project, targets_yaml)),
            ("Main features", render_main_features(vault_dir, project, trace_page)))
    hidden = [n for n, h in side + main if not h]
    hidden_html = (f'<p class="ph-hidden">Nothing to show for: {esc(", ".join(hidden))}.</p>' if hidden else "")
    return (
        '<div class="ph-layout"><div class="ph-main">'
        '<section class="project-home">'
        f'<div class="ph-label">{esc(label)}</div>'
        f"<h1>{esc(project)}</h1>"
        f'<p class="ph-desc">{esc(text)}</p>'
        f'<div class="ph-source">{esc(origin)}</div>'
        f'<div class="ph-chips">{"".join(chips)}</div></section>'
        + f'<p class="ph-glossary"><a href="glossary.html">Glossary: what the project\'s own words mean</a></p>'
        + _brief_block(vault_dir, project, targets_yaml)
        + render_start_here(vault_dir, project)
        + _state_block(vault_dir, project)
        + render_known_issues(vault_dir, project)
        + "".join(h for _, h in main if h)
        + '</div><aside class="ph-side" aria-label="Recent changes and data sources">'
        + "".join(h for _, h in side if h) + hidden_html + "</aside></div>"
    )


CSS = """\
.ph-layout { display: grid; grid-template-columns: minmax(0, 1fr) 380px; gap: 28px; align-items: start; }
.ph-main { display: flex; flex-direction: column; gap: 12px; min-width: 0; }
.ph-side { display: flex; flex-direction: column; gap: 16px; min-width: 0; }
.ph-side section { border: 1px solid var(--rule); border-radius: 12px; padding: 16px; background: var(--paper); }
.ph-side h2 { margin: 0 0 10px; font-size: 18px; }
.ph-side .ph-change { display: flex; gap: 8px; }
@media (max-width: 1100px) { .ph-layout { grid-template-columns: minmax(0, 1fr); } }
.ph-shot { width: 100%; max-width: 220px; border: 1px solid var(--rule); border-radius: 6px; display: block; }
.project-home { display: flex; flex-direction: column; gap: 12px; }
.project-home .ph-label { font: 500 12px var(--mono); letter-spacing: .06em; text-transform: uppercase; color: var(--ink-2, var(--ink)); }
.project-home h1 { margin: 0; }
.project-home .ph-desc { margin: 0; font-size: 18px; line-height: 1.5; max-width: 760px; }
.project-home .ph-source { font-size: 13px; color: var(--ink-2, var(--ink)); opacity: .8; }
.project-home .ph-chips { display: flex; flex-wrap: wrap; gap: 8px; }
.project-home .ph-chip { padding: 6px 10px; border: 1px solid var(--rule); border-radius: 999px; font-size: 13px; background: var(--paper); }
.ph-start h2 { margin: 24px 0 12px; }
.ph-cards { list-style: none; margin: 0; padding: 0; display: grid; gap: 8px; max-width: 760px; }
.ph-card a { display: flex; gap: 12px; align-items: center; padding: 12px 14px; border: 1px solid var(--rule); border-radius: 8px; background: var(--paper); color: var(--ink); text-decoration: none; }
.ph-card.accent a { border-color: var(--accent); box-shadow: inset 3px 0 0 var(--accent); font-weight: 600; }
.ph-num { font: 500 12px var(--mono); color: var(--ink-2, var(--ink)); }
.ph-clear { margin-top: 24px; color: var(--ink-2, var(--ink)); }
.ph-strip { list-style: none; margin: 0 0 8px; padding: 0; display: flex; flex-wrap: wrap; align-items: stretch; gap: 8px; }
.ph-rt { display: flex; flex-direction: column; gap: 4px; padding: 12px 14px; border: 1px solid var(--rule); border-radius: 8px; background: var(--paper); max-width: 240px; font-size: 13px; }
.ph-rt em { font-style: normal; color: var(--ink-2, var(--ink)); }
.ph-arrow { align-self: center; color: var(--ink-2, var(--ink)); }
.ph-feat-grid { list-style: none; margin: 0; padding: 0; display: grid; grid-template-columns: repeat(auto-fill, minmax(240px, 1fr)); gap: 12px; }
.ph-feat { padding: 12px 14px; border: 1px solid var(--rule); border-radius: 8px; background: var(--paper); }
.ph-feat h3 { margin: 0 0 4px; font-size: 15px; }
.ph-feat p { margin: 0 0 8px; font-size: 13px; }
.ph-src-list, .ph-change-list { list-style: none; margin: 0; padding: 0; display: grid; gap: 6px; max-width: 760px; }
.ph-src { display: flex; flex-wrap: wrap; align-items: baseline; gap: 4px 10px; font-size: 14px; }
.ph-dot { width: 9px; height: 9px; border-radius: 50%; background: #2e9e5b; display: inline-block; }
.ph-sq { width: 9px; height: 9px; background: var(--accent); display: inline-block; }
.ph-cause { flex-basis: 100%; padding-left: 19px; font-size: 13px; color: var(--ink-2, var(--ink)); }
.ph-change { font-size: 14px; }
.ph-change time { font: 500 12px var(--mono); margin-right: 8px; }
.ph-hidden { font-size: 13px; color: var(--ink-2, var(--ink)); opacity: .8; }
.ph-feat a { margin-right: 8px; font-size: 13px; }
"""


# --- Home priority (#298): which project needs me, and why -------------------------------

PRIORITY_DOWN, PRIORITY_ISSUES, PRIORITY_STALE, PRIORITY_CLEAR = 0, 1, 2, 3


def _plural_s(n: int, word: str) -> str:
    return f"{n} {word}" + ("" if n == 1 else "s")


def priority(vault_dir: Path, project: str, triage: int = 0, now=None) -> dict:
    """{rank, reason, action, href} for one project card, from recorded data only.

    Order: app down or run failed, new known issues, stale data, nothing to do.
    Pending (suggested) features never count as a problem.
    """
    href = project_url(project, "overview")
    findings_href = project_url(project, "findings")
    try:
        import state_checks
        state = state_checks.load(vault_dir, project) or {}
    except Exception:
        state = {}
    snap = _latest_snap(vault_dir, project)
    try:
        mf = json.loads(_read(snap / "manifest.json")) if snap else {}
    except ValueError:
        mf = {}
    failed = sorted(k for k, v in ((mf.get("resync") or {}) if isinstance(mf.get("resync"), dict) else {}).items()
                    if isinstance(v, dict) and v.get("status") == "failed")
    if state.get("running") is False:
        return {"rank": PRIORITY_DOWN, "reason": "The app is not running.",
                "action": "See current state", "href": href + "#current-state"}
    if failed:
        return {"rank": PRIORITY_DOWN, "reason": f"The last run failed at {', '.join(failed)}.",
                "action": "See what failed", "href": href}
    if triage > 0:
        return {"rank": PRIORITY_ISSUES, "reason": f"{_plural_s(triage, 'new known issue')} to look at.",
                "action": "Open known issues", "href": findings_href}
    try:
        import freshness
        fresh = freshness.compute(vault_dir, project, mf, now=now)
    except Exception:
        fresh = {}
    if fresh.get("stale"):
        return {"rank": PRIORITY_STALE,
                "reason": f"The data is {freshness.age_text(fresh['age_hours'])}.",
                "action": "Review and resync", "href": href}
    if fresh.get("behind"):
        return {"rank": PRIORITY_STALE, "reason": "The notes are behind develop.",
                "action": "Review and resync", "href": href}
    if state and state.get("ok") is False:
        return {"rank": PRIORITY_STALE, "reason": "A current-state check is failing.",
                "action": "See current state", "href": href + "#current-state"}
    return {"rank": PRIORITY_CLEAR, "reason": "Nothing to do.", "action": "Open overview", "href": href}
