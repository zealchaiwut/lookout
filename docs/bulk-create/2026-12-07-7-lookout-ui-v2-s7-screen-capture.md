# S7 Screen capture from UAT

- Date: 2026-12-07
- Sprint label: sprint-32
- Default labels: lookout, ui-v2, capture (plus `backlog`; the `uat` tag is omitted because it collides with the `UAT` state label)
- Sprint goal: Resync captures every screen of the running UAT app, logged in, at desktop and phone size, and Lookout shows them everywhere.
- Depends on: S1 (and perf-coach capture login sprint, optional).
- Status: queued (created; dispatch after dependencies merge)

## Context

Lookout knows every route from the code index screens map but has never seen the app. This sprint adds screenshots captured from UAT only, never production. Boards: Screens.dc.html, Shot.dc.html, Resync.dc.html (capture options and sign-in state).

Login order, decided 7 Dec: 1) UAT test login: if the env var named by uat.login.token_env is set, POST it to the project test-login path and use the returned session (perf-coach gets this route in its own sprint, UAT only, for a seeded test athlete); 2) saved session: a Playwright storage state file at uat.login.session saved by Log in to UAT; 3) otherwise the capture step stops with status needs_login and the UI shows Log in to UAT. Resync never waits for a human.

Config per target in targets.yaml:
uat:
  base_url: http://...
  login:
    token_env: LOOKOUT_UAT_TOKEN
    test_login_path: /auth/test-login
    session: vault/.auth/<project>.json
  viewports: [desktop, phone]
  routes: auto
  samples:
    plan_id: ...

Dependency decision: Playwright (and Pillow for image diff) become an optional extra, requirements-capture.txt, imported only by capture modules. Everything else stays standard library; the wiring tests must allow these imports only in capture modules.

Design source: docs/design/ui-v2/ (SPEC.md plus one .dc.html mockup per page, exported from the Lookout UI review v2 canvas). Read SPEC.md and the boards named in each ticket before coding; match layout, copy, tokens and behaviour. The boards are mockups, not code to ship: rebuild each page in the site generator (render_site.py and the page modules) and assets/lookout.css and assets/lookout.js.

Invariants: one script (assets/lookout.js, defer); JavaScript may drive interaction but every page shows its content with JavaScript off; POST endpoints stay localhost only with the origin check from #150; human-owned files (features.yaml, decisions.md, the findings review file) change only through explicit user actions; standard library only, except the optional capture extra introduced in S7; placeholders in the boards ([N], [value], [UAT url]) are never shipped as copy.

## Prompts

```
Add capture.py: for a target with a uat block, resolve routes from the code index screens map (routes: auto) plus explicit routes, fill path parameters from uat.samples (a route with a missing sample is recorded as not captured with the parameter name), open each route headless at desktop 1440x900 and phone 390x844, wait for network idle, and save PNGs under vault/projects/<project>/screens/<timestamp>/<viewport>/<route-slug>.png with a screens.json manifest (route, screen file, viewport, status, reason, size, sha256). Refuse to run when base_url matches a production host listed in targets.yaml or uat is missing. Add requirements-capture.txt and keep Playwright imports inside capture modules; extend the wiring tests accordingly. AC: perf-coach captures every resolvable screen at both sizes in under 3 minutes; the plan detail route is recorded as not captured with plan_id named; capture refuses a production URL; tests pass without Playwright installed (capture tests skip).
---
Implement the login order from the context. Token: read only the env var named by token_env, POST to test_login_path, keep the cookie in memory, never log the token. Saved session: load the storage state file, detect expiry by a redirect to the login page and report session_expired. Add lookout login <project>, which opens a visible browser window on the Mac mini using installed Chrome (channel chrome) at the UAT login page, waits until the user reaches a logged-in page or closes the window, and saves the storage state with mode 600 under vault/.auth (git-ignored). Add a localhost-only POST /login/<project> on serve_site that starts it. Report sign-in state (test athlete via token, saved session with expiry, needs login) in screens.json and to the Resync panel. AC: with the token set, capture works with no browser window; with only a saved session it works until expiry and then reports session_expired; with neither it reports needs_login and the rest of the resync still runs; vault/.auth is git-ignored and never rendered into the site.
---
Compare each new capture with the previous capture of the same route and viewport: changed when more than a threshold of pixels differ (default 0.5 percent, configurable), with the bounding box of the changed area. Store the result in screens.json together with the commits between the two capture times from history.json. Keep the last 10 captures per route and prune older ones. AC: recapturing an unchanged app marks nothing changed; a UI change in perf-coach marks that route changed with a box around it; pruning keeps 10 per route.
---
Build the Screens page to Screens.dc.html: header with source, last capture, captured of total and sign-in state chips, Desktop and Phone switch, Capture now (opens the Resync panel with capture checked), filters All, Changed since last capture, Not captured; a grid of Shot frames (browser bar with URL, image, caption with viewport and date) with Before / after, Diagram and feature links; not captured cards with the reason and fix; a before and after section with the changed box outlined and the commits in between; and the How capture works box showing the uat config. AC: perf-coach Screens shows every captured route at both sizes, the switch swaps them without reload, not captured routes explain themselves, and with no captures at all the page shows setup steps instead of an empty grid.
---
Use the latest capture wherever the boards show a Shot frame: the Features review Where you see it slot, the Wiki header Where it shows, Diagrams screen cards (thumbnail next to the diagram preview), Map and Trace screen boxes (hover or tap preview), and the project home Start here when screens changed since the last visit. Fall back to the screen name card when no capture exists. AC: perf-coach race finish estimate wiki shows the Performance screenshot; the Features review shows the screen for suggestions that have one; every page still renders when the screens folder is empty.
```

## Posted issues

| # | Title | Issue |
|---|---|---|
| 1 | Capture engine: routes, viewports and storage | #184 |
| 2 | UAT login: test token, saved session, Log in to UAT | #185 |
| 3 | Change detection and before and after | #186 |
| 4 | Screens page | #187 |
| 5 | Screenshots on other pages | #188 |
