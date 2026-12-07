# S6 Wiki

- Date: 2026-12-07
- Sprint label: sprint-31
- Default labels: lookout, ui-v2, wiki (plus `backlog`; the `uat` tag is omitted because it collides with the `UAT` state label)
- Sprint goal: Each feature wiki page reads as a short explainer: what it does, how it is calculated, settings, history and open questions.
- Depends on: S1.
- Status: queued (created; dispatch after dependencies merge)

## Context

wiki_sections.py, wiki_narrative.py, wiki_drift.py and wiki_page.py already build the content. This sprint changes the page layout and adds answering open questions. Board: Wiki.dc.html.

Design source: docs/design/ui-v2/ (SPEC.md plus one .dc.html mockup per page, exported from the Lookout UI review v2 canvas). Read SPEC.md and the boards named in each ticket before coding; match layout, copy, tokens and behaviour. The boards are mockups, not code to ship: rebuild each page in the site generator (render_site.py and the page modules) and assets/lookout.css and assets/lookout.js.

Invariants: one script (assets/lookout.js, defer); JavaScript may drive interaction but every page shows its content with JavaScript off; POST endpoints stay localhost only with the origin check from #150; human-owned files (features.yaml, decisions.md, the findings review file) change only through explicit user actions; standard library only, except the optional capture extra introduced in S7; placeholders in the boards ([N], [value], [UAT url]) are never shipped as copy.

## Prompts

```
Rebuild wiki_page.py output to Wiki.dc.html. Left: features in the same area, then On this page links with counts for open questions and known issues. Header: kind label (Feature · confirmed · area), title, one-sentence summary, chips (runtime, LLM or not, caller count), Map, Diagram and Trace links, and the Where it shows screenshot slot (screen name card until S7 captures exist). How it is calculated: numbered step cards with title, plain explanation, code link, and a Verified badge or an accent Docs disagree badge linking to the finding. Settings: table of name, value, what it changes, where. History and decisions: one row per sprint with linked issue or PR, decisions in bold, replaces chips, superseded entries struck through and muted. Known issues: findings for this feature. AC: race-finish-estimate, plan-matching and training-load render in the new layout with real values (no placeholders); step 4 of race finish estimate shows Docs disagree linked to its finding; the page works with JavaScript off.
---
Render each open question as the dashed accent box with Answer and record decision. The button opens an inline form (answer text, optional supersedes) that posts to a localhost endpoint which appends a decision entry to the human-owned decisions file through the same code path as decision confirm, with a confirmed_from line pointing at the wiki question, and marks the question answered so the next wiki build shows the decision in History instead of the question. AC: answering the race finish estimate question adds one decision entry and removes the open question on the next build; nothing else in decisions.md changes; cross-origin posts are rejected.
```

## Posted issues

| # | Title | Issue |
|---|---|---|
| 1 | Wiki page layout | #182 |
| 2 | Answer an open question and record the decision | #183 |
