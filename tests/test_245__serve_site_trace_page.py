"""Issue #245 — _trace_page uses the project from the page path."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import serve_site  # noqa: E402


class _H:
    valid_targets = ["alpha", "beta"]
    
    _trace_page = serve_site.Handler._trace_page


def _h(out):
    h = _H()
    h.out_dir = out
    h.vault_dir = out / "vault"
    return h


def test_245__project_from_path(tmp_path):
    h = _h(tmp_path)
    assert serve_site._trace_project(tmp_path / "beta" / "trace" / "index.html", h.valid_targets) == "beta"


def test_245__undeterminable_project_is_none(tmp_path):
    h = _h(tmp_path)
    for p in (tmp_path / "gamma" / "trace" / "index.html", tmp_path / "trace" / "index.html",
              tmp_path.parent / "x" / "trace" / "index.html"):
        assert serve_site._trace_project(p, h.valid_targets) is None
        assert h._trace_page(p, "q") is None


def test_245__trace_page_searches_path_project(tmp_path, monkeypatch):
    import trace_view as tv
    seen = []
    monkeypatch.setattr(tv.map_view, "load_graphs", lambda v, p: seen.append(p) or {})
    monkeypatch.setattr(tv, "search_extras", lambda *a: {})
    monkeypatch.setattr(tv, "render_trace_results", lambda *a: "")
    page = tmp_path / "beta" / "trace" / "index.html"
    page.parent.mkdir(parents=True)
    page.write_text('<form><input type="search" name="q" value=""></form>')
    assert _h(tmp_path)._trace_page(page, "x") is not None
    assert seen == ["beta"]
