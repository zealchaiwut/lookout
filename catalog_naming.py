"""catalog_naming.py — capped LLM naming pass for unseeded code clusters.

Finds groups of code modules (same directory, >= 2 files) that no catalog
entry's `files` covers, asks llm.ask() (one call per cluster, at most `cap`
calls) for a feature name, area, description and suggested merges, and appends
the answers to vault/projects/<target>/features.yaml as `candidate` entries
with evidence tagged `llm:`.

Guards: every proposal must cite files from the cluster; a proposal citing a
file not in the code index (or outside the cluster) is dropped and logged.
With LOOKOUT_LLM unset the pass is skipped and reported; nothing is written.

Usage: python3 catalog_naming.py <target> [--vault <dir>] [--cap N]
"""
import argparse
import datetime
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

import yaml

import catalog_seed
import feature_catalog
import llm

REPO_ROOT = Path(__file__).parent
DEFAULT_CAP = 10
_TEST_RE = re.compile(r"(^|/)(tests?|migrations)/|(^|/)test_")


def unseeded_clusters(index: dict, features: list) -> list:
    """[{dir, files, routes}] for uncovered modules grouped by directory."""
    py = (index or {}).get("python") or {}
    covered = {f for e in features for f in (e.get("files") or [])}
    by_dir = defaultdict(list)
    for rel in sorted(py.get("modules") or {}):
        if rel in covered or _TEST_RE.search(rel):
            continue
        by_dir[str(Path(rel).parent)].append(rel)
    routes = py.get("routes") or []
    out = []
    for d, files in sorted(by_dir.items()):
        if len(files) < 2:
            continue
        rs = sorted({f'{r["method"]} {r["path"]}' for r in routes if r["file"] in files})
        out.append({"dir": d, "files": files, "routes": rs})
    return out


def _prompt(c: dict) -> str:
    return (
        "You are naming an undocumented feature in a code base. Given these files "
        "and routes, reply with ONLY a JSON object with keys: name, area, "
        "description (one line), merges (list of existing feature ids it should "
        "merge with, may be empty), files (the files from the list that belong to "
        "this feature).\n\nFiles:\n" + "\n".join(f"- {f}" for f in c["files"])
        + "\n\nRoutes:\n" + ("\n".join(f"- {r}" for r in c["routes"]) or "- (none)"))


def _parse(text: str):
    m = re.search(r"\{.*\}", text or "", re.DOTALL)
    if not m:
        return None
    try:
        d = json.loads(m.group(0))
    except ValueError:
        return None
    return d if isinstance(d, dict) else None


def propose(index: dict, features: list, cap: int = DEFAULT_CAP, log=None) -> dict:
    """Run the pass. Returns {skipped, reason, candidates, dropped, calls}."""
    log = log or (lambda m: print(m, file=sys.stderr))
    res = {"skipped": False, "reason": "", "candidates": [], "dropped": [], "calls": 0}
    if not llm.enabled():
        res.update(skipped=True, reason="LOOKOUT_LLM not set — naming pass skipped")
        log("catalog_naming: " + res["reason"])
        return res
    known = set(((index or {}).get("python") or {}).get("modules") or {})
    taken = {e.get("id") for e in features}
    for c in unseeded_clusters(index, features)[:max(cap, 0)]:
        res["calls"] += 1
        d = _parse(llm.ask(_prompt(c), fallback="", purpose="catalog-naming"))
        cited = [f for f in (d or {}).get("files") or [] if isinstance(f, str)]
        name = str((d or {}).get("name") or "").strip()
        bad = [f for f in cited if f not in known or f not in c["files"]]
        if not d or not name or not cited or bad:
            why = f"cites files not in cluster/index: {bad}" if bad else "unusable proposal"
            res["dropped"].append({"dir": c["dir"], "reason": why})
            log(f"catalog_naming: dropped proposal for {c['dir']}: {why}")
            continue
        fid, i = catalog_seed._slug(name) or "feature", 2
        base = fid
        while fid in taken:
            fid, i = f"{base}-{i}", i + 1
        taken.add(fid)
        ev = [f"llm: named from {', '.join(cited)}"]
        if d.get("description"):
            ev.append(f"llm: {str(d['description']).strip()}")
        for m in d.get("merges") or []:
            ev.append(f"llm: suggested merge with {m}")
        entry = {"id": fid, "label": name, "area": str(d.get("area") or c["dir"]),
                 "status": "candidate", "files": sorted(cited), "evidence": ev}
        if c["routes"]:
            entry["entry_points"] = c["routes"]
        res["candidates"].append(entry)
    return res


def _col(text: str) -> int:
    items = catalog_seed._item_slices(text) if text.strip() else []
    return items[0][3] if items else 2


def name_target(vault, target, cap=DEFAULT_CAP, today=None, log=None) -> dict:
    vault = Path(vault)
    path = vault / "projects" / target / "features.yaml"
    feats = feature_catalog.parse_catalog(path) if path.is_file() else []
    index = feature_catalog.latest_code_index(vault, target) or {}
    res = propose(index, feats, cap, log)
    if res["candidates"]:
        today = today or datetime.date.today().isoformat()
        for e in res["candidates"]:
            e["created"] = e["updated"] = today
        old = path.read_text(encoding="utf-8") if path.is_file() else "features:\n"
        if not old.endswith("\n"):
            old += "\n"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(old + catalog_seed._dump_entries(res["candidates"], _col(old)),
                        encoding="utf-8")
    return res


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("target")
    ap.add_argument("--vault", default=str(REPO_ROOT / "vault"))
    ap.add_argument("--cap", type=int, default=DEFAULT_CAP)
    a = ap.parse_args(argv)
    r = name_target(a.vault, a.target, a.cap)
    print(r["reason"] if r["skipped"] else
          f"{len(r['candidates'])} candidates, {len(r['dropped'])} dropped, {r['calls']} calls")
    return 0


if __name__ == "__main__":
    sys.exit(main())
