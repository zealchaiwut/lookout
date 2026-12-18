# Lookout MCP eval

Compare Claude Code on perf-coach (`~/dev/perf-coach`) **with** and **without** the Lookout MCP.
Run each task twice in a fresh session, once per condition. Judge the result yourself.

## Tasks
| id | kind | task |
|---|---|---|
| plan-1 | plan | Plan a change to `race-finish-estimate` so it accounts for `training-load`. |
| fix-1 | fix | Fix a real open finding in `activity-sync-and-reconcile`. |
| fix-2 | fix | Fix a real open finding in `training-load`. |
| question-1 | question | Which files and symbols does `race-finish-estimate` read and write? |
| question-2 | question | Why was `activity-sync-and-reconcile` built the way it is? Cite decisions. |

## Running one
```
python scripts/mcp_eval.py question-1 \
  --with ~/.claude/projects/<slug>/<with-session>.jsonl \
  --without ~/.claude/projects/<slug>/<without-session>.jsonl \
  --with-correct yes --without-correct no
```
The helper reads the session logs for tokens (input + output + cache), minutes (first to last
timestamp), files opened before the first edit (distinct Read/Grep/Glob targets) and Lookout MCP
calls. It writes `vault/inbox/mcp-eval-<date>.md` (appending when several tasks run on one day).
Correctness is not derivable from logs: pass `--with-correct` / `--without-correct`, otherwise it
shows `unjudged`.

## Results
| task | metric | with MCP | without MCP |
|---|---|---|---|
| plan-1 | tokens / minutes / files / right | | |
| fix-1 | tokens / minutes / files / right | | |
| fix-2 | tokens / minutes / files / right | | |
| question-1 | tokens / minutes / files / right | | |
| question-2 | tokens / minutes / files / right | | |

### Harness example (synthetic fixture logs, not a real perf-coach run)
`tests/fixtures/mcp_eval/` with `question-1`:

| metric | with MCP | without MCP |
|---|---|---|
| tokens | 4400 | 26300 |
| minutes | 3.0 | 8.0 |
| files opened before first edit | 1 | 3 |
| answer/fix right | yes | unjudged |

The real runs on the Mac mini are left to the human, per the ticket.
