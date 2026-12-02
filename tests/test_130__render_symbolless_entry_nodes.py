"""#130: wiki render must not crash when an entry-point node has no symbol/runtime."""
import wiki_sections as ws


def test_render_survives_nodes_without_symbol_or_runtime():
    graph = {"title": "T", "summary": "s", "entry_points": ["api_x", "fn_y"],
             "nodes": [{"id": "api_x"},  # route-ish node: no symbol, no file
                       {"id": "fn_y", "symbol": "do_y", "file": "a.py", "runtime": "render"}]}
    data = {"endpoints": [], "schema": [], "tunables": [], "reasons": [], "fields": [],
            "screens": [], "main_fields": []}
    try:
        out = ws.render("t", "T", graph, data)
    except KeyError as e:  # pragma: no cover
        raise AssertionError(f"render crashed on missing key {e}")
    assert "`do_y`" in out and "(runtime: render)" in out
