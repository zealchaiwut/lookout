# sprint-15 changelog

- #102: Feature graph JSON schema (`schemas/feature_graph.schema.json`), field reference docs (`docs/feature-graph.md`), and two hand-written fixture graphs under `tests/fixtures/feature-graph/`
- #103: `verify_graph.py` — node/edge/symbol evidence verifier; CLI and public `verify_graph()` API
- #104: `features_index.py` derive stage (step 10): indexes every vault feature graph, marks stale and unverified entries, writes `features/index.json`; two new lint families (`check_features_verified` error, `check_features_stale` warning)
