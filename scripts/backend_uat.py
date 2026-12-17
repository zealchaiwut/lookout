#!/usr/bin/env python3
"""Backend UAT harness (issue #143): run the LLM stages per backend, report metrics.

For each backend (cli, api) and each target, runs the capability-description
stage and the assessment pass against a throwaway copy of the vault with an
empty cache, then prints a markdown table: calls, failures, median/worst
latency, 404s, size-guard skips. Never touches the real vault or cache.

    LOOKOUT_CLAUDE_BIN=claude-ica python scripts/backend_uat.py --backends cli
    python scripts/backend_uat.py --backends api        # needs the ICA key env var
"""
from __future__ import annotations

import argparse
import contextlib
import io
import os
import shutil
import statistics
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

import llm  # noqa: E402

DEFAULT_TARGETS = ("perf-coach", "commander")


def measure(backend: str, targets, work: Path) -> dict:
    """Run both stages for `backend`; return metrics + outputs."""
    import assessment_pass
    import capability_card

    os.environ["LOOKOUT_LLM"] = "1"
    os.environ["LOOKOUT_LLM_BACKEND"] = backend
    vault = work / backend / "vault"
    shutil.copytree(REPO / "vault", vault, ignore=shutil.ignore_patterns(".llm-cache", ".git"))
    cache = work / backend / "cache"
    llm.DEFAULT_CACHE_DIR = cache  # empty cache per backend

    for k in ("hits", "misses", "calls", "failures", "skipped"):
        llm.STATS[k] = 0
    llm.STATS["by_backend"] = {}
    latencies: list[float] = []
    log = io.StringIO()
    orig = llm._attempt

    def timed(*a, **kw):
        t0 = time.monotonic()
        try:
            return orig(*a, **kw)
        finally:
            latencies.append(time.monotonic() - t0)

    llm._attempt = timed
    outputs: dict[str, str] = {}
    try:
        with contextlib.redirect_stderr(log):
            for t in targets:
                path = capability_card.generate_capability_card(target=t, vault_dir=vault)
                outputs[f"capability:{t}"] = capability_card._extract_what_it_is(path.read_text())
            with contextlib.redirect_stdout(io.StringIO()):
                done = assessment_pass.run_assessment_pass(vault / "ideas", vault)
            for p in done[:3]:
                outputs[f"assessment:{p.name}"] = p.read_text()
    finally:
        llm._attempt = orig
    text = log.getvalue()
    return {
        "backend": backend,
        "calls": llm.STATS["calls"],
        "failures": llm.STATS["failures"],
        "median_s": round(statistics.median(latencies), 2) if latencies else 0.0,
        "worst_s": round(max(latencies), 2) if latencies else 0.0,
        "http_404": text.count("HTTP 404"),
        "size_guard_skips": text.count("exceeds") + text.count("too large"),
        "outputs": outputs,
        "log": text,
    }


def table(results) -> str:
    cols = ("calls", "failures", "median_s", "worst_s", "http_404", "size_guard_skips")
    lines = ["| backend | " + " | ".join(cols) + " |", "|---" * (len(cols) + 1) + "|"]
    for r in results:
        lines.append(f"| {r['backend']} | " + " | ".join(str(r[c]) for c in cols) + " |")
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--backends", default="cli,api")
    ap.add_argument("--targets", default=",".join(DEFAULT_TARGETS))
    args = ap.parse_args()
    targets = [t for t in args.targets.split(",") if t]
    results = []
    with tempfile.TemporaryDirectory() as tmp:
        for b in [b for b in args.backends.split(",") if b]:
            results.append(measure(b, targets, Path(tmp)))
        print(table(results))
        for r in results:
            print(f"\n## {r['backend']} outputs")
            for k, v in r["outputs"].items():
                print(f"### {k}\n{v[:600]}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
