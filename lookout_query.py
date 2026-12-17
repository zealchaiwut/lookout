"""lookout_query: one read-only query module over a project vault.

Serves the MCP server, the CLI and the site; callers get plain dicts.
A vault is loaded once and cached by the mtimes of the files it reads.
"""
import json
import os
import re
from pathlib import Path

import feature_catalog

REPO_ROOT = Path(__file__).parent
CONFIRMED, SUGGESTED = "confirmed", "suggested"
NOT_CONFIRMED = "not confirmed"

# match weights per field; a confirmed feature gets a small boost over a suggestion
_W = {"label": 6, "id": 5, "summary": 3, "entry": 3, "symbol": 3, "wiki": 2, "evidence": 1}
_CONFIRMED_BOOST = 1.25
_STOP = {"the", "a", "an", "of", "to", "in", "and", "or", "is", "for", "on", "with", "how", "do", "does"}

_CACHE: dict = {}


def vault_root() -> Path:
    return Path(os.environ.get("LOOKOUT_VAULT") or REPO_ROOT / "vault")


def _project_dir(project, vault=None) -> Path:
    return Path(vault or vault_root()) / "projects" / project


def _stem(w: str) -> str:
    for suf in ("ing", "es", "ed", "s"):
        if len(w) > len(suf) + 3 and w.endswith(suf):
            return w[: -len(suf)]
    return w


def _tokens(text: str) -> list:
    out = []
    for w in re.findall(r"[a-z0-9]+", (text or "").lower()):
        if w not in _STOP:
            out.append(_stem(w))
    return out


def _signature(pdir: Path) -> tuple:
    files = [pdir / "features.yaml"]
    for sub, pat in (("features", "*.json"), ("wiki", "*.md")):
        d = pdir / sub
        if d.is_dir():
            files += sorted(d.glob(pat))
    sig = []
    for f in files:
        try:
            sig.append((str(f), f.stat().st_mtime_ns))
        except OSError:
            sig.append((str(f), None))
    return tuple(sig)


def _wiki_oneliner(path: Path) -> str:
    """First prose paragraph after the title/front matter."""
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return ""
    if text.startswith("---"):
        parts = text.split("---", 2)
        text = parts[2] if len(parts) == 3 else text
    for para in re.split(r"\n\s*\n", text):
        p = para.strip()
        if p and not p.startswith(("#", "_", "|", "```", "-")):
            return " ".join(p.split())
    return ""


def _graph(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _load(project, vault=None) -> dict:
    pdir = _project_dir(project, vault)
    sig = _signature(pdir)
    hit = _CACHE.get(str(pdir))
    if hit and hit["sig"] == sig:
        return hit
    feats = []
    cat = pdir / "features.yaml"
    if cat.is_file():
        for f in feature_catalog.parse_catalog(cat):
            if f.get("status") == "dismissed" or not f.get("id"):
                continue
            fid = f["id"]
            g = _graph(pdir / "features" / f"{fid}.json")
            nodes = g.get("nodes") or []
            feats.append({
                "id": fid,
                "label": f.get("label") or fid,
                "status": CONFIRMED if f.get("status") == "confirmed" else SUGGESTED,
                "summary": g.get("summary") or "",
                "entry": list(f.get("entry_points") or []),
                "symbols": [n["symbol"] for n in nodes if n.get("symbol")],
                "wiki": _wiki_oneliner(pdir / "wiki" / f"{fid}.md"),
                "evidence": list(f.get("evidence") or []),
                "commit": g.get("commit_sha"),
            })
    state = {"sig": sig, "features": feats}
    _CACHE[str(pdir)] = state
    return state


def _score(feat: dict, qtokens: list) -> tuple:
    fields = {
        "label": feat["label"], "id": feat["id"].replace("-", " "),
        "summary": feat["summary"], "entry": " ".join(feat["entry"]),
        "symbol": " ".join(feat["symbols"]).replace("_", " "),
        "wiki": feat["wiki"], "evidence": " ".join(feat["evidence"]),
    }
    ftoks = {k: set(_tokens(v)) for k, v in fields.items()}
    score, why = 0.0, []
    for q in set(qtokens):
        for k, toks in ftoks.items():
            if q in toks:
                score += _W[k]
                why.append(f"{q!r} in {k}")
    return score, why


def find_feature(project, text, limit=5, vault=None) -> dict:
    """Rank a project's features against free text.

    Returns {"project", "query", "matches": [{id, label, status, score, why, commit}]}.
    A status of "suggested" means not confirmed: it comes from an unconfirmed
    catalog candidate and carries "note": "not confirmed"."""
    qtokens = _tokens(text)
    matches = []
    for feat in _load(project, vault)["features"]:
        score, why = _score(feat, qtokens)
        if score <= 0:
            continue
        if feat["status"] == CONFIRMED:
            score *= _CONFIRMED_BOOST
        m = {"id": feat["id"], "label": feat["label"], "status": feat["status"],
             "score": round(score, 2), "why": why, "commit": feat["commit"]}
        if feat["status"] == SUGGESTED:
            m["note"] = NOT_CONFIRMED
        matches.append(m)
    matches.sort(key=lambda m: (-m["score"], m["id"]))
    return {"project": project, "query": text, "matches": matches[: max(0, int(limit))]}
