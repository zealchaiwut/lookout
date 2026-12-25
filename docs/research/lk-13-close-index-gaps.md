# LK-13: closing the three gaps in our own code index

Ticket #292. Follows LK-12 (#291), where the owner chose to keep our own index and
add no outside tool. LK-12 scored our index 12 of 20 and found three gaps. This
note records the fix and how it was measured. Nothing was added: no tool, package
or background program (`requirements*.txt` and `constraints.txt` are unchanged).

## What changed

| Gap | Cause | Fix |
|---|---|---|
| Page to route, 1 of 4 | `fetch(` was matched only with a literal address; calls through a wrapper were missed; pages that Python renders were not screens | `extractors/js_urls.py` joins addresses from variables, template strings and constants in the same script. A wrapper is a function whose parameter reaches the address of a fetch (or of another wrapper): found from what it does, never from a list of names or files. A script that a Python module serves (`<script src=...>` in a string) and no `.html` page loads becomes a screen with `rendered_by` and `rendered_line`. |
| Function to table, 0 of 4 | No link from a function to a table existed | `python.table_links`: SQL strings (also f-strings and module constants) and ORM models through `__tablename__`. Each link has `access` = read or write, `via` = sql or orm, file and line. |
| Callers, 3 of 4 | A function passed as a value (`_call(ib.list_items, ...)`) was not a use | `modules[*].refs`: recorded with `kind: reference`, kept apart from `calls`. `fan_in` still counts calls only; `ref_fan_in` counts references. |

Nothing is guessed and nothing is dropped silently:

* an address that cannot be worked out stays in the screen's `api_calls` with
  `route: null` and `unsure: <reason>`, and is listed in `unsure_calls`;
* a table name built at run time, or an ORM model on more than one table, goes in
  `python.table_unsure` with the reason, file and line.

Where the links show up: **Impact and the MCP tools** (a "From the code index"
section: who reads or writes a table, who calls a function and who passes it as a
value, which screen calls a route, each with file and line), **Map** (screen
diagrams take tables from `table_links`; the edge says read or write), **Trace**
(the call path follows references, and the slice sent to the model carries the table
links), and the wiki call closure. Pages and graphs that exist today are unchanged;
an index without the new keys still works.

## Score on the 20 LK-12 questions (ours, recorded)

| Question type | Before | After |
|---|---|---|
| page_to_route | 1/4 exact, 0 wrong, 3 missing | 4/4 exact, 0 wrong, 0 missing |
| route_to_function | 4/4 exact, 0 wrong, 0 missing | 4/4 exact, 0 wrong, 0 missing |
| function_to_table | 0/4 exact, 0 wrong, 4 missing | 4/4 exact, 0 wrong, 0 missing |
| callers | 3/4 exact, 0 wrong, 1 missing | 4/4 exact, 0 wrong, 0 missing |
| impact | 4/4 exact, 0 wrong, 0 missing | 4/4 exact, 0 wrong, 0 missing |
| **All** | **12/20** | **20/20** |

More than 12 are exact, no question that was right became wrong, and no wrong item
was added (0 wrong before, 0 after).

## 12 new questions, written before the extractor was changed

`tests/fixtures/lk12/questions_lk13.json`: 4 page to route, 4 function to table,
4 callers, over commander, perf-coach and viral-radar at the LK-12 pinned commits.
Each was checked by hand against the source with grep; the `check` field names the
file and line. They were written before the change, so the fix was not fitted to them.

| Question type | Before | After |
|---|---|---|
| page_to_route | 2/4 exact, 2 missing | 4/4 exact |
| function_to_table | 0/4 exact, 4 missing | 4/4 exact |
| callers | 0/4 exact, 4 missing | 4/4 exact |
| **All** | **2/12**, 0 wrong | **12/12**, 0 wrong |

The two page-to-route questions that were already right (N03, N04, plain `fetch` and
a template string) are the controls: they did not change.

## What was measured about existing links

Rerunning the extractor on the three sources and comparing every call position with
the old index: no call vanished except two in commander `project.html` where the old
guess `/api/projects` (the first literal of a longer joined address) was replaced by
the full address. In perf-coach 104 and in commander 21 addresses were extended from
a prefix to the whole joined address; every one is the old text plus a longer tail.
SQL text that is really prose ("select the best from the list") is not taken for SQL;
a first draft did that and it was caught before the numbers above were taken.

## Run time and index size (per project, the same machine, sources from LK-12)

| Project | Run time before | Run time after | Index size before | Index size after |
|---|---|---|---|---|
| commander | 28.4 s | 21.3 to 22.3 s | 8.62 MB | 9.17 MB |
| perf-coach | 56.0 s | 55.5 to 57.1 s | 14.48 MB | 16.49 MB |
| viral-radar | 5.0 s | 6.0 to 6.8 s | 2.65 MB | 3.30 MB |

Before: three runs of the previous code (34.0 / 66.3 / 5.1 s the first time, then
28.4 / 56.0 / 5.0 s); after: two runs of the new code. Times move with machine load,
so read them as "about the same". Size grows because the index now holds the new
links and the viral-radar screens (28 to 52 screens, 0 to 118 page calls).

Two speed problems were found and fixed on the way, and are covered by a test: the
function pattern backtracked badly on a 198 KB minified script (88 s), and a second
walk over every module added about 16 s on perf-coach.

## Limits

* The answer keys were written by the coder, once, over 32 questions, and the 12 new
  ones are in the same three projects as the fix was made on. Another project would
  tell more.
* A wrapper has to pass its parameter on as the address (alone or after a prefix). A
  wrapper that picks the address from a table is marked unsure.
* ORM read or write comes from how the model is used in the function (a write call,
  `Model(...)`, `.delete()`, a query). A model on more than one table is unsure.
* SQL is read from string constants and f-strings in the same function or module.
  SQL built by joining pieces at run time is marked unsure, not guessed.
