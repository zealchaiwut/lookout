# LLM usage

Lookout is deterministic by default. A handful of stages produce output that no
amount of regex can make useful, and those — and only those — may call a model.

**The rule: every model call goes through `llm.ask()`. No metered Anthropic API
key, ever.** `llm.ask()` has two backends: `cli` (`claude -p`, the default) and
`api` (direct OpenAI-compatible calls to IBM ICA v3). Nothing in this repository
may import `anthropic` or `openai`, read `ANTHROPIC_API_KEY`, or read any API key
env var outside `llm_backends/openai_http.py`.

---

## Backends

| Backend | Reaches the model via | Credential |
|---|---|---|
| `cli` (default) | `claude -p` (or `LOOKOUT_CLAUDE_BIN`, e.g. `claude-ica`) | the CLI's own login |
| `api` | `POST {base_url}/chat/completions` over urllib | env var named by `llm.api.api_key_env` (default `OPENAI_API_KEY`), an ICA key |

The metered Anthropic API / SDK remains forbidden.
`tests/test_pipeline_wiring.py` fails the build if a module imports `anthropic`
or `openai`, if any code reads `ANTHROPIC_API_KEY`, or if anything other than
`llm_backends/openai_http.py` reads an API key env var.

### Config block (`targets.yaml`)

```yaml
llm:
  backend: cli            # cli | api
  fallback_backend: cli   # optional; tried if the primary fails
  model: haiku            # default alias
  models:                 # optional alias -> id overrides, per backend
    api: {haiku: claude-haiku-4-5, sonnet: claude-sonnet-5-5}
  api:
    base_url: https://sg.ica.ibm.com/ica/apis/v3
    api_key_env: OPENAI_API_KEY
    max_tokens: 4096
    max_prompt_tokens: 60000
    max_concurrent: 2
    timeout: 200
```

Resolution order for the backend: `bin/lookout --llm-backend NAME` >
`LOOKOUT_LLM_BACKEND` > `llm.backend` > `cli`.

### ICA limits (api backend)

Prompts over `max_prompt_tokens` (~4 chars/token) are refused before sending;
`max_tokens` caps the reply; at most `max_concurrent` requests are in flight;
HTTP 404/408/429/5xx are retried once; no `thinking` field is ever sent. Check
that ICA serves your model ids with `python llm.py --ping`.

### Switching

```bash
python llm.py --use api     # rewrites only llm.backend in targets.yaml
python llm.py --use cli
python llm.py --status      # backend + source, alias -> id, readiness; no network
python llm.py --ping        # one tiny live prompt per alias on the active backend
bin/lookout --llm-backend api <target>   # one run only
```

`--status` reports for `api` the base_url and whether the key env var is set
(`yes`/`no`; never the value). STATS in `llm.py` records the backend name and
per-backend call/failure counts, and `vault/sweep-status.md` shows the backend.

---

## The four guarantees

`llm.py` enforces these so callers don't have to think about them.

**1 — No metered key.** Only the `cli` and `api` backends exist (see above).

**2 — Cached.** Responses are keyed by `sha256(model + prompt)` under
`vault/.llm-cache/` (gitignored). Re-running a pipeline over unchanged input
costs nothing. This matters because the same prompt is rebuilt on every run.

**3 — Never fatal.** A missing binary, a non-zero exit, a timeout, or an empty
response returns the caller's `fallback` string. This mirrors `gather.py`, where
an unreachable source is recorded as `absent` and the run still exits 0. A model
being unavailable must never break a snapshot.

**4 — Off by default.** `ask()` returns the fallback without spawning anything
unless `LOOKOUT_LLM=1`. The nightly sweep therefore spends nothing.

---

## Switching it on

```bash
# one target, one stage
LOOKOUT_LLM=1 python capability_card.py asset-studio

# one target, whole derive pass
LOOKOUT_LLM=1 python derive.py asset-studio

# check the wiring without spending anything
python llm.py --status
```

| Variable | Default | Meaning |
|---|---|---|
| `LOOKOUT_LLM` | unset (off) | `1`/`true`/`yes`/`on` enables model calls |
| `LOOKOUT_LLM_MODEL` | `haiku` (`claude-sonnet-5-5` when the CLI is `claude-ica`) | model passed to `claude --model` |
| `LOOKOUT_LLM_TIMEOUT` | `120` | seconds before a call is abandoned |

Haiku is the default deliberately. Every task below is structured, bounded, and
mechanical; nothing here needs Sonnet, and nothing here justifies Opus.

---

## Where it is used, and where it is not

Three stages. Each one had a deterministic implementation that produced
structurally valid, semantically empty output.

### 1. Capability card description — `capability_card._build_what_it_is`

The deterministic answer is *"`<target>` is a project tracked by Lookout via
Commander"*, which is true of every target and therefore says nothing. With
enrichment on, the target's own README (first 6 000 chars) plus its documented
GET endpoints are summarised into at most two sentences.

**Preserved across runs.** A real description already on the card survives a
deterministic run — the same protection `## Notes for AI` has always had.
Without it, the nightly sweep would overwrite the good description with the
generic sentence and the next enriched run would have to buy it again. So this
is one call per target, ever, until the README changes enough to be worth
re-running.

### 2. Situation one-liner — `synthesize._capability_what_it_is`

**No call of its own.** It reads the description out of `capability.md` and
reuses it. A target costs at most one description call per run, not two. If the
card holds only the generic sentence, the one-liner falls back to reporting
health.

### 3. Atlas relevance in the assessment pass — `assessment_pass._rank_atlas_notes`

The deterministic pass linked the *first three atlas notes alphabetically* for
each target the idea touched, regardless of what the idea said. For a target with
28 atlas notes that is close to noise. With enrichment on, the model is shown the
idea's freeform text and the full slug list, and picks up to three relevant notes.

**Its answer is intersected with the real slug list before use.** A slug the
model invents is discarded. This preserves the DESIGN.md §9 invariant that every
`[[wikilink]]` in an assessment resolves to a real file. If the model returns
nothing usable, the deterministic first-three answer stands.

Skipped entirely when the target has three or fewer atlas notes — there is
nothing to rank.

### Deliberately not using it

| Stage | Why not |
|---|---|
| `atlas_trace` | Real import traversal. Every node is a file that exists. An LLM would only add the risk of a fabricated edge — the exact failure the module was built to prevent. |
| `drift` | Regex over docs vs git history. The signal is textual and verifiable. |
| `capability_map` | Set intersection over documented paths. A guess here would put a false edge on the fleet map. |
| `ideas_ledger`, `ship_pass` | Frontmatter bookkeeping. |
| `_collect_endpoints` | Parses documented tables. Lookout is read-only against targets and must not call a target's API to introspect it. |

The pattern: **a model may choose or describe; it may not assert a relationship
that the vault cannot confirm.**

---

## Cost shape

Per target, per enriched run:

| Stage | Calls | Input |
|---|---|---|
| capability card | 1, then cached and preserved | ~6 KB README + endpoint list |
| situation one-liner | 0 | — |
| assessment pass | ≤1 per (idea × target), capped at 3 ideas per run | idea text + slug list |

A full enriched sweep of five targets is single-digit Haiku calls on the first
run and near zero afterwards. The nightly sweep is zero by default.

---

## Adding a new LLM-backed stage

1. Write the deterministic version first. It becomes the `fallback` and it is
   what runs nightly.
2. Call `llm.ask(prompt, fallback=…, purpose="stage:target")`. Never
   `subprocess.run(["claude", …])` directly.
3. If the output names anything — a file, a note, a project — validate it against
   the vault before writing it. Grounding is not the model's job.
4. If the output is expensive and stable, preserve it across deterministic runs
   the way the capability description is preserved.
5. Add a test that the stage still produces valid output with `LOOKOUT_LLM` unset.

---

## Note on the fleet

`asset-studio` already shells out to the `claude` CLI for its own
`POST /api/outline` endpoint, so this is the established pattern across these
projects rather than a new one. Commander's own model policy
(`~/dev/CLAUDE.md`) reaches the same conclusion from the other direction: default
to Haiku for mechanical work, and never default to Opus.
