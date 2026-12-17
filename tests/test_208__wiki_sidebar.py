"""#208: wiki feature list in the sidebar, Not written yet + Write it, Suggested topics (in-process, no HTTP)."""
import io
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import render_site  # noqa: E402
import uat_crawl  # noqa: E402

CAT = """features:
  - id: training-load
    label: Training load
    area: training
    status: confirmed
  - id: activity-sync
    label: Activity sync
    area: integrations
    status: confirmed
  - id: acwr
    label: ACWR guardrail
    area: calculations
    status: candidate
    evidence:
      - 'docs/calculations/acwr.md: topic document'
  - id: other
    label: Other candidate
    area: x
    status: candidate
    evidence:
      - 'README.md: feature table entry'
"""


def _build(tmp_path):
    base = tmp_path
    vault = base / "vault"
    p = vault / "projects" / "alpha"
    (p / "wiki").mkdir(parents=True)
    (p / "features.yaml").write_text(CAT)
    (p / "situation.md").write_text("# Sit\n\ntext\n")
    (p / "wiki" / "training-load.md").write_text("# Training load\n\nSummary.\n\n## How it is calculated\n\nx\n")
    (base / "targets.yaml").write_text("snapshot_branch: develop\ntargets:\n  alpha:\n    github: x/alpha\n")
    out = base / "site"
    render_site.generate_site(vault, out, base / "targets.yaml")
    return out


def test_208__list_in_sidebar_and_index(tmp_path):
    out = _build(tmp_path)
    for rel in ("alpha/wiki/index.html", "alpha/wiki/training-load.html"):
        h = (out / rel).read_text()
        side = re.search(r'<aside class="sidebar">.*?</aside>', h, re.S).group(0)
        assert 'href="training-load.html"' in side
        assert "Activity sync" in side and "Not written yet" in side
        assert "Write it" in side
    body = (out / "alpha/wiki/index.html").read_text().split("</aside>", 1)[1]
    assert "wiki-index" not in body and "wiki-missing" not in body


def test_208__current_page_highlighted(tmp_path):
    h = (_build(tmp_path) / "alpha/wiki/training-load.html").read_text()
    assert re.search(r'ft-leaf current"[^>]*>.*?<a class="ft-title" href="training-load.html" aria-current="page"', h, re.S)
    assert "On this page" in h


def test_208__suggested_links_to_features_review(tmp_path):
    h = (_build(tmp_path) / "alpha/wiki/index.html").read_text()
    assert "Suggested" in h
    assert 'href="acwr.html"' in h  # #251: opens a draft page
    assert "other" not in re.search(r'ft-suggested">.*?</ul>', h, re.S).group(0).lower().replace("acwr", "")
    assert "nav-off" not in h


def test_208__write_endpoint_runs_only_wiki_stages(tmp_path, monkeypatch):
    import serve_site
    import resync
    out = _build(tmp_path)
    calls = []
    monkeypatch.setattr(resync, "write_wiki", lambda p, f, v, t: (calls.append((p, f)) or (True, "written")))
    h = serve_site.Handler.__new__(serve_site.Handler)
    h.vault_dir, h.out_dir, h.targets_yaml, h.valid_targets = tmp_path / "vault", out, tmp_path / "targets.yaml", ["alpha"]
    h.headers = {"Accept": "application/json"}
    sent = []
    h._send = lambda code, body, ct="": sent.append((code, body))
    h._wiki_write("/wiki/alpha/activity-sync/write")
    assert calls == [("alpha", "activity-sync")] and sent[0][0] == 200
    h._wiki_write("/wiki/alpha/nope/write")      # not a confirmed feature
    h._wiki_write("/wiki/zzz/activity-sync/write")  # unknown target
    assert [c for c, _ in sent[1:]] == [404, 404] and len(calls) == 1


def test_208__write_wiki_without_graph_is_refused(tmp_path):
    import resync
    ok, note = resync.write_wiki("alpha", "activity-sync", tmp_path / "vault", tmp_path / "t.yaml")
    assert not ok and "Resync" in note


def test_208__crawl_has_no_failures_on_wiki_index_or_suggested_links(tmp_path):
    out = _build(tmp_path)
    bad = [x for v in uat_crawl.static_checks(out).values() for x in v
           if x.startswith("alpha/wiki/index.html") or "#d-alpha-" in x]
    assert bad == []
