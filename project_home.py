"""Project home page (issue #166): site/<project>/index.html, the Overview target."""
from __future__ import annotations

import html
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
    )


CSS = """\
.project-home { display: flex; flex-direction: column; gap: 12px; }
.project-home .ph-label { font: 500 12px var(--mono); letter-spacing: .06em; text-transform: uppercase; color: var(--ink-2, var(--ink)); }
.project-home h1 { margin: 0; }
.project-home .ph-desc { margin: 0; font-size: 18px; line-height: 1.5; max-width: 760px; }
.project-home .ph-source { font-size: 13px; color: var(--ink-2, var(--ink)); opacity: .8; }
.project-home .ph-chips { display: flex; flex-wrap: wrap; gap: 8px; }
.project-home .ph-chip { padding: 6px 10px; border: 1px solid var(--rule); border-radius: 999px; font-size: 13px; background: var(--paper); }
"""
