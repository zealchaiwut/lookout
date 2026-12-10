"""Issue #182: wiki page layout rebuilt to Wiki.dc.html. In-process, no network."""
import json
import re
import shutil
from pathlib import Path

import pytest

import render_site as rs

ROOT = Path(__file__).resolve().parent.parent
REAL = ROOT / "vault" / "projects" / "perf-coach"

WIKI = """---
title: Est — logic wiki
owner: machine
feature: est
---

# Est

Predicts a finish time from recent efforts.

## Where you see it

Call path: `GET /api/est` → `f` (runtime: render, neon)

## API reference

| Endpoint | Handler | Response fields |
|---|---|---|
| `GET /api/est` | `get_est` — svc/a.py:1 | — |
| `GET /api/est2` | `get_est2` — svc/a.py:2 | — |

## Tunables

| Constant | Value | Location |
|---|---|---|
| `EXPONENT` | `1.06` | svc/b.py:5 |
| `UNUSED_CONST` | `7` | svc/b.py:6 |

## How it is calculated

_LLM-written, verified._

1. **Load data** — `x = load()` (svc/a.py:3) — reads workouts
2. **Scale it** — `y = x * EXPONENT` (svc/b.py:9)
3. **Pick** — `z = max(y, c)` (svc/a.py:20)
4. **Choose which wins** — `w = newer(z)` (svc/c.py:25) — reads z

## Open questions

- Is it newer or calibrated?
- Second one?

## Debug

### Stale docs

- `README.md` — last edited 2026-08-05; 1 later commit(s) touched this feature's files:
  - `d1380635` 2026-08-06 a change

### Contradiction candidates (unconfirmed)

- Candidate: docstring says calibration always wins, code keeps newer
  - doc: "calibration always wins" — svc/c.py:3
  - code: "newer(z)" — svc/c.py:25
"""

HIST = {"project": [], "nodes": {}, "features": {"est": [
    {"date": "2026-02-02", "timestamp": "2026-02-02T00:00:00", "sprint": "sprint-2", "issues": [8],
     "pr": 5, "commit": "bbbb2222", "title": "Race-first season", "supersedes": [
         {"issue": 3, "commit": "aaaa1111", "via": "explicit"}]},
    {"date": "2026-01-01", "timestamp": "2026-01-01T00:00:00", "sprint": "sprint-1", "issues": [3],
     "pr": None, "commit": "aaaa1111", "title": "Projection GET writes predictions", "supersedes": []}]}}

LOG = "# Decisions\n\n## TED1 — Stop writing\n\n> stop it\n\nfeature: est\nconfirmed_from: pr 5\n"


def build(tmp_path, wiki=WIKI):
    v = tmp_path / "vault"
    p = v / "projects/t"
    (p / "wiki").mkdir(parents=True)
    (p / "wiki/est.md").write_text(wiki)
    (p / "wiki/est-sibling.md").write_text("# Sibling\n\n## How it is calculated\n\n")
    (p / "situation.md").write_text("# S\n")
    (p / "history.json").write_text(json.dumps(HIST))
    (p / "decisions.md").write_text(LOG)
    (p / "features.yaml").write_text(
        "features:\n- id: est\n  label: Est\n  area: Racing\n  status: confirmed\n  screens: [Performance]\n"
        "  entry_points: ['svc/a.py::f']\n  evidence:\n  - 'svc/a.py: x'\n"
        "- id: est-sibling\n  label: Sibling feature\n  area: Racing\n  status: confirmed\n"
        "  entry_points: ['svc/a.py::g']\n  evidence:\n  - 'svc/a.py: y'\n"
        "- id: other\n  label: Other area\n  area: Plan\n  status: confirmed\n"
        "  entry_points: ['svc/a.py::h']\n  evidence:\n  - 'svc/a.py: z'\n")
    out = tmp_path / "site"
    rs.generate_site(v, out)
    return (out / "t/wiki/est.html").read_text()


def _section(page, sid):
    m = re.search(rf'<section[^>]*id="{sid}".*?</section>', page, re.S)
    assert m, sid
    return m.group(0)


def test_182__header_kind_title_summary_chips_links(tmp_path):
    page = build(tmp_path)
    assert "Feature · confirmed · Racing" in page
    assert "Predicts a finish time from recent efforts." in page
    assert "render" in page and "neon" in page          # runtimes
    assert "No LLM" in page
    assert "Used by 2 callers" in page
    hdr = re.search(r'<header class="wiki-head".*?</header>', page, re.S).group(0)
    for label in ("Map", "Diagram", "Trace"):
        assert re.search(rf'<a href="[^"]+">{label}</a>', hdr), label


def test_182__where_it_shows_screen_name_card(tmp_path):
    page = build(tmp_path)
    assert 'class="screen-card"' in page and "Performance" in page and "Where it shows" in page


def test_182__left_nav_siblings_and_counts(tmp_path):
    page = build(tmp_path)
    nav = re.search(r'<nav class="on-this-page".*?</nav>', page, re.S).group(0)
    # #208: the feature list moved to the sidebar; On this page is only the page's own sections.
    assert "Sibling feature" not in nav and "Other area" not in nav and "On this page" in nav
    assert "Open questions · 2" in nav and "Known issues · 2" in nav
    for t in re.findall(r'href="#([^"]+)"', nav):
        assert f'id="{t}"' in page, t


def test_182__step_cards_verified_and_docs_disagree_linked(tmp_path):
    page = build(tmp_path)
    calc = _section(page, "calc")
    cards = re.findall(r'<li class="step-card[^"]*" id="step-(\d+)">(.*?)</li>', calc, re.S)
    assert [n for n, _ in cards] == ["1", "2", "3", "4"]
    for n, body in cards[:3]:
        assert "Verified" in body and "Docs disagree" not in body
    assert "Docs disagree" in cards[3][1]
    assert re.search(r'href="(\.\./)+(t/)?findings/index\.html#f-[0-9a-f]{10}"', cards[3][1])
    assert "svc/c.py:25" in cards[3][1] and "Choose which wins" in cards[3][1]


def test_182__settings_table_columns_and_values(tmp_path):
    page = build(tmp_path)
    s = _section(page, "settings")
    for h in ("Name", "Value", "What it changes", "Where"):
        assert f">{h}</th>" in s
    assert "EXPONENT" in s and "1.06" in s and "Scale it" in s and "svc/b.py:5" in s
    assert "[value]" not in page


def test_182__history_one_row_per_sprint_with_decisions_and_replaces(tmp_path):
    page = build(tmp_path)
    h = _section(page, "history")
    rows = re.findall(r'<div class="h-row[ "]', h)
    assert len(rows) == 2
    assert "<b>Race-first season</b>" in h                      # decision in bold
    assert "replaces #3" in h and 'href="#ev-aaaa1111"' in h
    assert re.search(r'<s>Projection GET writes predictions</s>', h)   # superseded, struck
    assert 'class="h-row superseded"' in h


def test_182__known_issues_and_questions(tmp_path):
    page = build(tmp_path)
    k = _section(page, "issues")
    assert "README.md is 1 commit behind the code" in k and "docstring says calibration always wins" in k
    q = _section(page, "questions")
    assert "Is it newer or calibrated?" in q


def test_182__works_without_javascript(tmp_path):
    page = build(tmp_path)
    body = page.split("<main", 1)[-1]
    assert " hidden" not in body.split('data-history')[1]
    assert "<script" not in _section(page, "calc")


@pytest.mark.parametrize("slug", ["race-finish-estimate", "plan-matching", "training-load"])
def test_182__real_perf_coach_pages_render_real_values(tmp_path, slug):
    v = tmp_path / "vault"
    d = v / "projects/perf-coach"
    (d / "wiki").mkdir(parents=True)
    (d / "features").mkdir()
    shutil.copy(REAL / "wiki" / f"{slug}.md", d / "wiki")
    shutil.copy(REAL / "features" / f"{slug}.json", d / "features")
    shutil.copy(REAL / "features.yaml", d)
    (d / "situation.md").write_text("# S\n")
    out = tmp_path / "site"
    rs.generate_site(v, out)
    page = (out / f"perf-coach/wiki/{slug}.html").read_text()
    assert not re.search(r"\[value\]|\bTODO\b|lorem|\{\{", page, re.I)
    assert re.search(r'class="step-card', page) and 'id="calc"' in page
    assert "Used by" in page and ("No LLM" in page or "LLM" in page)
    if slug == "race-finish-estimate":
        assert "1.06" in _section(page, "settings") and "RIEGEL_EXPONENT" in page
        assert "Docs disagree" in _section(page, "calc")
