"""Project home page (issue #166): site/<project>/index.html, the Overview target."""
from __future__ import annotations

import html
import json
import re
from pathlib import Path

import yaml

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
    local = _target(project, targets_yaml).get("local")
    roots = [pdir / "spec"]
    if local:
        roots.append(Path(str(local)).expanduser())
    for name in ("PRODUCT.md", "README.md"):
        for root in roots:
            para = first_paragraph(_read(root / name))
            if para:
                return para, name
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
    """(date, short sha, commit url) from the latest snapshot; empty strings when unknown."""
    raw = vault_dir / "projects" / project / "raw"
    snaps = sorted((d for d in raw.iterdir() if d.is_dir()), reverse=True) if raw.is_dir() else []
    slug = str(_target(project, targets_yaml).get("github") or "")
    for snap in snaps:
        sha = ""
        for line in _read(snap / "gitlog.txt").splitlines():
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
    n = sum(1 for f in feats if isinstance(f, dict) and f.get("status") in ("candidate", "suggested"))
    if n:
        acts.append({"n": n, "text": f"Review {n} suggested feature{'s' * (n != 1)}",
                     "href": "../features/index.html"})
    n = _count_flags(_read(pdir / "drift.md"))
    if n:
        acts.append({"n": n, "text": f"Triage {n} finding{'s' * (n != 1)}",
                     "href": f"../notes/projects/{project}/drift.html"})
    pages = _open_question_pages(pdir / "wiki")
    if pages:
        n = len(pages)
        acts.append({"n": n, "text": f"Check {n} wiki page{'s' * (n != 1)} with unverified steps or open questions",
                     "href": f"../notes/projects/{project}/wiki/{pages[0]}.html"})
    n = _missing_sources(vault_dir, project)
    if n:
        acts.append({"n": n, "text": f"Fix {n} missing source{'s' * (n != 1)}",
                     "href": f"../notes/projects/{project}/situation.html"})
    return acts[:4]


def render_start_here(vault_dir: Path, project: str) -> str:
    acts = next_actions(vault_dir, project)
    if not acts:
        return '<p class="ph-clear">All clear — nothing is waiting on you.</p>'
    cards = "".join(
        f'<li class="ph-card{" accent" if i == 0 else ""}"><a href="{html.escape(a["href"])}">'
        f'<span class="ph-num">{i + 1}</span><span class="ph-text">{html.escape(a["text"])}</span></a></li>'
        for i, a in enumerate(acts))
    return f'<section class="ph-start"><h2>Start here</h2><ol class="ph-cards">{cards}</ol></section>'


def render_body(vault_dir: Path, project: str, situation_href: str | None = None,
                targets_yaml: Path | None = None) -> str:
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
    sit = (f'<p class="ph-note"><a href="{esc(situation_href)}">Situation</a> — the latest '
           'state of this project.</p>') if situation_href else ""
    return (
        '<section class="project-home">'
        f'<div class="ph-label">{esc(label)}</div>'
        f"<h1>{esc(project)}</h1>"
        f'<p class="ph-desc">{esc(text)}</p>'
        f'<div class="ph-source">{esc(origin)}</div>'
        f'<div class="ph-chips">{"".join(chips)}</div>{sit}</section>'
        + render_start_here(vault_dir, project)
    )


CSS = """\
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
"""
