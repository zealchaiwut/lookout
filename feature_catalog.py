"""feature_catalog.py — parse and lint vault/projects/<target>/features.yaml.

The catalog is human-owned. Lint families (rule ids):
  unknown-status, duplicate-id, missing-merged-into, missing-entry-point.

Entry points are strings: a route ("GET /x" or "/x"), a job name, or a
function symbol ("path/file.py::name"). They are checked against the latest
code index (code_index.json) when one is supplied.

Usage: python3 feature_catalog.py <target> [--vault <dir>]
"""
import argparse
import datetime
import copy
import json
import sys
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).parent
STATUSES = ("confirmed", "candidate", "dismissed")
SCHEMA_PATH = REPO_ROOT / "schemas" / "feature_catalog.schema.json"


def _norm(v):
    if isinstance(v, (datetime.date, datetime.datetime)):
        return v.isoformat()
    return v


_PARSE_CACHE: dict = {}


def parse_catalog(path) -> list:
    """Return the list of feature dicts (dates normalised to strings).

    Parsed once per file version: a site render asks for the same catalog on every page."""
    path = Path(path)
    try:
        st = path.stat()
        key = (str(path), st.st_mtime_ns, st.st_size)
    except OSError:
        key = None
    if key is not None and key in _PARSE_CACHE:
        return [copy.deepcopy(f) for f in _PARSE_CACHE[key]]
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    feats = data.get("features") if isinstance(data, dict) else data
    out = []
    for f in feats or []:
        out.append({k: _norm(v) for k, v in f.items()})
    if key is not None:
        if len(_PARSE_CACHE) >= 32:
            _PARSE_CACHE.clear()
        _PARSE_CACHE[key] = out
    return [copy.deepcopy(f) for f in out]


def schema_errors(features) -> list:
    from jsonschema import Draft7Validator
    schema = json.loads(SCHEMA_PATH.read_text())
    return [e.message for e in Draft7Validator(schema).iter_errors({"features": features})]


def index_entry_points(index: dict) -> set:
    """All entry-point strings the code index knows about."""
    known = set()
    py = index.get("python") or {}
    for r in py.get("routes") or []:
        known.add(f'{r["method"]} {r["path"]}')
        known.add(r["path"])
        known.add(f'{r["file"]}::{r["handler"]}')
    for m in (py.get("modules") or {}).values():
        for fn in m.get("functions") or []:
            known.add(f'{m["path"]}::{fn["name"]}')
    for j in index.get("jobs") or []:
        known.add(j["name"])
    return known


def lint_catalog(features, index=None) -> list:
    """Return findings: dicts with rule, id, message."""
    out = []

    def add(rule, fid, msg):
        out.append({"rule": rule, "id": fid, "message": f"{rule}: {fid}: {msg}"})

    ids = [f.get("id") for f in features]
    seen = set()
    for fid in ids:
        if fid in seen and not any(o["rule"] == "duplicate-id" and o["id"] == fid for o in out):
            add("duplicate-id", fid, "id appears more than once")
        seen.add(fid)
    known_ids = set(ids)
    known_eps = index_entry_points(index) if index is not None else None
    for f in features:
        fid = f.get("id")
        if f.get("status") not in STATUSES:
            add("unknown-status", fid,
                f"status {f.get('status')!r} not one of {', '.join(STATUSES)}")
        tgt = f.get("merged_into")
        if tgt and tgt not in known_ids:
            add("missing-merged-into", fid, f"merged_into {tgt!r} is not a feature id")
        if known_eps is not None:
            for ep in f.get("entry_points") or []:
                if ep not in known_eps:
                    add("missing-entry-point", fid,
                        f"entry point {ep!r} not in latest code index")
    return out


def latest_code_index(vault: Path, target: str):
    raw = Path(vault) / "projects" / target / "raw"
    if not raw.is_dir():
        return None
    for d in sorted((p for p in raw.iterdir() if (p / "code_index.json").is_file()),
                    reverse=True):
        return json.loads((d / "code_index.json").read_text())
    return None


def lint_target(vault, target) -> list:
    path = Path(vault) / "projects" / target / "features.yaml"
    if not path.is_file():
        return []
    feats = parse_catalog(path)
    return lint_catalog(feats, latest_code_index(vault, target))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("target")
    ap.add_argument("--vault", default=str(REPO_ROOT / "vault"))
    a = ap.parse_args(argv)
    findings = lint_target(a.vault, a.target)
    for f in findings:
        print(f["message"])
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
