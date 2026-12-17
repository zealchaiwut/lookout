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


def _wiki_tunables(path: Path) -> list:
    """Rows of the wiki '## Tunables' table as (constant, value, location)."""
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return []
    m = re.search(r"^## Tunables\s*\n(.*?)(?=^## |\Z)", text, re.S | re.M)
    rows = []
    for ln in (m.group(1).splitlines() if m else []):
        cells = [c.strip().strip("`") for c in ln.strip().strip("|").split("|")]
        if len(cells) == 3 and cells[0] not in ("Constant",) and not set(cells[0]) <= {"-"}:
            rows.append(tuple(cells))
    return rows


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
                "traced_at": g.get("traced_at"),
                "nodes": nodes,
                "graph_entry": list(g.get("entry_points") or []),
                "questions": list(g.get("open_questions") or []),
                "tunables": _wiki_tunables(pdir / "wiki" / f"{fid}.md"),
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


# ---- feature_context ------------------------------------------------------------------

def estimate_tokens(text: str) -> int:
    return (len(text) + 3) // 4


def _loc(n: dict) -> str:
    f, a, b = n.get("file"), n.get("line_start"), n.get("line_end")
    if not f:
        return ""
    if isinstance(a, int):
        return f"{f}:{a}-{b}" if isinstance(b, int) and b != a else f"{f}:{a}"
    return f


def _one(text, n=160) -> str:
    t = " ".join(str(text or "").split())
    return t if len(t) <= n else t[: n - 1] + "…"


def _history(pdir: Path, fid: str) -> list:
    try:
        data = json.loads((pdir / "history.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    evs = (data.get("features") or {}).get(fid) or []
    evs = sorted(evs, key=lambda e: e.get("timestamp") or e.get("date") or "")
    return evs[-5:][::-1]


def _decisions(pdir: Path, feat: dict) -> list:
    """Decisions that name the feature (id, label, or one of its symbols/files)."""
    try:
        import decisions_lib
        decs = decisions_lib.load_decisions(pdir, gh={})
    except Exception:
        return []
    keys = {feat["id"], feat["label"].lower()}
    keys |= {n["symbol"] for n in feat["nodes"] if n.get("symbol") and len(n["symbol"]) > 6}
    out = []
    for d in decs:
        hay = f'{d.get("title","")} {d.get("body","")} {" ".join(d.get("targets") or [])}'.lower()
        if d.get("status") in ("active", "proposed") and any(k.lower() in hay for k in keys):
            out.append(d)
    return out


def _findings(vault, project, fid: str) -> list:
    try:
        import findings
        fs = findings.load(vault_root() if vault is None else vault, project)
    except Exception:
        return []
    return [f for f in fs if f.get("feature") == fid and f.get("status") != "dismissed"]


def _confirmed_sections(project, feat, vault) -> list:
    pdir = _project_dir(project, vault)
    nodes = feat["nodes"]
    by_id = {n.get("id"): n for n in nodes}
    entry = []
    for e in feat["entry"]:
        entry.append(e)
    for gid in feat["graph_entry"]:
        n = by_id.get(gid)
        if n:
            entry.append(f'{n.get("title") or gid} — {_loc(n)}')
    boxes = [f'- `{n.get("symbol") or n.get("id")}` {_loc(n)} — {_one(n.get("summary"), 110)}'
             for n in nodes]
    reads = sorted({t for n in nodes for t in n.get("reads") or []})
    writes = sorted({t for n in nodes for t in n.get("writes") or []})
    secs = [
        ("summary", "What it does", [feat["summary"] or feat["wiki"] or "(no summary traced)"]),
        ("entry_points", "Entry points", [f"- {e}" for e in entry]),
        ("boxes", "Boxes", boxes),
        ("tables", "Tables", [f"- reads: {', '.join(reads) or 'none'}",
                              f"- writes: {', '.join(writes) or 'none'}"]),
        ("settings", "Settings", [f"- `{c}` = {_one(v, 60)} ({loc})" for c, v, loc in feat["tunables"]]),
        ("decisions", "Decisions", [f'- {d["id"]} ({d["date"]}) {_one(d["title"], 80)} — '
                                    f'{_one(d["decision"] or d["context"], 140)}'
                                    for d in _decisions(pdir, feat)]),
        ("questions", "Open questions", [f"- {_one(q_, 200)}" for q_ in feat["questions"]]),
        ("findings", "Findings", [f'- [{f.get("status")}] {_one(f.get("title"), 100)} — {_one(f.get("detail"), 120)}'
                                  for f in _findings(vault, project, feat["id"])]),
        ("changes", "Last 5 changes", [f'- {e.get("date")} {e.get("commit")} {_one(e.get("title"), 90)}'
                                       + (f' (PR #{e["pr"]})' if e.get("pr") else "")
                                       for e in _history(pdir, feat["id"])]),
        ("traced", "Traced commit", [f'`{feat["commit"] or "unknown"}`'
                                     + (f' traced {feat["traced_at"]}' if feat.get("traced_at") else "")
                                     + " (freshness not checked)"]),
    ]
    return secs


def _suggested_sections(feat) -> list:
    entry = [f"- {e}" for e in feat["entry"]]
    ev = [f"- {_one(e, 200)}" for e in feat["evidence"]]
    return [
        ("summary", "What it might do", [feat["summary"] or feat["wiki"] or feat["label"]]),
        ("entry_points", "Entry points", entry),
        ("boxes", "Code index matches", ev),
    ]


def _render(title, banner, secs, cut, commit) -> str:
    lines = [f"# {title}"]
    if banner:
        lines.append(banner)
    for i, (key, head, body) in enumerate(secs, 1):
        lines += ["", f"## {i}. {head}"] + (body or ["_none_"])
    if cut:
        lines += ["", f'_Cut to fit the budget: {", ".join(cut)}. Traced commit `{commit or "unknown"}`._']
    return "\n".join(lines) + "\n"


def feature_context(project, feature_id, budget=3000, vault=None) -> dict:
    """The context pack for one feature, within `budget` tokens (chars / 4).

    Returns {project, feature, status, commit, budget, tokens, cut, sections, markdown}
    or {"error": ...} for an unknown feature. Sections keep the issue's order and are
    trimmed from the bottom; the summary, entry points and boxes are always kept (the
    boxes list is shortened, never dropped). A "suggested" feature gets a smaller pack
    headed "not confirmed"."""
    feat = next((f for f in _load(project, vault)["features"] if f["id"] == feature_id), None)
    if feat is None:
        return {"project": project, "feature": feature_id, "error": "unknown feature"}
    suggested = feat["status"] == SUGGESTED
    secs = _suggested_sections(feat) if suggested else _confirmed_sections(project, feat, vault)
    title = f'{feat["label"]} ({feat["id"]})'
    banner = ("**not confirmed** — a suggested feature built from code index matches, "
              "not a traced feature.") if suggested else ""
    budget = max(1, int(budget))
    all_heads = [h for _, h, _ in secs]
    keep = min(3, len(secs))  # summary, entry points, boxes survive any budget

    def build(cut):
        return _render(title, banner, secs, cut, feat["commit"])

    def cut_names():
        return [h for h in all_heads if h not in {x[1] for x in secs}]

    while len(secs) > keep and estimate_tokens(build(cut_names() + ["x"])) > budget:
        secs.pop()
    # still over: shorten the boxes list (never drop it) and mark that
    boxes = next((s_ for s_ in secs if s_[0] == "boxes"), None)
    shortened = False
    while boxes and len(boxes[2]) > 1 and estimate_tokens(build(cut_names() + ["x"])) > budget:
        boxes[2].pop()
        shortened = True
    cut = cut_names() + (["boxes (list shortened)"] if shortened else [])
    md = build(cut)
    return {"project": project, "feature": feat["id"], "label": feat["label"],
            "status": feat["status"], "commit": feat["commit"], "budget": budget,
            "tokens": estimate_tokens(md), "cut": cut,
            "sections": {k: b for k, _, b in secs}, "markdown": md,
            **({"note": NOT_CONFIRMED} if suggested else {})}
