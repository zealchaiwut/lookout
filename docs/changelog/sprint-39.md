# sprint-39 changelog

Shipped on the sprint branch: #247, #248, #249, #251, #253, #254, #255. #250, #252 and #256 were in the dispatch but are not on the branch, so they are not documented here.

- #247: Features review queue is one grouped list (by Source, Code area or None) with a filter box, chips (All / Linked to code / Likely duplicates), collapsible groups with counts, Previous / Next with "N of M", and keys J / K / C / D / M / X.
- #248: Bulk actions in the review queue. Row and group checkboxes show a bulk bar (Dismiss, Merge into, Confirm). `POST /features/<target>/batch` (`action`, repeated `id`, `into`) runs `catalog_review.review_batch` as one read and one write, all-or-nothing; the response's `undo` is the original file text, and `action=undo` with `chunk` restores it via `catalog_review.restore_batch`. Form body limit raised from 64 KB to 1 MB.
- #249: One set of counts. A To review / Confirmed / Dismissed switch and one summary sentence replace the separate counts (`features_page.page_counts`, `project_home.py`).
- #251: Wiki topics are listed only in the left nav. A docs/calculations topic opens a draft page labelled "From your docs, not checked against code" with Confirm as feature and Dismiss buttons. "On this page" is sticky and highlights the section in view.
- #253: Shared pan and zoom viewer (`lookout.js`, `lookout.css`) for Map and Trace diagrams.
- #254: Map draws each feature whole with no split groups. Service boxes collapse and show a function count (`map_view.py`).
- #255: Trace page shows a call tree beside the diagram (`trace_view.py`). Selecting a node in either one selects it in the other. The "From X" list is replaced by a Copy as text button.
- Tests: `tests/test_247__review_queue_navigation.py`, `test_248__bulk_actions.py`, `test_249__one_set_of_counts.py`, `test_251__wiki_topics_nav.py`, `test_253__pan_zoom_viewer.py`, `test_254__map_whole_feature.py`, `test_255__trace_call_tree.py`, plus updates to existing page tests. No live HTTP calls.
