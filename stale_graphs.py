"""stale_graphs.py — nightly upkeep of feature graphs (#296).

For each confirmed feature that has a graph in features/<id>.json:
  * none of its cited files changed  -> only commit_sha is bumped (no model call)
  * cited files changed              -> traced again, within the nightly limit
    (`nightly.retrace_limit` in targets.yaml, default 3; oldest graph first)
  * changed but over the limit       -> features/stale/<id>.json lists the files
  * a new trace that loses verified links (node file+symbol, or edges between
    them) is NOT adopted: the old graph stays, the new one is kept in
    features/review/<id>.json for a person to look at.
Unconfirmed suggestions are never traced. Features with no graph yet are left to
`trace_graph.py --all-stale`.
"""
import datetime
import json
from pathlib import Path

import feature_catalog
import llm
import trace_graph

DEFAULT_LIMIT = 3


def retrace_limit(targets_yaml) -> int:
    import yaml
    try:
        data = yaml.safe_load(Path(targets_yaml).read_text()) or {}
        return max(0, int((data.get("nightly") or {}).get("retrace_limit", DEFAULT_LIMIT)))
    except (OSError, ValueError, TypeError, yaml.YAMLError):
        return DEFAULT_LIMIT


def changed_files(fdir: Path, fid: str, graph: dict, root: Path) -> list:
    """Cited files whose content differs from when the graph was traced."""
    files = trace_graph.graph_files(graph)
    side = fdir / f"{fid}.files.json"
    old = None
    if side.is_file():
        try:
            old = json.loads(side.read_text())
        except ValueError:
            old = None
    if old is None:
        return files if trace_graph.is_stale(fdir.parents[2], fdir.parent.name, fid, root) else []
    return sorted(f for f in set(files) | set(old)
                  if trace_graph._hash(root, f) != old.get(f))


def _node_key(n):
    return (n.get("file") or "", (n.get("symbol") or ""))


def links(graph: dict) -> set:
    nodes = {n.get("id"): _node_key(n) for n in graph.get("nodes") or []}
    out = {("node",) + _node_key(n) for n in graph.get("nodes") or [] if n.get("file")}
    for e in graph.get("edges") or []:
        a, b = nodes.get(e.get("from")), nodes.get(e.get("to"))
        if a and b and a[0] and b[0]:
            out.add(("edge",) + a + b)
    return out


def lost_links(old: dict, new: dict) -> list:
    return sorted(links(old) - links(new))


def _read(p):
    try:
        return json.loads(p.read_text())
    except (OSError, ValueError):
        return None


def refresh(target, vault, root, limit=DEFAULT_LIMIT, now=None, **trace_kw) -> dict:
    vault, root = Path(vault), Path(root)
    fdir = vault / "projects" / target / "features"
    cat = vault / "projects" / target / "features.yaml"
    feats = feature_catalog.parse_catalog(cat) if cat.is_file() else []
    now = now or datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    res = {"bumped": [], "retraced": [], "stale": [], "held": [], "failed": []}
    head = trace_graph._commit(root)
    changed = []
    for f in feats:
        fid = f.get("id")
        if f.get("status") != "confirmed" or not fid:
            continue
        gp = fdir / f"{fid}.json"
        g = _read(gp) if gp.is_file() else None
        if not isinstance(g, dict):
            continue
        files = changed_files(fdir, fid, g, root)
        if not files:
            if head and g.get("commit_sha") != head:
                g["commit_sha"] = head
                gp.write_text(json.dumps(g, indent=2))
            _marker(fdir, "stale", fid).unlink(missing_ok=True)
            res["bumped"].append(fid)
        else:
            changed.append((g.get("traced_at") or "", fid, files))
    changed.sort()
    can_trace = llm.enabled()
    budget = limit if can_trace else 0
    for i, (_, fid, files) in enumerate(changed):
        gp = fdir / f"{fid}.json"
        if i >= budget:
            _mark_stale(fdir, fid, files, now)
            res["stale"].append(fid)
            continue
        old_text = gp.read_text()
        old = json.loads(old_text)
        side = fdir / f"{fid}.files.json"
        old_side = side.read_text() if side.is_file() else None
        r = trace_graph.trace(target, fid, vault, root, now=now, **trace_kw)
        if r["status"] not in ("written", "open"):
            _restore(gp, old_text, side, old_side)
            _mark_stale(fdir, fid, files, now)
            res["failed"].append(fid)
            continue
        new = r["graph"]
        lost = lost_links(old, new)
        if lost:
            _restore(gp, old_text, side, old_side)
            _marker(fdir, "review", fid).write_text(json.dumps(
                {"feature": fid, "held_at": now, "lost_links": [list(x) for x in lost],
                 "new_graph": new}, indent=2))
            _mark_stale(fdir, fid, files, now)
            res["held"].append(fid)
            continue
        _marker(fdir, "stale", fid).unlink(missing_ok=True)
        _marker(fdir, "review", fid).unlink(missing_ok=True)
        try:
            import atlas_trace
            atlas_trace.write_note_from_graph(vault, target, new, fid)
        except Exception:
            pass
        res["retraced"].append(fid)
    return res


def _marker(fdir, kind, fid):
    """features/<kind>/<id>.json — kept out of features/*.json, which other
    readers treat as graphs."""
    d = fdir / kind
    d.mkdir(parents=True, exist_ok=True)
    return d / f"{fid}.json"


def _restore(gp, text, side, side_text):
    gp.write_text(text)
    if side_text is not None:
        side.write_text(side_text)


def _mark_stale(fdir, fid, files, now):
    _marker(fdir, "stale", fid).write_text(json.dumps(
        {"stale": True, "changed_files": files, "marked_at": now}, indent=2))
