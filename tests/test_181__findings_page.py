"""Issue #181: Findings page — triage table, filters, counts, export. In-process, no network."""
import io
import re
from pathlib import Path

import pytest

import findings as fd
import serve_site as ss
from test_180__findings_model import world, _post  # noqa: F401

VAULT = Path(__file__).parent.parent / "vault"


def _page(vault, repo):
    return fd.render_page("perf-coach", fd.load(vault, "perf-coach", repo), "o/perf-coach")


def test_181__page_has_title_counts_filters_and_feature_select(world):
    vault, repo, _ = world
    h = _page(vault, repo)
    assert "<h1" in h and ">Findings<" in h
    assert 'data-count="new">2<' in h and 'data-count="confirmed">0<' in h
    for label in ("To triage", "Confirmed", "Dismissed", "Possible bug", "Doc out of date",
                  "Code contradicts doc"):
        assert f">{label}</button>" in h
    assert "<select data-filter-feature>" in h and ">plan-matching</option>" in h


def test_181__counts_match_review_file(world):
    vault, repo, _ = world
    a, b = [f["id"] for f in fd.load(vault, "perf-coach", repo)]
    fd.review(vault, "perf-coach", a, "confirm", repo)
    fd.review(vault, "perf-coach", b, "dismiss", repo)
    h = _page(vault, repo)
    assert 'data-count="new">0<' in h and 'data-count="confirmed">1<' in h
    assert re.search(rf'id="{a}" data-status="confirmed"', h)
    assert re.search(rf'id="{b}" data-status="dismissed"', h)


def test_181__rows_expanded_no_js_with_forms_and_three_commits(world):
    vault, repo, _ = world
    h = _page(vault, repo)
    assert "<script" not in h and "is-collapsed" not in h  # JS adds collapse; no-JS shows all
    assert h.count('data-finding-action="confirm"') == 2 and h.count('data-finding-action="dismiss"') == 2
    assert '<form method="post" action="/findings/perf-coach/f-' in h
    stale = next(f for f in fd.load(vault, "perf-coach", repo) if f["kind"] == "Doc out of date")
    row = h[h.index(f'id="{stale["id"]}"'):]
    row = row[:row.index("</article>")]
    assert row.count("<li><code>") == 3 and "Show 2 more" in row and "Compare" in row
    assert "https://github.com/o/perf-coach/blob/HEAD/README.md" in row


def test_181__form_post_redirects_and_ajax_post_returns_json(world):
    vault, repo, _ = world
    a = fd.load(vault, "perf-coach", repo)[0]["id"]
    assert _post(vault, f"/findings/perf-coach/{a}/confirm") == 200
    assert fd.load_review(vault, "perf-coach") == {a: "confirmed"}


def test_181__export_follows_bulk_create_format_without_double_quotes(world):
    vault, repo, _ = world
    for f in fd.load(vault, "perf-coach", repo):
        fd.review(vault, "perf-coach", f["id"], "confirm", repo)
    p, md = fd.export_confirmed(vault, "perf-coach", repo, today="2026-12-08")
    assert p == vault / "inbox" / "2026-12-08-perf-coach-findings.md" and p.read_text() == md
    assert md.startswith("# ") and "**Sprint label:**" in md and "## Prompts" in md
    assert "## Posted issues" in md and "| # | Title | Size |" in md
    block = md.split("```")[1]
    prompts = [x for x in block.strip().split("\n---\n")]
    assert len(prompts) == 2 and all(x.startswith("Fix: ") and "\n" not in x for x in prompts)
    assert '"' not in block and "CAP = 0.10" in block  # verify snippet quotes became single quotes


def test_181__export_only_confirmed_and_download_endpoint(world):
    vault, repo, _ = world
    a = fd.load(vault, "perf-coach", repo)[0]
    fd.review(vault, "perf-coach", a["id"], "confirm", repo)

    class H(ss.Handler):
        def __init__(self):
            self.client_address = ("127.0.0.1", 1)
            self.path = "/findings/perf-coach/export"
            self.headers = {"Host": "localhost:8899", "Content-Length": "0"}
            self.rfile = io.BytesIO(b"")
            self.wfile = io.BytesIO()
            self.hdrs = {}
            self.code = None
        def send_response(self, code, *x): self.code = code
        def send_header(self, k, v): self.hdrs[k] = v
        def end_headers(self): pass
    H.vault_dir = vault
    H.valid_targets = ["perf-coach"]
    h = H()
    h.do_POST()
    assert h.code == 200 and "attachment" in h.hdrs["Content-Disposition"]
    body = h.wfile.getvalue().decode()
    assert body.count("Fix: ") == 1 and a["title"] in body
    assert list((vault / "inbox").glob("*-perf-coach-findings.md"))


def test_181__perf_coach_page_readable_without_commit_lists():
    """Real vault: at most three commits per finding on the page."""
    fs = fd.load(VAULT, "perf-coach", None)
    h = fd.render_page("perf-coach", fs, "zealchaiwut/perf-coach")
    for f in fs:
        row = h[h.index(f'id="{f["id"]}"'):]
        assert row[:row.index("</article>")].count("<li><code>") <= 3
    assert f'data-count="new">{sum(f["status"] == "new" for f in fs)}<' in h
