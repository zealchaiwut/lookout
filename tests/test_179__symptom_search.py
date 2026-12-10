"""Issue #179 — symptom search on the Trace page."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import trace_view as tv  # noqa: E402
import serve_site  # noqa: E402

VAULT = ROOT / "vault"


def _g():
    return tv.map_view.load_graphs(VAULT, "perf-coach")


def _best(q):
    g = _g()
    html = tv.render_trace_results(g, q, tv.search_extras(VAULT, "perf-coach", g))
    return html


def test_179__duplicate_activity_opens_sync_trace():
    h = _best("duplicate activity after sync")
    assert 'data-best="activity-sync-and-reconcile"' in h and 'class="chip best"' in h


def test_179__training_load_opens_its_trace():
    assert 'data-best="training-load"' in _best("training load")


def test_179__no_match_shows_five_most_traced():
    h = _best("zzzqq")
    assert "empty" in h and "No trace matches" in h and h.count("<li>") == 5
    assert h.count("<li>") == len(tv.most_traced(_g()))


def test_179__page_has_get_form_to_same_page_and_prefill():
    html = tv.render_trace_html("perf-coach", _g(), VAULT, query="training load")
    assert '<form class="trace-search"' in html and 'action="index.html" method="get"' in html
    assert 'name="q" value="training load"' in html and 'data-best="training-load"' in html


def test_179__wiki_oneliner_and_findings_are_indexed():
    g = _g()
    ex = tv.search_extras(VAULT, "perf-coach", g)
    assert ex["training-load"]["wiki"].startswith("Computes athlete training load")
    assert any(e["kind"] == "feature" and any(t == ex["training-load"]["wiki"] for _, t in e["fields"])
               for e in tv.build_index(g, ex))


def test_179__query_is_escaped():
    html = tv.render_trace_html("perf-coach", _g(), VAULT, query='"><script>x</script>')
    assert "<script>x" not in html


def test_179__server_answers_without_js(tmp_path):
    out = tmp_path / "perf-coach" / "trace"
    out.mkdir(parents=True)
    (out / "index.html").write_text(tv.render_trace_html("perf-coach", _g(), VAULT))
    h = object.__new__(serve_site.SimpleHTTPRequestHandler)
    h.valid_targets = ["perf-coach"]
    page = serve_site.Handler._trace_page(h, out / "index.html", "training load") \
        if hasattr(serve_site, "Handler") else None
    assert page is not None and b'data-best="training-load"' in page
    assert b'name="q" value="training load"' in page
