"""#324: Features opens on what the app does; every page lists the same confirmed set."""
import shutil
from pathlib import Path

import pytest
import yaml

import features_page
import map_view
import render_site
import wiki_page

REPO = Path(__file__).resolve().parent.parent
REAL = REPO / "vault"


@pytest.fixture()
def vault(tmp_path):
    p = tmp_path / "vault" / "projects"
    p.mkdir(parents=True)
    shutil.copytree(REAL / "projects" / "perf-coach", p / "perf-coach", ignore=shutil.ignore_patterns("raw", "atlas"))
    return tmp_path / "vault"


def test_real_catalog_confirms_training_load():
    feats = yaml.safe_load((REAL / "projects/perf-coach/features.yaml").read_text())["features"]
    assert {f["id"] for f in feats if f["status"] == "confirmed"} >= {"training-load"}
    assert len(features_page.confirmed(features_page.load(REAL, "perf-coach"))) == 6


def test_cards_by_group_with_links(vault):
    h = features_page.render_home(vault, "perf-coach")
    assert h.count('class="ft-card"') == 6
    assert h.count('class="ft-group"') == 3
    for g in ("Getting your data in", "Understanding your training", "Planning your week"):
        assert f"<h2>{g}</h2>" in h
    assert 'data-ref="ft.title"' in h and "6 features you have confirmed" in h
    assert "You see it:" in h and "Page not written yet" in h
    assert 'href="../wiki/training-load.html">Read about it' in h
    assert 'href="../map/training-load.html">Map' in h and 'href="../trace/training-load.html">Trace' in h


def test_banner_after_cards_counts_real_pending(vault):
    feats = features_page.load(vault, "perf-coach")
    pending = sum(1 for f in feats if f["status"] == "candidate")
    h = features_page.render_home(vault, "perf-coach")
    assert h.index("ft-groups") < h.index('data-ref="ft.sort-banner"')
    assert f"<b>{pending} more names were found in your docs.</b>" in h
    assert 'href="sort.html">Sort names' in h


def test_no_confirmed_features_shows_banner_and_explanation(vault):
    p = vault / "projects/perf-coach/features.yaml"
    p.write_text(p.read_text().replace("status: confirmed", "status: candidate"))
    h = features_page.render_home(vault, "perf-coach")
    assert 'class="ft-card"' not in h
    assert 'data-ref="ft.sort-banner"' in h and "No features are confirmed" in h and "Sort names" in h


def test_all_pages_same_confirmed_set(vault):
    want = {f["id"] for f in features_page.confirmed(features_page.load(vault, "perf-coach"))}
    assert len(want) == 6
    # the sidebar tree lists the confirmed entries (candidates are only counted in its pending box)
    assert {e["slug"] for e in features_page.catalog_entries(vault, "perf-coach")
            if e["status"] == "confirmed"} == want
    assert set(map_view.load_graphs(vault, "perf-coach")) == want
    assert {f["id"] for f in wiki_page.confirmed_features(vault, "perf-coach")} == want
    import project_home
    assert {c["id"] for c in project_home.feature_cards(vault, "perf-coach")} == want


def test_site_writes_home_and_sort_pages(vault, tmp_path):
    out = tmp_path / "site"
    render_site.generate_site(vault, out)
    home = (out / "perf-coach/features/index.html").read_text()
    sort = (out / "perf-coach/features/sort.html").read_text()
    assert 'data-ref="ft.sort-banner"' in home and "fp-list" not in home
    assert "fp-list" in sort


def test_old_suggestion_link_redirects_to_sort_page():
    js = (REPO / "site/assets/lookout.js").read_text()
    assert 'sort.html" + location.hash' in js and '"#d-"' in js
    assert "innerHTML" not in js
