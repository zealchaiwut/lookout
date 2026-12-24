# Lookout MCP: Claude Code setup

Lookout answers "which feature is this, what does it touch, why was it built this way" from the
vault, so Claude Code asks it first instead of reading 20 files. Answers cite `file:line` and the
commit they were built from; anything marked "not confirmed" is a suggestion, not a feature.

## 1. Install the MCP SDK (venv only, never system-wide)

    cd ~/dev/lookout/coder        # or wherever lookout lives
    python3.12 -m venv .venv-mcp
    .venv-mcp/bin/pip install -r requirements-mcp.txt

The requirements file pins `mcp<2` (mcp 2.x removed `mcp.server.fastmcp`, which
`lookout_mcp.py` imports) and includes `pyyaml` (needed by `feature_catalog`).

## 2. Print the setup for a project

    bin/lookout mcp install perf-coach

It prints three things and installs nothing:

1. the exact `claude mcp add lookout -- <venv python> <repo>/lookout_mcp.py` command;
2. a CLAUDE.md snippet for the target repo;
3. an optional git `post-commit` hook that runs `lookout resync --fast <project>` in the background.

Run the `claude mcp add` command once. Paste the snippet into the target repo's CLAUDE.md. Install the
hook (optional) by saving it as `.git/hooks/post-commit` in the target repo and running `chmod +x` on it.

## 3. Use it

In Claude Code, in the target repo, `/mcp` lists the `lookout` server and its tools:
`list_projects`, `find_feature`, `feature_context`, `impact`, `trace`, `decisions`, `refresh`.
The snippet tells Claude: before planning or fixing, call `find_feature` then `feature_context`;
before editing a file, call `impact`; after committing, call `refresh`.

## CLI (scripts and Commander)

The same functions, no MCP SDK needed:

    bin/lookout ask find <project> <text>
    bin/lookout ask context <project> <feature> [--budget N]
    bin/lookout ask impact <project> <file|symbol|route|table> [--budget N]
    bin/lookout ask trace <project> <symptom> [--budget N]
    bin/lookout ask decisions <project> <topic> [--budget N]
    bin/lookout ask for-text <project> [FILE|-]       # issue body: find_feature, then the top pack

`--budget` is a token budget (characters / 4). Exit codes: 0 ok, 1 unknown project/target or I/O error,
2 bad usage.

## Checks

    .venv-mcp/bin/python scripts/mcp_smoke.py

## Newcomer test (#286)
`scripts/newcomer_eval.py <commander|perf-coach|viral-radar>` hands a fresh `claude-ica` agent a temp
folder holding only that project's rendered Lookout pages (never the source), asks the 10 questions in
`docs/newcomer_eval/<project>.json`, scores the answers against the checked `expect` terms and appends
`{date, score, out_of, pages_opened, unanswered}` to `vault/newcomer-eval/<project>.json`.
Hand-run only, one agent at a time; it prints the expected number of model calls (1) and asks first.
Build the site first (`--site DIR`, default `site/`). `--from-recorded FILE` scores a saved
stream-json transcript with no model call. Record the three baselines before Sprint 43 starts.
