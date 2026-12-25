"""resync.py — the Resync run behind the panel (#189).

A run is a fixed list of steps. Each step runs per project; a step that fails is
marked and recorded in the project's latest snapshot manifest (so the project
home "Data sources" panel can explain it) and the remaining steps still run.
Only one run can be active at a time.
"""
import datetime as dt
import json
import subprocess
import threading
from pathlib import Path

REPO_ROOT = Path(__file__).parent

STEPS = (
    ("pull", "Pull latest code"),
    ("code_index", "Read the code index"),
    ("features", "Features and graphs"),
    ("capture", "Capture screens from UAT"),
    ("diagrams", "Diagrams"),
    ("wiki", "Wiki and findings"),
    ("build", "Build the site"),
)
PENDING, RUNNING, DONE, SKIPPED, FAILED, NEEDS_LOGIN = (
    "pending", "running", "done", "skipped", "failed", "needs_login")
LOGIN_FIX = "UAT session expired: Log in to UAT, or set LOOKOUT_UAT_TOKEN."
MINUTES_PER_PROJECT = 2

_lock = threading.Lock()
_state: dict = {"running": False, "started": False}


def estimate(n_projects: int) -> str:
    return f"about {MINUTES_PER_PROJECT * max(1, n_projects)} min"


def _fresh(projects, options):
    return {"running": True, "started": True, "finished": False, "projects": list(projects),
            "options": dict(options), "error": None,
            "steps": [{"key": k, "label": l, "state": PENDING, "note": ""} for k, l in STEPS]}


def status() -> dict:
    with _lock:
        return json.loads(json.dumps(_state))


def reset() -> None:
    with _lock:
        _state.clear()
        _state.update(running=False, started=False)


def begin(projects, options) -> bool:
    """Atomically claim the single run slot. False when a run is already active."""
    with _lock:
        if _state.get("running"):
            return False
        _state.clear()
        _state.update(_fresh(projects, options))
        return True


def _set(key, state, note=""):
    with _lock:
        for s in _state["steps"]:
            if s["key"] == key:
                s["state"], s["note"] = state, note


def _note(key, note):
    with _lock:
        for s in _state["steps"]:
            if s["key"] == key:
                s["note"] = note


def record_failure(vault: Path, project: str, key: str, error: str | None, fix: str = "") -> None:
    """Write (or clear, when error is None) a step failure in the latest snapshot manifest."""
    raw = Path(vault) / "projects" / project / "raw"
    snaps = sorted(d for d in raw.iterdir() if d.is_dir()) if raw.is_dir() else []
    if not snaps:
        return
    mf = snaps[-1] / "manifest.json"
    try:
        data = json.loads(mf.read_text(encoding="utf-8")) if mf.is_file() else {}
    except ValueError:
        data = {}
    if not isinstance(data, dict):
        return
    rs = data.get("resync") if isinstance(data.get("resync"), dict) else {}
    if error is None:
        rs.pop(key, None)
    else:
        rs[key] = {"status": "failed", "error": error, "fix": fix,
                   "at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    data["resync"] = rs
    mf.write_text(json.dumps(data, indent=2), encoding="utf-8")


def run(projects, options, vault, out_dir, targets_yaml=None, runners=None, claimed=False) -> dict:
    """Run every step for `projects`. `runners` maps step key -> fn(ctx) -> (state, note)
    and overrides the defaults (tests inject fakes). Returns the final status."""
    if not claimed and not begin(projects, options):
        return status()
    ctx_base = {"vault": Path(vault), "out_dir": Path(out_dir), "targets_yaml": targets_yaml,
                "options": options, "progress": None}
    fns = dict(_default_runners())
    fns.update(runners or {})
    try:
        for key, _label in STEPS:
            _set(key, RUNNING)
            notes, states = [], []
            for p in projects:
                ctx = dict(ctx_base, project=p, projects=list(projects),
                           progress=lambda done, total, k=key: _note(k, f"{done} of {total} shots"))
                import stage_progress
                res = {}
                st_, val_, _secs = stage_progress.run_stage(
                    key, lambda: res.setdefault("r", fns[key](ctx)),
                    targets_yaml=targets_yaml, label=f"{p}/")
                if st_ == "ok":
                    state, note = res["r"]
                elif st_ == stage_progress.TIMEOUT:
                    state, note = FAILED, val_
                else:
                    state, note = FAILED, val_
                states.append(state)
                if note:
                    notes.append(note if len(projects) == 1 else f"{p}: {note}")
                if state in (FAILED, NEEDS_LOGIN):
                    fix = LOGIN_FIX if state == NEEDS_LOGIN else ""
                    try:
                        record_failure(ctx["vault"], p, key, LOGIN_FIX if state == NEEDS_LOGIN else note, fix)
                    except Exception:
                        pass
                elif state == DONE:
                    try:
                        record_failure(ctx["vault"], p, key, None)
                    except Exception:
                        pass
            final = (NEEDS_LOGIN if NEEDS_LOGIN in states else FAILED if FAILED in states
                     else SKIPPED if all(s == SKIPPED for s in states) else DONE)
            _set(key, final, "; ".join(notes))
    finally:
        with _lock:
            _state["running"] = False
            _state["finished"] = True
    return status()


# ---- default step implementations -------------------------------------------------

def _repo(ctx):
    import derive
    ty = Path(ctx["targets_yaml"]) if ctx.get("targets_yaml") else derive.TARGETS_YAML
    repo = derive._target_local_path(ctx["project"], ty)
    return ty, (repo if repo is not None and repo.is_dir() else None)


def _stage(name):
    def fn(ctx):
        import nightly_stages as ns
        ty, repo = _repo(ctx)
        c = {"target": ctx["project"], "vault": ctx["vault"], "repo": repo, "targets_yaml": ty,
             "budget": 0}
        status_, detail = ns._FUNCS[name](c)
        return (SKIPPED if status_ == ns.SKIPPED else DONE), detail
    return fn


def _git(repo, *args):
    return subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, timeout=30)


def _snapshot_branch(ctx) -> str:
    """The target's snapshot branch: per-target override, else top-level, else develop."""
    import derive
    import yaml
    ty = Path(ctx["targets_yaml"]) if ctx.get("targets_yaml") else derive.TARGETS_YAML
    try:
        data = yaml.safe_load(ty.read_text(encoding="utf-8")) or {}
        t = (data.get("targets") or {}).get(ctx["project"]) or {}
        return str(t.get("snapshot_branch") or data.get("snapshot_branch") or "develop")
    except Exception:
        return "develop"


def _warn(ctx, msg):
    import logging
    logging.getLogger("lookout.resync").warning("%s: %s", ctx.get("project"), msg)
    return SKIPPED, "warning: " + msg


def _pull(ctx):
    _, repo = _repo(ctx)
    if repo is None or not (repo / ".git").exists():
        return SKIPPED, "no local checkout"
    branch = _git(repo, "branch", "--show-current").stdout.strip()
    want = _snapshot_branch(ctx)
    if branch != want:
        return _warn(ctx, f"skipped pull: checkout is on '{branch or 'detached HEAD'}', not '{want}'")
    dirty = _git(repo, "status", "--porcelain", "--untracked-files=no")
    if dirty.returncode != 0 or dirty.stdout.strip():
        return _warn(ctx, "skipped pull: checkout has uncommitted changes")
    p = subprocess.run(["git", "pull", "--ff-only"], cwd=repo, capture_output=True, text=True, timeout=120)
    if p.returncode != 0:
        return FAILED, (p.stderr or p.stdout).strip()[:200]
    return DONE, (p.stdout.strip().splitlines() or ["up to date"])[-1][:80]


def _features(ctx):
    state, note = _stage("catalog_seed")(ctx)
    if ctx["options"].get("llm"):
        import nightly_stages as ns
        ty, repo = _repo(ctx)
        ns._FUNCS["catalog_naming"]({"target": ctx["project"], "vault": ctx["vault"], "repo": repo,
                                     "targets_yaml": ty, "budget": 20})
        note += ", LLM naming"
    s2, n2 = _stage("map")(ctx)
    try:
        import lookout_query
        lookout_query.write_impact(ctx["project"], ctx["vault"])
        n2 += "; impact index"
    except Exception as exc:  # the index is derived; never fail the resync over it
        n2 += f"; impact index failed ({type(exc).__name__})"
    return state, f"{note}; {n2}"


def _capture(ctx):
    import capture
    if not ctx["options"].get("capture"):
        return SKIPPED, "off"
    ty = Path(ctx["targets_yaml"]) if ctx.get("targets_yaml") else capture.REPO_ROOT / "targets.yaml"
    try:
        out, entries = capture.capture(ctx["project"], ctx["vault"], ty, progress=ctx["progress"],
                                       viewports=("desktop",) if not ctx["options"].get("phone", True) else None)
    except capture.CaptureRefused as exc:
        return SKIPPED, str(exc)[:100]
    if entries and entries[0]["status"] == capture.NOT_RUNNING:
        return SKIPPED, entries[0]["reason"][:100]
    bad = [e for e in entries if e["status"] in ("needs_login", "session_expired")]
    if bad:
        return NEEDS_LOGIN, "needs login"
    shots = [e for e in entries if e["status"] == "captured"]
    changed = sum(1 for e in shots if e.get("changed"))
    return DONE, f"{len(shots)} shots, {changed} changed"


def _wiki(ctx):
    a, na = _stage("history")(ctx)
    b, nb = _stage("wiki_sections")(ctx)
    return (DONE if DONE in (a, b) else SKIPPED), f"{na}; {nb}"


def write_wiki(project, feature_id, vault, targets_yaml=None):
    """Run only the wiki stages (sections, then narrative when an LLM is on) for one feature."""
    import derive
    import llm
    import wiki_narrative
    import wiki_sections
    vault = Path(vault)
    if not (vault / "projects" / project / "features" / f"{feature_id}.json").is_file():
        return False, "no feature graph yet: run Resync"
    ty = Path(targets_yaml) if targets_yaml else derive.TARGETS_YAML
    repo = derive._target_local_path(project, ty)
    if repo is None or not Path(repo).is_dir():
        return False, "no local checkout"
    wiki_sections.generate(project, feature_id, vault, repo)
    if llm.enabled():
        wiki_narrative.generate(project, feature_id, vault, repo)
    return True, "written"


def _build(ctx):
    import render_site
    try:  # #314: remember this resync's findings so the next one can tell what is new
        import findings
        _, repo = _repo(ctx)
        findings.record_resync(ctx["vault"], ctx["project"], repo)
    except Exception:
        pass
    n = render_site.generate_site(ctx["vault"], ctx["out_dir"], ctx.get("targets_yaml"))
    return DONE, f"{n} pages"


def _default_runners():
    return {"pull": _pull, "code_index": _stage("code_index"), "features": _features,
            "capture": _capture, "diagrams": _stage("diagrams"), "wiki": _wiki, "build": _build}


# ---- no-JS status page ------------------------------------------------------------

_MARK = {DONE: "✓", RUNNING: "•", FAILED: "!", NEEDS_LOGIN: "!", SKIPPED: "–", PENDING: "·"}


def render_current(st: dict) -> str:
    """One line naming the stage running now and how long it has run."""
    import html
    import stage_progress
    if not st.get("running"):
        return ""
    cur = stage_progress.current()
    if cur:
        txt = f"Current stage: {cur['stage']} ({stage_progress.elapsed(cur)}s)"
    else:
        run = next((s for s in st.get("steps", []) if s["state"] == RUNNING), None)
        txt = f"Current stage: {run['label']}" if run else "Starting…"
    return f'<p class="rs-current" role="status">{html.escape(txt)}</p>'


def render_steps(st: dict) -> str:
    import html
    lis = []
    for s in st["steps"]:
        note = s["note"] or {"pending": "", "running": "running", "done": "done",
                              "needs_login": "needs login", "failed": "failed", "skipped": "skipped"}[s["state"]]
        lis.append(f'<li class="rs-step rs-{s["state"]}"><span class="rs-mark" aria-hidden="true">'
                   f'{_MARK[s["state"]]}</span><span class="rs-label">{html.escape(s["label"])}</span>'
                   f'<span class="rs-note">{html.escape(note)}</span></li>')
    return f'<ol class="rs-steps">{"".join(lis)}</ol>'


def render_status_page(st: dict, next_href: str = "/") -> bytes:
    import html
    running = st.get("running") or not st.get("started")
    refresh = '<meta http-equiv="refresh" content="2">' if running else ""
    head = "Resyncing…" if running else "Resync finished"
    login = ""
    if any(s["state"] == NEEDS_LOGIN for s in st.get("steps", [])):
        login = "".join(f'<form method="post" action="/login/{html.escape(p)}"><button type="submit">'
                        f'Log in to UAT ({html.escape(p)})</button></form>' for p in st["projects"])
        login = f'<p>{html.escape(LOGIN_FIX)}</p>{login}'
    back = "" if running else f'<p><a href="{html.escape(next_href)}">Back to the docs</a></p>'
    steps = render_steps(st) if st.get("started") else "<p>No resync has run.</p>"
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">{refresh}<title>{head}</title>
<style>body{{font-family:-apple-system,sans-serif;margin:2rem;color:#222}}
.rs-steps{{list-style:none;padding:0;max-width:34rem}}.rs-step{{display:flex;gap:12px;padding:8px 0;border-bottom:1px solid #eee}}
.rs-label{{flex:1}}.rs-note{{font:12px monospace;color:#555}}.rs-failed,.rs-needs_login{{color:#bf4520}}</style>
</head><body><h1>{head}</h1>{render_current(st)}{steps}{login}{back}</body></html>""".encode("utf-8")


# ---- fast resync (#273) -------------------------------------------------------------

def _restamp_graphs(project, vault, repo) -> str:
    """Move feature graphs whose cited code still verifies (files, symbols, line ranges)
    onto the clone's HEAD, and refresh their file hashes. No LLM. Graphs that no longer
    verify keep their old commit and stay reported as stale."""
    import trace_graph
    import verify_graph
    head = trace_graph._commit(repo)
    fdir = Path(vault) / "projects" / project / "features"
    if not head or not fdir.is_dir():
        return "no graphs"
    moved = kept = 0
    for gp in sorted(fdir.glob("*.json")):
        if gp.name.endswith((".files.json", ".trace-failed.json")):
            continue
        try:
            g = json.loads(gp.read_text(encoding="utf-8"))
        except ValueError:
            continue
        if not isinstance(g, dict) or not g.get("nodes"):
            continue
        if verify_graph.verify_graph(g, repo, commit_sha=None):
            kept += 1
            continue
        if g.get("commit_sha") != head:
            g["commit_sha"] = head
            gp.write_text(json.dumps(g, indent=2), encoding="utf-8")
        trace_graph._write_hashes(fdir, gp.stem, g, repo)
        moved += 1
    return f"{moved} graphs re-verified, {kept} need a re-trace"


def run_fast(project, vault, targets_yaml=None) -> dict:
    """Refresh only the code index, feature graphs and impact.json for one project.
    No LLM, no capture, no site build. Returns {step: (state, note)}."""
    ctx = {"vault": Path(vault), "project": project, "targets_yaml": targets_yaml,
           "options": {}, "progress": None}
    out = {}
    _, repo = _repo(ctx)
    steps = [("code_index", lambda: _stage("code_index")(ctx)),
             ("features", lambda: _features(ctx)),
             ("graphs", lambda: (DONE, _restamp_graphs(project, vault, repo))
              if repo is not None else (SKIPPED, "no local checkout"))]
    for key, fn in steps:
        try:
            out[key] = fn()
        except Exception as exc:
            out[key] = (FAILED, f"{type(exc).__name__}: {exc}")
    try:  # the impact index reads the graphs, so rebuild it after they are re-stamped
        import lookout_query
        lookout_query.write_impact(project, vault)
        out["impact"] = (DONE, "impact.json")
    except Exception as exc:
        out["impact"] = (FAILED, f"{type(exc).__name__}: {exc}")
    return out
