# Automatic refresh (launchd)

Two jobs keep Lookout current. **This repo does not install them**; do it by hand.

| Job | When | Does |
|---|---|---|
| `com.lookout.refresh` | every 15 min | `refresh_check.py`: compares each project's develop commit with the one its notes were read from; re-runs only changed projects. **No model calls.** |
| `com.lookout.nightly` | 02:30 daily | `refresh_check.py --nightly`: every project (GitHub data, notes), stale graphs, then the pages. |

**One run at a time.** Both jobs and `lookout --all` share the lock `/tmp/lookout-all.lock`. A job that finds it held exits and the next tick retries.

**Catch-up after sleep.** launchd runs a missed `StartInterval` / `StartCalendarInterval` job once when the Mac wakes.

## Install

1. Copy each plist to `~/Library/LaunchAgents/`, replacing `__REPO_ROOT__` (this clone), `__PYTHON__` (python with `yaml`) and `__PATH__` (must contain `git` and `gh`).
2. `mkdir -p <repo>/logs`
3. `launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.lookout.refresh.plist` (and `.nightly.plist`).
4. Check: `launchctl print gui/$(id -u)/com.lookout.refresh`, then `logs/lookout-refresh.log`.

Remove with `launchctl bootout gui/$(id -u)/com.lookout.refresh`.

## Pulling a release on UAT

Notes Lookout generates under `vault/` on UAT must not block `git pull`. Use `refresh_check.pull_release(repo)`, which sets those notes aside, fast-forwards, and drops them (the next refresh rebuilds them). Other local edits still block the pull.

## Freshness banner

Every page footer shows the data's age and commit. It turns into a warning when the data is over 48 hours old or the last check saw a newer develop commit (state in `vault/.refresh-state.json`, not committed).
