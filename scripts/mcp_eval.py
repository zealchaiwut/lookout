"""Eval harness: compare Claude Code sessions with and without the Lookout MCP.
Reads session logs (JSONL) for tokens, minutes and files opened before the first edit,
and writes vault/inbox/mcp-eval-<date>.md.
Usage: python scripts/mcp_eval.py TASK_ID --with LOG --without LOG
           [--with-correct yes|no] [--without-correct yes|no] [--vault DIR] [--date YYYY-MM-DD]
Log: ~/.claude/projects/<project-slug>/<session>.jsonl. Standard library only."""
import argparse
import json
import os
import sys
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

TASKS = {
    "plan-1": ("plan", "Plan a change to race-finish-estimate so it accounts for training-load."),
    "fix-1": ("fix", "Fix a defect in activity-sync-and-reconcile (pick a real open finding)."),
    "fix-2": ("fix", "Fix a defect in training-load (pick a real open finding)."),
    "question-1": ("question", "Which files and symbols does race-finish-estimate read and write?"),
    "question-2": ("question", "Why was activity-sync-and-reconcile built the way it is? Cite decisions."),
}
READ_TOOLS = {"Read", "Grep", "Glob", "NotebookRead"}
EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}


def _ts(s):
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00"))
    except (AttributeError, ValueError):
        return None


def parse_session(path):
    """-> dict(tokens, minutes, files_before_edit, mcp_calls). Missing log gives None."""
    p = Path(path)
    if not p.is_file():
        return None
    tokens, times, files, mcp, edited = 0, [], set(), 0, False
    for line in p.read_text(errors="replace").splitlines():
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        if not isinstance(ev, dict):
            continue
        t = _ts(ev.get("timestamp"))
        if t:
            times.append(t)
        msg = ev.get("message")
        if not isinstance(msg, dict):
            continue
        u = msg.get("usage")
        if isinstance(u, dict):
            tokens += sum(int(u.get(k) or 0) for k in (
                "input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
        content = msg.get("content")
        for c in content if isinstance(content, list) else []:
            if not isinstance(c, dict) or c.get("type") != "tool_use":
                continue
            name, inp = c.get("name", ""), c.get("input") or {}
            if name.startswith("mcp__lookout"):
                mcp += 1
            elif name in EDIT_TOOLS:
                edited = True
            elif name in READ_TOOLS and not edited:
                files.add(inp.get("file_path") or inp.get("path") or inp.get("pattern") or name)
    minutes = round((max(times) - min(times)).total_seconds() / 60, 1) if len(times) > 1 else None
    return {"tokens": tokens, "minutes": minutes, "files_before_edit": len(files), "mcp_calls": mcp}


def _cell(m, key):
    return "n/a" if m is None or m.get(key) is None else str(m[key])


def render(task_id, with_m, without_m, with_ok, without_ok, day):
    kind, prompt = TASKS[task_id]
    rows = [("tokens", "tokens"), ("minutes", "minutes"), ("files opened before first edit", "files_before_edit")]
    out = [f"# Lookout MCP eval — {day}", "", f"Task `{task_id}` ({kind}): {prompt}", "",
           "| metric | with MCP | without MCP |", "|---|---|---|"]
    out += [f"| {label} | {_cell(with_m, k)} | {_cell(without_m, k)} |" for label, k in rows]
    out += [f"| Lookout MCP calls | {_cell(with_m, 'mcp_calls')} | {_cell(without_m, 'mcp_calls')} |",
            f"| answer/fix right | {with_ok or 'unjudged'} | {without_ok or 'unjudged'} |", ""]
    return "\n".join(out)


def main(argv=None):
    a = argparse.ArgumentParser()
    a.add_argument("task", choices=sorted(TASKS))
    a.add_argument("--with", dest="with_log", required=True)
    a.add_argument("--without", dest="without_log", required=True)
    a.add_argument("--with-correct", choices=["yes", "no"])
    a.add_argument("--without-correct", choices=["yes", "no"])
    a.add_argument("--vault", default=os.environ.get("LOOKOUT_VAULT") or str(ROOT / "vault"))
    a.add_argument("--date", default=date.today().isoformat())
    n = a.parse_args(argv)
    w, wo = parse_session(n.with_log), parse_session(n.without_log)
    if w is None and wo is None:
        print("no readable session logs", file=sys.stderr)
        return 1
    dest = Path(n.vault) / "inbox" / f"mcp-eval-{n.date}.md"
    dest.parent.mkdir(parents=True, exist_ok=True)
    text = render(n.task, w, wo, n.with_correct, n.without_correct, n.date)
    if dest.exists():  # several tasks per day: append, don't clobber
        text = dest.read_text().rstrip() + "\n\n" + text.split("\n", 2)[2]
    dest.write_text(text)
    print(dest)
    return 0


if __name__ == "__main__":
    sys.exit(main())
