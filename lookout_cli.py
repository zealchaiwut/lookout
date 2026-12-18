"""lookout_cli: `lookout mcp install` and `lookout ask ...`. Thin text layer over lookout_query;
the same functions the MCP tools call, for scripts and Commander. Read-only: it prints, never installs."""
import shlex
import sys
from pathlib import Path

import lookout_mcp
import lookout_query as q

REPO_ROOT = Path(__file__).resolve().parent
ASK_USAGE = ("usage: lookout ask find <project> <text>\n"
             "       lookout ask context <project> <feature> [--budget N]\n"
             "       lookout ask impact <project> <target> [--budget N]\n"
             "       lookout ask trace <project> <symptom> [--budget N]\n"
             "       lookout ask decisions <project> <topic> [--budget N]\n"
             "       lookout ask for-text <project> [FILE|-] [--budget N]   (issue body from FILE or stdin)")
FOR_TEXT_CHARS = 2000  # an issue body is matched on its opening, not every word


def snippet() -> str:
    return ("## Lookout (code knowledge base)\n"
            "Lookout holds an indexed map of this repo's features, files:lines, decisions and history.\n"
            "- Before planning or fixing, call `find_feature`, then `feature_context` for the match.\n"
            "- Before editing a file, call `impact` with the file path.\n"
            "- After committing, call `refresh` so the index matches the new code.\n"
            "Answers cite file:line and the commit they were built from; anything marked "
            "\"not confirmed\" is a suggestion, not a feature.\n")


def hook(project: str, repo: Path = REPO_ROOT) -> str:
    return ("#!/bin/sh\n"
            "# .git/hooks/post-commit: re-index Lookout in the background after each commit\n"
            f"({shlex.quote(str(repo / 'bin' / 'lookout'))} resync --fast {shlex.quote(project)} "
            ">/dev/null 2>&1 &)\n"
            "exit 0\n")


def install_text(project: str, repo: Path = REPO_ROOT, vault=None) -> str:
    """Everything `mcp install` prints. Raises KeyError for an unknown project."""
    if not (q._project_dir(project, vault)).is_dir():
        raise KeyError(project)
    py = repo / ".venv-mcp" / "bin" / "python"
    cmd = f"claude mcp add lookout -- {shlex.quote(str(py))} {shlex.quote(str(repo / 'lookout_mcp.py'))}"
    return (f"# 1. Register the server (run once, from any directory; needs the venv in docs/mcp.md)\n{cmd}\n\n"
            f"# 2. Add to the CLAUDE.md of {project}\n{snippet()}\n"
            f"# 3. Optional: .git/hooks/post-commit in the {project} repo (chmod +x)\n{hook(project, repo)}")


def _pop_budget(args: list):
    if "--budget" in args:
        i = args.index("--budget")
        try:
            n = int(args[i + 1])
        except (IndexError, ValueError):
            raise ValueError("--budget needs a number")
        del args[i:i + 2]
        return n
    return None


def for_text(project: str, text: str, budget=None) -> str:
    """find_feature on an issue body, then the context pack of the best confirmed match."""
    found = q.find_feature(project, text[:FOR_TEXT_CHARS])
    out = lookout_mcp._text(found)
    top = next((m for m in found.get("matches", []) if not m.get("note")), None)
    if not top:
        return out
    kw = {"budget": budget} if budget else {}
    return f"{out}\n\n{lookout_mcp._text(q.feature_context(project, top['id'], **kw))}"


def ask(args: list) -> int:
    args = list(args)
    try:
        budget = _pop_budget(args)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if len(args) < 2:
        print(ASK_USAGE, file=sys.stderr)
        return 2
    sub, project, rest = args[0], args[1], args[2:]
    kw = {"budget": budget} if budget else {}
    try:
        if sub == "for-text":
            src = rest[0] if rest else "-"
            text = sys.stdin.read() if src == "-" else Path(src).read_text(encoding="utf-8")
            out = for_text(project, text, budget)
        elif sub in ("find", "context", "impact", "trace", "decisions") and rest:
            arg = " ".join(rest)
            fn = {"find": lambda: q.find_feature(project, arg),
                  "context": lambda: q.feature_context(project, arg, **kw),
                  "impact": lambda: q.impact(project, arg, **kw),
                  "trace": lambda: q.trace(project, arg, **kw),
                  "decisions": lambda: q.decisions(project, arg, **kw)}[sub]
            r = fn()
            if isinstance(r, dict) and r.get("error"):
                print(f"error: {r['error']}", file=sys.stderr)
                return 1
            out = lookout_mcp._text(r)
        else:
            print(ASK_USAGE, file=sys.stderr)
            return 2
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(out)
    return 0


def main(argv: list) -> int:
    if argv[:2] == ["mcp", "install"] and len(argv) == 3:
        try:
            print(install_text(argv[2]), end="")
        except KeyError:
            print(f"error: unknown project {argv[2]!r}. Known: "
                  f"{', '.join(p['id'] if isinstance(p, dict) else str(p) for p in q.list_projects().get('projects', []))}",
                  file=sys.stderr)
            return 1
        return 0
    if argv[:1] == ["ask"]:
        return ask(argv[1:])
    print("usage: lookout mcp install <project>\n" + ASK_USAGE, file=sys.stderr)
    return 2
