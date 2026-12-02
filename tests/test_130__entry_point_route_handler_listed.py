"""#130: a feature whose entry point IS a route handler must list that route."""
import wiki_sections as ws


def test_root_route_handler_is_listed():
    index = {"python": {
        "modules": {
            "app/main.py": {"functions": [{"name": "reconcile", "line": 1, "end_line": 5}],
                            "calls": []},
        },
        "routes": [{"method": "POST", "path": "/api/reconcile", "file": "app/main.py",
                    "handler": "reconcile", "line": 1}],
    }}
    found = ws.endpoints_for(index, ["app/main.py::reconcile"])
    assert [(r["method"], r["path"]) for r in found] == [("POST", "/api/reconcile")]
