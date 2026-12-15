"""#251: wiki topics only in the left nav, doc topics open as drafts, On this page is sticky + highlights (in-process)."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import render_site  # noqa: E402

CAT = """features:
  - id: training-load
    label: Training load
    area: training
    status: confirmed
  - id: acwr
    label: ACWR guardrail
    area: calculations
    status: candidate
    evidence:
      - 'docs/calculations/acwr.md: topic document'
"""
DOC = "# ACWR\n\nIntro.\n\n## Formula\n\nacute / chronic\n\n## Thresholds\n\nBelow 1.5\n"


def _build(tmp_path):
    repo = tmp_path / "repo"
    (repo / "docs" / "calculations").mkdir(parents=True)
    (repo / "docs" / "calculations" / "acwr.md").write_text(DOC)
    vault = tmp_path / "vault"
    p = vault / "projects" / "alpha"
    (p / "wiki").mkdir(parents=True)
    (p / "features.yaml").write_text(CAT)
    (p / "situation.md").write_text("# Sit\n\ntext\n")
    (p / "wiki" / "training-load.md").write_text("# Training load\n\nSummary.\n\n## How it is calculated\n\nx\n")
    (tmp_path / "targets.yaml").write_text(f"snapshot_branch: develop\ntargets:\n  alpha:\n    github: x/alpha\n    local: {repo}\n")
    out = tmp_path / "site"
    render_site.generate_site(vault, out, tmp_path / "targets.yaml")
    return out


def test_251__every_sidebar_topic_opens_a_page(tmp_path):
    out = _build(tmp_path)
    h = (out / "alpha/wiki/index.html").read_text()
    side = re.search(r'<aside class="sidebar">.*?</aside>', h, re.S).group(0)
    hrefs = re.findall(r'<a class="ft-title" href="([^"#]+)"', side) + re.findall(r'<ul class="ft-suggested">(.*?)</ul>', side, re.S)[0:0]
    hrefs += re.findall(r'href="([a-z-]+\.html)"', re.search(r'ft-suggested">.*?</ul>', side, re.S).group(0))
    assert {"training-load.html", "acwr.html"} <= set(hrefs)
    for href in hrefs:
        assert (out / "alpha/wiki" / href).is_file(), href
    body = h.split("</aside>", 1)[1]
    assert "ft-leaf" not in body and "ft-suggested" not in body


def test_251__draft_page_from_doc(tmp_path):
    h = (_build(tmp_path) / "alpha/wiki/acwr.html").read_text()
    assert "From your docs, not checked against code" in h
    assert "acute / chronic" in h
    assert "Confirm as feature" in h and "Dismiss" in h
    assert 'action="/features/alpha/confirm"' in h and 'action="/features/alpha/dismiss"' in h
    assert "nav-off" not in h


def test_251__on_this_page_links_resolve_and_highlight_script(tmp_path):
    out = _build(tmp_path)
    for rel in ("alpha/wiki/acwr.html", "alpha/wiki/training-load.html"):
        h = (out / rel).read_text()
        nav = re.search(r'<nav class="on-this-page".*?</nav>', h, re.S).group(0)
        ids = re.findall(r'href="#([^"]+)"', nav)
        assert ids
        for i in ids:
            assert f'id="{i}"' in h, (rel, i)
    assert "position: sticky" in (out / "style.css").read_text()
    js = (ROOT / "site/assets/lookout.js").read_text()
    assert "nav-current" in js and "on-this-page" in js
