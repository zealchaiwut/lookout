# sprint-34 changelog

- #206: Site crawler (`scripts/uat_crawl.py`), extended from the #191 link/placeholder check. Usage: `python3 scripts/uat_crawl.py [site_dir] [--no-browser] [--no-report]`.
  - Static checks (standard library, always run): `links`, `fragments`, `header` (project switcher and header nav stay on the current project), `cross_project`, `tabs` (each project has all eight tab pages), `shared_tabs` (top-level tab paths are redirects), `size` (pages over 400 KB), `placeholders`.
  - Browser checks (only when Playwright is installed, otherwise skipped and reported as skipped): each tab page of each project at 1440 and 390 px for console/page errors, one-line header, no horizontal scroll, visible fragment targets, and nav clicks that keep the project. The `file://` pages are loaded locally, so there are no HTTP calls.
  - `fragment_visible` and `nav_keeps_project` failures are listed as "expected" in the report with the ticket that fixes them (Fix B, Fix C); they do not fail the run. Every other failure exits 1.
  - Run as a script it writes `vault/inbox/site-crawl-<date>.md` with counts per check and the first 20 failures of each.
  - `crawl()` keeps its #191 behaviour (broken links and placeholders). The stricter link check is in `static_checks()`.
- Tests: `tests/test_site_crawl.py` (filesystem only; the browser test is skipped without Playwright).
