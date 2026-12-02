"""atlas_map.py — map existing atlas notes onto catalog features (issue #117).

Each vault/projects/<target>/atlas/<slug>.md note is matched to a feature in
features.yaml by (in order): slug == feature id, normalised title == label,
shared source files, then title-token overlap. Mapped notes become sub-entries
of the feature; the rest are listed as unmapped for review. Nothing is deleted
and features.yaml (human-owned) is never modified. Output is the machine-owned
vault/projects/<target>/atlas-map.yaml.

Usage: python3 atlas_map.py <target> [--vault <dir>]
"""
import argparse
import re
import sys
from pathlib import Path

import yaml

import feature_catalog

REPO_ROOT = Path(__file__).parent
_STOP = {"the", "a", "an", "of", "and", "to", "in", "for", "with", "view", "flow", "page"}


def _slug(s):
    return re.sub(r"[^a-z0-9]+", "-", str(s).lower()).strip("-")


def _tokens(s):
    return {t for t in _slug(s).split("-") if t and t not in _STOP}


def read_note(path: Path) -> dict:
    text = path.read_text(encoding="utf-8", errors="replace")
    fm = {}
    m = re.match(r"---\n(.*?)\n---", text, re.S)
    if m:
        try:
            fm = yaml.safe_load(m.group(1)) or {}
        except yaml.YAMLError:
            fm = {}
    files = [Path(str(f)).name for f in (fm.get("files_read") or fm.get("files") or [])
             if f and str(f) != "pending"]
    return {"slug": path.stem, "title": str(fm.get("feature") or path.stem), "files": files}


def load_notes(vault, target) -> list:
    d = Path(vault) / "projects" / target / "atlas"
    if not d.is_dir():
        return []
    return [read_note(p) for p in sorted(d.glob("*.md")) if p.name != "index.md"]


def match(note, features):
    """Return (feature_id, reason) or (None, None)."""
    ids = {f["id"]: f for f in features}
    if note["slug"] in ids:
        return note["slug"], "slug"
    for f in features:
        if _slug(note["title"]) == _slug(f.get("label") or "") or \
                _slug(note["title"]) == f["id"]:
            return f["id"], "title"
    nfiles = set(note["files"])
    if nfiles:
        best = None
        for f in features:
            n = len(nfiles & {Path(x).name for x in f.get("files") or []})
            if n and (best is None or n > best[0]):
                best = (n, f["id"])
        if best:
            return best[1], "files"
    nt = _tokens(note["title"]) | _tokens(note["slug"])
    best = None
    for f in features:
        ft = _tokens(f.get("label") or "") | _tokens(f["id"])
        if not nt or not ft:
            continue
        score = len(nt & ft) / len(nt | ft)
        if score >= 0.5 and (best is None or score > best[0]):
            best = (score, f["id"])
    return (best[1], "tokens") if best else (None, None)


def map_notes(notes, features) -> dict:
    mapped, unmapped = {}, []
    for n in notes:
        fid, why = match(n, features)
        if fid:
            mapped.setdefault(fid, []).append({"note": n["slug"], "title": n["title"],
                                               "matched_by": why})
        else:
            unmapped.append({"note": n["slug"], "title": n["title"]})
    return {"mapped": dict(sorted(mapped.items())), "unmapped": unmapped}


def map_path(vault, target) -> Path:
    return Path(vault) / "projects" / target / "atlas-map.yaml"


def run(vault, target) -> dict:
    notes = load_notes(vault, target)
    fpath = Path(vault) / "projects" / target / "features.yaml"
    feats = feature_catalog.parse_catalog(fpath) if fpath.is_file() else []
    feats = [f for f in feats if f.get("status") != "dismissed"]
    result = map_notes(notes, feats)
    result["total"] = len(notes)
    p = map_path(vault, target)
    p.write_text(yaml.safe_dump(result, sort_keys=False, allow_unicode=True), encoding="utf-8")
    return result


def load_map(vault, target) -> dict:
    p = map_path(vault, target)
    if not p.is_file():
        return {}
    try:
        return yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError:
        return {}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("target")
    ap.add_argument("--vault", default=str(REPO_ROOT / "vault"))
    a = ap.parse_args(argv)
    r = run(a.vault, a.target)
    n_mapped = sum(len(v) for v in r["mapped"].values())
    print(f"{r['total']} notes: {n_mapped} mapped, {len(r['unmapped'])} unmapped")
    return 0


if __name__ == "__main__":
    sys.exit(main())
