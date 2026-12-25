# Lookout UI v2 — design spec

Source of truth: the canvas *Lookout UI review v2* (https://claude.ai/artifact/RRVtVJGVT2qHuHtnC47WF3). The `.dc.html` files in this folder are exported boards from that canvas. Read them as HTML mockups: the markup, inline styles, copy and the small logic class at the bottom of each file show the layout and behaviour. Do not ship them as is; rebuild each page in the site generator.

## Tokens

| Token | Value | Use |
|---|---|---|
| paper | #f5f5f5 | page background |
| surface | #ffffff | cards, panels, top bar |
| ink | #2d3142 | text, primary buttons, active nav |
| muted | #4f5d75 | secondary text, mono labels |
| line | #d9dce3 | card borders; #eceef2 for row dividers; #c9cdd6 for inputs and chips |
| accent | #bf4520 | project switcher, focal node, attention (max 2 accent elements per view) |
| accent tint | #fbeee8 / #fdf6f3 | switcher background, missing or warning boxes |
| link | #2e5aa8 | links |
| ok | #e6f2ea on #1f6b3d | Verified, Confirmed badges |
| kind colors | doc #eef1f7/#2e5aa8, bug #fbeee8/#a63a19, contradiction #f3eefa/#6a3fa0 | finding kinds |

Fonts: Instrument Serif (page titles, big numbers), Geist (UI text), Geist Mono (labels, code, ids, stamp). Radius 8 to 12. Touch targets at least 44 px for primary controls, 40 px for chips. Text contrast at least 4.5:1.

## Shell (TopBar.dc.html)

- Left: lookout wordmark, then the project switcher: accent-bordered pill with a dot, project name and a caret; opens a menu of all targets and keeps the current page type.
- Nav, in order: Overview, Features, Screens, Wiki, Diagrams, Map, Trace, Findings. Active item is ink background with white text.
- Right: search field (placeholder Search features, APIs, files, findings; Cmd+K focuses it), then a Resync button that opens the Resync panel.
- Footer on every page, bottom right, mono 12 px: branch · short sha · built date time.
- Sidebar (on pages that have one): features grouped by area, switch By area / By screen / By code. By code keeps the old vault/route tree. A dashed accent box links to the review queue while suggestions are pending.

## Pages

| Board | Page | Key behaviour |
|---|---|---|
| Main | Project home (Overview), the default page of a project | Title, one-paragraph description from PRODUCT.md (fallback README), runtime chips from targets.yaml runtimes, last change. Start here: up to 4 numbered actions with live counts, first one accent. How it runs strip. Main features cards with Wiki · Diagram · Trace links. Recent changes. Data sources: one line per source with green dot or accent square, cause and fix in plain words; sections with nothing to show are hidden and listed in one muted line. |
| Features | Feature review | List of suggestions for one area at a time with status badge; detail panel: summary, Confirm, Merge into select, Rename, Dismiss; evidence (entry point, files, found by), merge hint box, screenshot of the screen it appears on. Progress bar reviewed of total. Filters by status, Has a screen, Likely duplicates. Keys: C confirm, M merge, R rename, D dismiss, J/K next/previous. Actions save without a page reload and move to the next item. |
| Screens | UAT screenshots | Source, last capture, count, sign-in state chips. Desktop / Phone switch. Filters All, Changed since last capture, Not captured. Grid of screenshot cards with links to Before / after, Diagram, features. Not captured cards say why and how to fix. Before / after section with changed area outlined and the commits in between. How capture works box with the uat config block. |
| Wiki | Feature wiki | Left: features in the area and On this page links. Header: kind label, title, one-sentence summary, chips, Map · Diagram · Trace links, screenshot of where it shows. How it's calculated: numbered step cards with code link and Verified or Docs disagree badge (accent border). Settings table. History and decisions by sprint, with replaces links and struck-through superseded entries. Open question box with Answer and record decision. |
| Diagrams | Diagram index | Filter chips All / System / Screens / Features with counts. Screen cards with a thumbnail; a diagram that is not built shows the reason and a Build diagram button. System and feature cards. A link to a missing diagram lands here with that card highlighted, never a 404. |
| Map | One feature at a time | Feature picker with filter on the left. Diagram in runtime columns (bands per runtime from targets.yaml), one focal node, cards are links. View switch Whole feature / Focus on selected. Below: selected box panel (Open code, Wiki, Trace from here) and Also part of chips. |
| Trace | Symptom to code | Symptom search field and matching feature chips. Diagram: screen → API → service → called functions → table, laid out left to right, fan-out drawn as one-to-many lines; every box links. Side panel for the selected box: description, runs on, file, called by, calls, writes, Open code on GitHub, wiki, related settings, findings and history. Open as text list fallback. |
| Findings | Triage list | Counts to triage and confirmed. Filters by status, kind (Possible bug, Doc out of date, Code contradicts doc) and feature. Table rows: kind badge, plain-language title and one-line detail, feature, since, Confirm / Dismiss. Expanded row: 3 biggest commits, Show N more, open file, compare. Export confirmed as bulk-create file. |
| Resync | Resync panel | Slide-over panel. Scope: this project or all, with time estimates. Options: Capture screens from UAT (with sign-in state, Log in to UAT button), Desktop and phone sizes, Run LLM steps. Start button. Step list with live state (number, running dot in accent, check when done) and notes such as 14 of 22 shots. Failures do not stop the run and are explained on the project home. |
| Shot | Screenshot frame | Reusable frame: browser bar with the URL, image, caption chip bottom left (viewport · date). |

## Rules kept from v1

- One script, assets/lookout.js, loaded with defer. JavaScript is now allowed for interaction (panels, filters, keyboard shortcuts, saving without reload), but every page must still show its content with JavaScript off.
- POST endpoints are localhost only and keep the origin check.
- Human-owned files (features.yaml, decisions.md, findings review file) change only through explicit actions.
- Placeholders in the boards such as [N], [UAT url] or [value] are not copy: show real values or hide the element.

## Review queue: one list (#247)

The Features review queue is one scrollable list of every suggestion in the current status, grouped by Source (README.md, docs/features, PRODUCT.md, ...). Each group is collapsible and shows its count. A doc folder is labelled **Source**; confirmed features keep their real **Area**. Above the list: a filter box, chips All / Linked to code / Likely duplicates (plus the status chips), and Group by Source / Code area / None. The detail panel has Previous / Next with "N of M" for the current view (wraps both ways). Keys: J next, K previous, C confirm, D dismiss, M merge, X select. Filtering keeps the selection when it is still visible; otherwise it moves to the first visible row.

Note: boards FeaturesReview2.dc.html and TraceExplorer.dc.html were not in this folder; the section follows the text of the issue.

**Bulk actions (#248).** Row and group-header checkboxes in the review queue. Selecting any shows a dark bar: "N selected", Dismiss, Merge into, Confirm. One `POST /features/<target>/batch` (`action`, repeated `id`, `into`) applies the action through `catalog_review.review_batch` as a single write; the response carries the original file text as the undo token and one toast offers Undo (`action=undo`), restoring the file byte for byte.

## Wiki topics in the left nav (#251)

- The wiki feature list lives only in the left sidebar (By area); the wiki body holds no list.
- A suggested docs/calculations topic opens `<project>/wiki/<id>.html`: a draft rendered from the doc, labelled "From your docs, not checked against code", with **Confirm as feature** and **Dismiss** buttons (POST `/features/<project>/confirm|dismiss`). No greyed non-links.
- **On this page** is sticky and highlights the section in view (`nav-current`, set by lookout.js on scroll).
- Boards FeaturesReview2.dc.html and TraceExplorer.dc.html were not in docs/design/ui-v2/; this follows the issue text.

## Diagrams (option 6, sprint-40)

Mockup: `DiagramV6.dc.html`. How it must look: `DiagramV6.png`. Decision of 17 Dec: Map and Trace both use option 6.

- **Layer bands.** One tinted band per layer, in order Screen · API · Backend · Database · Worker. Each band has an icon and a numbered title with the runtime name from targets.yaml (1. API · Render, blue; 2. Backend · Python, green; 3. Database · Neon, purple). Only layers with content are drawn.
- **One shape per kind.**
  - screen: window with a dark top bar
  - API route: blue pill
  - service: bold box with a shadow; the entry service of a module sits at the top of its box (accent border)
  - function: small grey box with ƒ
  - table: cylinder
  - worker job: parallelogram
- **Grouped by file.** Functions sit inside their module box, in two columns. More than 10 collapse to "+N more", which expands on click.
- **Few lines.**
  - Lines run only between neighbouring bands: API → module, and module → table.
  - There is one line per (module, table) pair, labelled "writes · 3 functions" or "writes · fn" when one function writes.
  - Write lines and tables are database purple; call lines are grey.
  - Reads never get a line. They show as chips on the box that reads.
  - A table already drawn for another entry point is drawn again as a dashed "same table ↑" copy.
  - Tables are ordered by their first writer.
- **Legend** under every diagram, listing only the kinds on screen.
- **Interaction.**
  - Hovering or focusing a function highlights the tables it writes, the line and its chips, and fades the rest.
  - Clicking a box opens the side panel: kind, file:line, called by, calls, writes, reads, Open code on GitHub, Wiki.
- **Outline.** A toggle next to Fit shows the same model as stacked layer cards with chips and ↓ between them, and no lines. It is the default at phone width and when JavaScript is off.
- **Layout.** Layout is deterministic code in `diagram_render.py`. There is no LLM drawing and no new dependency. The LLM only names groups and writes one-line descriptions.

## Review 25 Dec

Boards, decisions and `data-ref` names: [review-25dec/INDEX.md](review-25dec/INDEX.md). Read it first.

- Build from the clean boards (`M1-map-wide.png` and `.html`, and so on). The `-changes` copies show what changed and why; never build their orange boxes, numbers or legend.
- Put the board's `data-ref` names on the real elements.
- Where this spec or an older ticket disagrees with these boards, the boards win.
- Decisions of 26 Dec: Features opens on what the app does, and sorting names is its own page. Trace follows one action at a time. Training Load is a confirmed feature. The option 6 graph look stays.
- Counts, names and dates in the boards are sample data. Show real values.
