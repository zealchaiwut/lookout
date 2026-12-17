"""Jobs adapter: launchd plists, crontabs, scheduler registrations, CLI entry points."""
import ast
import os
import plistlib
import re
import shlex
from pathlib import Path

from extractors.base import Adapter
from extractors.profile import _SKIP_DIRS, is_skipped_dir

_CRON_NAMES = {"crontab", "cron"}
_CRON_SUFFIXES = (".cron", ".crontab")


def _walk(repo):
    for root, dirs, files in os.walk(repo):
        dirs[:] = sorted(d for d in dirs if not is_skipped_dir(d))
        for f in sorted(files):
            yield Path(root) / f


def _target(repo, command_tokens):
    """Resolve a command to a repo file (and ``::main``/module symbol when known)."""
    toks = list(command_tokens)
    for i, t in enumerate(toks):
        if t == "-m" and i + 1 < len(toks):
            rel = toks[i + 1].replace(".", "/")
            for cand in (rel + ".py", rel + "/__main__.py"):
                if (repo / cand).is_file():
                    return _symbol(repo, cand)
    for t in toks:
        t = t.strip("\"'")
        if not t.endswith(".py"):
            continue
        parts = Path(t).parts
        for i in range(len(parts)):  # strip leading dirs until it resolves in repo
            cand = "/".join(parts[i:])
            if cand and (repo / cand).is_file():
                return _symbol(repo, cand)
    return None


def _symbol(repo, rel):
    try:
        tree = ast.parse((repo / rel).read_text(errors="replace"))
        if any(isinstance(n, ast.FunctionDef) and n.name == "main" for n in tree.body):
            return f"{rel}::main"
    except (SyntaxError, ValueError, OSError):
        pass
    return rel


class JobsAdapter(Adapter):
    name = "jobs"

    def detect(self, repo_path):
        return True

    def extract(self, repo_path):
        repo = Path(repo_path)
        jobs = []
        for f in _walk(repo):
            rel = f.relative_to(repo).as_posix()
            try:
                if ".plist" in f.name:
                    jobs += self._plist(repo, f, rel)
                elif f.name in _CRON_NAMES or f.name.endswith(_CRON_SUFFIXES):
                    jobs += self._cron(repo, f, rel)
                elif f.suffix == ".py":
                    jobs += self._scheduler(f, rel)
                elif f.name == "pyproject.toml":
                    jobs += self._pyproject(f, rel)
                elif f.name == "package.json":
                    jobs += self._package_json(f, rel)
            except Exception:
                continue
        return {"jobs": jobs}

    def _plist(self, repo, f, rel):
        text = f.read_text(errors="replace")
        if "<plist" not in text:
            return []
        # templates carry __TOKENS__ and XML comments; plistlib copes with both
        data = plistlib.loads(text.encode())
        args = data.get("ProgramArguments") or (
            [data["Program"]] if data.get("Program") else [])
        toks = []
        for a in args:
            try:
                toks += shlex.split(a.replace("&&", " ; ")) if " " in a else [a]
            except ValueError:
                toks.append(a)
        sched = data.get("StartCalendarInterval") or data.get("StartInterval")
        if data.get("RunAtLoad") and not sched:
            sched = "RunAtLoad"
        return [{"kind": "launchd", "name": data.get("Label", f.stem), "file": rel,
                 "command": " ".join(args), "schedule": sched,
                 "target": _target(repo, toks)}]

    def _cron(self, repo, f, rel):
        out = []
        for n, line in enumerate(f.read_text(errors="replace").splitlines(), 1):
            line = line.strip()
            if not line or line.startswith("#") or re.match(r"^[A-Za-z_]+=", line):
                continue
            if line.startswith("@"):
                parts = line.split(None, 1)
                sched, cmd = parts[0], parts[1] if len(parts) > 1 else ""
            else:
                parts = line.split(None, 5)
                if len(parts) < 6:
                    continue
                sched, cmd = " ".join(parts[:5]), parts[5]
            try:
                toks = shlex.split(cmd)
            except ValueError:
                toks = cmd.split()
            out.append({"kind": "cron", "name": f"{rel}:{n}", "file": rel,
                        "command": cmd, "schedule": sched,
                        "target": _target(repo, toks)})
        return out

    def _scheduler(self, f, rel):
        text = f.read_text(errors="replace")
        if not re.search(r"apscheduler|schedule|scheduler|celery", text):
            return []
        try:
            tree = ast.parse(text)
        except (SyntaxError, ValueError):
            return []
        out = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                attr = node.func.attr
                if attr == "add_job" and node.args:
                    sym = self._name(node.args[0])
                    if sym:
                        out.append(self._sched_job(rel, node, sym, node.args[1:]
                                                   and node.args[1], node.keywords))
                elif attr == "do" and node.args:
                    sym = self._name(node.args[0])
                    if sym:
                        out.append(self._sched_job(rel, node, sym, None, []))
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for dec in node.decorator_list:
                    if (isinstance(dec, ast.Call) and isinstance(dec.func, ast.Attribute)
                            and dec.func.attr in ("scheduled_job", "periodic_task")):
                        out.append(self._sched_job(rel, dec, node.name, None, dec.keywords))
        return out

    @staticmethod
    def _name(n):
        if isinstance(n, ast.Name):
            return n.id
        if isinstance(n, ast.Attribute):
            return n.attr
        if isinstance(n, ast.Constant) and isinstance(n.value, str):
            return n.value
        return None

    @staticmethod
    def _sched_job(rel, node, sym, trigger, keywords):
        sched = {}
        if isinstance(trigger, ast.Constant):
            sched["trigger"] = trigger.value
        for kw in keywords:
            if kw.arg and isinstance(kw.value, ast.Constant):
                sched[kw.arg] = kw.value.value
        return {"kind": "scheduler", "name": sym, "file": rel,
                "command": f"{sym}()", "schedule": sched or None,
                "target": f"{rel}::{sym}", "line": node.lineno}

    def _pyproject(self, f, rel):
        out, inside = [], False
        for line in f.read_text(errors="replace").splitlines():
            s = line.strip()
            if s.startswith("["):
                inside = s in ("[project.scripts]", "[tool.poetry.scripts]")
                continue
            m = re.match(r'^([\w.-]+)\s*=\s*["\']([^"\']+)["\']', s)
            if inside and m:
                mod, _, func = m.group(2).partition(":")
                path = mod.replace(".", "/") + ".py"
                out.append({"kind": "cli", "name": m.group(1), "file": rel,
                            "command": m.group(1), "schedule": None,
                            "target": f"{path}::{func}" if func else path})
        return out

    def _package_json(self, f, rel):
        import json
        data = json.loads(f.read_text(errors="replace"))
        bins = data.get("bin")
        if isinstance(bins, str):
            bins = {data.get("name", f.parent.name): bins}
        return [{"kind": "cli", "name": k, "file": rel, "command": k,
                 "schedule": None, "target": v} for k, v in (bins or {}).items()]
