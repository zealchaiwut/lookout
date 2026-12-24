#!/usr/bin/env python3
"""LK-12: score four code indexes on 20 checked questions.

Tools compared: our own extractors (extractors/), codebase-memory-mcp,
code-review-graph and graphify. Nothing here is wired into the pipeline.

Two modes:

  score   (default) read tests/fixtures/lk12/questions.json and
          recorded_results.json and print the comparison. Pure JSON in, text
          out: no network, no GitHub, no model, no tool installed.

  collect re-record recorded_results.json from the four tools' local stores
          after a manual run in a sandbox (see docs/research/
          lk-12-code-graph-tool-comparison.md). It only opens local files
          (JSON and SQLite) and imports no network module.

Answers are sets of strings. Routes fold {param} segments to {}; functions are
"relative/file.py::name"; tables are bare names; files are relative paths.
Test files are dropped from every answer, because the questions ask about
production code.
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FIXTURES = HERE.parent / "tests" / "fixtures" / "lk12"
TOOLS = ["ours", "codebase-memory-mcp", "code-review-graph", "graphify"]
TYPES = ["page_to_route", "route_to_function", "function_to_table", "callers", "impact"]


# ---------------------------------------------------------------- scoring

def norm_route(p: str) -> str:
    """Fold {param}, :param and ${expr} segments to {} and drop a query string."""
    p = (p or "").split("?", 1)[0]
    return re.sub(r"\$\{[^}]*\}|\{[^}]*\}|:[A-Za-z_]\w*", "{}", p)


def is_test_path(rel: str) -> bool:
    parts = rel.split("/")
    return "tests" in parts[:-1] or parts[-1].startswith("test_") or parts[-1].endswith("_test.py")


def score_question(q: dict, answer) -> dict:
    """right / wrong / missing for one question.

    right   = expected items the tool returned (an accepted alias counts)
    wrong   = returned items that are not expected
    missing = expected items the tool did not return
    """
    expected = list(q["expected"])
    alias = {}
    for item, alts in (q.get("accept") or {}).items():
        for a in alts:
            alias[a] = item
    got = {alias.get(a, a) for a in (answer or [])}
    right = [e for e in expected if e in got]
    wrong = sorted(got - set(expected))
    missing = [e for e in expected if e not in got]
    return {"right": len(right), "wrong": len(wrong), "missing": len(missing),
            "exact": not wrong and not missing, "wrong_items": wrong, "missing_items": missing}


def score_all(questions: dict, recorded: dict) -> dict:
    """{tool: {question_id: score_question(...)}} for every recorded tool."""
    out = {}
    for tool, answers in recorded["answers"].items():
        out[tool] = {q["id"]: score_question(q, answers.get(q["id"])) for q in questions["questions"]}
    return out


def totals(questions: dict, scored: dict, tool: str, by: str, key: str) -> dict:
    t = {"right": 0, "wrong": 0, "missing": 0, "exact": 0, "questions": 0}
    for q in questions["questions"]:
        if q[by] != key:
            continue
        s = scored[tool][q["id"]]
        t["questions"] += 1
        for f in ("right", "wrong", "missing"):
            t[f] += s[f]
        t["exact"] += 1 if s["exact"] else 0
    return t


def render(questions: dict, recorded: dict) -> str:
    scored = score_all(questions, recorded)
    tools = [t for t in TOOLS if t in scored]
    projects = list(questions["projects"])
    lines = ["# LK-12 scores (right / wrong / missing items; exact = questions answered with nothing wrong or missing)", ""]
    lines += ["## By project", "", "| Tool | " + " | ".join(projects) + " | All |", "|---|" + "---|" * (len(projects) + 1)]
    for t in tools:
        cells, all_ = [], {"right": 0, "wrong": 0, "missing": 0, "exact": 0, "questions": 0}
        for p in projects:
            x = totals(questions, scored, t, "project", p)
            for f in all_:
                all_[f] += x[f]
            cells.append(f"{x['exact']}/{x['questions']} exact · {x['right']}r {x['wrong']}w {x['missing']}m")
        cells.append(f"{all_['exact']}/{all_['questions']} exact · {all_['right']}r {all_['wrong']}w {all_['missing']}m")
        lines.append(f"| {t} | " + " | ".join(cells) + " |")
    lines += ["", "## By question type", "", "| Tool | " + " | ".join(TYPES) + " |", "|---|" + "---|" * len(TYPES)]
    for t in tools:
        cells = []
        for ty in TYPES:
            x = totals(questions, scored, t, "type", ty)
            cells.append(f"{x['exact']}/{x['questions']} exact · {x['right']}r {x['wrong']}w {x['missing']}m")
        lines.append(f"| {t} | " + " | ".join(cells) + " |")
    lines += ["", "## Run facts", "",
              "| Tool | Version | Run time (s) c / p / v | Disk (MB) c / p / v | Export format | Needs a model | Network seen |",
              "|---|---|---|---|---|---|---|"]
    for t in tools:
        m = recorded["tools"][t]
        secs = " / ".join(str(m["run_seconds"][p]) for p in projects)
        mb = " / ".join(str(round(m["disk_bytes"][p] / 1e6)) for p in projects)
        lines.append(f"| {t} | {m['version']} | {secs} | {mb} | {m['export_format']} | {m['needs_model']} | {m['network']} |")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------- collect

def _load_ours(work: Path, project: str) -> dict:
    return json.loads((work / "out" / f"ours-{project}.json").read_text())


def _split(subject: str):
    f, _, fn = subject.partition("::")
    return f, fn


def ours(work: Path, q: dict) -> list:
    idx, py = _load_ours(work, q["project"]), None
    py = idx.get("python") or {}
    f, fn = _split(q["subject"])
    t = q["type"]
    if t == "page_to_route":
        out = set()
        for s in idx.get("screens", []):
            for c in s.get("api_calls", []):
                if c.get("file") == f and (not fn or c.get("function") == fn):
                    out.add(norm_route((c.get("route") or {}).get("path") or c["path"]))
        return sorted(out)
    if t == "route_to_function":
        return sorted({f"{r['file']}::{r['handler']}" for r in py.get("routes", [])
                       if norm_route(r["path"]) == q["subject"]})
    if t == "function_to_table":  # LK-13: links from SQL strings and ORM models
        return sorted({l["table"] for l in py.get("table_links", []) if l["function"] == q["subject"]})
    mods = py.get("modules", {})
    if t == "callers":
        out = set()
        for rel, m in mods.items():
            if is_test_path(rel):
                continue
            for c in m.get("calls", []):
                if c.get("resolved") == q["subject"]:
                    enc = [x for x in m.get("functions", []) if x["line"] <= c["line"] <= x["end_line"]]
                    if enc:
                        out.add(f"{rel}::{enc[-1]['name']}")
            for c in m.get("refs", []):  # LK-13: a function passed as a value is a caller too
                if c.get("resolved") == q["subject"]:
                    enc = [x for x in m.get("functions", []) if x["line"] <= c["line"] <= x["end_line"]]
                    if enc:
                        out.add(f"{rel}::{enc[-1]['name']}")
        return sorted(out)
    out = set()  # impact: files with a call resolved into the subject file
    for rel, m in mods.items():
        if rel != q["subject"] and not is_test_path(rel):
            if any((c.get("resolved") or "").startswith(q["subject"] + "::") for c in m.get("calls", [])):
                out.add(rel)
    return sorted(out)


def cbm(work: Path, q: dict) -> list:
    db = sqlite3.connect(work / "home" / ".cache" / "codebase-memory-mcp"
                         / f"private-tmp-lk12-src-{q['project']}.db")
    f, fn = _split(q["subject"])
    t = q["type"]
    rows = lambda sql, *a: db.execute(sql, a).fetchall()  # noqa: E731
    if t == "page_to_route":
        sql = ("select t.name from edges e join nodes s on s.id=e.source_id join nodes t on t.id=e.target_id "
               "where e.type='HTTP_CALLS' and t.label='Route' and s.file_path=?" + (" and s.name=?" if fn else ""))
        return sorted({norm_route(r[0]) for r in rows(sql, *([f, fn] if fn else [f]))})
    if t == "route_to_function":
        sql = ("select s.file_path, s.name, t.name from edges e join nodes s on s.id=e.source_id "
               "join nodes t on t.id=e.target_id where e.type='HANDLES' and t.label='Route'")
        return sorted({f"{r[0]}::{r[1]}" for r in rows(sql) if norm_route(r[2]) == q["subject"]})
    if t == "function_to_table":
        return []  # no table nodes in this index (labels: Function, Route, Variable, ...)
    if t == "callers":
        sql = ("select s.file_path, s.name from edges e join nodes s on s.id=e.source_id join nodes t on t.id=e.target_id "
               "where e.type in ('CALLS','CALL_REFERENCE') and t.file_path=? and t.name=?")
        return sorted({f"{a}::{b}" for a, b in rows(sql, f, fn) if not is_test_path(a)})
    sql = ("select distinct s.file_path from edges e join nodes s on s.id=e.source_id join nodes t on t.id=e.target_id "
           "where e.type in ('IMPORTS','CALLS','CALL_REFERENCE') and t.file_path=? and s.file_path<>?")
    return sorted(r[0] for r in rows(sql, f, f) if not is_test_path(r[0]))


def crg(work: Path, q: dict) -> list:
    root = f"/private/tmp/lk12/src/{q['project']}/"
    db = sqlite3.connect(work / "src" / q["project"] / ".code-review-graph" / "graph.db")
    f, fn = _split(q["subject"])
    t = q["type"]
    rel = lambda qn: qn.removeprefix(root)  # noqa: E731
    if t == "page_to_route":
        return []  # no route nodes and no page-to-route edges
    if t == "route_to_function":
        out = set()
        for qn, extra in db.execute("select qualified_name, extra from nodes where kind='Function' and extra like '%decorators%'"):
            try:
                decs = json.loads(extra).get("decorators", [])
            except (TypeError, ValueError):
                continue
            for dec in decs:
                m = re.search(r"""\(\s*['"](/[^'"]*)['"]""", dec)
                if m and norm_route(m.group(1)) == q["subject"]:
                    out.add(rel(qn))
        return sorted(out)
    if t == "function_to_table":
        return []
    if t == "callers":
        tgt = root + q["subject"]
        rows = db.execute("select source_qualified from edges where kind='CALLS' and target_qualified=?", (tgt,))
        return sorted({rel(r[0]) for r in rows if not is_test_path(rel(r[0]).split("::")[0])})
    tgt = root + q["subject"]
    rows = db.execute("select distinct file_path from edges where target_qualified like ? and kind in "
                      "('IMPORTS_FROM','CALLS','REFERENCES')", (tgt + "%",))
    return sorted(rel(r[0]) for r in rows if rel(r[0]) != q["subject"] and not is_test_path(rel(r[0])))


def gfy(work: Path, q: dict) -> list:
    g = json.loads((work / "src" / q["project"] / "graphify-out" / "graph.json").read_text())
    pre = f"src/{q['project']}/"
    byid = {n["id"]: n for n in g["nodes"]}
    src = lambda n: (n.get("source_file") or "").removeprefix(pre)  # noqa: E731
    f, fn = _split(q["subject"])
    t = q["type"]
    if t in ("page_to_route", "route_to_function", "function_to_table"):
        return []  # no route or table nodes in graph.json
    inside = {i for i, n in byid.items() if src(n) == f and (t == "impact" or n["label"].rstrip("()") == fn)}
    out = set()
    for e in g["links"]:
        if e["target"] in inside and e["relation"] in ("calls", "imports", "imports_from", "indirect_call"):
            s = byid.get(e["source"])
            if not s or is_test_path(src(s)) or src(s) == f:
                continue
            out.add(src(s) if t == "impact" else f"{src(s)}::{s['label'].rstrip('()')}")
    return sorted(out)


COLLECT = {"ours": ours, "codebase-memory-mcp": cbm, "code-review-graph": crg, "graphify": gfy}


def collect(work: Path, meta: dict, questions: dict) -> dict:
    answers = {t: {q["id"]: fn(work, q) for q in questions["questions"]} for t, fn in COLLECT.items()}
    return {"_about": "Recorded by scripts/compare_code_graph_tools.py collect from sandboxed runs on 2026-12-24.",
            "tools": meta, "answers": answers}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("mode", nargs="?", default="score", choices=["score", "collect"])
    ap.add_argument("--questions", default=str(FIXTURES / "questions.json"))
    ap.add_argument("--recorded", default=str(FIXTURES / "recorded_results.json"))
    ap.add_argument("--work", default="/tmp/lk12")
    ap.add_argument("--meta", help="JSON of per-tool run facts (collect only)")
    a = ap.parse_args(argv)
    questions = json.loads(Path(a.questions).read_text())
    if a.mode == "collect":
        meta = json.loads(Path(a.meta).read_text())
        Path(a.recorded).write_text(json.dumps(collect(Path(a.work), meta, questions), indent=1, ensure_ascii=False) + "\n")
        print(f"wrote {a.recorded}")
        return 0
    print(render(questions, json.loads(Path(a.recorded).read_text())), end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
