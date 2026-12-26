"""nightly_stages.py — deterministic explorer stages for `lookout --all` (#136).

Per target, in order: code_index, catalog_seed, history, wiki_sections,
diagrams, map, capture (screenshots; needs a token or saved
session, else recorded as `skipped: needs login`). None of them call an LLM, so a default nightly run spends zero
tokens. LLM stages (catalog_naming) run only when a positive budget is passed
(`lookout --all --llm-budget N`); the default is 0 (off).

Every stage is isolated: a failure is recorded and the rest still run.
"""
import json
import sys
import traceback
from pathlib import Path

DETERMINISTIC_STAGES = ("code_index", "catalog_seed", "history", "stale_graphs",
                        "wiki_sections", "diagrams", "map", "capture")
LLM_STAGES = ("catalog_naming",)
OK, SKIPPED, ERROR = "ok", "skipped", "error"


def _graph_ids(vault, target):
    import map_view
    return sorted(map_view.load_graphs(vault, target))


def _stage_code_index(ctx):
    from extractors import registry
    if ctx["repo"] is None:
        return SKIPPED, "no local checkout"
    raw = ctx["vault"] / "projects" / ctx["target"] / "raw"
    snaps = sorted(d for d in raw.iterdir() if d.is_dir()) if raw.is_dir() else []
    if not snaps:
        return SKIPPED, "no snapshot"
    # Always re-extract into the latest snapshot so the index tracks code changes.
    registry.write_code_index(ctx["repo"], snaps[-1])
    return OK, "refreshed"


def _stage_catalog_seed(ctx):
    import catalog_seed
    if ctx["repo"] is None:
        return SKIPPED, "no local checkout"
    changed = catalog_seed.seed_target(ctx["vault"], ctx["target"], repo=ctx["repo"])
    return OK, "updated" if changed else "unchanged"


def _stage_history(ctx):
    import history
    return OK, history.generate_history(ctx["target"], ctx["vault"], ctx["repo"]).name


def _stage_stale_graphs(ctx):
    import stale_graphs
    if ctx["repo"] is None:
        return SKIPPED, "no local checkout"
    r = stale_graphs.refresh(ctx["target"], ctx["vault"], ctx["repo"],
                             limit=stale_graphs.retrace_limit(ctx["targets_yaml"]))
    return OK, ", ".join(f"{len(v)} {k}" for k, v in r.items())


def _stage_wiki_sections(ctx):
    import wiki_sections
    ids = _graph_ids(ctx["vault"], ctx["target"])
    if not ids:
        return SKIPPED, "no feature graphs"
    if ctx["repo"] is None:
        return SKIPPED, "no local checkout"
    for fid in ids:
        wiki_sections.generate(ctx["target"], fid, ctx["vault"], ctx["repo"])
    return OK, f"{len(ids)} pages"


def _stage_diagrams(ctx):
    import diagram_render
    import map_view
    import screen_diagrams
    graphs = map_view.load_graphs(ctx["vault"], ctx["target"])
    if not graphs:
        return SKIPPED, "no feature graphs"
    out = ctx["vault"] / "projects" / ctx["target"] / "diagrams"
    out.mkdir(parents=True, exist_ok=True)
    n = 0
    for fid, g in graphs.items():
        for d in diagram_render.render_diagrams(g):
            (out / f"{fid}-{d['name']}.svg").write_text(d["svg"])
            n += 1
    if ctx["repo"] is not None:
        n += len(screen_diagrams.generate(ctx["target"], ctx["vault"], ctx["repo"],
                                          ctx["targets_yaml"]))
    return OK, f"{n} diagrams"


def _stage_map(ctx):
    import map_view
    out = ctx["vault"] / "projects" / ctx["target"] / "map.html"
    p = map_view.generate(ctx["vault"], ctx["target"], out)
    if p:   # #328: the actions behind each feature, no LLM
        import action_trace
        import feature_catalog
        action_trace.generate(ctx["vault"], ctx["target"], map_view.load_graphs(ctx["vault"], ctx["target"]),
                              feature_catalog.latest_code_index(ctx["vault"], ctx["target"]) or {})
    return (OK, p.name) if p else (SKIPPED, "no feature graphs")


def _stage_capture(ctx):
    """Screenshot every uat route. No window, no LLM: needs a token or saved session."""
    import capture
    try:
        data, cfg = capture._load_cfg(ctx["target"], ctx["targets_yaml"])
        uat = capture.check_allowed(data, cfg)
        if capture._login_cfg(uat) and capture.signin_state(
                ctx["target"], ctx["targets_yaml"])["state"] == "needs_login":
            return SKIPPED, "skipped: needs login"
    except capture.CaptureRefused:
        return SKIPPED, "skipped: no uat block"
    _, entries = capture.capture(ctx["target"], vault=ctx["vault"],
                                 targets_yaml=ctx["targets_yaml"])
    if entries and entries[0]["status"] == capture.NOT_RUNNING:
        return SKIPPED, "skipped: " + entries[0]["reason"]
    bad = [e for e in entries if e["status"] != "captured"]
    expired = [e for e in bad if e["status"] in ("needs_login", "session_expired")]
    if expired:
        return SKIPPED, ("skipped: needs login" if expired[0]["status"] == "needs_login"
                         else "skipped: session expired")
    return OK, f"{len(entries) - len(bad)} captured, {len(bad)} not captured"


def _stage_catalog_naming(ctx):
    import catalog_naming
    res = catalog_naming.name_target(ctx["vault"], ctx["target"], cap=ctx["budget"])
    return OK, f"{len(res.get('candidates') or [])} candidates (cap {ctx['budget']})"


_FUNCS = {
    "code_index": _stage_code_index, "catalog_seed": _stage_catalog_seed,
    "history": _stage_history, "stale_graphs": _stage_stale_graphs, "wiki_sections": _stage_wiki_sections,
    "diagrams": _stage_diagrams, "map": _stage_map, "capture": _stage_capture,
    "catalog_naming": _stage_catalog_naming,
}


def run_stages(target, vault_dir, targets_yaml=None, llm_budget=0) -> dict:
    """Run the nightly stages for one target. Returns {stage: {status, detail}}."""
    import derive
    vault = Path(vault_dir)
    ty = Path(targets_yaml) if targets_yaml else derive.TARGETS_YAML
    repo = derive._target_local_path(target, ty)
    if repo is not None and not repo.is_dir():
        repo = None
    ctx = {"target": target, "vault": vault, "repo": repo,
           "targets_yaml": ty, "budget": llm_budget}
    results = {}
    for name in DETERMINISTIC_STAGES:
        results[name] = _run(name, ctx)
    for name in LLM_STAGES:
        if llm_budget and llm_budget > 0:
            results[name] = _run(name, ctx)
        else:
            results[name] = {"status": SKIPPED, "detail": "LLM budget off"}
    return results


def _run(name, ctx):
    import stage_progress
    box = {}

    def call():
        box["r"] = _FUNCS[name](ctx)
    status, val, secs = stage_progress.run_stage(
        name, call, targets_yaml=ctx.get("targets_yaml"), label=f"{ctx['target']}/")
    if status == "ok":
        st, detail = box["r"]
        return {"status": st, "detail": str(detail), "seconds": round(secs, 1)}
    return {"status": ERROR if status == "error" else "timeout", "detail": val,
            "seconds": round(secs, 1)}
