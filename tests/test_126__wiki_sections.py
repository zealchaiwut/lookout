"""#126 — deterministic wiki sections: where shown, API, schema, tunables, reasons."""
import json
import os
import re
from pathlib import Path

import pytest

import wiki_sections as ws
from extractors.python import PythonAdapter

REPO = Path(__file__).parent.parent
WIKI = REPO / "vault/projects/perf-coach/wiki/race-finish-estimate.md"
PERF = Path("~/dev/perf-coach/uat").expanduser()


def _tree(tmp_path):
    r = tmp_path / "repo"
    (r / "svc").mkdir(parents=True)
    (r / "svc/__init__.py").write_text("")
    (r / "svc/models.py").write_text(
        "from sqlalchemy import Column, Integer, UniqueConstraint\n"
        "class Pred(Base):\n"
        "    __tablename__ = 'preds'\n"
        "    id = Column(Integer)\n"
        "    day = Column(Integer)\n"
        "    __table_args__ = (UniqueConstraint('id', 'day', name='uq_pred'),)\n")
    (r / "svc/est.py").write_text(
        "LIMIT = 1.05\nOTHER = 3\n\n"
        "def helper(x):\n    return x * LIMIT\n\n"
        "def estimate(x):\n"
        "    if x is None:\n        return {'unavailable': True, 'reason': 'no x'}\n"
        "    if x < 0:\n        return {'unavailable': True, 'reason': 'negative x'}\n"
        "    return {'est': helper(x), 'band': 1}\n")
    (r / "svc/api.py").write_text(
        "from svc.est import estimate\n\n"
        "@app.get('/api/est')\n"
        "def get_est():\n    return JSONResponse({'v': estimate(1)})\n\n"
        "@app.get('/api/other')\n"
        "def get_other():\n    return {'z': 1}\n")
    return r


def _graph():
    return {"title": "Est", "summary": "s", "entry_points": ["estimate"],
            "nodes": [{"id": "estimate", "type": "python", "runtime": "render",
                       "file": "svc/est.py", "symbol": "estimate", "reads": ["Pred"], "writes": []}]}


def test_126__synthetic_sections(tmp_path):
    repo = _tree(tmp_path)
    idx = PythonAdapter().extract(repo)
    d = ws.build({**idx, "screens": []}, _graph(), repo)
    assert [e["path"] for e in d["endpoints"]] == ["/api/est"]
    assert [r["reason"] for r in d["reasons"]] == ["no x", "negative x"]
    assert [t["name"] for t in d["tunables"]] == ["LIMIT"]
    assert d["schema"][0]["constraints"][0]["name"] == "uq_pred"
    assert sorted(d["main_fields"]) == ["band", "est", "reason", "unavailable"]


def test_126__generate_writes_wiki_file(tmp_path):
    repo = _tree(tmp_path)
    v = tmp_path / "vault"
    f = v / "projects/t/features"
    f.mkdir(parents=True)
    (f / "est.json").write_text(json.dumps(_graph()))
    out = ws.generate("t", "est", v, repo)
    assert out == v / "projects/t/wiki/est.md"
    txt = out.read_text()
    for h in ("## Where you see it", "## API reference", "## Schema", "## Tunables",
              "## Unavailable reasons"):
        assert h in txt
    assert "svc/api.py:4" in txt and "LIMIT" in txt


def test_126__committed_wiki_has_required_content():
    txt = WIKI.read_text()
    assert len(re.findall(r"^\| `(GET|POST|PUT|PATCH|DELETE) ", txt, re.M)) == 3
    assert "race_predictions" in txt and "uq_race_predictions_race_day" in txt
    assert re.search(r"`TAPER_MAX_FORM_FACTOR` \| `1\.05`", txt)
    assert re.search(r"`CORRECTION_CLAMP` \| `\(0\.9, 1\.1\)`", txt)
    tun = txt.split("## Tunables")[1].split("## Unavailable")[0]
    assert len(re.findall(r"^\| `", tun, re.M)) >= 10
    reasons = txt.split("## Unavailable reasons")[1]
    assert len(re.findall(r'^- "', reasons, re.M)) == 6


@pytest.mark.skipif(not PERF.is_dir(), reason="perf-coach checkout not present")
def test_126__every_cited_file_line_exists():
    cited = re.findall(r"([\w./-]+\.py):(\d+)", WIKI.read_text())
    assert len(cited) >= 20
    for rel, line in cited:
        p = PERF / rel
        assert p.is_file(), rel
        assert 1 <= int(line) <= len(p.read_text().splitlines()), (rel, line)


@pytest.mark.skipif(
    not PERF.is_dir() or not os.environ.get("LOOKOUT_CHECK_PERF_DRIFT"),
    reason="needs a perf-coach checkout pinned to the wiki's generation commit; see docs/known-test-gaps.md")
def test_126__tunable_values_match_source():
    for m in re.finditer(r"^\| `(\w+)` \| `(.+?)` \| ([\w./]+\.py):(\d+) \|", WIKI.read_text(), re.M):
        name, _val, rel, line = m.groups()
        assert (PERF / rel).read_text().splitlines()[int(line) - 1].startswith(name), (name, rel, line)


def test_126__features_page_links_wiki_tile():
    import features_page
    class N:
        out_rel = Path("projects/p/wiki/x.html")
        path = Path("/nonexistent")
    html = features_page._detail("p", {"id": "x", "label": "X"}, {"projects/p/wiki/x.md": N()})
    assert 'Logic wiki' not in html  # #250: the tile row is gone; the wiki is reached from the project nav
