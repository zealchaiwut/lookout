"""
code_coverage.py — report what the code_index extractors found per target.

For every target in targets.yaml, runs the extractor registry over the local
checkout and prints one table: adapters that ran, counts (routes, models,
constants, jobs, LLM call sites, screens, frontend links), the top 15
functions by fan-in, and atlas notes with no detectable entry point.

A target with no applicable adapter beyond ``profile`` is shown as profile
only, with a note. Output is deterministic: no timestamps, sorted everywhere.

Usage
-----
    python3 code_coverage.py [--vault <dir>] [--targets-yaml <path>]
"""
import argparse
import json
import sys
from pathlib import Path

import yaml

import atlas_trace
import feature_catalog
from atlas_coverage import _atlas_notes, _feature_name
from extractors import registry

REPO_ROOT = Path(__file__).parent
TARGETS_YAML = REPO_ROOT / "targets.yaml"
TOP_N = 15

PROFILE_ONLY_NOTE = ("no applicable adapter beyond profile "
                     "(no Python, jobs or frontend detected)")


def _load_targets(targets_yaml: Path) -> dict:
    with open(targets_yaml) as fh:
        return (yaml.safe_load(fh) or {}).get("targets", {}) or {}


def summarise(index: dict) -> dict:
    py = index.get("python") or {}
    screens = index.get("screens") or []
    links = sum(len(s.get("api_calls") or []) for s in screens)
    fan_in = py.get("fan_in") or {}
    top = sorted(fan_in.items(), key=lambda kv: (-kv[1], kv[0]))[:TOP_N]
    out = {
        "adapters": list(index.get("adapters_used", [])),
        "errors": sorted(e["adapter"] for e in index.get("adapter_errors", [])),
        "counts": [
            ("routes", len(py.get("routes") or [])),
            ("models", len(py.get("models") or [])),
            ("constants", len(py.get("constants") or [])),
            ("jobs", len(index.get("jobs") or [])),
            ("LLM call sites", len(py.get("llm_call_sites") or [])),
            ("screens", len(screens)),
            ("frontend links", links),
        ],
        "top_fan_in": top,
    }
    out["profile_only"] = (set(out["adapters"]) <= {"profile"}
                           or not any(v for _, v in out["counts"]))
    return out


def catalog_counts(vault_dir: Path, target: str) -> dict:
    """Feature counts by status, plus trace-graph counts."""
    base = Path(vault_dir) / "projects" / target
    counts = {s: 0 for s in feature_catalog.STATUSES}
    cat = base / "features.yaml"
    feats = feature_catalog.parse_catalog(cat) if cat.is_file() else []
    for f in feats:
        if f.get("status") in counts:
            counts[f["status"]] += 1
    gdir = base / "features"
    graphs = ([p for p in gdir.glob("*.json") if not p.name.endswith(".files.json")]
              if gdir.is_dir() else [])
    nodes = edges = 0
    for p in graphs:
        try:
            g = json.loads(p.read_text(encoding="utf-8"))
        except ValueError:
            continue
        nodes += len(g.get("nodes") or [])
        edges += len(g.get("edges") or [])
    return {"features": len(feats), **counts, "graphs": len(graphs),
            "graph nodes": nodes, "graph edges": edges}


def analyse_target(target: str, local_path, vault_dir: Path) -> dict:
    if local_path is None or not Path(local_path).is_dir():
        return {"status": "unavailable"}
    local_path = Path(local_path)
    res = summarise(registry.run_adapters(local_path))
    res["status"] = "ok"
    res["catalog"] = catalog_counts(vault_dir, target)
    no_entry = []
    for note in _atlas_notes(vault_dir / "projects" / target):
        text = note.read_text(encoding="utf-8", errors="replace")
        name = _feature_name(text, note.stem)
        if not atlas_trace._candidate_entry_points(note.stem, name, local_path):
            no_entry.append(note.stem)
    res["no_entry_point"] = sorted(no_entry)
    return res


def render_report(results: dict) -> str:
    lines = ["# Code index coverage", ""]
    for target in sorted(results):
        r = results[target]
        lines += [f"## {target}", ""]
        if r["status"] != "ok":
            lines += ["_local checkout unavailable — nothing indexed_", ""]
            continue
        lines.append(f"Adapters ran: {', '.join(r['adapters']) or 'none'}")
        if r["errors"]:
            lines.append(f"Adapter errors: {', '.join(r['errors'])}")
        if r["profile_only"]:
            lines.append(f"Note: profile only — {PROFILE_ONLY_NOTE}")
        lines += ["", "| metric | count |", "|---|---|"]
        lines += [f"| {k} | {v} |" for k, v in r["counts"]]
        lines += ["", "| catalog / graph | count |", "|---|---|"]
        lines += [f"| {k} | {v} |" for k, v in (r.get("catalog") or {}).items()]
        lines += ["", f"Top {TOP_N} functions by fan-in:", ""]
        if r["top_fan_in"]:
            lines += ["| function | fan-in |", "|---|---|"]
            lines += [f"| {k} | {v} |" for k, v in r["top_fan_in"]]
        else:
            lines.append("_none_")
        lines += ["", "Atlas notes with no detectable entry point:", ""]
        if r["no_entry_point"]:
            lines += [f"- {s}" for s in r["no_entry_point"]]
        else:
            lines.append("_none_")
        lines.append("")
    return "\n".join(lines) + "\n"


def build_report(vault_dir: Path, targets_yaml: Path) -> str:
    results = {}
    for target, cfg in _load_targets(targets_yaml).items():
        local = (cfg or {}).get("local")
        local_path = Path(local).expanduser() if local else None
        results[target] = analyse_target(target, local_path, vault_dir)
    return render_report(results)


def main() -> None:
    parser = argparse.ArgumentParser(prog="code_coverage.py", description=__doc__)
    parser.add_argument("--vault", default=str(REPO_ROOT / "vault"))
    parser.add_argument("--targets-yaml", default=str(TARGETS_YAML))
    args = parser.parse_args()
    sys.stdout.write(build_report(Path(args.vault), Path(args.targets_yaml)))


if __name__ == "__main__":
    main()
