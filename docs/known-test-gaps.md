# Known test gaps

Tests that skip because they depend on state outside this repo. Tracked under issue #244.

| Test | Skips when | Why |
|---|---|---|
| `tests/test_uat_ideas_pipeline__28.py::test_at_least_one_uat_idea_is_promoted` | No UAT idea in `vault/ideas/` has `status: promoted` | Promotion is a manual operator step (it links real GitHub issues); the vault is machine generated and must not be hand-edited. Run the test after promoting one. |
| `tests/test_126__wiki_sections.py::test_126__tunable_values_match_source` | `LOOKOUT_CHECK_PERF_DRIFT` is unset | Compares the committed perf-coach wiki with a live `~/dev/perf-coach/uat` checkout, which moves independently (`TAPER_MAX_FORM_FACTOR` is now at line 245, the wiki says 241). Regenerating the wiki with `wiki_sections.py` also changes its API rows, which `test_126__committed_wiki_has_required_content` pins, so the wiki needs a deliberate refresh. Set the variable to check drift. |
