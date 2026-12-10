"""#205: the fleet landing is a project picker (in-process, no HTTP)."""
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import render_site  # noqa: E402

VAULT = ROOT / "vault"


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    out = tmp_path_factory.mktemp("site205")
    render_site.generate_site(VAULT, out)
    return out


def _cards(h):
    return re.findall(r'<a class="card" href="([^"]*)">(.*?)</a>', h, re.S)


def test_205__one_card_per_project_with_real_counts(site):
    h = (site / "index.html").read_text()
    targets = render_site.load_targets_config(None)["targets"]
    cards = _cards(h)
    assert len(cards) == len(targets) >= 5
    for label in ("Confirmed features", "Pending features", "Findings to triage", "Last capture", "Last resync"):
        assert all(label in body for _, body in cards)
    assert not any("placeholder" in b.lower() or "lorem" in b.lower() for _, b in cards)


def test_205__every_card_opens_its_project(site):
    h = (site / "index.html").read_text()
    for href, body in _cards(h):
        name = re.search(r"<h3>([^<]+)</h3>", body).group(1)
        assert href == f"{name}/index.html"
        assert (site / href).is_file()


def test_205__counts_match_catalog(site):
    import features_page
    h = (site / "index.html").read_text()
    for href, body in _cards(h):
        name = href.split("/")[0]
        feats = features_page.visible(features_page.load(VAULT, name))
        conf = sum(1 for f in feats if f.get("status") == "confirmed")
        assert f"<dt>Confirmed features</dt><dd>{conf}</dd>" in body
        assert f"<dt>Pending features</dt><dd>{len(feats) - conf}</dd>" in body


def test_205__nav_only_overview_and_vault_link(site):
    h = (site / "index.html").read_text()
    nav = re.search(r'<nav class="shell-nav".*?</nav>', h, re.S).group(0)
    assert re.findall(r'href="([^"]*)"', nav) == ["index.html"]
    assert re.search(r'<p class="fleet-vault"><a href="notes/[^"]+">Vault</a>', h)
    assert (site / re.search(r'fleet-vault"><a href="([^"]+)"', h).group(1)).is_file()
