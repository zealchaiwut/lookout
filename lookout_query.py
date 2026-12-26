"""lookout_query: one read-only query module over a project vault.

Serves the MCP server, the CLI and the site; callers get plain dicts.
A vault is loaded once and cached by the mtimes of the files it reads.
"""
import json
import os
import re
from pathlib import Path

import feature_catalog
import feature_words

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
    files = [pdir / "features.yaml", pdir / "feature_words.yaml"]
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
    vroot = pdir.parent.parent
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
                "label": feature_words.name(vroot, project, fid, f.get("label") or fid),
                "sentence": feature_words.sentence(vroot, project, fid, _wiki_oneliner(pdir / "wiki" / f"{fid}.md"),
                                                   g.get("summary") or ""),
                "status": CONFIRMED if f.get("status") == "confirmed" else SUGGESTED,
                "summary": g.get("summary") or "",
                "entry": list(f.get("entry_points") or []),
                "screens": list(f.get("screens") or []),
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
        ("summary", "What it does", [feat["sentence"] or feat["summary"] or feat["wiki"] or "(no summary traced)"]),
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


# ---- freshness: traced commit vs the clone's HEAD ---------------------------------------

def _clone_path(project, targets_yaml=None):
    """The target's clone from targets.yaml (LOOKOUT_TARGETS or the repo's file), or None."""
    ty = Path(targets_yaml or os.environ.get("LOOKOUT_TARGETS") or REPO_ROOT / "targets.yaml")
    try:
        import yaml
        data = yaml.safe_load(ty.read_text(encoding="utf-8")) or {}
        local = ((data.get("targets") or {}).get(project) or {}).get("local")
        p = Path(local).expanduser() if local else None
        return p if p is not None and p.is_dir() else None
    except Exception:
        return None


def _git(clone, *args):
    import subprocess
    try:
        r = subprocess.run(["git", "-C", str(clone), *args], capture_output=True, text=True, timeout=30)
        return r.stdout if r.returncode == 0 else None
    except Exception:
        return None


def _hashes(pdir: Path, fid: str) -> dict:
    try:
        d = json.loads((pdir / "features" / f"{fid}.files.json").read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _same_content(clone, f, want) -> bool:
    import hashlib
    try:
        return bool(want) and hashlib.sha256((Path(clone) / f).read_bytes()).hexdigest() == want
    except OSError:
        return False


def _freshness(project, cited, targets_yaml=None) -> dict:
    """`cited` is a list of (traced_commit, file[, sha256]); a file whose current content
    matches the recorded hash was re-verified by `resync --fast` and is not stale. Returns {head, stale, since, markdown, footer}:
    `stale` lists cited files that differ between the traced commit and the clone's HEAD, `markdown` is the "Stale: N cited files changed since <sha>" header ('' if none)."""
    clone = _clone_path(project, targets_yaml)
    head = (_git(clone, "rev-parse", "HEAD") or "").strip() if clone else ""
    by_commit = {}
    hashes = {}
    for c in cited:
        commit, f = c[0], c[1]
        if commit and f:
            by_commit.setdefault(commit, set()).add(f)
            if len(c) > 2 and c[2]:
                hashes[f] = c[2]
    stale, since = [], None
    if clone and head:
        for commit, files in by_commit.items():
            out = _git(clone, "diff", "--name-only", "--relative", commit, "--")
            if out is None:
                continue
            hit = sorted(f for f in files & set(out.split("\n"))
                         if not _same_content(clone, f, hashes.get(f)))
            if hit and since is None:
                since = commit
            stale += [f for f in hit if f not in stale]
    md = ""
    if stale:
        md = (f'**Stale: {len(stale)} cited file{"" if len(stale) == 1 else "s"} changed since '
              f'{(since or "")[:12]}**\n' + "\n".join(f"- {f}" for f in stale) + "\n\n")
    commits = sorted(by_commit)
    footer = (f'_Traced commit `{(commits[0] if commits else "unknown")[:12]}`'
              + (f', repo HEAD `{head[:12]}`' if head else ", repo HEAD unknown") + "._\n")
    return {"head": head or None, "stale": stale, "since": since, "markdown": md, "footer": footer}


def _apply_fresh(r: dict, fr: dict, md: str) -> str:
    """Put the stale header first and the commit/HEAD footer last; record both on `r`."""
    md = fr["markdown"] + md.rstrip("\n") + "\n\n" + fr["footer"]
    r.update(head=fr["head"], stale=fr["stale"], stale_since=fr["since"],
             tokens=estimate_tokens(md), markdown=md)
    return md


def _reserve(fr: dict) -> int:
    return estimate_tokens(fr["markdown"] + fr["footer"]) + 1


def _render(title, banner, secs, cut, commit) -> str:
    lines = [f"# {title}"]
    if banner:
        lines.append(banner)
    for i, (key, head, body) in enumerate(secs, 1):
        lines += ["", f"## {i}. {head}"] + (body or ["_none_"])
    if cut:
        lines += ["", f'_Cut to fit the budget: {", ".join(cut)}. Traced commit `{commit or "unknown"}`._']
    return "\n".join(lines) + "\n"


def feature_context(project, feature_id, budget=3000, vault=None, targets_yaml=None) -> dict:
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
    fr = _freshness(project, [(feat["commit"], n.get("file"), _hashes(_project_dir(project, vault), feat["id"]).get(n.get("file")))
                         for n in feat["nodes"]], targets_yaml)
    budget_full, budget = budget, max(1, budget - _reserve(fr))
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
    r = {"project": project, "feature": feat["id"], "label": feat["label"], "sentence": feat["sentence"],
         "status": feat["status"], "commit": feat["commit"], "budget": budget_full,
         "cut": cut, "sections": {k: b for k, _, b in secs},
         **({"note": NOT_CONFIRMED} if suggested else {})}
    _apply_fresh(r, fr, md)
    return r


# ---- impact: reverse index ------------------------------------------------------------

_KINDS = ("files", "symbols", "routes", "tables")
_ROUTE_RE = re.compile(r"^(?:(GET|POST|PUT|PATCH|DELETE|ANY|HEAD|OPTIONS)\s+)?(/\S*)$", re.I)


def _norm_route(text: str) -> str:
    m = _ROUTE_RE.match((text or "").strip())
    if not m:
        return ""
    path = re.sub(r"(\{[^}/]*\}|:[A-Za-z_]\w*)", "{}", m.group(2)).rstrip("/") or "/"
    return f"{(m.group(1) or '').upper()} {path}".strip()


def _route_keys(text: str) -> list:
    """Index keys for a route: the method-qualified form and the bare path."""
    n = _norm_route(text)
    if not n:
        return []
    return [n, n.split(" ", 1)[1]] if " " in n else [n]


def _feature_files(pdir: Path, feat: dict) -> set:
    files = {n["file"] for n in feat["nodes"] if n.get("file")}
    try:
        files |= set(json.loads((pdir / "features" / f'{feat["id"]}.files.json')
                                .read_text(encoding="utf-8")))
    except (OSError, ValueError, TypeError):
        pass
    for e in feat["entry"]:
        if "::" in e:
            files.add(e.split("::", 1)[0])
    return files


def _code_index(project, vault):
    try:
        return feature_catalog.latest_code_index(Path(vault or vault_root()), project) or {}
    except (OSError, ValueError):
        return {}


def _screen_links(index: dict, feats: list) -> dict:
    """feature id -> screens, joining index screens to features by handler or api route."""
    out = {f["id"]: set(f["screens"]) for f in feats}
    for sc in index.get("screens") or []:
        handlers, routes = set(sc.get("handlers") or []), {_norm_route(p) for p in sc.get("api_routes") or []}
        for f in feats:
            fh = {f'{n.get("file")}::{n.get("symbol")}' for n in f["nodes"] if n.get("symbol")}
            fh |= {e for e in f["entry"] if "::" in e}
            fr = {k for e in f["entry"] + [n.get("title") or "" for n in f["nodes"]] for k in _route_keys(e)}
            if handlers & fh or any(r and r in {k.split(" ", 1)[-1] for k in fr} for r in routes):
                out[f["id"]].add(sc["screen"])
    return out


def build_impact(project, vault=None) -> dict:
    """Build the reverse index: file / symbol / route / table -> the features, screens,
    wiki pages and findings that use it. Pure; `write_impact` stores it."""
    state = _load(project, vault)
    feats = state["features"]
    pdir = _project_dir(project, vault)
    index = _code_index(project, vault)
    screens = _screen_links(index, feats)
    try:
        import findings
        fnds = [f for f in findings.load(vault_root() if vault is None else vault, project)
                if f.get("status") != "dismissed"]
    except Exception:
        fnds = []
    wiki_text = {p.stem: p.read_text(encoding="utf-8", errors="replace")
                 for p in sorted((pdir / "wiki").glob("*.md"))} if (pdir / "wiki").is_dir() else {}
    idx = {k: {} for k in _KINDS}

    def slot(kind, key):
        return idx[kind].setdefault(key, {"features": {}, "screens": [], "wiki": [], "findings": []})

    def link(kind, key, feat, cite=None, access=None):
        if not key:
            return
        e = slot(kind, key)["features"].setdefault(
            feat["id"], {"id": feat["id"], "label": feat["label"], "status": feat["status"],
                         "cites": [], "access": []})
        if cite and cite not in e["cites"]:
            e["cites"].append(cite)
        if access and access not in e["access"]:
            e["access"].append(access)

    for f in feats:
        for path in sorted(_feature_files(pdir, f)):
            link("files", path, f)
        for n in f["nodes"]:
            cite = _loc(n)
            if n.get("file"):
                link("files", n["file"], f, cite)
            if n.get("symbol"):
                link("symbols", n["symbol"], f, cite)
            for k in _route_keys(n.get("title") or ""):
                link("routes", k, f, cite)
            for t in n.get("reads") or []:
                link("tables", t, f, cite, "reads")
            for t in n.get("writes") or []:
                link("tables", t, f, cite, "writes")
        for e in f["entry"]:
            for k in _route_keys(e):
                link("routes", k, f)
            if "::" in e:
                link("symbols", e.split("::", 1)[1], f)
    for kind in ("files", "symbols", "routes", "tables"):
        for key, ent in idx[kind].items():
            ids = set(ent["features"])
            ent["screens"] = sorted({s for i in ids for s in screens.get(i, ())})
            ent["wiki"] = sorted(i for i in ids if i in wiki_text)
            if kind == "files":
                ent["wiki"] = sorted(set(ent["wiki"]) | {w for w, t in wiki_text.items() if key in t})
            ent["findings"] = sorted({f["id"] for f in fnds if f.get("feature") in ids and (
                key in f"{f.get('title','')} {f.get('detail','')}"
                or any(l.get("file") == key for l in f.get("links") or []))})
            ent["features"] = sorted(ent["features"].values(), key=lambda x: x["id"])
    # screens themselves are files too
    for sc in index.get("screens") or []:
        ent = slot("files", sc["screen"])
        ent["screens"] = sorted(set(ent["screens"]) | {sc["screen"]})
    commits = sorted({f["commit"] for f in feats if f["commit"]})
    return {"schema_version": 1, "project": project, "commits": commits,
            "findings": {f["id"]: {"title": f.get("title"), "feature": f.get("feature")} for f in fnds},
            "code": _code_links(index),
            "index": idx}


def _code_links(index: dict) -> dict:
    """Links the code index found, keyed the way impact targets are: table name,
    "file::function" and route path. Every link keeps its file and line; an address
    or table the index could not work out stays in `unsure` with its reason."""
    py = (index or {}).get("python") or {}
    tables, funcs, routes, unsure = {}, {}, {}, []
    for l in py.get("table_links") or []:
        tables.setdefault(l["table"], []).append(
            {"function": l["function"], "access": l["access"], "file": l["file"], "line": l["line"]})
        funcs.setdefault(l["function"], []).append(
            {"kind": l["access"], "table": l["table"], "file": l["file"], "line": l["line"]})
    for u in py.get("table_unsure") or []:
        unsure.append({"function": u["function"], "file": u["file"], "line": u["line"],
                       "reason": u["reason"]})
    for rel, m in (py.get("modules") or {}).items():
        fns = m.get("functions") or []
        for kind, rows in (("call", m.get("calls") or []), ("reference", m.get("refs") or [])):
            for c in rows:
                tgt = c.get("resolved")
                enc = [f for f in fns if f["line"] <= c["line"] <= f["end_line"]]
                if tgt and enc:
                    funcs.setdefault(tgt, []).append(
                        {"kind": kind, "function": f'{rel}::{enc[-1]["name"]}', "file": rel,
                         "line": c["line"]})
    for sc in (index or {}).get("screens") or []:
        for c in sc.get("api_calls") or []:
            if c.get("route"):
                routes.setdefault(c["route"]["path"], []).append(
                    {"screen": sc["screen"], "file": c["file"], "line": c["line"],
                     "method": c["method"], **({"via": c["via"]} if c.get("via") else {})})
            elif c.get("unsure"):
                unsure.append({"screen": sc["screen"], "file": c["file"], "line": c["line"],
                               "reason": c["unsure"]})
    for d in (tables, funcs, routes):
        for k in d:
            d[k].sort(key=lambda x: (x.get("function") or x.get("screen") or "", x["file"], x["line"]))
    return {"tables": tables, "functions": funcs, "routes": routes, "unsure": unsure}


def write_impact(project, vault=None) -> Path:
    """Resync step: store the reverse index as vault/projects/<p>/impact.json."""
    data = build_impact(project, vault)
    path = _project_dir(project, vault) / "impact.json"
    path.write_text(json.dumps(data, indent=2, sort_keys=True), encoding="utf-8")
    return path


def _load_impact(project, vault) -> dict:
    path = _project_dir(project, vault) / "impact.json"
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return build_impact(project, vault)


def _resolve(idx: dict, target: str):
    t = target.strip()
    if "::" in t:  # path::symbol
        path, sym = t.split("::", 1)
        if sym in idx["symbols"]:
            return "symbols", sym
        t = path
    t = re.sub(r":\d+(-\d+)?$", "", t)  # path:line
    for k in _route_keys(t):
        if k in idx["routes"]:
            return "routes", k
    if t in idx["files"]:
        return "files", t
    if t in idx["symbols"]:
        return "symbols", t
    low = t.lower()
    for kind in ("tables", "symbols", "files"):
        for key in idx[kind]:
            if key.lower() == low:
                return kind, key
    suffix = [k for k in idx["files"] if k.endswith("/" + t)]
    if len(suffix) == 1:
        return "files", suffix[0]
    return None, t


def _nearest(project, target, kind_key, idx, feats, vault, limit=3):
    """Suggestions for uncovered code: features in the same directory, then text matches."""
    out, seen = [], set()

    def add(f, why):
        if f["id"] not in seen and len(out) < limit:
            seen.add(f["id"])
            m = {"id": f["id"], "label": f["label"], "status": f["status"], "why": why}
            if f["status"] == SUGGESTED:
                m["note"] = NOT_CONFIRMED
            out.append(m)

    pdir = os.path.dirname(kind_key.split("::")[0]) if "/" in kind_key else ""
    if pdir:
        for f in feats:
            if any(os.path.dirname(p) == pdir for p in _feature_files(_project_dir(project, vault), f)):
                add(f, f"same directory {pdir}/")
    for m in find_feature(project, re.sub(r"[/._:]", " ", target), limit=limit, vault=vault)["matches"]:
        add(next(f for f in feats if f["id"] == m["id"]), "text match")
    return out


def _code_for(code: dict, target: str, kind, key) -> list:
    """Code-index links for the target: who touches a table, who calls or references a
    function, which screens call a route. Looked up apart from the feature index, so a
    target no feature covers still gets its links."""
    t = re.sub(r":\d+(-\d+)?$", "", (target or "").strip())
    out = []
    for k, rows in (code.get("tables") or {}).items():
        if k.lower() == t.lower():
            out += [{"relation": f'{r["access"]}s table', **r} for r in rows]
    funcs = code.get("functions") or {}
    hit = [k for k in funcs if k == t or (("::" not in t) and k.endswith("::" + t))]
    for k in hit:
        for r in funcs[k]:
            if r.get("table"):
                out.append({"relation": f'{r["kind"]}s table {r["table"]}', "function": k, **r})
            else:
                rel = "passed as a value by" if r["kind"] == "reference" else "called by"
                out.append({"relation": rel, **r})
    for k in _route_keys(t):
        path = k.split(" ", 1)[-1]
        for rk, rows in (code.get("routes") or {}).items():
            if _norm_route(rk).split(" ", 1)[-1] == path:
                out += [{"relation": "called from screen", **r} for r in rows]
        break
    seen, uniq = set(), []
    for r in out:
        key2 = (r["relation"], r.get("function"), r.get("screen"), r["file"], r["line"])
        if key2 not in seen:
            seen.add(key2)
            uniq.append(r)
    return uniq


def _render_impact(r: dict) -> str:
    lines = [f'# Impact of `{r["target"]}`' + (f' ({r["kind"]})' if r.get("kind") else "")]
    if not r["covered"]:
        lines.append(f'**{NOT_COVERED}.**')
    for f in r["features"]:
        tag = "" if f["status"] == CONFIRMED else f" — {NOT_CONFIRMED}"
        acc = f' [{", ".join(f["access"])}]' if f.get("access") else ""
        cites = f' at {", ".join(f["cites"][:3])}' if f.get("cites") else ""
        lines.append(f'- {f["label"]} ({f["id"]}){acc}{cites}{tag}')
    if r["screens"]:
        lines += ["", "Screens: " + ", ".join(r["screens"])]
    if r.get("code"):
        lines += ["", "From the code index:"]
        for c in r["code"][:12]:
            who = c.get("function") or c.get("screen") or ""
            via = f' via {c["via"]}' if c.get("via") else ""
            lines.append(f'- {c["relation"]}: {who}{via} at {c["file"]}:{c["line"]}')
    if r["wiki"]:
        lines.append("Wiki: " + ", ".join(r["wiki"]))
    if r["findings"]:
        lines.append("Findings: " + "; ".join(f'{f["id"]} {_one(f.get("title"), 70)}' for f in r["findings"]))
    if r["nearest"]:
        lines += ["", "Nearest (suggestions, not features):"]
        lines += [f'- {n["label"]} ({n["id"]}) — {n["why"]}'
                  + (f" — {NOT_CONFIRMED}" if n.get("note") else "") for n in r["nearest"]]
    lines += ["", f'_Built from commit(s) {", ".join(f"`{c}`" for c in r["commits"]) or "unknown"}._']
    return "\n".join(lines) + "\n"


NOT_COVERED = "not covered by a confirmed feature"


def impact(project, target, budget=2000, vault=None, targets_yaml=None) -> dict:
    """What uses `target` (a path, symbol, route or table)?

    Returns {project, target, kind, covered, features, screens, wiki, findings, nearest,
    commits, tokens, markdown}. `covered` is True only when a confirmed feature uses the
    target; otherwise the markdown says "not covered by a confirmed feature" and `nearest`
    lists suggestions (suggested features carry "note": "not confirmed")."""
    data = _load_impact(project, vault)
    idx = data["index"]
    kind, key = _resolve(idx, target)
    ent = idx[kind][key] if kind else {"features": [], "screens": [], "wiki": [], "findings": []}
    feats = ent["features"]
    covered = any(f["status"] == CONFIRMED for f in feats)
    allf = _load(project, vault)["features"]
    feats = [dict(f, **({"note": NOT_CONFIRMED} if f["status"] == SUGGESTED else {})) for f in feats]
    nearest = [] if covered else _nearest(project, target, key, idx, allf, vault)
    nearest = [n for n in nearest if n["id"] not in {f["id"] for f in feats}]
    code = _code_for(data.get("code") or {}, target, kind, key)
    r = {"project": project, "target": target, "kind": kind[:-1] if kind else None, "code": code,
         "covered": covered, "features": feats, "screens": ent["screens"], "wiki": ent["wiki"],
         "findings": [dict(id=i, **(data.get("findings", {}).get(i) or {})) for i in ent["findings"]],
         "nearest": nearest, "commits": data.get("commits") or []}
    budget = max(1, int(budget))
    pdir = _project_dir(project, vault)
    by_id = {f["id"]: f for f in allf}
    cited = lambda: [(by_id[f["id"]]["commit"], x, _hashes(pdir, f["id"]).get(x))
                     for f in r["features"] if f["id"] in by_id
                     for x in _feature_files(pdir, by_id[f["id"]])]
    fr = _freshness(project, cited(), targets_yaml)
    budget = max(1, budget - _reserve(fr))
    md = _render_impact(r)
    while estimate_tokens(md) > budget and (r["nearest"] or len(r["features"]) > 1 or r["findings"]
                                            or r["screens"] or r["code"]):
        for k in ("nearest", "findings", "code", "screens", "features"):
            if r[k] and (k != "features" or len(r[k]) > 1):
                r[k] = r[k][:-1]
                break
        md = _render_impact(r)
        r["truncated"] = True
    _apply_fresh(r, fr, md)
    return r


# ---- trace and decisions --------------------------------------------------------------

_STAGE_HEAD = {"screen": "Screen", "route": "Route", "service": "Service",
               "function": "Functions"}


def _trace_graphs(project, vault) -> dict:
    pdir = _project_dir(project, vault)
    out = {}
    for f in _load(project, vault)["features"]:
        g = _graph(pdir / "features" / f'{f["id"]}.json')
        if g.get("nodes"):
            g.setdefault("title", f["label"])
            out[f["id"]] = g
    return out


def _feature_actions(project, vault, fid) -> list:
    """The actions that start a feature with their ordered steps (#328): stored, else derived."""
    import action_trace
    got = action_trace.load(Path(vault or vault_root()), project, fid)
    if got is not None:
        return got
    g = _trace_graphs(project, vault).get(fid)
    index = feature_catalog.latest_code_index(Path(vault or vault_root()), project) or {}
    return action_trace.actions_for(g, index) if g else []


def _render_actions(actions: list) -> list:
    lines = ["", "## Actions"]
    for a in actions:
        lines.append(f'### {a["name"]}' + (f' — {a["route"]}' if a.get("route") else " — job")
                     + (f' ({a["screen_note"]})' if a.get("screen_note") else ""))
        for s in a["steps"]:
            loc = f'{s["file"]}:{s["line"]}' if s.get("file") and s.get("line") else (s.get("file") or "")
            tb = (f' reads {", ".join(s["reads"])}' if s.get("reads") else "") + \
                 (f' writes {", ".join(s["writes"])}' if s.get("writes") else "")
            lines.append(f'{s["n"]}. {s["sentence"]} — {loc}{tb}')
    return lines


def _render_trace(r: dict) -> str:
    lines = [f'# Trace: {r["symptom"]}']
    if not r.get("feature"):
        lines.append("_No traced feature matches this symptom._")
        return "\n".join(lines) + "\n"
    lines.append(f'Most likely feature: {r["label"]} ({r["feature"]})'
                 + (f" — {NOT_CONFIRMED}" if r["status"] != CONFIRMED else ""))
    for st in r["stages"]:
        lines += ["", f'## {st["stage"]}']
        for s in st["steps"]:
            focal = " ← likely" if s.get("focal") else ""
            lines.append(f'- {s["title"]}' + (f' (`{s["symbol"]}`)' if s.get("symbol") else "")
                         + (f' — {s["cite"]}' if s["cite"] else "") + focal)
    if r.get("actions"):
        lines += _render_actions(r["actions"])
    if r["also"]:
        lines += ["", "Also possible: " + ", ".join(f'{a["label"]} ({a["id"]})' for a in r["also"])]
    return "\n".join(lines) + "\n"


def trace(project, symptom, budget=2500, vault=None, targets_yaml=None) -> dict:
    """Where does a symptom come from? Ranks features with the Trace symptom search and
    returns the call path route -> service -> functions -> tables, each step with file:line.

    Returns {project, symptom, feature, label, status, commit, stages, actions, also, tokens, markdown};
    `feature` is None when nothing matches. A suggested feature is labelled not confirmed."""
    import trace_view
    graphs = _trace_graphs(project, vault)
    feats = {f["id"]: f for f in _load(project, vault)["features"]}
    r = {"project": project, "symptom": symptom, "feature": None, "stages": [], "also": [],
         "commit": None, "label": None, "status": None}
    hits = []
    if graphs:
        extras = trace_view.search_extras(Path(vault or vault_root()), project, graphs)
        entries = trace_view.build_index(graphs, extras)
        for h in trace_view.search(entries, symptom, limit=50):
            fs = h.get("features") or [h["feature"]]
            for fid in fs:
                if fid not in hits:
                    hits.append(fid)
    if hits:
        fid = hits[0]
        g, f = graphs[fid], feats[fid]
        tg = trace_view.build_trace_graph(g, symptom)
        nodes = {n["id"]: n for n in g["nodes"]}
        stages = {}
        for n in tg["nodes"]:
            src = nodes.get(n["id"]) or {}
            if n["runtime"] == "table":
                stages.setdefault("Tables", []).append(
                    {"title": n["title"], "symbol": None, "cite": "", "focal": False})
                continue
            stages.setdefault(_STAGE_HEAD.get(n["runtime"], n["runtime"]), []).append(
                {"title": n["title"], "symbol": src.get("symbol"), "cite": _loc(src),
                 "focal": bool(n.get("focal"))})
        # reads are part of the path too: add read-only tables with the access noted
        written = {s["title"] for s in stages.get("Tables", [])}
        for n in g["nodes"]:
            for t in n.get("reads") or []:
                if t not in written:
                    written.add(t)
                    stages.setdefault("Tables", []).append(
                        {"title": f"{t} (read)", "symbol": None, "cite": _loc(n), "focal": False})
        r.update(feature=fid, label=f["label"], status=f["status"], commit=f["commit"],
                 stages=[{"stage": k, "steps": stages[k]}
                         for k in ("Screen", "Route", "Service", "Functions", "Tables") if k in stages],
                 also=[{"id": i, "label": feats[i]["label"]} for i in hits[1:3]],
                 actions=_feature_actions(project, vault, fid),
                 _nodes=[n for n in g["nodes"] if n.get("file")])
    fr = _freshness(project, [(r["commit"], x["file"], _hashes(_project_dir(project, vault), r["feature"]).get(x["file"]))
                         for x in r.get("_nodes", [])], targets_yaml)
    budget = max(1, int(budget) - _reserve(fr))
    md = _render_trace(r)
    while estimate_tokens(md) > budget and any(len(s["steps"]) > 1 for s in r["stages"]):
        big = max(r["stages"], key=lambda s: len(s["steps"]))
        big["steps"].pop()
        r["truncated"] = True
        md = _render_trace(r)
    r.pop("_nodes", None)
    while estimate_tokens(md) > budget and r.get("actions"):   # actions are the first thing cut for budget
        r["actions"].pop()
        r["truncated"] = True
        md = _render_trace(r)
    _apply_fresh(r, fr, md)
    return r


_DEC_KEYS = ("date", "reason", "source", "issue", "pr", "supersedes", "replaces", "feature",
             "confirmed_from", "status")


def _parse_decisions_md(path: Path) -> list:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return []
    out = []
    for blk in re.split(r"^## ", text, flags=re.M)[1:]:
        head, _, rest = blk.partition("\n")
        m = re.match(r"(\S+)\s+[—–-]\s+(.*)", head.strip())
        if not m:
            continue
        kv, quote, prose = {}, [], []
        for ln in rest.splitlines():
            km = re.match(r"^\s*[*_]*(\w+)[*_]*:[*_]*\s*(.*)$", ln)
            if km and km.group(1).lower() in _DEC_KEYS:
                kv[km.group(1).lower()] = km.group(2).strip()
            elif ln.startswith(">"):
                quote.append(ln.lstrip("> ").strip())
            elif ln.strip():
                prose.append(ln.strip())
        refs = lambda s: re.findall(r"#\d+|[A-Z]{2,}D\d+", s or "")  # noqa: E731
        src = kv.get("source") or kv.get("confirmed_from") or " ".join(
            x for x in (kv.get("issue"), kv.get("pr")) if x)
        replaces = kv.get("supersedes") or kv.get("replaces") or ""
        out.append({"id": m.group(1), "title": m.group(2).strip(),
                    "date": kv.get("date", ""),
                    "reason": kv.get("reason") or " ".join(quote) or " ".join(prose[:2]),
                    "source": src, "source_refs": refs(src) or refs(m.group(1) + " " + m.group(2)),
                    "replaces": refs(replaces) or ([replaces] if replaces else []),
                    "feature": kv.get("feature", ""), "status": kv.get("status", "")})
    return out


def _render_decisions(r: dict) -> str:
    lines = [f'# Decisions: {r["topic"]}']
    if not r["matches"]:
        lines.append("_No matching decision._")
    for d in r["matches"]:
        lines += ["", f'## {d["id"]} — {d["title"]}' + (f' ({d["date"]})' if d["date"] else "")]
        if d["reason"]:
            lines.append(f'Reason: {_one(d["reason"], 240)}')
        if d["source"]:
            lines.append(f'Source: {d["source"]}')
        if d["replaces"]:
            lines.append("Replaces: " + ", ".join(d["replaces"]))
        if d.get("replaced_by"):
            lines.append("Replaced by: " + ", ".join(d["replaced_by"]) + " (superseded)")
    return "\n".join(lines) + "\n"


def decisions(project, topic, limit=5, budget=2000, vault=None) -> dict:
    """Search the project's decisions.md for `topic`.

    Returns {project, topic, matches: [{id, title, date, reason, source, replaces,
    replaced_by, feature}], tokens, markdown}. Newer decisions that replace an older one
    rank first and the older one is marked "replaced_by"."""
    pdir = _project_dir(project, vault)
    decs = _parse_decisions_md(pdir / "decisions.md")
    qt = set(_tokens(topic))
    for d in decs:
        d["replaced_by"] = []
    for d in decs:
        for rep in d["replaces"]:
            for o in decs:
                if o is not d and (rep == o["id"] or rep in o["source_refs"]):
                    o["replaced_by"].append(d["id"])
    scored = []
    for d in decs:
        title, body = set(_tokens(d["title"])), set(_tokens(" ".join(
            [d["reason"], d["feature"], d["id"], d["source"]])))
        s = 3 * len(qt & title) + len(qt & body)
        if s:
            scored.append((bool(d["replaced_by"]), -s, d["date"], d["id"], d))
    scored.sort(key=lambda x: (x[0], x[1], [-ord(c) for c in x[2]], x[3]))
    r = {"project": project, "topic": topic,
         "matches": [{k: v for k, v in x[4].items() if k != "source_refs"}
                     for x in scored[: max(0, int(limit))]]}
    md = _render_decisions(r)
    while estimate_tokens(md) > max(1, int(budget)) and len(r["matches"]) > 1:
        r["matches"].pop()
        r["truncated"] = True
        md = _render_decisions(r)
    r.update(tokens=estimate_tokens(md), markdown=md)
    return r


# ---- project listing, wiki pages, refresh (served by the MCP layer) -------------------

def list_projects(vault=None) -> dict:
    """Projects in the vault: {projects: [{id, features, confirmed, suggested, wiki_pages}]}."""
    root = Path(vault or vault_root()) / "projects"
    out = []
    for d in sorted(p for p in root.iterdir() if p.is_dir()) if root.is_dir() else []:
        feats = _load(d.name, vault)["features"]
        conf = sum(1 for f in feats if f["status"] == CONFIRMED)
        out.append({"id": d.name, "features": len(feats), "confirmed": conf,
                    "suggested": len(feats) - conf, "wiki_pages": len(wiki_pages(d.name, vault))})
    lines = [f'{p["id"]}: {p["confirmed"]} confirmed, {p["suggested"]} not confirmed' for p in out]
    return {"projects": out, "markdown": "\n".join(lines) or "no projects"}


def wiki_pages(project, vault=None) -> list:
    wdir = _project_dir(project, vault) / "wiki"
    return sorted(p.stem for p in wdir.glob("*.md")) if wdir.is_dir() else []


def read_wiki(project, page, vault=None):
    """Markdown of one wiki page, or None. The page name cannot leave the wiki folder."""
    if not re.fullmatch(r"[\w.-]+", page or "") or page.startswith("."):
        return None
    p = _project_dir(project, vault) / "wiki" / f"{page}.md"
    try:
        return p.read_text(encoding="utf-8")
    except OSError:
        return None


def refresh(project, vault=None, targets_yaml=None) -> dict:
    """Run `resync --fast` for one project (the only write path). Returns {project, steps, markdown}."""
    if not (_project_dir(project, vault)).is_dir():
        return {"project": project, "error": "unknown project"}
    import resync
    steps = resync.run_fast(project, Path(vault or vault_root()), targets_yaml)
    _CACHE.pop(str(_project_dir(project, vault)), None)
    lines = [f"{k}: {s} {n}".rstrip() for k, (s, n) in steps.items()]
    return {"project": project, "steps": {k: list(v) for k, v in steps.items()},
            "markdown": "\n".join(lines)}


def glossary_terms(project, text="", limit=10, vault=None) -> dict:
    """Glossary terms of a project (hidden ones left out), filtered by `text` when given."""
    import glossary
    if not _project_dir(project, vault).is_dir():
        return {"project": project, "error": "unknown project"}
    terms = glossary.visible(glossary.build(Path(vault or vault_root()), project))
    qt = set(_tokens(text))
    if qt:
        def hit(t):
            return (2 if qt & set(_tokens(t["term"])) else 0) + (1 if qt & set(_tokens(t["definition"])) else 0)
        terms = [t for t in sorted(terms, key=lambda t: -hit(t)) if hit(t)]
    terms = terms[:max(1, int(limit))]
    lines = [f'{t["term"]}{glossary.label(t)}: {t["definition"]}' + (f' [{t["source"]}]' if t["source"] else "")
             for t in terms]
    return {"project": project, "terms": terms, "markdown": "\n".join(lines) or "no glossary terms"}
