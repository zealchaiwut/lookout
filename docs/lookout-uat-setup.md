# Connecting Lookout capture to the UAT apps (#287)

Capture reads the `uat:` block of each project in `targets.yaml`. It only ever
targets UAT apps. No secret is stored in this repo: `targets.yaml` holds the
**names** of environment variables; the values live in the environment of the
process that runs Lookout.

## Safety rules (enforced in `capture.py`)

- A `base_url` whose host is in `production_hosts`, or that is a local port in
  `production_ports` (default `[8000]`, PRD), is refused.
- A `login.account` must start with `lookout-` (a dedicated test account).
  The owner's account is refused.
- If the app does not answer, nothing is captured; the Screens page shows
  **Not running · last capture <date>** and keeps the older screenshots.

## Projects

| Project | UAT URL | Login |
|---|---|---|
| commander | `http://localhost:8001` | none |
| perf-coach | `http://localhost:9001` | `POST /auth/test-login`, athlete `lookout-test` |
| viral-radar | `http://localhost:60999` | shared password, HTTP Basic |
| lookout | `http://localhost:8900` | none |

Adjust `base_url` and fill `samples` (ids for routes such as `/plans/{plan_id}`)
in `targets.yaml` to match your UAT instance.

## perf-coach server settings (UAT server)

- `APP_ENV=uat` (the test-login route is only registered then; elsewhere it 404s).
- `LOOKOUT_UAT_TOKEN` set to a long random value (an unset or empty value never authenticates).
- The `lookout-test` athlete seeded: `APP_ENV=uat ENVIRONMENT=uat .venv/bin/python scripts/seed_uat_test_athlete.py`.

Lookout side: export `LOOKOUT_UAT_TOKEN` (same value) before capturing. The
token is sent as `Authorization: Bearer <token>` and is never logged or saved.

## viral-radar

- UAT server: `VR_AUTH_PASSWORD` set (HTTP Basic, any username).
- Lookout side: export `VR_AUTH_PASSWORD` with the same value. The username
  sent is `login.account` (`lookout-capture`).

## commander and lookout

No login. Make sure the UAT app is running before capture.
