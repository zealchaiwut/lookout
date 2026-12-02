"""catalog_seed.py — seed collector for the feature catalog (no LLM).

Reads a target's docs and the latest code_index.json and writes *candidate*
entries into vault/projects/<target>/features.yaml. Entries whose status is
`confirmed` or `dismissed` are never touched: their original text is carried
over byte for byte. Candidates are regenerated each run; a candidate whose
content is unchanged keeps its existing text (and dates), so a rerun on
unchanged inputs changes nothing.

Seeds
  docs   every *.md under docs/{calculations,features,integrations,architecture}
         (README.md index files skipped), README feature table, PRODUCT.md
         `##` headings
  code   route groups by path prefix, module prefix clusters, functions with
         fan-in >= 3
Each candidate carries evidence strings naming the exact file or symbol.
Areas come from the shared route prefix or module cluster.

Usage: python3 catalog_seed.py <target> [--vault <dir>] [--repo <path>]
"""
import argparse
import datetime
import os
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import yaml

import atlas_seed
import feature_catalog

REPO_ROOT = Path(__file__).parent
DOC_TOPICS = ("calculations", "features", "integrations", "architecture")
FAN_IN_MIN = 3
_SKIP_HEADINGS = atlas_seed._SKIP_HEADINGS | {"vision", "non-goals", "notes"}


def _slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def _title(path: Path, text: str) -> str:
    m = re.search(r"^#\s+(.+?)\s*$", text, re.MULTILINE)
    base = m.group(1) if m else path.stem.replace("-", " ").replace("_", " ")
    return base.split(" — ")[0].split(" - ")[0].strip() or path.stem


def _read(p: Path):
    try:
        return p.read_text(encoding="utf-8")
    except OSError:
        return None


def _route_prefix(path: str) -> str:
    segs = [s for s in path.split("/") if s]
    return "/" + "/".join(segs[:2]) if segs else "/"


def _cluster_key(stem: str):
    toks = [t for t in stem.split("_") if t]
    return "_".join(toks[:2]) if len(toks) >= 2 else None


def collect_seeds(repo: Path, index: dict) -> list:
    """Return candidate dicts (no dates, no status) for repo + code index."""
    seeds = []
    docs = {}  # rel path -> text
    docs_dir = repo / "docs"
    for topic in DOC_TOPICS:
        for p in sorted((docs_dir / topic).rglob("*.md")) if (docs_dir / topic).is_dir() else []:
            if p.name.lower() == "readme.md":
                continue
            text = _read(p)
            if text is None:
                continue
            rel = p.relative_to(repo).as_posix()
            docs[rel] = text
            seeds.append({"id": _slug(p.stem), "label": _title(p, text), "area": topic,
                          "evidence": [f"{rel}: topic document"], "_kind": "doc"})

    readme = _read(repo / "README.md")
    if readme:
        for f in atlas_seed.extract_features(readme, None):
            seeds.append({"id": f["slug"], "label": f["name"], "area": "readme",
                          "evidence": [f"README.md: feature table entry {f['name']!r}"],
                          "_kind": "readme"})
    product = _read(repo / "PRODUCT.md")
    if product:
        for m in re.finditer(r"^##\s+(.+?)\s*$", product, re.MULTILINE):
            h = m.group(1).strip()
            if h.lower() not in _SKIP_HEADINGS:
                seeds.append({"id": _slug(h), "label": h, "area": "product",
                              "evidence": [f"PRODUCT.md: section heading {h!r}"],
                              "_kind": "product"})

    py = (index or {}).get("python") or {}
    routes = py.get("routes") or []
    fan_in = py.get("fan_in") or {}
    modules = py.get("modules") or {}

    by_file_prefix = defaultdict(Counter)
    for r in routes:
        by_file_prefix[r["file"]][_route_prefix(r["path"])] += 1

    def area_for(files, default):
        c = Counter()
        for f in files:
            c.update(by_file_prefix.get(f, {}))
        return c.most_common(1)[0][0] if c else default

    # route groups
    groups = defaultdict(list)
    for r in routes:
        groups[_route_prefix(r["path"])].append(r)
    for prefix, rs in sorted(groups.items()):
        if len(rs) < 2 or prefix == "/":
            continue
        files = sorted({r["file"] for r in rs})
        seeds.append({
            "id": "routes-" + _slug(prefix), "label": f"{prefix} routes", "area": prefix,
            "entry_points": sorted({f'{r["method"]} {r["path"]}' for r in rs}),
            "files": files,
            "evidence": [f"{len(rs)} routes under {prefix} in {', '.join(files)}"],
            "_kind": "routes"})

    # module prefix clusters
    clusters = defaultdict(list)
    for rel in sorted(modules):
        if re.search(r"(^|/)(tests?|migrations)/|(^|/)test_", rel):
            continue
        key = _cluster_key(Path(rel).stem)
        if key:
            clusters[(str(Path(rel).parent), key)].append(rel)
    in_cluster = set()
    for (d, key), files in sorted(clusters.items()):
        if len(files) < 2:
            continue
        in_cluster.update(files)
        name = key
        ev = [f"module cluster {key}_*: {', '.join(files)}"]
        for rel, text in docs.items():
            if key in text or name in text:
                ev.append(f"{rel}: mentions {key}")
        syms = sorted(((s, n) for s, n in fan_in.items() if s.split("::")[0] in files),
                      key=lambda kv: (-kv[1], kv[0]))
        for s, n in syms:
            ev.append(f"{s}: fan-in {n}")
        eps = sorted({f'{r["file"]}::{r["handler"]}' for r in routes if r["file"] in files})
        seeds.append({
            "id": _slug(name), "label": name.replace("_", " ").capitalize(),
            "area": area_for(files, d if d != "." else key),
            "entry_points": eps, "files": files, "evidence": ev, "_kind": "cluster"})

    # high fan-in functions not already inside a cluster
    for sym, n in sorted(fan_in.items()):
        f, _, name = sym.partition("::")
        if n < FAN_IN_MIN or f in in_cluster or name.startswith("_"):
            continue
        ev = [f"{sym}: fan-in {n}"]
        for rel, text in docs.items():
            if re.search(rf"\b{re.escape(name)}\b", text):
                ev.append(f"{rel}: mentions {name}")
        seeds.append({"id": _slug(name), "label": name.replace("_", " ").capitalize(),
                      "area": area_for([f], str(Path(f).parent)),
                      "entry_points": [sym], "files": [f], "evidence": ev, "_kind": "symbol"})

    # unique ids, deterministic
    seen, out = set(), []
    for s in sorted(seeds, key=lambda s: (s["id"], s["_kind"], s["label"])):
        if not s["id"]:
            continue
        sid, i = s["id"], 2
        while sid in seen:
            sid = f'{s["id"]}-{s["_kind"]}' if i == 2 else f'{s["id"]}-{s["_kind"]}-{i}'
            i += 1
        s["id"] = sid
        seen.add(sid)
        s.pop("_kind")
        out.append(s)
    return out


def _item_slices(text: str):
    """[(start_line, end_line, mapping_dict, col)] for each top-level feature."""
    root = yaml.compose(text)
    if root is None or not hasattr(root, "value"):
        return []
    seq = None
    if isinstance(root, yaml.SequenceNode):
        seq = root
    else:
        for k, v in root.value:
            if k.value == "features" and isinstance(v, yaml.SequenceNode):
                seq = v
    if seq is None:
        return []
    lines = text.splitlines(keepends=True)
    out = []
    for i, node in enumerate(seq.value):
        start = node.start_mark.line
        end = seq.value[i + 1].start_mark.line if i + 1 < len(seq.value) else len(lines)
        out.append((start, end, yaml.SafeLoader("").construct_object(node, deep=True),
                    max(node.start_mark.column - 2, 0)))
    return out


def _clean(entry):
    return {k: v for k, v in entry.items() if k not in ("created", "updated")}


def _dump_entries(entries, indent):
    body = yaml.safe_dump(entries, sort_keys=False, default_flow_style=False, allow_unicode=True)
    pad = " " * indent
    return "".join(pad + ln if ln.strip() else ln for ln in body.splitlines(keepends=True))


def seed_text(existing_text, seeds, today=None) -> str:
    """Return new features.yaml text; confirmed/dismissed items kept verbatim."""
    today = today or datetime.date.today().isoformat()
    existing_text = existing_text or ""
    lines = existing_text.splitlines(keepends=True)
    items = _item_slices(existing_text) if existing_text.strip() else []
    kept, old_cands, col = [], {}, 2
    header = "features:\n"
    if items:
        header = "".join(lines[:items[0][0]])
        col = items[0][3]
    for start, end, d, c in items:
        chunk = "".join(lines[start:end])
        if (d or {}).get("status") in ("confirmed", "dismissed"):
            kept.append((chunk, d))
        else:
            old_cands[(d or {}).get("id")] = (chunk, d)
    if kept and not kept[-1][0].endswith("\n"):
        kept[-1] = (kept[-1][0] + "\n", kept[-1][1])
    reserved = {d.get("id") for _, d in kept}
    out = header + "".join(c for c, _ in kept)
    for s in seeds:
        if s["id"] in reserved:
            continue
        entry = {"id": s["id"], "label": s["label"], "area": s.get("area", ""),
                 "status": "candidate"}
        for k in ("entry_points", "files", "evidence"):
            if s.get(k):
                entry[k] = list(s[k])
        old = old_cands.get(s["id"])
        if old and _clean({k: (feature_catalog._norm(v)) for k, v in old[1].items()}) == entry:
            out += old[0] if old[0].endswith("\n") else old[0] + "\n"
            continue
        created = feature_catalog._norm(old[1].get("created")) if old and old[1].get("created") else today
        entry["created"], entry["updated"] = str(created), today
        out += _dump_entries([entry], col)
    return out


def seed_target(vault, target, repo=None, today=None) -> bool:
    """Write features.yaml for the target; return True if the file changed."""
    vault = Path(vault)
    path = vault / "projects" / target / "features.yaml"
    index = feature_catalog.latest_code_index(vault, target) or {}
    if repo is None:
        repo = _repo_for(target)
    seeds = collect_seeds(Path(repo), index) if repo and Path(repo).is_dir() else []
    old = path.read_text(encoding="utf-8") if path.is_file() else None
    new = seed_text(old, seeds, today)
    if new == old:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(new, encoding="utf-8")
    return True


def _repo_for(target):
    cfg = (yaml.safe_load((REPO_ROOT / "targets.yaml").read_text()) or {}).get("targets", {})
    local = (cfg.get(target) or {}).get("local")
    return Path(os.path.expanduser(str(local))) if local else None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("target")
    ap.add_argument("--vault", default=str(REPO_ROOT / "vault"))
    ap.add_argument("--repo")
    a = ap.parse_args(argv)
    changed = seed_target(a.vault, a.target, a.repo)
    print("features.yaml updated" if changed else "features.yaml unchanged")
    return 0


if __name__ == "__main__":
    sys.exit(main())
