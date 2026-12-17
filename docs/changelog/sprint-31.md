# sprint-31 changelog

- #182: Wiki page layout rebuilt in `wiki_page.py` to match `Wiki.dc.html`: nav with counts, step cards with GitHub code links, contradiction findings attached to the step they concern, settings table, history rows. Works with JS off.
- #183: Answer an open question — each open question on a wiki page has a form (`POST /questions/<project>/answer`, localhost only, `serve_site.py`). `decision_candidates.answer_question` appends a decision to `decisions.md` (new shared `append_decision`), records the answer in `questions_answered.json` so the question drops off the open list, and supports an optional `supersedes` decision id (400 if it does not exist).
