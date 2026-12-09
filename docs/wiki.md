# Logic wiki

One page per confirmed feature at `vault/projects/<target>/wiki/<feature-id>.md`,
shown on the site as "Logic wiki" in the feature detail tiles. Built in stages;
each stage rewrites only its own sections, so re-runs are idempotent.

| Stage | Command | LLM | Writes |
|---|---|---|---|
| Deterministic sections | `python3 wiki_sections.py <target> [<feature-id>]` | no | Where you see it, API reference, Schema, Tunables, Unavailable reasons |
| Calculation narrative | `python3 wiki_narrative.py <target> [<feature-id>]` | yes (`LOOKOUT_LLM=1`, capped by `llm.py`) | How it is calculated, Open questions |
| Debug | `python3 wiki_drift.py <target> [<feature-id>]` | drift: no; contradictions: yes | Debug |

All accept `--vault` and `--repo`.

- **Sections (#126)** come from the feature graph, the code index and the target
  source. Every `path:line` cited is checked against the source tree.
- **Narrative (#127)**: the model proposes ordered steps from graph nodes and their
  source. Each step is verified: the cited file:line must exist and every numeric
  constant in the formula must appear in that file. Failing steps are dropped and
  recorded as open questions.
- **Debug (#128)**: *stale docs* — a hand-written doc mapped to the feature (via
  catalog evidence) is stale when commits touched the feature's files after the doc
  last changed. *Contradiction candidates* — doc/docstring claims the code does not
  follow; both quoted spans must be found verbatim. Always labelled candidates.
- **Page layout (#129)** (`wiki_page.py`): "On this page" list, calculation steps
  that link to anchored detail panels, and a History and decisions section built
  from `history.json` and the decision log/candidates. The page is complete with JS
  off; `site/assets/lookout.js` only adds step/filter interactions. Confirm/dismiss
  buttons are disabled in static output and enabled by `serve_site.py`, which
  returns to the originating page after a POST.
- **Page layout rebuilt (#182)** (`wiki_page.py`): the page follows `Wiki.dc.html` —
  a nav with counts, per-step cards (code link on GitHub, a contradiction finding
  shown at the step it concerns), a settings table, and history rows. Still complete
  with JS off.
- **Answer an open question (#183)**: each open question has an "Answer and record
  decision" form. `POST /questions/<project>/answer` (`feature`, `question`, `answer`,
  optional `supersedes` decision id; localhost only, `serve_site.py`) calls
  `decision_candidates.answer_question`, which appends a decision to the human-owned
  `decisions.md` (via `append_decision`, also used by confirm), records the question
  in `projects/<project>/questions_answered.json` so it no longer shows as open, and
  redirects back. A `supersedes` id that does not exist returns 400.
- **UAT (#130)** on perf-coach: `race-finish-estimate`, `plan-matching`,
  `training-load`. Generator fixes: label seeding in `trace_graph.py` skips
  `alembic/` migrations and prefers feature-named modules; `wiki_sections.py`
  tolerates entry nodes without symbol/runtime and lists a route handler that is
  itself an entry point.

- **Tunables rule**: `wiki_sections.py` lists module-level constants found in the
  feature's functions plus the functions they call, up to `TUNABLE_HOPS = 2` call
  hops from the roots (roots are hop 0). Constants further away are not listed.
- **Drift LLM failure**: if the drift LLM call returns nothing, the Debug section
  says "LLM call failed" rather than "None raised." (which means the model ran and
  found nothing verifiable).

Generated candidates never touch the human-owned `decisions.md`.
