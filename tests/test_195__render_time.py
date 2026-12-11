"""#195: generate_site hot paths are cached/cheap so render time keeps margin under the smoke limit."""
import difflib
import json
from pathlib import Path

import feature_catalog
import features_page
import render_site


def test_195__label_close_matches_difflib():
    pairs = [("user login flow", "user login flows"), ("billing export", "search index"),
             ("a" * 20, "a" * 19 + "b"), ("checkout", "check out page extra")]
    for a, b in pairs:
        assert features_page._label_close(a, b) == (difflib.SequenceMatcher(None, a, b).ratio() >= 0.9)


def test_195__relative_href_unchanged_and_cached():
    a, b = Path("projects/x/a.html"), Path("projects/y/b/c.html")
    assert render_site._relative_href(a, b) == "../y/b/c.html"
    assert render_site._relative_href(a, b) == "../y/b/c.html"
    assert (a, b) in render_site._HREF_CACHE


def test_195__index_screens_parses_code_index_once(tmp_path, monkeypatch):
    d = tmp_path / "projects" / "p" / "raw" / "2026-01-01"
    d.mkdir(parents=True)
    (d / "code_index.json").write_text(json.dumps({"screens": [{"screen": "Home"}, {"screen": "Cart"}]}))
    calls = []
    real = feature_catalog.latest_code_index
    monkeypatch.setattr(feature_catalog, "latest_code_index",
                        lambda *a, **k: calls.append(1) or real(*a, **k))
    assert render_site._index_screens(tmp_path, "p") == ["Home", "Cart"]
    assert render_site._index_screens(tmp_path, "p") == ["Home", "Cart"]
    assert len(calls) == 1
    assert render_site._index_screens(tmp_path, "none") == []
