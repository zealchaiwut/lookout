# Sprint-41: Lookout MCP, a second brain for Claude Code (17 Dec 2026)

Issues #269–#276 (F1–F8), created in backlog. Not dispatched yet.

Goal: Claude Code (and later Commander agents) ask Lookout first instead of reading 20 files. Read-only toward code and the vault, except the fast resync in F5. Everything reuses what the vault already holds: features.yaml, features/*.json graphs, the code index, wiki, decisions.md, findings, questions.json, history.

Rules for every ticket:
- One query module serves the MCP server, the CLI and later the website. No logic in the MCP layer.
- Answers cite file:line and the commit they were built from.
- Unconfirmed suggestions are labelled "not confirmed" and never presented as features.
- Output stays within a token budget (characters / 4).
- Standard library only, except the optional MCP extra in F6.
- Verify on the Mac mini against the real vault on perf-coach (activity-sync-and-reconcile, race-finish-estimate, training-load), with scripts/mcp_smoke.py from F6 on, and finally in a Claude Code session in ~/dev/perf-coach.

| # | Ticket | Depends on |
|---|---|---|
| #269 | F1 lookout_query.py and find_feature | none |
| #270 | F2 feature_context pack within a token budget | #269 |
| #271 | F3 impact reverse index (impact.json) | #269 |
| #272 | F4 trace and decisions | #269 |
| #273 | F5 freshness and resync --fast | #270 |
| #274 | F6 stdio MCP server, tools, wiki resources, mcp_smoke.py | #270–#273 |
| #275 | F7 lookout mcp install, CLAUDE.md snippet, lookout ask CLI, docs/mcp.md | #274 |
| #276 | F8 eval harness (scripts/mcp_eval.md) | #275 |

The full text of each feature (F1–F8) is in the issue bodies.
