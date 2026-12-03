# Feature Graph

A feature graph is a structured JSON document that maps one feature's execution path: which code units are involved, how they connect, and which runtimes they run on.  One file per feature lives at:

```
vault/projects/<target>/features/<slug>.json
```

The schema is at `schemas/feature_graph.schema.json`.

---

## Top-level fields

| Field | Type | Description |
|---|---|---|
| `schema_version` | string | Schema version (`"1"`) |
| `target` | string | Key from `targets.yaml` (e.g. `"perf-coach"`) |
| `slug` | string | Kebab-case feature slug, matches the filename |
| `title` | string | Human-readable feature title |
| `summary` | string | One-paragraph description |
| `traced_at` | string (ISO 8601) | When the graph was traced |
| `commit_sha` | string | Git commit the trace was produced from |
| `entry_points` | string[] | Node IDs that are external entry points |
| `nodes` | Node[] | All code units in this feature |
| `edges` | Edge[] | Directed connections between nodes |
| `open_questions` | string[] | Unanswered questions for future investigation |

---

## Node fields

| Field | Type | Required | Description |
|---|---|---|---|
| `id` | string | yes | Unique identifier within this graph |
| `type` | enum | yes | One of `ui`, `api`, `python`, `llm`, `db`, `job`, `external` |
| `title` | string | yes | Short human label |
| `runtime` | string | yes | Free-text label matching a key in the target's `runtimes` map (e.g. `browser`, `render`, `neon`, `mac-mini`, `external`) |
| `file` | string | no | Repo-relative path to the source file |
| `symbol` | string | no | Fully-qualified symbol name |
| `line_start` | integer | no | 1-indexed start line in `file` |
| `line_end` | integer | no | 1-indexed end line in `file` |
| `reads` | string[] | no | Data stores this node reads from |
| `writes` | string[] | no | Data stores this node writes to |
| `summary` | string | yes | One-sentence description |
| `llm` | object | **when `type` is `llm`** | LLM configuration (see below) |

### `llm` object (required on `type: "llm"` nodes only)

| Field | Type | Required | Description |
|---|---|---|---|
| `model` | string | yes | Model identifier, e.g. `"claude-haiku-4-5"` |
| `provider` | string | yes | Provider, e.g. `"anthropic"`, `"openai"` |
| `prompt_file` | string | no | Relative path to the prompt template |
| `output_schema` | string | no | Pydantic model or schema name used to validate LLM output |
| `guardrail` | string | no | Description of output safety / quality guardrail |

---

## Edge fields

| Field | Type | Description |
|---|---|---|
| `from` | string | Source node ID |
| `to` | string | Destination node ID |
| `kind` | enum | One of `calls`, `reads`, `writes`, `triggers`, `renders` |

---

## `runtimes` map in `targets.yaml`

Each target may declare a `runtimes` map.  The keys are the free-text labels used in node `runtime` fields; values are human descriptions.

```yaml
targets:
  perf-coach:
    commander_slug: perf-coach
    github: zealchaiwut/perf-coach
    local: ~/dev/perf-coach/uat
    runtimes:
      render: "Render.com web service"
      neon: "Neon serverless Postgres"
      mac-mini: "Local Mac Mini (launchd jobs)"
      external: "Third-party service called over HTTP"
```

Keys that look like path patterns (contain `/`, `*` or `.`) map a glob to a runtime label, e.g. `"backend/**": render`. The first matching pattern wins and overrides the LLM's label (see `classify_graph.py`).

The `runtimes` map is optional — targets without it are still valid.

---

## Worked example: Coaching Session Recommendation

This example traces the `coaching-session` feature in `perf-coach`.  The full file lives at `tests/fixtures/feature-graph/perf-coach-coaching-session.json`.

```json
{
  "schema_version": "1",
  "target": "perf-coach",
  "slug": "coaching-session",
  "title": "Coaching Session Recommendation",
  "summary": "Accepts a completed training session, runs it through an LLM coaching model to generate a personalised recommendation, persists the recommendation to the database, and returns it to the mobile client.",
  "traced_at": "2026-11-29T10:00:00Z",
  "commit_sha": "abc1234567890abcdef1234567890abcdef123456",
  "entry_points": ["api_post_session"],
  "nodes": [
    {
      "id": "api_post_session",
      "type": "api",
      "title": "POST /api/sessions",
      "runtime": "render",
      "file": "routes/sessions.py",
      "symbol": "routes.sessions.create_session",
      "line_start": 42,
      "line_end": 68,
      "reads": [],
      "writes": ["sessions_table"],
      "summary": "Receives a completed session payload from the mobile client, validates it, and kicks off the coaching pipeline."
    },
    {
      "id": "coaching_llm",
      "type": "llm",
      "title": "Coaching Recommendation LLM",
      "runtime": "render",
      "file": "services/coaching.py",
      "symbol": "services.coaching.generate_recommendation",
      "line_start": 15,
      "line_end": 55,
      "reads": ["sessions_table", "athlete_profile_table"],
      "writes": [],
      "summary": "Calls the LLM with a structured prompt about the session and athlete history to produce a JSON coaching recommendation.",
      "llm": {
        "model": "claude-haiku-4-5",
        "provider": "anthropic",
        "prompt_file": "prompts/coaching_recommendation.txt",
        "output_schema": "models.CoachingRecommendation",
        "guardrail": "Output is validated against CoachingRecommendation schema; empty or malformed responses are retried once then logged as errors."
      }
    },
    {
      "id": "db_save_recommendation",
      "type": "db",
      "title": "Save Recommendation",
      "runtime": "neon",
      "file": "models/recommendations.py",
      "symbol": "models.recommendations.Recommendation.save",
      "line_start": 88,
      "line_end": 102,
      "reads": [],
      "writes": ["recommendations_table"],
      "summary": "Persists the LLM-generated recommendation to the Neon Postgres recommendations table."
    }
  ],
  "edges": [
    {"from": "api_post_session", "to": "coaching_llm", "kind": "calls"},
    {"from": "coaching_llm", "to": "db_save_recommendation", "kind": "triggers"}
  ],
  "open_questions": [
    "Should the LLM be called asynchronously so the API can return a 202 and poll?",
    "What is the retry strategy when the LLM returns a malformed schema?"
  ]
}
```

### What the graph shows

```
[api_post_session] --calls--> [coaching_llm] --triggers--> [db_save_recommendation]
  runtime: render                runtime: render              runtime: neon
  type: api                      type: llm                    type: db
```

The entry point is the REST endpoint.  It calls an LLM node — which **must** carry an `llm` object because its `type` is `"llm"`.  The LLM result then triggers a database write on a different runtime (`neon`).

---

## Validation

Validate a graph file with:

```bash
python3 - <<'EOF'
import json, jsonschema, pathlib

schema = json.loads(pathlib.Path("schemas/feature_graph.schema.json").read_text())
graph  = json.loads(pathlib.Path("vault/projects/perf-coach/features/coaching-session.json").read_text())
jsonschema.validate(graph, schema)
print("valid")
EOF
```

### Common validation errors

| Error | Cause |
|---|---|
| `'llm' is a required property` | A node with `"type": "llm"` is missing its `llm` object |
| `'llm' should not be valid` | A non-LLM node includes an `llm` object |
| `'<field>' is a required property` | A required top-level or node field is absent |
| `'<value>' is not one of [...]` | An enum field (`type`, `kind`) has an unrecognised value |


---

## Producing graphs

- `python3 trace_graph.py <target> <feature-id>` seeds from the catalog entry points, walks the code index's resolved calls, and asks the LLM (`LOOKOUT_LLM=1`; no-op otherwise) for a graph. The reply is checked by `verify_graph`; on failure it gets one retry, then `features/<id>.trace-failed.json` records the reason. Oversized seed files are sliced to the entry-point functions (focused slicing) so they fit `--budget`.
- `python3 trace_graph.py <target> --all-stale [--batch-size N]` traces up to N (default 3) confirmed features whose graph is missing or stale (file-hash sidecar `features/<id>.files.json`, else `git diff` against `commit_sha`, else mtime). Atlas notes (`atlas/<id>.md`) are regenerated from each graph.
- `python3 classify_graph.py <target> <feature-id>` deterministically sets `runtime` (from `runtimes` globs) and `llm`/`db` node types (from the code index), with no LLM call. LLM-claimed `llm` nodes without a call site are downgraded to `python` with an open question.

## Diagrams and site views (sprint-22)

| Module | Command | Output |
|---|---|---|
| `diagram_render.py` | `python3 diagram_render.py <target> <feature-id> [--out DIR]` | Inline SVG from a stored graph, linted (`lint_svg`) |
| `screen_diagrams.py` | `python3 screen_diagrams.py <target> [--out DIR]` | Per-screen diagrams from the code index `screens` map |
| `map_view.py` | `python3 map_view.py ...` (also run by `render_site.py`) | `site/map/index.html` |
| `trace_view.py` | `python3 trace_view.py ...` (also run by `render_site.py`) | `site/trace/index.html`, `site/findings/index.html` |

Pages are static HTML and complete with JS off; `lookout.js` only adds tabs,
focus mode and index filtering. Findings come from wiki Debug sections
(`wiki_drift.py`) and `drift.md`.
