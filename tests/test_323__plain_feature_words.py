"""#323: one short name per feature on every page; sentence in feature_context."""
import json
import shutil
from pathlib import Path

import pytest
import yaml

import feature_words
import features_page
import lookout_query
import map_view
import project_home
import wiki_page

REPO = Path(__file__).resolve().parent.parent
REAL = REPO / "vault"
RAW = "Week Board (week-board) Execution Graph"


@pytest.fixture()
def vault(tmp_path):
    p = tmp_path / "vault" / "projects"
    p.mkdir(parents=True)
    shutil.copytree(REAL / "projects" / "perf-coach", p / "perf-coach",
                    ignore=shutil.ignore_patterns("raw", "atlas"))
    return tmp_path / "vault"


def test_words_file_has_six_features_three_groups():
    w = feature_words.load(REAL, "perf-coach")
    assert len(w) == 6
    assert {e["group"] for e in w.values()} == {
        "Getting your data in", "Understanding your training", "Planning your week"}
    assert all(e["name"] and e["sentence"] and e["question"] for e in w.values())


def test_same_short_name_everywhere(vault):
    words = feature_words.load(vault, "perf-coach")
    graphs = map_view.load_graphs(vault, "perf-coach")  # Map and Trace read these
    assert graphs["week-board"]["title"] == words["week-board"]["name"] == "Week board"
    assert RAW not in {g["title"] for g in graphs.values()}
    assert wiki_page._graph(vault, "perf-coach", "week-board")["title"] == "Week board"
    cat = {f["id"]: f["label"] for f in features_page.load(vault, "perf-coach")}
    sidebar = {e["slug"]: e["title"] for e in features_page.catalog_entries(vault, "perf-coach")}
    cards = {c["id"]: c["label"] for c in project_home.feature_cards(vault, "perf-coach")}
    ctx = lookout_query.feature_context("perf-coach", "week-board", vault=vault)
    for fid, w in words.items():
        assert cat[fid] == sidebar[fid] == w["name"]
        if fid in cards:
            assert cards[fid] == w["name"]
        if fid in graphs:
            assert graphs[fid]["title"] == w["name"]
    assert ctx["label"] == "Week board"


def test_fallback_without_words_never_raw_title(vault):
    (vault / "projects" / "perf-coach" / "feature_words.yaml").unlink()
    graphs = map_view.load_graphs(vault, "perf-coach")
    assert graphs["week-board"]["title"] == "Week board"  # catalog label, not the raw doc title
    assert all("Execution Graph" not in g["title"] for g in graphs.values())
    ctx = lookout_query.feature_context("perf-coach", "week-board", vault=vault)
    assert ctx["sentence"]  # graph summary
    assert "Execution Graph" not in ctx["markdown"] if "markdown" in ctx else True


def test_feature_context_has_sentence_and_old_fields(vault):
    ctx = lookout_query.feature_context("perf-coach", "week-board", vault=vault)
    assert ctx["sentence"] == "Drafts your training week, balances the muscle groups, and puts it on your calendar."
    for k in ("project", "feature", "label", "status", "commit", "budget", "cut", "sections"):
        assert k in ctx
    assert ctx["sections"]["summary"] == [ctx["sentence"]]


def test_features_yaml_not_rewritten(vault):
    p = vault / "projects" / "perf-coach" / "features.yaml"
    before = p.read_text()
    features_page.load(vault, "perf-coach")
    assert p.read_text() == before


def test_clean_title():
    assert feature_words.clean_title(RAW, "week-board") == "Week Board"
    assert feature_words.is_raw_title(RAW)
