import map_view


def test_217__long_labels_wrapped_not_truncated():
    title = "a_very_long_function_name_that_exceeds_twenty_four_chars.handler"
    f = {"slug": "s", "title": "t", "edges": [],
         "nodes": {"a": {"title": title, "tag": "PY", "rank": 0, "row": 0}}}
    svg = map_view._svg(f)
    assert "…" not in svg
    import re
    text = "".join(re.findall(r'font-size="12">([^<]*)</text>', svg))
    assert text == title
