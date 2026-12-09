"""decision_candidates.py — mine decision candidates from commit and PR text (issue #125).

For one target, reads commit bodies (local git, newest first) and PR bodies
(raw/<latest>/facts.json) of changes in the feature histories, asks llm.ask()
(one call per text, at most `cap` calls) for decisions that are *explicit* in
the text, and writes proposals to vault/projects/<target>/decisions_candidates.json.

It never writes the decision log. Only an explicit confirm() appends to the
human-owned vault/projects/<target>/decisions.md (with a `confirmed_from:` line);
dismiss() is remembered in the candidates file and the candidate is never
proposed again.

Guards: a proposal's quote must appear verbatim in the source text and be under
30 words; anything else is dropped. LOOKOUT_LLM unset skips the pass entirely.

Candidate: {id, quote, title, source: {kind: commit|pr, id}, feature, status}
status: pending | dismissed | confirmed.

Usage: python3 decision_candidates.py <target> [--vault <dir>] [--cap N]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import llm

REPO_ROOT = Path(__file__).parent
DEFAULT_CAP = 20
MAX_QUOTE_WORDS = 29  # "under 30 words"
_ID_RE = re.compile(r"\b[A-Z]{2}D(\d+)\b")


class CandidateError(Exception):
    def __init__(self, msg, code=400):
        super().__init__(msg)
        self.code = code


def prefix(target: str) -> str:
    clean = re.sub(r"[^a-zA-Z]", "", target)
    return (clean[:2] if len(clean) >= 2 else (clean + "X")[:2]).upper()


def candidates_path(vault: Path, target: str) -> Path:
    return Path(vault) / "projects" / target / "decisions_candidates.json"


def log_path(vault: Path, target: str) -> Path:
    return Path(vault) / "projects" / target / "decisions.md"


def load(vault: Path, target: str) -> dict:
    p = candidates_path(vault, target)
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        d = {}
    if not isinstance(d, dict):
        d = {}
    d.setdefault("candidates", [])
    d.setdefault("scanned", [])
    return d


def _save(vault: Path, target: str, data: dict) -> None:
    p = candidates_path(vault, target)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip().lower()


def _key(c: dict) -> tuple:
    s = c.get("source") or {}
    return (s.get("kind"), s.get("id"), _norm(c.get("quote", "")))


def _next_number(vault: Path, target: str, data: dict) -> int:
    pre = prefix(target)
    nums = [0]
    lp = log_path(vault, target)
    texts = [lp.read_text(encoding="utf-8", errors="replace")] if lp.is_file() else []
    texts += [c.get("id", "") for c in data["candidates"]]
    for t in texts:
        for m in re.finditer(rf"\b{pre}D(\d+)\b", t):
            nums.append(int(m.group(1)))
    return max(nums) + 1


def _prompt(kind: str, sid: str, text: str) -> str:
    return (
        "You are mining a software project's history for design DECISIONS that the "
        "text below states explicitly (e.g. 'cap X at Y', 'we chose A over B', "
        "'stop doing Z because ...'). Do NOT infer, summarise routine changes, or "
        "report bug fixes, refactors or chores that state no decision. For each "
        "decision reply with a verbatim quote copied exactly from the text, under "
        "30 words, and a short title. Prefer the span that states the decision "
        "together with its stated trigger or reason (e.g. a commit subject line "
        "such as 'cap X at Y — Z was inflation') over a bare fragment. Reply with ONLY a JSON object: "
        '{"decisions": [{"quote": "...", "title": "..."}]} — use an empty list '
        f"when the text states no explicit decision.\n\nSource: {kind} {sid}\n\n"
        f"---\n{text}\n---")


def _parse(text: str) -> list:
    m = re.search(r"\{.*\}", text or "", re.DOTALL)
    if not m:
        return []
    try:
        d = json.loads(m.group(0))
    except ValueError:
        return []
    items = d.get("decisions") if isinstance(d, dict) else None
    return [i for i in items if isinstance(i, dict)] if isinstance(items, list) else []


def _valid_quote(quote, text: str) -> bool:
    if not isinstance(quote, str) or not quote.strip():
        return False
    return len(quote.split()) <= MAX_QUOTE_WORDS and _norm(quote) in _norm(text)


def sources(repo, project_dir: Path) -> list[dict]:
    """[{kind, id, text, feature}] — commits (newest first) then PRs."""
    import history
    hist_path = project_dir / "history.json"
    feat_of: dict[str, str] = {}
    try:
        hist = json.loads(hist_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        hist = {}
    for ev in hist.get("project", []):
        if ev.get("features"):
            feat_of[ev["commit"]] = ev["features"][0]
    out = []
    if repo is not None and Path(repo).is_dir():
        for c in sorted(history._read_log(Path(repo)), key=lambda c: (c["ts"], c["sha"]),
                        reverse=True):
            body = (c.get("body") or "").strip()
            if not body:
                continue
            out.append({"kind": "commit", "id": c["sha"][:8], "feature": feat_of.get(c["sha"][:8], ""),
                        "text": f'{c["subject"]}\n\n{body}'})
    facts = history._load_facts(project_dir)
    for p in sorted(facts.get("prs", []), key=lambda p: -p["number"]):
        body = (p.get("body") or "").strip()
        if body:
            out.append({"kind": "pr", "id": str(p["number"]), "feature": "",
                        "text": f'{p.get("title", "")}\n\n{body}'})
    return out


def propose(vault, target: str, srcs: list[dict], cap: int = DEFAULT_CAP, log=None) -> dict:
    """Run the pass; writes only decisions_candidates.json. Returns a result dict."""
    log = log or (lambda m: print(m, file=sys.stderr))
    vault = Path(vault)
    res = {"skipped": False, "reason": "", "added": [], "dropped": [], "calls": 0}
    if not llm.enabled():
        res.update(skipped=True, reason="LOOKOUT_LLM not set — decision pass skipped")
        log("decision_candidates: " + res["reason"])
        return res
    data = load(vault, target)
    seen_keys = {_key(c) for c in data["candidates"]}
    scanned = set(data["scanned"])
    pre = prefix(target)
    for s in srcs:
        tag = f'{s["kind"]}:{s["id"]}'
        if tag in scanned:
            continue
        if res["calls"] >= max(cap, 0):
            break
        res["calls"] += 1
        items = _parse(llm.ask(_prompt(s["kind"], s["id"], s["text"]), fallback="",
                               purpose="decision-candidates"))
        for it in items:
            quote = it.get("quote")
            if not _valid_quote(quote, s["text"]):
                res["dropped"].append({"source": tag, "reason": "quote not verbatim or too long"})
                log(f"decision_candidates: dropped proposal from {tag}: quote not verbatim/too long")
                continue
            cand = {"quote": " ".join(quote.split()),
                    "title": str(it.get("title") or "").strip(),
                    "source": {"kind": s["kind"], "id": s["id"]},
                    "feature": s["feature"], "status": "pending"}
            if _key(cand) in seen_keys:
                continue
            seen_keys.add(_key(cand))
            cand["id"] = f"{pre}D{_next_number(vault, target, data)}"
            data["candidates"].append(cand)
            res["added"].append(cand)
        scanned.add(tag)
    data["scanned"] = sorted(scanned)
    _save(vault, target, data)
    return res


def run(target: str, vault=None, cap: int = DEFAULT_CAP, log=None) -> dict:
    import derive
    vault = Path(vault) if vault else REPO_ROOT / "vault"
    if not llm.enabled():  # skip before touching git/disk
        return propose(vault, target, [], cap, log)
    srcs = sources(derive._target_local_path(target), vault / "projects" / target)
    return propose(vault, target, srcs, cap, log)


def append_decision(vault, target: str, did: str, title: str, quote: str,
                    feature: str | None, confirmed_from: str, supersedes: str | None = None) -> None:
    """Append one decision entry to the human-owned log (the single write path for confirm and wiki answers)."""
    lp = log_path(vault, target)
    old = lp.read_text(encoding="utf-8") if lp.is_file() else ""
    block = (f"## {did} — {title}\n\n> {quote}\n\n"
             + (f"feature: {feature}\n" if feature else "")
             + (f"supersedes: {supersedes}\n" if supersedes else "")
             + f"confirmed_from: {confirmed_from}\n")
    if old and not old.endswith("\n"):
        old += "\n"
    lp.parent.mkdir(parents=True, exist_ok=True)
    lp.write_text((old + "\n" if old.strip() else "# Decisions\n\n") + block, encoding="utf-8")


def answer_question(vault, target: str, feature: str, question: str, answer: str,
                    supersedes: str = "") -> str:
    """Record a wiki open question's answer as a decision and mark the question answered."""
    vault = Path(vault)
    one = lambda t: " ".join(str(t).split())  # noqa: E731
    question, answer, feature, supersedes = one(question), one(answer), one(feature), one(supersedes)
    if not question or not answer or not feature:
        raise CandidateError("question, answer and feature are required", 400)
    lp = log_path(vault, target)
    old = lp.read_text(encoding="utf-8") if lp.is_file() else ""
    if supersedes and not re.search(rf"^## {re.escape(supersedes)}\b", old, re.M):
        raise CandidateError(f"no decision {supersedes!r} to supersede", 400)
    data = load(vault, target)
    did = f"{prefix(target)}D{_next_number(vault, target, data)}"
    append_decision(vault, target, did, answer, question, feature, f"question {feature}",
                    supersedes or None)
    ap = answered_path(vault, target)
    try:
        ans = json.loads(ap.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        ans = []
    ans.append({"feature": feature, "question": question, "decision": did})
    ap.write_text(json.dumps(ans, indent=2) + "\n", encoding="utf-8")
    return did


def answered_path(vault, target: str) -> Path:
    return Path(vault) / "projects" / target / "questions_answered.json"


def answered_questions(vault, target: str, feature: str) -> set:
    try:
        ans = json.loads(answered_path(vault, target).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return set()
    return {" ".join(a["question"].split()) for a in ans
            if isinstance(a, dict) and a.get("feature") == feature}


def review(vault, target: str, cid: str, action: str) -> dict:
    """confirm (append to the decision log) or dismiss (remember) a pending candidate."""
    if action not in ("confirm", "dismiss"):
        raise CandidateError(f"unknown action {action!r}", 404)
    vault = Path(vault)
    data = load(vault, target)
    hit = next((c for c in data["candidates"] if c.get("id") == cid), None)
    if hit is None:
        raise CandidateError(f"no candidate {cid!r}", 404)
    if hit["status"] != "pending":
        raise CandidateError(f"candidate {cid} is already {hit['status']}", 409)
    if action == "confirm":
        lp = log_path(vault, target)
        old = lp.read_text(encoding="utf-8") if lp.is_file() else ""
        taken = {m.group(0) for m in re.finditer(rf"\b{prefix(target)}D\d+\b", old)}
        if hit["id"] in taken:  # human log grew since proposal
            hit["id"] = f"{prefix(target)}D{_next_number(vault, target, data)}"
        src = hit["source"]
        append_decision(vault, target, hit["id"], hit["title"] or hit["quote"], hit["quote"],
                        hit.get("feature"), f"{src['kind']} {src['id']}")
        hit["status"] = "confirmed"
    else:
        hit["status"] = "dismissed"
    _save(vault, target, data)
    return hit


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("target")
    ap.add_argument("--vault", default=str(REPO_ROOT / "vault"))
    ap.add_argument("--cap", type=int, default=DEFAULT_CAP)
    a = ap.parse_args(argv)
    res = run(a.target, a.vault, a.cap)
    print(f"decision_candidates: {len(res['added'])} proposed, {res['calls']} calls"
          + (f" ({res['reason']})" if res["skipped"] else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
