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
    return re.findall(r'<a class="card"[^>]*data-fleet-card[^>]*href="([^"]*)">(.*?)</a>', h, re.S)


def test_205__one_card_per_project_with_real_counts(site):
    h = (site / "index.html").read_text()
    targets = render_site.load_targets_config(None)["targets"]
    cards = _cards(h)
    assert len(cards) == len(targets) >= 5
    for label in ("confirmed features", "known issues"):
        assert all(label in body for _, body in cards)
    assert not any("placeholder" in b.lower() or "lorem" in b.lower() for _, b in cards)


def test_205__every_card_opens_its_project(site):
    h = (site / "index.html").read_text()
    for href, body in _cards(h):
        name = re.search(r"<h3>([^<]+)</h3>", body).group(1)
        assert href.startswith(f"{name}/")
        assert (site / href.split("#")[0]).is_file()


def test_205__counts_match_catalog(site):
    import features_page
    h = (site / "index.html").read_text()
    for href, body in _cards(h):
        name = href.split("/")[0]
        feats = features_page.visible(features_page.load(VAULT, name))
        conf = sum(1 for f in feats if f.get("status") == "confirmed")
        assert f"{conf} confirmed features" in body
        assert "Pending features" not in body  # #298: not a problem


def test_205__nav_only_overview_and_vault_link(site):
    h = (site / "index.html").read_text()
    nav = re.search(r'<nav class="shell-nav".*?</nav>', h, re.S).group(0)
    assert re.findall(r'href="([^"]*)"', nav) == ["index.html"]
    assert re.search(r'<p class="fleet-vault"><a href="notes/[^"]+">Vault</a>', h)
    assert (site / re.search(r'fleet-vault"><a href="([^"]+)"', h).group(1)).is_file()
