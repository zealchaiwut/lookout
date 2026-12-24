"""overview_brief.py — the one-page brief at the top of a project's Overview (issue #293).

Parts: what it is for and for whom, the main loop (3 to 5 steps), one line per main page
(from the page inventory, linked to its screenshot), how it runs, and what changed in the
last 14 days.

Purpose: PRODUCT.md is the authority; README.md is used only when PRODUCT.md is missing.
When both exist and disagree about the audience or the subject, that is a finding
(findings.purpose_conflict_findings). Every Lookout page that states a purpose takes it from
purpose() so the text is the same everywhere.

Model text: written text lists its sources and is rewritten only when a source changes
(content hashes kept in vault/projects/<p>/overview-brief.json). With no model, or when the
call fails, a plain version built from the same sources is shown instead.
"""
from __future__ import annotations

import datetime
import hashlib
import html
import json
import re
from pathlib import Path

import project_home as ph
from project_urls import project_url

WINDOW_DAYS = 14
MAX_PAGES = 12
CACHE_NAME = "overview-brief.json"

_PERSONAL = re.compile(r"\b(personal|solo|single[- ]user|one[- ]person|for (?:me|myself)|own use)\b", re.I)
_PUBLIC = re.compile(r"\b(creators?|marketers?|teams?|customers?|businesses|companies|agenc(?:y|ies)|enterprises?"
                     r"|clients?|public)\b", re.I)
_STOP = set("this that with from have they their which what will your also into than then them are the and for "
            "tool app project uses used using can its was were been being more most some such each only over".split())


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z]{4,}", text.lower()) if w not in _STOP}


def conflicts(product: str, readme: str) -> str:
    """Why two purpose paragraphs disagree, or '' when they agree (deterministic, no model)."""
    if not product or not readme:
        return ""
    p_pers, p_pub = bool(_PERSONAL.search(product)), bool(_PUBLIC.search(product))
    r_pers, r_pub = bool(_PERSONAL.search(readme)), bool(_PUBLIC.search(readme))
    if p_pers and not p_pub and r_pub and not r_pers:
        return "PRODUCT.md describes a personal tool; the README describes a tool for other people."
    if p_pub and not p_pers and r_pers and not r_pub:
        return "PRODUCT.md describes a tool for other people; the README describes a personal tool."
    a, b = _words(product), _words(readme)
    if len(a) >= 6 and len(b) >= 6 and len(a & b) / len(a | b) < 0.08:
        return "PRODUCT.md and the README describe different things (almost no words in common)."
    return ""


def _find(vault_dir: Path, project: str, targets_yaml, name: str) -> str:
    roots = [Path(vault_dir) / "projects" / project / "spec"]
    local = ph._target(project, targets_yaml).get("local")
    if local:
        roots.append(Path(str(local)).expanduser())
    for root in roots:
        text = ph._read(root / name)
        if text.strip():
            return text
    return ""


def purpose(vault_dir: Path, project: str, targets_yaml: Path | None = None) -> dict:
    """{text, source, conflict, product_text}: text is '' when neither PRODUCT.md nor README.md has prose."""
    product_text = _find(vault_dir, project, targets_yaml, "PRODUCT.md")
    product = ph.first_paragraph(product_text)
    readme_text = _find(vault_dir, project, targets_yaml, "README.md")
    readme = ph.first_paragraph(readme_text)
    if product:
        return {"text": product, "source": "PRODUCT.md", "conflict": conflicts(product, readme),
                "product_text": product_text}
    if readme:
        return {"text": readme, "source": "README.md", "conflict": "", "product_text": product_text}
    return {"text": "", "source": "", "conflict": "", "product_text": product_text}


# ---- model text with sources ----------------------------------------------------------

def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def _cache_path(vault_dir: Path, project: str) -> Path:
    return Path(vault_dir) / "projects" / project / CACHE_NAME


def _load_cache(vault_dir: Path, project: str) -> dict:
    try:
        d = json.loads(_cache_path(vault_dir, project).read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def written_text(vault_dir: Path, project: str, key: str, sources: dict[str, str], prompt: str,
                 fallback: str) -> dict:
    """{text, sources: [names], model: bool}. `sources` maps a source name to its content.

    A stored model text is reused while every source hash is unchanged. It is rewritten (one
    model call) only when a source changed. With no model, or a failed call, the plain
    `fallback` is returned and nothing is stored.
    """
    hashes = {k: _sha(v) for k, v in sources.items()}
    names = sorted(sources)
    cache = _load_cache(vault_dir, project)
    hit = cache.get(key)
    if isinstance(hit, dict) and hit.get("sources") == hashes and hit.get("text"):
        return {"text": hit["text"], "sources": names, "model": True}
    import llm
    if not llm.enabled() or not sources:
        return {"text": fallback, "sources": names, "model": False}
    text = (llm.ask(prompt, fallback="", purpose=f"overview:{project}:{key}", use_cache=False) or "").strip()
    if not text:
        return {"text": fallback, "sources": names, "model": False}
    cache[key] = {"text": text, "sources": hashes}
    try:
        p = _cache_path(vault_dir, project)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(cache, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    except OSError:
        pass
    return {"text": text, "sources": names, "model": True}


# ---- the parts --------------------------------------------------------------------------

def main_loop(vault_dir: Path, project: str, pur: dict) -> dict:
    """3 to 5 steps of the main loop from PRODUCT.md core flows; {} when none are written."""
    try:
        import project_flow
        steps = project_flow._extract_product_steps(pur.get("product_text") or "")
    except Exception:
        steps = []
    steps = [(t, d) for t, d in steps if t]
    if len(steps) < 3:
        return {}
    plain = [t for t, _ in steps[:5]]
    if len(steps) > 5:
        w = written_text(
            vault_dir, project, "loop",
            {"PRODUCT.md core flow": "\n".join(f"{t}: {d}" for t, d in steps)},
            "Condense these product steps into the main loop of the product, exactly 3 to 5 steps, one short "
            "plain phrase each, one per line, no numbering or extra text.\n\n"
            + "\n".join(f"- {t}: {d}" for t, d in steps),
            "\n".join(plain))
        got = [re.sub(r"^\s*(?:[-*]|\d+[.)])\s*", "", ln).strip() for ln in w["text"].splitlines() if ln.strip()]
        if 3 <= len(got) <= 5:
            return {"steps": got, "sources": w["sources"], "model": w["model"]}
    return {"steps": plain, "sources": ["PRODUCT.md core flow"], "model": False}


def page_lines(vault_dir: Path, project: str, limit: int = MAX_PAGES) -> list[dict]:
    """One line per page of the page inventory (crawl.json), with its screenshot href when captured."""
    try:
        import screens_page
        crawl = screens_page.load_crawl(vault_dir, project) or {}
        cap = screens_page.latest_capture(vault_dir, project)
    except Exception:
        return []
    shots: dict[str, str] = {}
    if cap:
        _, cdir, entries = cap
        for e in entries:
            if e.get("viewport") == "desktop" and e.get("screen") and e.get("route") not in shots:
                try:
                    shots[e["route"]] = (cdir / e["screen"]).relative_to(Path(vault_dir)).as_posix()
                except ValueError:
                    pass
    out = []
    for p in crawl.get("pages") or []:
        if not isinstance(p, dict) or not p.get("path") or (p.get("status") or 0) >= 400:
            continue
        title = p.get("title") or screens_page._title(p["path"])
        how = str(p.get("how") or "").strip()
        out.append({"title": title, "path": p["path"], "how": how, "shot": shots.get(p["path"], "")})
    return out[:limit]


def recent_events(vault_dir: Path, project: str, today: datetime.date | None = None) -> list[dict]:
    today = today or datetime.date.today()
    since = (today - datetime.timedelta(days=WINDOW_DAYS)).isoformat()
    return [e for e in ph.recent_changes(vault_dir, project, limit=1000)
            if since <= str(e.get("date") or "")[:10] <= today.isoformat()]


def changes_text(vault_dir: Path, project: str, events: list[dict]) -> dict:
    lines = [f'{str(e.get("date") or "")[:10]}: {e["title"]}' for e in events]
    plain = f"{len(events)} change{'s' * (len(events) != 1)} in the last {WINDOW_DAYS} days."
    return written_text(
        vault_dir, project, "changes", {"history.json (last 14 days)": "\n".join(lines)},
        f"In two sentences, say what changed in this project over the last {WINDOW_DAYS} days, based only on "
        "these entries. Plain words, no preamble.\n\n" + "\n".join(lines), plain)


# ---- render -----------------------------------------------------------------------------

def _src(w: dict) -> str:
    if w.get("model"):
        return f'<small class="ob-src">Written by a model from: {html.escape(", ".join(w["sources"]))}</small>'
    return '<small class="ob-src">Plain version (no model text available).</small>'


def render_brief(vault_dir: Path, project: str, targets_yaml: Path | None = None,
                 today: datetime.date | None = None) -> str:
    esc = html.escape
    pur = purpose(vault_dir, project, targets_yaml)
    text, source = pur["text"], pur["source"]
    if not text:
        text, source = ph.description(vault_dir, project, targets_yaml)
    parts = [f'<div class="ob-part" data-ob="purpose"><h3>What it is for</h3><p>{esc(text)}</p>'
             f'<small class="ob-src">From {esc(source)}</small>'
             + (f'<p class="ob-conflict" data-ob-conflict>Conflict: {esc(pur["conflict"])} '
                f'PRODUCT.md is used; see Findings.</p>' if pur["conflict"] else "") + "</div>"]
    loop = main_loop(vault_dir, project, pur)
    if loop:
        parts.append('<div class="ob-part" data-ob="loop"><h3>The main loop</h3><ol>'
                     + "".join(f"<li>{esc(s)}</li>" for s in loop["steps"]) + "</ol>"
                     + _src({"model": loop["model"], "sources": loop["sources"]}) + "</div>")
    pages = page_lines(vault_dir, project)
    if pages:
        lis = []
        for p in pages:
            label = f'<b>{esc(p["title"])}</b>'
            if p["shot"]:
                label = f'<a href="../{esc(p["shot"])}">{label}</a>'
            lis.append(f'<li>{label} <span>{esc(p["how"] or p["path"])}</span> <code>{esc(p["path"])}</code></li>')
        parts.append('<div class="ob-part" data-ob="pages"><h3>Main pages</h3><ul>' + "".join(lis) + "</ul></div>")
    runs = ph.render_how_it_runs(vault_dir, project, targets_yaml)
    if runs:
        parts.append(f'<div class="ob-part" data-ob="runs">{runs}</div>')
    events = recent_events(vault_dir, project, today)
    if events:
        w = changes_text(vault_dir, project, events)
        parts.append(f'<div class="ob-part" data-ob="changes"><h3>Last {WINDOW_DAYS} days</h3><p>{esc(w["text"])}</p>'
                     + _src(w) + "</div>")
    else:
        parts.append(f'<div class="ob-part" data-ob="changes"><h3>Last {WINDOW_DAYS} days</h3>'
                     f"<p>No changes recorded in the last {WINDOW_DAYS} days.</p></div>")
    return '<section class="ob-brief"><h2>Overview</h2>' + "".join(parts) + "</section>"


CSS = """\
.ob-brief { display: grid; gap: 14px; margin-top: 12px; max-width: 820px; }
.ob-brief h2 { margin: 0; }
.ob-part h3 { margin: 0 0 4px; font-size: 15px; }
.ob-part p, .ob-part ul, .ob-part ol { margin: 0; }
.ob-part ul { list-style: none; padding: 0; display: grid; gap: 4px; }
.ob-src { display: block; font-size: 12px; opacity: .75; }
.ob-conflict { color: var(--accent); font-size: 14px; }
"""
