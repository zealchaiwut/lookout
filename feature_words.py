"""feature_words.py — plain words for each feature, one source for every page.

vault/projects/<p>/feature_words.yaml is human-owned:

    features:
      week-board:
        name: Week board
        sentence: Drafts your training week ...
        question: How does it draft my next week?
        group: Planning your week

A feature with no entry falls back to its catalog label, and its sentence to the wiki
one-liner, then the graph summary. A raw doc title such as
"Week Board (week-board) Execution Graph" is never used as a name.
"""
import re
from pathlib import Path

import yaml

_RAW_TITLE = re.compile(r"\(([a-z0-9][a-z0-9-]*)\)\s*(execution graph)?\s*$", re.I)
_CACHE: dict = {}


def _path(vault, project) -> Path:
    return Path(vault) / "projects" / project / "feature_words.yaml"


def load(vault, project) -> dict:
    """{feature id: {name, sentence, question, group}} — empty when there is no file."""
    p = _path(vault, project)
    try:
        st = p.stat()
    except OSError:
        return {}
    key = (str(p), st.st_mtime_ns, st.st_size)
    if key in _CACHE:
        return _CACHE[key]
    try:
        data = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        data = {}
    feats = data.get("features") if isinstance(data, dict) else None
    out = {}
    for fid, e in (feats or {}).items():
        if isinstance(e, dict):
            out[str(fid)] = {k: " ".join(str(e.get(k) or "").split())
                             for k in ("name", "sentence", "question", "group")}
    if len(_CACHE) >= 32:
        _CACHE.clear()
    _CACHE[key] = out
    return out


def is_raw_title(text: str) -> bool:
    t = (text or "").strip()
    return bool(t) and bool(_RAW_TITLE.search(t) or t.lower().endswith("execution graph"))


def clean_title(text: str, fid: str) -> str:
    """Strip '(slug)' and 'Execution Graph' from a doc title; fall back to the id."""
    t = re.sub(r"\s*execution graph\s*$", "", text or "", flags=re.I)
    t = re.sub(r"\s*\([a-z0-9-]+\)\s*$", "", t).strip()
    return t or fid.replace("-", " ").capitalize()


def name(vault, project, fid: str, fallback: str = "") -> str:
    """The short name shown for a feature on every page."""
    n = (load(vault, project).get(fid) or {}).get("name")
    if n:
        return n
    if fallback and not is_raw_title(fallback):
        return fallback
    return clean_title(fallback, fid)


def sentence(vault, project, fid: str, wiki_oneliner: str = "", graph_summary: str = "") -> str:
    """One plain sentence: the words file, then the wiki one-liner, then the graph summary."""
    return ((load(vault, project).get(fid) or {}).get("sentence")
            or wiki_oneliner or graph_summary or "")


def question(vault, project, fid: str) -> str:
    return (load(vault, project).get(fid) or {}).get("question") or ""


def group(vault, project, fid: str) -> str:
    return (load(vault, project).get(fid) or {}).get("group") or ""


def display_name(vault, project, fid: str, doc_title: str = "") -> str:
    """Name for pages that hold a graph: words file, then catalog label, then a cleaned doc title."""
    n = (load(vault, project).get(fid) or {}).get("name")
    if n:
        return n
    if doc_title and not is_raw_title(doc_title):
        return doc_title
    try:
        import feature_catalog
        p = _path(vault, project).with_name("features.yaml")
        for f in feature_catalog.parse_catalog(p) if p.is_file() else []:
            if f.get("id") == fid and f.get("label"):
                return str(f["label"])
    except Exception:
        pass
    return clean_title(doc_title, fid)
