"""catalog_rank.py — rank suggested features by evidence so review is quick (#295).

No LLM, no network. Signals per suggestion: a live page (screens), routes, jobs,
tests, recent changes and mentions in PRODUCT.md. Each result carries the reason.
Suggestions with no page, route or job (and no PRODUCT.md mention) go to the
"Not a feature" group; strong ones are "likely". Confirmed/dismissed choices are
never re-grouped: only status == candidate is ranked.
"""
import re
import subprocess
from pathlib import Path

import feature_catalog

LIKELY_MIN = 4
_ROUTE = re.compile(r"^(GET|POST|PUT|PATCH|DELETE)?\s*/")
_ARCH = {"code state", "architecture", "overview", "introduction", "background", "summary",
         "implementation", "design", "structure", "data model", "configuration", "setup",
         "dependencies", "glossary", "changelog", "roadmap", "testing", "tests", "notes"}


def recent_files(repo, days: int = 30) -> set:
    """Files changed in the last N days (local git log; empty when unavailable)."""
    if not repo or not Path(repo).is_dir():
        return set()
    try:
        out = subprocess.run(["git", "-C", str(repo), "log", f"--since={days}.days", "--name-only",
                              "--pretty=format:"], capture_output=True, text=True, timeout=20).stdout
    except Exception:
        return set()
    return {l.strip() for l in out.splitlines() if l.strip()}


def _words(label: str) -> list:
    return [w for w in re.findall(r"[a-z0-9]+", str(label).lower()) if len(w) > 2]


def rank_one(f: dict, index=None, product: str = "", recent=frozenset(), test_files=frozenset()) -> dict:
    index = index or {}
    py = index.get("python") or {}
    routes = {f'{r["method"]} {r["path"]}' for r in py.get("routes") or []} | \
             {r["path"] for r in py.get("routes") or []}
    jobs = {j["name"] for j in index.get("jobs") or []}
    eps = [str(e) for e in f.get("entry_points") or []]
    files = [str(x) for x in f.get("files") or []]
    page = bool(f.get("screens"))
    n_routes = sum(1 for e in eps if e in routes or _ROUTE.match(e))
    n_jobs = sum(1 for e in eps if e in jobs)
    stems = {Path(x).stem for x in files}
    tests = sorted(t for t in test_files if any(s and s in Path(t).stem for s in stems))
    recents = sorted(set(files) & set(recent))
    label = str(f.get("label") or f.get("id") or "")
    low = label.lower().strip()
    ws = _words(label)
    product_l = product.lower()
    mentioned = bool(low) and (low in product_l or (len(ws) >= 2 and all(w in product_l for w in ws)))
    reasons, score = [], 0
    if page:
        score += 3; reasons.append("has a live page")
    if n_routes:
        score += 2; reasons.append(f"{n_routes} route{'s' if n_routes != 1 else ''}")
    if n_jobs:
        score += 2; reasons.append(f"{n_jobs} job{'s' if n_jobs != 1 else ''}")
    if tests:
        score += 1; reasons.append(f"{len(tests)} test file{'s' if len(tests) != 1 else ''}")
    if recents:
        score += 1; reasons.append("changed recently")
    if mentioned:
        score += 2; reasons.append("mentioned in PRODUCT.md")
    runnable = page or n_routes or n_jobs
    if not runnable and (not mentioned or low in _ARCH):
        group = "not_feature"
        reasons = ["no page, route or job" + (": architecture heading" if low in _ARCH else "")]
    elif score >= LIKELY_MIN:
        group = "likely"
    else:
        group = "review"
    return {"id": f["id"], "score": score, "group": group, "reason": "; ".join(reasons) or "no evidence"}


def rank(feats, index=None, product: str = "", recent=frozenset(), test_files=frozenset()) -> dict:
    """{id: {score, group, reason}} for candidates only."""
    return {f["id"]: rank_one(f, index, product, recent, test_files)
            for f in feats if f.get("status") == "candidate" and not f.get("merged_into")}


def ordered(feats, ranks: dict) -> list:
    """Candidates first by score (stable), others keep their order after."""
    return sorted(feats, key=lambda f: (-(ranks[f["id"]]["score"]) if f["id"] in ranks else 1,))


def context(vault, project, repo=None):
    """(index, product text, recent files, test files) from the vault and local repo."""
    index = feature_catalog.latest_code_index(Path(vault), project) or {}
    product = ""
    if repo and (Path(repo) / "PRODUCT.md").is_file():
        try:
            product = (Path(repo) / "PRODUCT.md").read_text(encoding="utf-8")
        except OSError:
            pass
    mods = ((index.get("python") or {}).get("modules") or {})
    tests = {m for m in mods if re.search(r"(^|/)test_|_test\.py$|(^|/)tests?/", m)}
    return index, product, recent_files(repo), tests


def likely(vault, project, repo=None, limit: int = 5) -> list:
    import features_page
    feats = features_page.load(Path(vault), project)
    idx, product, recent, tests = context(vault, project, repo)
    r = rank(feats, idx, product, recent, tests)
    by = {f["id"]: f for f in feats}
    top = sorted((v for v in r.values() if v["group"] == "likely"), key=lambda v: (-v["score"], v["id"]))
    return [{"id": v["id"], "label": by[v["id"]].get("label") or v["id"], "reason": v["reason"]}
            for v in top[:limit]]
