# LK-12: our code index against three open source code graph tools

Run 2026-12-24 for issue #291. Nothing here is added to the pipeline; LK-13 adopts a tool if the owner decides to.

## Recommendation: keep ours. Do not replace it.

Our index scored the best of the four (12 of 20 questions answered exactly, nothing wrong), and it is the smallest (2 to 9 MB), fastest on viral-radar, and needs nothing installed. Two things are worth acting on:

1. **Wrapper calls are a real gap in ours, as suspected.** Pages that build a URL from a variable (`api + '/screen'`, `apiFetch(...)`) link to no route (Q01, Q02, Q03). codebase-memory-mcp resolved two of those three (Q01, Q03). Fix our extractor first (it is a regex, not a limit of the approach).
2. **If we want a second source, take codebase-memory-mcp for page-to-route only.** It is the only tool that links pages to routes at all. Cost: 42 to 214 MB per project, 9 to 37 s, a local daemon and a UI on 127.0.0.1:9749. It was weak on callers and impact (it missed 11 of 19 impact files), so do not use it for those.

code-review-graph matched ours on callers and impact and found the same route handlers, so it adds nothing we lack, for 26 to 60 times the disk. graphify scored lowest (4 of 20): no route or table nodes, and it missed every import of `snapshot_cache`.

**Nobody links a function to its table** (Q09 to Q12, 0 of 4 for all four tools). The tables only appear inside SQL strings or ORM models. If we want that, we build it ourselves.

## Scores

20 questions, 4 per kind, across commander (3), perf-coach (5) and viral-radar (12). Each answer was checked by hand against the source (grep and `ast`), never taken from a tool. `r w m` = right, wrong, missing items.

| Tool | commander | perf-coach | viral-radar | All (exact) |
|---|---|---|---|---|
| ours | 3/3 · 11r 0w 0m | 3/5 · 10r 0w 2m | 6/12 · 12r 0w 6m | **12/20** · 33r 0w 8m |
| code-review-graph | 2/3 · 10r 0w 1m | 3/5 · 10r 0w 2m | 6/12 · 12r 0w 6m | 11/20 · 32r 0w 9m |
| codebase-memory-mcp | 1/3 · 2r 0w 9m | 3/5 · 10r 0w 2m | 5/12 · 10r 0w 8m | 9/20 · 22r 0w 19m |
| graphify | 0/3 · 0r 0w 11m | 1/5 · 9r 1w 3m | 3/12 · 8r 0w 10m | 4/20 · 17r 1w 24m |

| Tool | page to route | route to function | function to table | callers | impact |
|---|---|---|---|---|---|
| ours | 1/4 | 4/4 | 0/4 | 3/4 | 4/4 |
| code-review-graph | 0/4 | 4/4 | 0/4 | 3/4 | 4/4 |
| codebase-memory-mcp | 2/4 | 4/4 | 0/4 | 2/4 | 1/4 |
| graphify | 0/4 | 0/4 | 0/4 | 1/4 | 3/4 |

Misses worth knowing: Q16 is a call made by reference (`_call(ib.list_items, ...)`); ours and code-review-graph miss it, codebase-memory-mcp finds it. graphify's one wrong item (Q15) attaches a call to a file node instead of the calling function.

## Run facts

Times are commander / perf-coach / viral-radar on one Intel Mac, one run each.

| Tool (pinned) | Licence | Run time (s) | Disk (MB) | Export format | Needs a model |
|---|---|---|---|---|---|
| ours (develop) | n/a | 32 / 68 / 4 | 5 / 9 / 2 | code_index.json | no |
| codebase-memory-mcp v0.13.0 | MIT | 28 / 37 / 9 | 151 / 214 / 42 | SQLite in `~/.cache`; read through its CLI or MCP | no |
| code-review-graph 2.4.0.1 | MIT | 65 / 93 / 17 | 298 / 350 / 53 | SQLite `graph.db` inside the repo | no (embeddings optional) |
| graphify 0.9.133 | Apache-2.0 | 82 / 126 / 24 | 116 / 153 / 27 | `graph.json`, html, GraphML, Cypher | not for `update`; yes for docs and images |

## How it was run

- Pinned: codebase-memory-mcp v0.13.0 (release binary, sha256 matched `checksums.txt`), `code-review-graph==2.4.0.1`, `graphifyy==0.9.133`, each in its own venv or folder under `/tmp/lk12`.
- Targets: local clones of each UAT checkout's `develop` (commander 7b76bbcc, perf-coach 78552815, viral-radar e64ec3d). Project working folders were never written.
- Sandbox: `sandbox-exec` with all network denied, no write access outside `/tmp/lk12`, reads of `~/.ssh`, `~/.config`, `~/.aws`, `~/.claude` and `~/.gnupg` denied, and an empty environment (`env -i`, throwaway `HOME`). No secrets were reachable.
- **Network and telemetry: none observed.** All three indexed with the network denied (loopback was allowed because codebase-memory-mcp starts a local daemon; it needs `chmod` on a socket folder under `/tmp`). Static reading: graphify's query log is off unless enabled; code-review-graph uses `urllib` only in its optional embedding providers; codebase-memory-mcp has its own `update` command, which was not run. We did not capture packets, so "none observed" means the runs worked offline, not a proof that nothing is ever sent.
- No model was called and no GitHub or HTTP request was made by the tests.

## Limits

20 questions is a small sample and I wrote the answer key (one error in it, Q16, was found and fixed while scoring). 12 of the 20 are on viral-radar. One run each, so times are indicative. Re-record with `scripts/compare_code_graph_tools.py collect`; re-score offline with `scripts/compare_code_graph_tools.py score`.
