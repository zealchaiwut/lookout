# B7 Overview: UX pass, phase 2

Files changed: `project_home.py` (markup: Start here sub-line, feature summary dedupe, Resync action link), `site/assets/lookout.css` (`ux:overview` block). Nothing in `serve_site.py`, `trace_view.py` or the vault.

## Before / after

| View | Before | After |
|---|---|---|
| 1440, JS on | ![](before/live-1440.png) | ![](after/live-1440.png) |
| 390, JS on | ![](before/live-390.png) | ![](after/live-390.png) |
| 1440, no JS | ![](before/nojs-1440.png) | ![](after/nojs-1440.png) |

## Fixed

- **Hierarchy (P1-1):** h1 uses `--font-title` (Instrument Serif), 2.4 to 3.25rem, scoped to the project home. Start here numerals are 2.1rem serif. Each card has a bold title plus a muted sub-line, and the accent card gets an accent numeral.
- **Card surfaces (P1-2):** chips, Start here panel and cards, runtime boxes, feature cards and the side sections use `--paper-2` with `--rule-solid`. Start here is now one white panel with a 2-column card grid at desktop. The accent card has a full 1.5px border and no inset stripe.
- **Touch targets (P1-3, content column):** feature links, Resync action links, the Start here cards and the last-change sha link now have a 44px hit area. The sha link uses padding offset by negative margin, so the chip does not grow.
- **Data sources actions (P1-5):** each missing row gets an "Open Resync" link to `resync.html` after the existing cause and fix text. That text is unchanged, so tests and copy still match. It works without JS.
- **Undefined `--ink-2` (P2-1):** `--ink-2` is now defined in the shared tokens (`--ink-2: var(--muted)`), added by sprint 35 or A2. The page rules now use `--muted` directly, and the `opacity:.8` dims are removed.
- **How it runs strip (P2-2):** now an equal-column grid (`minmax(150px,1fr)`), with no `max-width` cap and no orphan arrows. The arrow glyphs stay in the DOM (test_168 counts them) but are hidden.
- **Feature summaries (P2-3):** the summary line is omitted when it only repeats the title, and long summaries are clamped to 2 lines. The grid minimum is 280px.
- **Start here copy (P2-4):** the wiki card names the page it opens ("Opens race finish estimate").
- **Empty line (P2-6):** "Nothing to show for: ..." is muted, with a top rule.
- **Green dot (P3-3):** uses `--ok` (theme-aware) instead of `#2e9e5b`.
- `prefers-reduced-motion`: the only transition is wrapped in `no-preference`.

## Already fixed by sprint 35 (re-measured, left alone)

- Phone layout: content comes first and the sidebar follows it, so the title is no longer at y=662 (P1-4).
- The duplicated "perf-coach" crumb is gone, and the "Situation" line was removed (P3-4, test_212).
- Project home is now a two-column grid with Recent changes and Data sources in an aside.
- Content is no longer capped at 72ch on this page (P3-2).
- The Resync control is a 44px target.

## Not fixed

- **Start here has 2 cards, not 4:** this needs data. There are 0 flags and no missing-source count for perf-coach, and no new data is allowed.
- **Recent changes section absent:** perf-coach has no `history.json`. The code renders the section when the data exists (test_212).
- **"Wiki · Diagram · Trace" is partial:** links appear only where a target exists, which is correct behaviour.
- **Runtime box kind labels and the `←` worker arrow (mock):** skipped. They would need new markup and copy, and the arrow has no data basis.
- **Footer sha is a dash (P3-1):** shared stamp builder, backend-side.
- **Sidebar tab colours, duplicated brand, focus rings and font weights (P2-5, P3-5, P3-6):** shared shell, owned by A-packages.
- **Trace result-injection glue:** recorded only, not approved.

## Score estimate

Withdrawn. The reviewer's re-measured 28/40 and 15/20 stood before round 2; round 2 fixes the defects behind them but has not been re-scored.

## Round 2 (fix of review.md, verdict FAIL)

Root cause confirmed: `lookout.css` loads before `style.css`, so equal-specificity overrides lost. All `ux:overview` selectors are now prefixed with `.ph-layout` (higher specificity), so they win. Re-measured computed styles at 1440 and 390, JS on:

- `.ph-chip`, `.ph-card a`, `.ph-rt`, `.ph-feat`, `.ph-sources`, `.ph-start`: background `rgb(255,255,255)`, border `--rule-solid` (accent card keeps its accent border), radius 12px (chips stay pills).
- `.ph-strip`: `display:grid`. `.ph-rt` widths are equal (164px in one row at 1440; 175px in a 2x2 grid at 390). scrollWidth equals the viewport.
- `.ph-act` "Open Resync" links: 44.2px tall (was 38), via padding with an offsetting negative margin.
- `.ph-num`: 33.6px Instrument Serif. Cards align to the top.
- Tests: same selection, 113 passed, 2 skipped. After screenshots refreshed (live-1440, live-390, nojs-1440).

Not done: the Journal missing row has no action link. Its fix text has no Resync step and there is no page to link to without new copy or data. Left as a decision.

## Tests

`pytest -k "start_here or how_it_runs or data_sources or project_home or test_207..212 or site_crawl or render_site or features"`: 115 passed, 2 skipped, no new failures. test_169 failed once during the work, when the Resync link split the fix text. I fixed this by appending the link instead.

## Needs a decision

1. Should the Overview also get the mock's runtime kind label and the `←` worker arrow? That needs a small markup change in `render_how_it_runs`.
2. Should "Open Resync" open the slide-over panel, as the header button does? Today it is a plain link to `resync.html`, which works without JS.
3. The feature-card Diagram link is missing on all cards because no wiki page has a mermaid block. This is a data question.
