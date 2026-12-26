"""#325: evidence for a name: no migrations/tests, exact file first, top 5, GitHub links, plain doc text."""
import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import features_page as fp  # noqa: E402

def _mod(p, fns=()):
    return {"path": p, "functions": [{"name": n, "line": 7, "end_line": 9} for n in fns], "classes": [], "calls": []}

INDEX = {"python": {
    "modules": {
        "alembic/versions/001_add_tss.py": _mod("alembic/versions/001_add_tss.py", ["upgrade_tss"]),
        "tests/test_tss.py": _mod("tests/test_tss.py", ["test_tss"]),
        "backend/services/tss.py": _mod("backend/services/tss.py", ["compute_tss"]),
        "backend/services/tss_helpers.py": _mod("backend/services/tss_helpers.py", ["tss_a", "tss_b"]),
        "backend/other.py": _mod("backend/other.py", ["tss_c", "tss_d"])},
    "routes": [{"method": "GET", "path": "/api/tss", "file": "backend/api.py", "line": 12, "handler": "t"}],
    "models": [{"class": "T", "table": "tss_daily", "columns": [], "file": "backend/models.py", "line": 3},
               {"class": "M", "table": "tss_mig", "columns": [], "file": "alembic/versions/001_add_tss.py", "line": 3}]}}

DOC = ("# TSS\n\n**Purpose:** Training stress score for a `session`, see [the guide](x.md).\n"
       "It is long. " + "More words here. " * 30 + "\n")


def _page(tmp_path):
    repo = tmp_path / "repo"
    (repo / "docs").mkdir(parents=True)
    (repo / "docs/tss.md").write_text(DOC)
    vault = tmp_path / "vault"
    snap = vault / "projects" / "p" / "raw" / "2026-01-01T00:00:00Z"
    snap.mkdir(parents=True)
    (snap / "code_index.json").write_text(json.dumps(INDEX))
    feats = [{"id": "tss", "label": "TSS", "area": "calculations", "status": "candidate",
              "evidence": ["docs/tss.md: topic document"]}]
    (vault / "projects" / "p" / "features.yaml").write_text(yaml.safe_dump({"features": feats}))
    t = tmp_path / "targets.yaml"
    t.write_text(yaml.safe_dump({"targets": {"p": {"github": "o/p", "local": str(repo)}}}))
    return fp.render_body(vault, ["p"], [], t)


def test_325__tss_first_no_migrations_no_tests_top5():
    ms = fp.code_matches({"id": "tss", "label": "TSS"}, INDEX)
    assert ms[0][1] == "backend/services/tss.py"
    assert len(ms[:5]) == 5
    txt = " ".join(m[1] for m in ms)
    assert "alembic" not in txt and "tests/" not in txt and "tss_mig" not in txt
    kinds = [m[0] for m in ms]
    assert kinds.index("route") < kinds.index("function") < kinds.index("table")


def test_325__page_five_links_to_github(tmp_path):
    h = _page(tmp_path)
    d = h[h.index('class="code-matches"'):]
    d = d[:d.index("</ul>")]
    assert d.count("<li") == 5
    assert 'href="https://github.com/o/p/blob/HEAD/backend/services/tss.py#L1"' in d
    assert d.count("<a href=") == 5
    assert "alembic" not in d


def test_325__doc_text_plain_full_sentence(tmp_path):
    h = _page(tmp_path)
    assert "**" not in h
    p = h[h.index('class="doc-para">') + 17:]
    p = p[:p.index("</p>")]
    assert p.startswith("Purpose: Training stress score for a session, see the guide.")
    assert p.endswith(".") and "`" not in p and "[" not in p


def test_325__plain_helper():
    assert fp._clip("**Purpose:** a thing") == "Purpose: a thing."
    assert fp._clip("One. Two is cut " + "x " * 200).endswith("One.")
