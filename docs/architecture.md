# Architecture

System map for lookout: the major components, how they talk to each other,
and where data lives. The documentor maintains the auto-managed region below;
discuss changes with it via the documentor command.

> **Run order, stage inputs and outputs, and what is deliberately not wired live
> in [pipeline.md](pipeline.md).** Read that first. This file covers layout and
> boundaries; pipeline.md covers execution.

## Layers

| Layer | Where | Role |
|---|---|---|
| Registry | `targets.yaml` | The only place a target is defined. Schema frozen by `contract_version`; see [hermes-contract.md](hermes-contract.md). |
| Collection | `gather.py`, `collectors/` | Reads the outside world, writes evidence. The only layer that touches a network or another repository. |
| Evidence | `vault/projects/<t>/raw/<ts>/` | Immutable per-run JSON. Sole source of truth for machine notes (`vault/agents.md`). Gitignored but force-added, so it is committed. |
| Derivation | `derive.py` + the stage modules | Reads evidence, writes notes. Never reaches the network. |
| Notes | `vault/` | What a human or agent reads. Machine-owned and human-owned files are separated by sentinel comments. |
| Validation | `.claude/skills/lookout/scripts/lint.py` | Ten check families over the whole vault. Gates the commit. |
| Model access | `llm.py` | The single gate for any LLM call. `claude -p` only. See [llm-usage.md](llm-usage.md). |

## Boundaries

**Nothing below the collection layer reaches the network.** A derive stage that
needs external data is a design error — the collector should have captured it.
`_collect_endpoints` parses documented tables rather than calling a target's API
for exactly this reason.

**Nothing writes outside this repository.** `vault/agents.md` states the
read-only invariant: no tool here may modify a target project, GitHub, Notion,
or the journal repo. `scripts/publish_digest.py` is the one Notion writer and is
deliberately outside the automatic path.

**Machine notes are regenerated, human notes are preserved.** Every generator
that touches a mixed file extracts the human region first and re-injects it
verbatim: `## Notes for AI` in capability cards, the Pipelines section of
`map.md`, the human section of an atlas index, the freeform top of an idea note.

## Module layout

Flat: every stage module is a single file at the repository root, standard
library plus `requests`/`pyyaml` only. `bin/lookout` is the CLI front door;
`all_runner.py` is the fleet sweep; `derive.py` sequences the derive stages.
Per-module API reference lives in `SKILL.md`.

<!-- Anything above this line is hand-maintained. -->

<!-- AUTO:architecture START -->
<!-- The documentor manages everything between these markers. Do not edit by hand. -->

## Feature graph subsystem (sprint-15)

Three new files form the feature-graph verification subsystem:

| File | Role |
|---|---|
| `schemas/feature_graph.schema.json` | JSON Schema draft-07 for feature graph documents. Defines `schema_version`, `target`, `slug`, `title`, `entry_points`, `nodes` (typed: ui/api/python/llm/db/job/external), and `edges`. Enforces that `llm` nodes carry an `llm` object (model, provider, prompt_file, output_schema, guardrail) and non-`llm` nodes must not. |
| `verify_graph.py` | Verifies every claim in a feature graph against the actual source tree: node files exist, symbols are defined (Python via `ast`, others via regex), line ranges are inside the file, every edge references a known node, every `prompt_file` exists. `verify_graph(graph, source_root, *, commit_sha=None)` reads from the filesystem when `commit_sha` is `None` (testable without git) or uses `git-show` at a given SHA. CLI exits 1 on any failure and prints a per-node report. |
| `features_index.py` | Derive stage 10 (per-target). Walks `vault/projects/<target>/features/*.json`, runs `verify_graph` on each, and writes `features/index.json` with per-feature metadata: `slug`, `title`, `node_count`, `llm_node_count`, `verified`, `traced_at`, `stale`. Stale = `commit_sha` is >30 commits behind target HEAD. |

**Lint integration:** `.claude/skills/lookout/scripts/lint.py` gains two new check families that read `features/index.json`:
- `check_features_verified` — an **error** for any unverified feature graph (names the slug)
- `check_features_stale` — a **warning** for graphs whose `commit_sha` is more than 30 commits behind HEAD

**Data flow:** `features_index` is wired as step 10 in `derive.derive_target`, running after `spec_workspace`. Projects with no feature graphs produce an empty index and are silently skipped by both lint checks.

**Fixtures:** `tests/fixtures/feature-graph/` holds two hand-written graphs used by the test suite: `perf-coach-coaching-session.json` (api → llm → db) and `viral-radar-digest-send.json` (job → python → external). Both validate against the schema.

**Documentation:** `docs/feature-graph.md` is the field-reference and worked-example guide for authors writing new feature graphs.

<!-- AUTO:architecture END -->
