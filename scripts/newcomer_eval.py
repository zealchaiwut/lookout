"""Newcomer test: does Lookout explain a project to someone who has only its pages?
Hand-run, one agent at a time. Gives a fresh claude-ica agent a temp dir holding ONLY the
project's rendered Lookout pages (never the source), asks the 10 questions in
docs/newcomer_eval/<project>.json, scores each answer, and appends one record per run
(score, pages opened, unanswered questions) to vault/newcomer-eval/<project>.json.
Usage: python scripts/newcomer_eval.py PROJECT [--site DIR] [--vault DIR] [--bin claude-ica]
           [--from-recorded FILE] [--yes] [--date YYYY-MM-DD]
--from-recorded scores a saved agent transcript (stream-json) with NO model call (tests use it).
Standard library only."""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
QDIR = ROOT / "docs" / "newcomer_eval"
PROJECTS = sorted(p.stem for p in QDIR.glob("*.json"))
MODEL_CALLS = 1  # one agent run answers all questions in a single session
GIVE_UP = re.compile(r"\b(unanswered|not answerable|cannot find|can't find|not stated|not on (the|any) page)", re.I)


def load_questions(project):
    data = json.loads((QDIR / f"{project}.json").read_text())
    return data["questions"]


def prompt_for(questions):
    lines = ["You are new to a software project. You may only read the files in the current directory: "
             "they are the project's pages from Lookout. You have no access to its source code.",
             "Answer each question from those pages only. If the pages do not answer it, write UNANSWERED.",
             'Reply with one JSON object mapping question id to answer text, e.g. {"1": "...", "2": "UNANSWERED"}.', ""]
    lines += [f"{q['id']}. {q['question']}" for q in questions]
    return "\n".join(lines)


def parse_answers(text):
    """Last JSON object in the text -> {id: answer}. Anything unparsable gives {}."""
    for m in reversed(list(re.finditer(r"\{.*?\}(?=\s*(?:```|$))", text or "", re.S))):
        try:
            d = json.loads(m.group(0))
        except ValueError:
            continue
        if isinstance(d, dict):
            return {str(k): str(v) for k, v in d.items()}
    try:
        d = json.loads(text)
        return {str(k): str(v) for k, v in d.items()} if isinstance(d, dict) else {}
    except (ValueError, AttributeError):
        return {}


def score(questions, answers):
    """-> (score, unanswered ids). A question counts when answered and its checked answer matches."""
    got, unanswered = 0, []
    for q in questions:
        a = answers.get(str(q["id"]), "").strip()
        if not a or a.upper().startswith("UNANSWERED") or GIVE_UP.search(a) and len(a) < 40:
            unanswered.append(q["id"])
            continue
        low = a.lower()
        # An expected item may be a list: any one of those wordings is enough.
        hit = [any(w.lower() in low for w in ([e] if isinstance(e, str) else e)) for e in q.get("expect", [])]
        ok = True if not hit else (any(hit) if q.get("match") == "any" else all(hit))
        got += ok
    return got, unanswered


def parse_stream(raw, root=None):
    """stream-json transcript -> (final answer text, sorted pages opened)."""
    pages, final = set(), ""
    for line in raw.splitlines():
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        if not isinstance(ev, dict):
            continue
        if ev.get("type") == "result" and isinstance(ev.get("result"), str):
            final = ev["result"]
        msg = ev.get("message")
        for c in (msg.get("content") if isinstance(msg, dict) else None) or []:
            if isinstance(c, dict) and c.get("type") == "tool_use" and c.get("name") == "Read":
                p = (c.get("input") or {}).get("file_path")
                if p:
                    pages.add(os.path.relpath(p, root) if root else
                              os.path.basename(os.path.dirname(p)) + "/" + os.path.basename(p))
    return final, sorted(pages)


def copy_pages(site, project, dest):
    src = Path(site) / project
    if not src.is_dir():
        raise SystemExit(f"no rendered pages at {src}; build the site first")
    for f in src.rglob("*.html"):
        t = dest / f.relative_to(src)
        t.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(f, t)


def run_agent(binary, prompt, workdir):
    r = subprocess.run([binary, "-p", prompt, "--output-format", "stream-json", "--verbose",
                        "--tools", "Read,Glob,Grep", "--allowedTools", "Read,Glob,Grep"], cwd=workdir, capture_output=True, text=True, timeout=900)
    if r.returncode != 0:
        raise SystemExit(f"agent failed: {(r.stderr or '').strip()[-200:]}")
    return r.stdout


def record(vault, project, day, qs, got, unanswered, pages):
    dest = Path(vault) / "newcomer-eval" / f"{project}.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    runs = json.loads(dest.read_text()) if dest.exists() else []
    runs.append({"date": day, "score": got, "out_of": len(qs), "pages_opened": pages, "unanswered": unanswered})
    dest.write_text(json.dumps(runs, indent=1) + "\n")
    return dest


def main(argv=None):
    a = argparse.ArgumentParser()
    a.add_argument("project", choices=PROJECTS)
    a.add_argument("--site", default=os.environ.get("LOOKOUT_SITE") or str(ROOT / "site"))
    a.add_argument("--vault", default=os.environ.get("LOOKOUT_VAULT") or str(ROOT / "vault"))
    a.add_argument("--bin", default="claude-ica")
    a.add_argument("--from-recorded")
    a.add_argument("--yes", action="store_true", help="skip the confirmation prompt")
    a.add_argument("--date", default=date.today().isoformat())
    n = a.parse_args(argv)
    qs = load_questions(n.project)
    if n.from_recorded:
        print("Expected model calls: 0 (scoring a recorded transcript)")
        raw, root = Path(n.from_recorded).read_text(), None
    else:
        print(f"Expected model calls: {MODEL_CALLS} (one {n.bin} session answering {len(qs)} questions)")
        if not n.yes and input("Run it? [y/N] ").strip().lower() != "y":
            return 1
        with tempfile.TemporaryDirectory() as tmp:
            copy_pages(n.site, n.project, Path(tmp))
            raw, root = run_agent(n.bin, prompt_for(qs), tmp), os.path.realpath(tmp)
    final, pages = parse_stream(raw, root)
    got, unanswered = score(qs, parse_answers(final))
    dest = record(n.vault, n.project, n.date, qs, got, unanswered, pages)
    print(f"{n.project}: {got}/{len(qs)}; pages opened {len(pages)}; unanswered {unanswered or 'none'}")
    print(dest)
    return 0


if __name__ == "__main__":
    sys.exit(main())
