"""#191 — full UAT: no 404 on any target, no board placeholders, contrast lint."""
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import uat_crawl  # noqa: E402
import render_site  # noqa: E402


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    out = tmp_path_factory.mktemp("site191")
    subprocess.run([sys.executable, str(ROOT / "render_site.py"), "--out", str(out)],
                   check=True, capture_output=True, cwd=ROOT)
    return out


def test_no_broken_links_on_any_page(built):
    broken, _ = uat_crawl.crawl(built)
    assert broken == []


def test_no_board_placeholders(built):
    _, ph = uat_crawl.crawl(built)
    assert ph == []


def test_every_nav_page_exists_for_every_target(built):
    for target in ("asset-studio", "commander", "crux", "perf-coach", "viral-radar"):
        assert (built / target / "index.html").is_file(), target


def test_contrast_lint_passes():
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "check_contrast.py")],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout


def test_crawler_flags_missing_link_and_placeholder(tmp_path):
    (tmp_path / "index.html").write_text('<a href="gone.html">x</a><p>[N] items</p>')
    broken, ph = uat_crawl.crawl(tmp_path)
    assert broken == [("index.html", "gone.html")] and ph


def test_vault_relative_md_link_resolves_or_degrades():
    class N:
        rel = Path("projects/x/a.md")
        out_rel = Path("notes/projects/x/a.html")
    tgt = type("T", (), {"out_rel": Path("notes/map.html")})()
    idx = {"map": tgt}
    ok = render_site.render_inline("[m](../../map.md#s)", N, idx)
    assert 'href="../../map.html#s"' in ok
    dead = render_site.render_inline("[f](docs/nope.md)", N, idx)
    assert "<a " not in dead
