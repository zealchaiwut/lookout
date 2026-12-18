# sprint-41 changelog

Shipped on the sprint branch: #269, #270, #271, #272, #273, #274. #275 and #276 were in the dispatch but are not on the branch, so they are not documented here.

- #269: `lookout_query.py` with `find_feature(project, text)`: ranked matches over label, id, summary, entry points, symbols, wiki and evidence. Unconfirmed suggestions carry a "not confirmed" note.
- #270: `feature_context(project, feature, budget)` returns a markdown pack cut to a token budget (characters / 4), citing `file:line` and the commit.
- #271: Impact reverse index from file, symbol, route or table to features (`build_impact`, `write_impact`, `impact`), with nearest-match suggestions.
- #272: `trace(project, symptom)` and `decisions(project, topic)`.
- #273: Freshness: cited files changed since the graph's commit are flagged stale. `resync --fast` (`resync.run_fast`) re-stamps graphs whose cited code still verifies, no LLM.
- #274: `lookout_mcp.py` stdio MCP server (tools: `list_projects`, `find_feature`, `feature_context`, `impact`, `trace`, `decisions`, `refresh`; wiki pages as resources) and `scripts/mcp_smoke.py`. Optional SDK in `requirements-mcp.txt`, installed in a venv.
- Tests: `tests/test_269__find_feature.py` through `test_274__mcp_server.py`. Fixtures only, no live HTTP, no LLM calls.
