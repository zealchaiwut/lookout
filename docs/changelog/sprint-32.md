# sprint-32 changelog

Screenshots: lookout can capture the running app and show it beside the docs.

- #184: Capture engine (`capture.py`). For a target with a `uat:` block in `targets.yaml` (`base_url`, `routes: auto | [...]`, `extra_routes`, `pages_root`, `samples`), routes are resolved from the screens map, path parameters are filled from `samples`, and each route is shot headless at desktop (1440x900) and phone (390x844). PNGs and a `screens.json` manifest go to `vault/projects/<project>/screens/<timestamp>/<viewport>/<route-slug>.png`. Production hosts are refused. Playwright is imported lazily; install with `requirements-capture.txt` (playwright, Pillow). Run: `python capture.py <target>`.
- #185: UAT login. Order: test-login token (env var named by `uat.login.token_env` + `test_login_path`), then a saved session (`vault/.auth/<project>.json`, gitignored), else "needs login". `bin/lookout login <project>` (or the localhost-only `POST /login/<project>`) opens a visible window to sign in once. A redirect to the login page during capture is reported as an expired session. Token values are never stored or logged.
- #186: Change detection. Each capture is diffed against the previous one per route and viewport (`diff_images`), with the commits between the two captures; old captures are pruned (keep 10).
- #187: Screens page (`screens_page.py`, `site/<project>/screens/index.html`, from `Screens.dc.html`): header chips, Desktop/Phone switch (no reload), filters, shot cards, not-captured cards with reason and fix, before/after for changed routes, and a "How capture works" box. With no captures it shows setup steps. Resync panel gains a "Capture screens" checkbox (`POST /resync` with `capture=1` runs `capture.py` before the render; a failed capture does not stop the rebuild).
- #188: Latest capture shown on the Features, Wiki, Diagrams, Map and Trace pages and as a "N screens changed" card in Start here on the project home.

No new pip dependencies for the core site; capture needs `requirements-capture.txt`.
