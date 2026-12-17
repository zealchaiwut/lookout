# Changelog

Per-sprint changelog for lookout. Entries are written by the documentor when a
sprint finishes. Dated per-sprint files live under [docs/changelog/](docs/changelog/).

## Unreleased

- Lookout MCP (sprint-41): `lookout_query.py` read-only query module with
  `find_feature` (#269), `feature_context` within a token budget (#270), an impact
  reverse index (#271), `trace` and `decisions` (#272), freshness of cited files and
  `resync --fast` (#273), and a stdio MCP server with `scripts/mcp_smoke.py` (#274).
  Changelog: [docs/changelog/sprint-41.md](docs/changelog/sprint-41.md).

- Review queue, Map and Trace (sprint-39): Features review queue becomes one
  grouped list with filter, chips and keyboard keys (#247), bulk actions through
  `POST /features/<target>/batch` with one undo (#248) and one set of counts
  (#249); wiki topics move to the left nav with draft pages for doc topics
  (#251); Map and Trace get a shared pan and zoom viewer (#253), Map draws each
  feature whole with collapsible service boxes (#254), and Trace gets a call tree
  beside the diagram (#255). Changelog:
  [docs/changelog/sprint-39.md](docs/changelog/sprint-39.md).

- Resync guard, nightly push, green suite, browser smoke (sprint-38): resync
  pulls only on a clean snapshot branch (#242); opt-in `LOOKOUT_NIGHTLY_PUSH`
  and an ahead-of-origin report (#243); suite green with documented skips
  (#244); render caches cleared per site build, literal contradiction verify and
  path-derived Trace project (#245); `scripts/browser_smoke.py` Playwright check
  of the Map and system diagram (#246). Changelog:
  [docs/changelog/sprint-38.md](docs/changelog/sprint-38.md).

- Map and diagram cards (sprint-36): `map_layout.py` layers the feature Map by
  call depth with one lane per edge and full labels, checked by
  `geometry_lint.py` (#213); Diagrams card thumbnails are scaled real diagrams
  and the System card is always present (#214); screen cards come from the
  screens map and `screen_views`, and Screens shows setup steps when nothing is
  captured (#215). Changelog: [docs/changelog/sprint-36.md](docs/changelog/sprint-36.md).

- Site UI rework (sprint-35): wiki list in the sidebar with "Not written yet"
  and a localhost-only "Write it" action (`POST /wiki/<project>/<feature>/write`,
  `resync.write_wiki`) plus Suggested topics (#208); Findings script fix and
  stacked cards below 900 px (#209); Trace symptom-first index, per-feature page,
  more readable diagram and collapsed text list (#210); full-width and phone
  layouts, Resync panel backdrop, title, close and focus trap (#211); project
  home shows the last change from the newest commit, drops the Situation link and
  moves Recent changes and Data sources to the right column (#212). Changelog:
  [docs/changelog/sprint-35.md](docs/changelog/sprint-35.md).

- Site crawler (sprint-34): `scripts/uat_crawl.py` adds static checks (links,
  fragments, header, cross-project links, tabs, size, placeholders) and optional
  Playwright browser checks at 1440 and 390 px, and writes a report to
  `vault/inbox/site-crawl-<date>.md` (#206). Changelog:
  [docs/changelog/sprint-34.md](docs/changelog/sprint-34.md).

- Screenshots (sprint-32): `capture.py` shoots a target's routes at desktop and
  phone sizes (#184) with a token or saved-session UAT login, `bin/lookout login
  <project>` (#185) and before/after change detection (#186); `screens_page.py`
  adds the Screens page (#187); latest shots appear on the other pages and in
  Start here (#188). Needs `requirements-capture.txt`. Changelog:
  [docs/changelog/sprint-32.md](docs/changelog/sprint-32.md).

- Wiki layout and open questions (sprint-31): `wiki_page.py` rebuilt to the
  `Wiki.dc.html` layout (#182); open questions can be answered from the wiki page
  via `POST /questions/<project>/answer`, which records a decision and marks the
  question answered (#183). Changelog: [docs/changelog/sprint-31.md](docs/changelog/sprint-31.md).

- Diagrams section (sprint-29): `diagrams_index.py` adds a Diagrams index page
  with filter chips; missing diagrams show as a card with a localhost-only
  "build one" action (`POST /build/diagram/...`); `system_diagram.py` draws a
  per-project System diagram; `map_view.py` gets a feature picker, runtime
  columns and a selection panel. Changelog:
  [docs/changelog/sprint-29.md](docs/changelog/sprint-29.md).

- Diagrams and views (sprint-22): `diagram_render.py` renders feature graphs
  as inline SVG with a geometry lint; `screen_diagrams.py` draws page -> API ->
  table diagrams per screen sub-view; `map_view.py` adds a one-feature-at-a-time
  Map page; `trace_view.py` adds Trace (symptom search) and Findings pages.
  All work with JS off. Changelog: [docs/changelog/sprint-22.md](docs/changelog/sprint-22.md).

- Logic wiki (sprint-21): per-feature wiki pages built by `wiki_sections.py`
  (deterministic), `wiki_narrative.py` (verified LLM calculation steps) and
  `wiki_drift.py` (stale docs + contradiction candidates), rendered by
  `wiki_page.py` with history/decisions and step/filter interactions. UAT on
  three perf-coach features. See [docs/wiki.md](docs/wiki.md) and
  [docs/changelog/sprint-21.md](docs/changelog/sprint-21.md).

- History and decision candidates (sprint-20): `gather.py` collects sprint /
  issue / PR facts (`facts.json`); `history.py` builds project, feature and
  node timelines with supersedes links (`history.json`);
  `decision_candidates.py <target> [--cap N]` asks the LLM (only when
  `LOOKOUT_LLM` is set) for decisions explicit in commit/PR text and writes
  `decisions_candidates.json`. Quotes must appear verbatim and be under 30
  words. Candidates never touch the human-owned `decisions.md` until
  confirmed (`POST /decisions/<target>/confirm`, localhost only, appends with a
  `confirmed_from:` line); dismissed candidates are never re-proposed.
  Changelog: [docs/changelog/sprint-20.md](docs/changelog/sprint-20.md).

- Feature graphs (sprint-19): `trace_graph.py` LLM-traces a feature from its
  catalog entry points into `vault/projects/<target>/features/<id>.json`;
  `--all-stale` batch mode retraces stale features and regenerates atlas notes
  from the graphs; `classify_graph.py` deterministically assigns runtimes and
  llm/db node types; oversized seed files are sliced to entry-point functions.
  Five perf-coach graphs traced as UAT. See [docs/feature-graph.md](docs/feature-graph.md).

- Site cleanup: drop `spec-view` stub; hide `spec/` and `decisions/` pack
  files from the project sidebar; remove Spec Hub Plan pane and PRODUCT
  milestones table (stale vs GitHub — rejoin later). API map + capability
  Read surfaces grouped by path category; atlas/handler sparsity explained.

- Decision Hub (`decisions-view.md`): human ADR-lite files under
  `decisions/` joined to GitHub issue/PR/sprint status from the snapshot,
  with three timelines (decided / issue created / implemented). CLI:
  `lookout decide`. Sample viral-radar decisions VR-D1 / VR-D2.

- Spec Hub (`spec.md`): Product · Requirements · Design · API · Plan with
  status chrome, TOC anchors, palette swatches on the site. Thin `spec-view`
  is a redirect stub. Discovery points at the Hub instead of dumping jobs.

- `lookout promote-spec <target>` copies an approved Spec pack into the target
  clone (PRODUCT/DESIGN/SCHEMA/api.yaml) and flips status to `promoted`.
  Supports `--dry-run`.

- Spec CLI: `lookout spec validate|submit|approve <target>` mock-validates
  OpenAPI (+ optional `mock/*.json`) and flips `draft`→`in-review`→`approved`
  after validation passes.

- Spec workspace under `vault/projects/<target>/spec/` with `status.yaml`
  lifecycle (`draft` → `in-review` → `approved` → `promoted`). Derive stage
  `spec_workspace` mirrors missing pack files from the clone without
  overwriting vault copies.

- Prefer `api.yaml` / `openapi.yaml` for endpoint collection; Markdown tables
  remain the fallback. Draft viral-radar OpenAPI lives at
  `vault/projects/viral-radar/spec/api.yaml` (promote into the clone to flip API ✓).

- Spec pack completeness: gather writes `spec.json`; discovery/situation show
  the PRODUCT · DESIGN · SCHEMA · API · docs badge (`docs/hermes-contract.md` §1b).

- Spec pack completeness (SDD): gather writes `spec.json` for PRODUCT / DESIGN /
  SCHEMA / API / docs presence; situation and discovery show a completeness badge.
  See `docs/hermes-contract.md` §1b.

- Seed atlas features from `PRODUCT.md` (core concepts, jobs, milestones) when
  a target has no README Features section; prefer the local clone over GitHub.
- Prefer a feature-named source file when the matching test walks the whole app
  past the diagram file limit (unlocks niche-recipe / wave-signal traces).
- Seeded viral-radar atlas from PRODUCT.md + code-aligned human features;
  coverage 0% → 48% (11 of 23 traced).

- #99: Stop inventing vault wikilinks from doc paths, and record consecutive
  `--all` failures in `vault/sweep-status.md` so a dropped target is visible
  without reading the log.

- Render Read surfaces as a 3-column table (API name, API, example → documented response).
- Per-project `flow.md` (lifecycle from `docs/workflow.md`, sitemap from atlas + docs) and `changelog.md` (merged PRs joined to atlas issues).
- Ideas ledger shows which project an idea belongs to; sidebar groups Ideas and Journal under Fleet.
- `serve_site.py` serves the HTML site with Resync all / Resync this project.

- Wire the derive pipeline into `bin/lookout` and `lookout --all` (`derive.py`).
  Previously both ran gather → lint → commit only, so no `situation.md`,
  `capability.md`, `drift.md`, or `todo-view.md` was ever produced by a run.
- Add `llm.py`, the single gate for model calls. `claude -p` only
  (subscription-funded), cached by prompt hash, deterministic fallback on any
  failure, off unless `LOOKOUT_LLM=1`. See `docs/llm-usage.md`.
- Collect `endpoints.json` in `gather.py`. It was read by `capability_card.py`
  but written by nothing, so Read surfaces was always empty and `vault/map.md`
  could never hold an edge.
- Fix `atlas_seed.py`: the README Features section ended at the first `###`, and
  only bold-bullet feature lists were recognised. asset-studio seeded 0 features
  and now seeds 28.
- Exclude volatile host telemetry from the `situation.md` manifest diff — every
  run reported `health.uptime_seconds` and friends as changes.
- Populate "What to do next" from open GitHub issues and the brief keys the live
  Commander payload actually uses; it was empty for every target.
- Preserve an enriched capability description across deterministic runs.
- Remove six pytest leftover targets from `targets.yaml`; `--all` iterated them
  nightly against pytest tmp paths. Fix `viral-radar`'s `local:` path — it is a
  flat-layout project with no `uat/` subclone, so every local collector was
  recording `absent`.
- Read brief item labels through a key-priority list. Commander suggestions are
  dicts keyed `text` and sprint lookahead entries are keyed `label`; the previous
  `str(item)` fallback wrote Python dict reprs into `situation.md` and failed
  vault lint on all four non-asset-studio targets.
- Only wikilink next-items derived from doc paths. Issue titles, suggestions,
  and sprint labels name no vault page and render as plain text.
- Recognise the `| **Feature** | … |` README table form in `atlas_seed`;
  commander seeded 0 features and now seeds 38.
- Make the launchd plists machine-independent. They hardcoded
  `/Users/zeal-server/dev/lookout/.commander/runtime/worktree-pool/slot-0` — a
  specific user and a transient Commander worktree slot — so the nightly job
  could not run on any other machine. They are now templates rendered by
  `scripts/install.sh`, which also gained `--with-digest` and `--uninstall`.
- Set PATH explicitly in the launchd jobs. launchd's default
  `/usr/bin:/bin:/usr/sbin:/sbin` has no `gh` and no `claude`, so a sweep
  collected zero GitHub issues and silently skipped every LLM call while still
  reporting success for all five targets.
- Record a `github` source entry in `manifest.json`. `gather()` discarded
  `_collect_gh`'s result, so that failure left no trace anywhere.
- New docs: `docs/pipeline.md` (stage table and run order), `docs/llm-usage.md`.
  `PRODUCT.md`, `DESIGN.md`, `docs/architecture.md`, and `README.md` rewritten
  from scaffold placeholders.

## sprint-14.1

- #89: Fix atlas_trace: entry-point discovery, per-feature tracing, and issue filtering
- #90: Render mermaid flowcharts to inline SVG at generate time
- #91: Show note ownership badge and link to source in the generated site
- #92: Fix three readability issues in the generated site

## sprint-7

- #29: Add lookout --all nightly runner with launchd scheduling
- #30: Build Notion weekly digest publisher script
- #31: Build vault inbox capture and promote command
- #32: Define and ship the Hermes reader contract

## sprint-6

- #24: Define idea note conventions and regenerate ledger
- #25: Add assessment pass to SKILL.md idea pipeline
- #26: Track shipped status via linked GitHub issue closure
- #27: Enrich todo-view.md with effort and blocked-by annotations

## sprint-5

- #19: Register three repos and harden collectors for missing files
- #20: Generate cross-project capability map in SKILL.md
- #21: Implement pack.py for lookout pack command
- #22: Add discuss pack command to pack.py
- #23: M5: Full vault lint pass and UAT sign-off

## sprint-4

- #15: Add atlas seeding bootstrap step to SKILL.md
- #17: Add staleness detection, trace cap, and lint path check
- #18: UAT M4: Seed and verify top five perf-coach feature diagrams

## sprint-3

- #10: Implement lookout skill synthesis contract and situation generator
- #11: Add drift detection and todo view generation to SKILL.md
- #12: Add journal cross-links and capability card to SKILL.md
- #13: Add question generation and decision read-back to SKILL.md
- #14: E2E UAT: validate perf-coach across two consecutive runs

## sprint-2

- #5: Implement gather.py snapshot core with commander collectors
- #6: Add gh, git, and docs-manifest local collectors to gather.py
- #8: Add journal delta collector for target mentions
- #9: Wire gather into lookout run wrapper with degradation

## sprint-1

- #1: Scaffold lookout repo structure per DESIGN.md §1
- #3: Add lint.py skeleton with wikilink and index checks
- #4: Add run wrapper script and project README
