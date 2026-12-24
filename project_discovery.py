"""
project_discovery.py — per-target Discovery note (docs-first).

Writes vault/projects/<target>/discovery.md — a single "start here" page that
joins product flow, API map (with atlas joins), a shallow module map, and
atlas links. Inspired by Understand-Anything's teach-the-codebase goal, but
static markdown only: no interactive graph SPA, no live API calls, no writes
into target clones.

Usage:
    python project_discovery.py <target> [--vault <dir>]
"""
import argparse
import json
import re
import sys
from pathlib import Path

import capability_card
import project_flow

REPO_ROOT = Path(__file__).parent
TARGETS_YAML = REPO_ROOT / "targets.yaml"

_MODULE_NODE_CAP = 15
_API_ROW_CAP = 80

_ENTRY_CANDIDATES = (
    "server.py", "app.py", "main.py", "api.py",
    "apps/dashboard/server.py", "apps/dashboard/app.py",
)
_CODE_TOP_DIRS = (
    "routers", "services", "apps", "src", "models", "hooks", "scripts",
)

_IMPORT_RE = re.compile(
    r"^(?:from\s+([\w.]+)\s+import|import\s+([\w.]+))",
    re.MULTILINE,
)
_KEY_PY_RE = re.compile(r"`([^`\s]+\.py)`")


def _load_target_local(target: str, targets_yaml: Path | None = None) -> Path | None:
    return project_flow._load_target_local(target, targets_yaml)


def _latest_snapshot(project_dir: Path) -> Path | None:
    return project_flow._latest_snapshot(project_dir)


def _md_cell(text: str) -> str:
    return capability_card._md_cell(text)


def _one_liner(project_dir: Path, target: str) -> str:
    try:  # #293: same purpose text as the Overview
        import overview_brief
        text = overview_brief.purpose(project_dir.parent.parent, target)["text"]
        if text:
            return text
    except Exception:
        pass
    cap = project_dir / "capability.md"
    if cap.exists():
        body = capability_card._extract_what_it_is(cap.read_text(encoding="utf-8"))
        if body:
            return body
    return f"`{target}` is a Lookout-tracked project."


def _product_flow_section(
    target: str,
    local: Path | None,
    project_dir: Path | None = None,
) -> list[str]:
    """Short pointer to Spec Hub — full jobs/requirements live there."""
    lines = [
        "## Product\n",
        f"Jobs, requirements, and design live in the "
        f"[[projects/{target}/spec|Spec Hub]] (planning SoT). "
        f"Lifecycle diagram: [[projects/{target}/flow]].\n",
    ]
    product_text = ""
    if project_dir is not None:
        vault_product = project_dir / "spec" / "PRODUCT.md"
        if vault_product.is_file():
            product_text = vault_product.read_text(encoding="utf-8", errors="replace")
    if not product_text and local:
        product_path = local / "PRODUCT.md"
        if product_path.is_file():
            product_text = product_path.read_text(encoding="utf-8", errors="replace")
    steps = project_flow._extract_product_steps(product_text) if product_text else []
    if steps:
        titles = [t for t, _ in steps[:8]]
        lines.append("**Jobs:** " + " · ".join(titles) + "\n")
    lines.append("")
    return lines


def _atlas_path_index(project_dir: Path, target: str) -> dict[str, dict]:
    """Map API path → {atlas_wikilink, handler} from atlas notes."""
    index: dict[str, dict] = {}
    atlas_dir = project_dir / "atlas"
    if not atlas_dir.is_dir():
        return index
    for path in sorted(atlas_dir.glob("*.md")):
        if path.name == "index.md":
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        rel = f"projects/{target}/atlas/{path.stem}"
        handlers = _KEY_PY_RE.findall(text)
        handler = handlers[0] if handlers else ""
        found_paths: set[str] = set()
        for m in re.finditer(r"Route:\s*`(/[^`]+)`", text):
            found_paths.add(m.group(1))
        for m in re.finditer(r"`(/api/[^`\s]+)`", text):
            found_paths.add(m.group(1))
        for m in re.finditer(r"(?<![`\w])(/api/[A-Za-z0-9_{}/\-]+)", text):
            found_paths.add(m.group(1))
        for api_path in found_paths:
            # Prefer the first atlas note that cites the path; keep handler if set.
            entry = index.setdefault(api_path, {"atlas": rel, "handler": ""})
            if handler and not entry["handler"]:
                entry["handler"] = handler
    return index


def _normalize_join_path(path: str) -> str:
    """Strip trailing slash; keep {param} forms as documented."""
    return path.rstrip("/") or path


_PATH_PREFIX_SEGMENTS = {"api", "rest", "service", "services"}
_VERSION_SEG_RE = re.compile(r"^v\d+$", re.IGNORECASE)


def _api_category(path: str) -> str:
    """Generic category for an endpoint: its first meaningful path segment.

    Skips leading ``api`` / version segments and ``{param}`` segments, so it
    depends only on the path's own shape, never on a specific project's paths.
    """
    for seg in path.split("?")[0].strip("/").split("/"):
        if not seg or seg.lower() in _PATH_PREFIX_SEGMENTS or _VERSION_SEG_RE.match(seg):
            continue
        if seg.startswith("{") or seg.startswith(":"):
            continue
        return re.sub(r"[-_]+", " ", seg).strip().title() or "General"
    return "General"


def _group_endpoints_by_category(endpoints: list) -> list[tuple[str, list]]:
    """Group endpoints by ``_api_category``, in order of first appearance."""
    groups: dict[str, list] = {}
    for ep in endpoints:
        groups.setdefault(_api_category(ep.get("path", "")), []).append(ep)
    return list(groups.items())


def _find_atlas_join(path: str, atlas_index: dict[str, dict]) -> dict | None:
    key = _normalize_join_path(path)
    join = atlas_index.get(key) or atlas_index.get(path)
    if not join:
        bare = re.sub(r"\{[^}]+\}", "", path)
        for k, v in atlas_index.items():
            if re.sub(r"\{[^}]+\}", "", k) == bare:
                return v
    return join


def _api_map_section(
    target: str,
    endpoints: list,
    atlas_index: dict[str, dict],
) -> list[str]:
    lines = ["## API map\n"]
    if not endpoints:
        lines.append(
            "_No GET endpoints in the latest snapshot. "
            f"See [[projects/{target}/capability]] after gather finds doc tables._\n"
        )
        return lines

    shown = endpoints[:_API_ROW_CAP]
    joined = sum(1 for ep in shown if _find_atlas_join(ep.get("path", ""), atlas_index))
    lines.append(
        "Documented GET surfaces from the latest snapshot, grouped by first "
        "path segment. Atlas / Handler columns fill when an atlas note cites "
        "the path (deterministic join, no live server calls).\n"
    )
    lines.append(
        f"Atlas join: {joined} of {len(shown)} endpoints cited by an atlas note.\n"
    )

    for category, eps in _group_endpoints_by_category(shown):
        lines.append(f"### {category}\n")
        lines.append("| API name | API | Example | Atlas | Handler |")
        lines.append("|---|---|---|---|---|")
        for ep in eps:
            path = ep.get("path", "")
            name = _md_cell(ep.get("description", "") or path)
            api = f"`GET {_md_cell(path)}`"
            example = capability_card._example_cell(ep, target)
            join = _find_atlas_join(path, atlas_index)
            if join:
                atlas_cell = f"[[{join['atlas']}]]"
                handler_cell = f"`{join['handler']}`" if join.get("handler") else "—"
            else:
                atlas_cell = "—"
                handler_cell = "—"
            lines.append(
                f"| {name} | {api} | {example} | {atlas_cell} | {handler_cell} |"
            )
        lines.append("")
    if len(endpoints) > _API_ROW_CAP:
        lines.append(
            f"_Showing {_API_ROW_CAP} of {len(endpoints)} endpoints. "
            f"Full list: [[projects/{target}/capability]]._\n"
        )
    return lines


def _discover_entry_files(local: Path) -> list[Path]:
    found: list[Path] = []
    for rel in _ENTRY_CANDIDATES:
        p = local / rel
        if p.is_file():
            found.append(p)
    return found


def _top_level_modules(local: Path) -> dict[str, Path]:
    """Map short module label → path for entry files and top-level code packages."""
    mods: dict[str, Path] = {}
    for name in _ENTRY_CANDIDATES:
        p = local / name
        if p.is_file():
            label = str(Path(name)) if "/" in name else p.name
            mods[label] = p
    for dirname in _CODE_TOP_DIRS:
        d = local / dirname
        if not d.is_dir():
            continue
        mods[dirname + "/"] = d
        # apps/dashboard-style children only (still shallow)
        if dirname == "apps":
            for child in sorted(d.iterdir()):
                if child.is_dir() and not child.name.startswith("."):
                    mods[f"apps/{child.name}/"] = child
    # Extra top-level *.py that look like packages/entry-ish (excluding entries)
    for child in sorted(local.iterdir()):
        if child.is_file() and child.suffix == ".py" and child.name not in mods:
            if child.name not in ("setup.py", "conftest.py"):
                mods[child.name] = child
    return mods


def _local_import_targets(py_file: Path, local: Path, modules: dict[str, Path]) -> list[str]:
    """Return module-map labels that this file imports."""
    try:
        text = py_file.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    hits: list[str] = []
    for m in _IMPORT_RE.finditer(text):
        mod = (m.group(1) or m.group(2) or "").split(".")[0]
        if not mod:
            continue
        for label, path in modules.items():
            stem = label.rstrip("/").split("/")[-1].removesuffix(".py")
            if stem == mod:
                if label not in hits and path != py_file:
                    hits.append(label)
                    break
    return hits


def _module_map_section(target: str, local: Path | None) -> list[str]:
    lines = ["## Module map\n"]
    if local is None or not local.is_dir():
        lines.append(
            f"_No local clone configured for `{target}`. "
            "Register `local:` in targets.yaml to populate this map._\n"
        )
        return lines

    modules = _top_level_modules(local)
    entries = _discover_entry_files(local)
    if not modules and not entries:
        lines.append(
            f"_No entry files (`server.py` / `main.py` / …) or code packages "
            f"found under `{local}`._\n"
        )
        return lines

    # Candidate nodes: entries first, then other top-level packages.
    ordered: list[str] = []
    for entry in entries:
        label = str(entry.relative_to(local))
        if label not in ordered:
            ordered.append(label)
    for label in modules:
        if label not in ordered:
            ordered.append(label)

    overflow = max(0, len(ordered) - _MODULE_NODE_CAP)
    nodes = ordered[:_MODULE_NODE_CAP]
    allowed = set(nodes)

    edges: list[tuple[str, str]] = []
    for entry in entries:
        src = str(entry.relative_to(local))
        if src not in allowed:
            continue
        for dest in _local_import_targets(entry, local, modules):
            if dest in allowed and (src, dest) not in edges:
                edges.append((src, dest))

    lines.append(
        f"Shallow map of entry points and top-level packages under the "
        f"`{target}` clone (deterministic import skim, capped at "
        f"{_MODULE_NODE_CAP} nodes). Not a full call graph.\n"
    )

    if len(nodes) >= 2 and edges:
        used: set = set()
        ids: dict[str, str] = {}
        mermaid = ["```mermaid", "flowchart LR"]
        for label in nodes:
            nid = project_flow._node_id(label, used)
            ids[label] = nid
            short = label if len(label) <= 22 else label[:20] + "…"
            mermaid.append(f"  {nid}[{short}]")
        for a, b in edges:
            mermaid.append(f"  {ids[a]} --> {ids[b]}")
        mermaid.append("```")
        lines.append("\n".join(mermaid) + "\n")
    elif nodes:
        lines.append("Top-level modules:\n")
        for label in nodes:
            lines.append(f"- `{label}`")
        lines.append("")
    else:
        lines.append("_Module map is empty._\n")

    if overflow:
        lines.append(
            f"_{overflow} additional module(s) omitted for readability. "
            f"See the source tree and [[projects/{target}/atlas/index]]._\n"
        )
    return lines


def _atlas_coverage(project_dir: Path, target: str) -> list[str]:
    lines = ["## Feature atlas\n"]
    atlas_dir = project_dir / "atlas"
    index_path = atlas_dir / "index.md"
    if not atlas_dir.is_dir():
        lines.append(
            f"_No atlas yet. Seed with `python atlas_seed.py {target}`._\n"
        )
        return lines

    feature_notes = [
        p for p in atlas_dir.glob("*.md") if p.name != "index.md"
    ]
    total = len(feature_notes)
    traced = 0
    for p in feature_notes:
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        # A note is "traced" when files_read is a non-empty list or flowchart
        # has more than the empty header.
        if re.search(r"files_read:\s*\n(?:\s+-\s+\S+\n)+", text):
            traced += 1
        elif re.search(r"flowchart LR\n\s+\w+", text):
            traced += 1

    lines.append(
        f"[[projects/{target}/atlas/index|Atlas index]] — "
        f"**{traced}** traced / **{total}** features.\n"
    )
    if total:
        # Show a few feature wikilinks
        lines.append("Sample features:\n")
        for p in sorted(feature_notes, key=lambda x: x.stem)[:8]:
            lines.append(f"- [[projects/{target}/atlas/{p.stem}|{p.stem}]]")
        lines.append("")
    return lines


def _read_next(target: str) -> list[str]:
    return [
        "## Read next\n",
        f"- [[projects/{target}/spec|Spec Hub]] — Product · Requirements · Design\n",
        f"- [[projects/{target}/decisions-view|Decisions Hub]] — history + GitHub status\n",
        f"- [[projects/{target}/situation|Situation]] — current state\n",
        f"- [[projects/{target}/capability|Capability]] — full API card\n",
        f"- [[projects/{target}/flow|Flow]] — product lifecycle + how work ships\n",
        f"- [[projects/{target}/changelog|Changelog]] — PRs and git history\n",
        f"- [[projects/{target}/todo-view|Todo view]] — open work\n",
    ]


def _spec_pack_section(snapshot: Path | None, target: str) -> list[str]:
    """Human-readable Spec pack completeness from the latest snapshot."""
    lines = ["## Spec pack\n"]
    lines.append(
        f"Full Spec: [[projects/{target}/spec|Spec Hub]] "
        "(Product · Requirements · Design · API · Plan).\n"
    )
    if snapshot is None or not (snapshot / "spec.json").exists():
        lines.append(
            "_No `spec.json` in the latest snapshot. Run `bin/lookout <target>` "
            "to collect PRODUCT / DESIGN / SCHEMA / API / docs presence._\n"
        )
        return lines
    try:
        from collectors.spec import format_badge_line
        data = json.loads((snapshot / "spec.json").read_text(encoding="utf-8"))
    except Exception:
        lines.append("_`spec.json` could not be read._\n")
        return lines
    badge = format_badge_line(data)
    completeness = data.get("completeness") or {}
    absent = completeness.get("absent") or []
    lines.append(f"{badge}\n" if badge else "_No completeness data._\n")
    if absent:
        lines.append(
            "Missing (recommended for SDD): "
            + ", ".join(f"`{a}`" for a in absent)
            + "\n"
        )
    lines.append("_(source: spec.json)_\n")
    return lines


def generate_discovery(target: str, vault_dir: Path | None = None) -> Path:
    if vault_dir is None:
        vault_dir = REPO_ROOT / "vault"
    project_dir = vault_dir / "projects" / target
    project_dir.mkdir(parents=True, exist_ok=True)
    local = _load_target_local(target)
    snapshot = _latest_snapshot(project_dir)
    endpoints = (
        capability_card._load_endpoints(snapshot) if snapshot else []
    )
    atlas_index = _atlas_path_index(project_dir, target)

    lines = [
        f"# {target} — Discovery\n",
        "Start-here page for this project: Spec link, API map, shallow "
        "module map, and atlas. Machine-generated from docs, the latest "
        "snapshot, and the local clone. Lookout does not invent edges.\n",
        "## One-liner\n",
        _one_liner(project_dir, target) + "\n",
    ]
    lines.extend(_spec_pack_section(snapshot, target))
    lines.extend(_product_flow_section(target, local, project_dir))
    lines.extend(_api_map_section(target, endpoints, atlas_index))
    lines.extend(_module_map_section(target, local))
    lines.extend(_atlas_coverage(project_dir, target))
    lines.extend(_read_next(target))

    out = project_dir / "discovery.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate discovery.md for a target")
    parser.add_argument("target")
    parser.add_argument("--vault", default=str(REPO_ROOT / "vault"))
    args = parser.parse_args()
    out = generate_discovery(args.target, Path(args.vault))
    print(f"Wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
