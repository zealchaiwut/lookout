"""#327: Sort names, piles. Fixed rules, no LLM; one batch POST for the headings pile; undo restores the file."""
import io
import json
import re
import shutil
from pathlib import Path
from urllib.parse import quote, urlencode

import pytest

import features_page
import serve_site as ss
import sort_page

REPO = Path(__file__).resolve().parent.parent
REAL = REPO / "vault"


@pytest.fixture()
def vault(tmp_path):
    p = tmp_path / "vault" / "projects"
    p.mkdir(parents=True)
    shutil.copytree(REAL / "projects" / "perf-coach", p / "perf-coach", ignore=shutil.ignore_patterns("raw", "atlas"))
    return tmp_path / "vault"


def _yaml(v):
    return (v / "projects/perf-coach/features.yaml").read_bytes()


def _post(vault, path, body):
    sent = {}

    class H(ss.Handler):
        def __init__(self):
            self.vault_dir = vault
            self.valid_targets = ["perf-coach"]
            self.headers = {"Content-Length": str(len(body)), "Accept": "application/json"}
            self.rfile = io.BytesIO(body.encode())
            self.wfile = io.BytesIO()

        def _regen_features(self):
            pass

        def _send(self, code, b, ct=""):
            sent.update(code=code, body=b)
    H()._review(path)
    return sent


def _piles(h):
    return [(m.group(1), int(m.group(2))) for m in re.finditer(r'data-pile-key="([^"]*)".*?class="n">(\d+)', h)]


def _left(vault):
    return len([f for f in features_page.load(vault, "perf-coach") if f.get("status") == "candidate" and not f.get("merged_into")])


def test_327__piles_add_up_to_total_left(vault):
    h = sort_page.render_sort(vault, "perf-coach")
    assert sum(n for _, n in _piles(h)) == _left(vault)
    assert h.count('class="sort-item"') == _left(vault)


def test_327__each_name_in_exactly_one_pile(vault):
    h = sort_page.render_sort(vault, "perf-coach")
    ids = re.findall(r'<section class="sort-item" id="n-([^"]*)"', h)
    assert len(ids) == len(set(ids)) == _left(vault)
    kinds = {}
    for m in re.finditer(r'class="sort-item" id="n-([^"]*)"[^>]*data-pile="([^"]*)"', h):
        kinds[m.group(1)] = m.group(2)
    assert len(kinds) == len(ids)
    counts = {}
    for p in kinds.values():
        counts[p] = counts.get(p, 0) + 1
    for key, n in _piles(h):
        assert counts.get(key if not key.startswith("Look like parts") else key, 0) == n or key.startswith("Look like parts")


def test_327__parts_piles_need_five(vault):
    h = sort_page.render_sort(vault, "perf-coach")
    for key, n in _piles(h):
        if key.startswith("Look like parts of"):
            assert n >= sort_page.MIN_PART_PILE


def test_327__headings_pile_has_tick_list_reasons_and_one_button(vault):
    h = sort_page.render_sort(vault, "perf-coach")
    pn = h.split('data-kind="headings"')[1].split("</section>")[0]
    n = pn.count('type="checkbox"')
    assert n and pn.count("checked") >= n and "Heading in PRODUCT.md" in pn
    assert f"Hide these {n}" in pn and pn.count("<button") == 1
    assert 'data-ref="sort.pile"' in h and 'data-ref="sort.piles"' in h
    assert "Are these just headings?" in pn


def test_327__hide_headings_is_one_post_and_undo_restores(vault, monkeypatch):
    before = _yaml(vault)
    h = sort_page.render_sort(vault, "perf-coach")
    pn = h.split('data-kind="headings"')[1].split("</section>")[0]
    ids = re.findall(r'name="id" value="([^"]*)"', pn)
    keep = ids.pop()  # untick one row
    writes = []
    orig = Path.write_text
    monkeypatch.setattr(Path, "write_text", lambda self, *a, **k: (writes.append(self), orig(self, *a, **k))[1])
    r = _post(vault, "/features/perf-coach/batch", urlencode([("action", "dismiss")] + [("id", i) for i in ids]))
    assert r["code"] == 200 and len(writes) == 1
    feats = {f["id"]: f for f in features_page.load(vault, "perf-coach")}
    assert all(feats[i]["status"] == "dismissed" for i in ids) and feats[keep]["status"] == "candidate"
    d = json.loads(r["body"])
    r = _post(vault, "/features/perf-coach/batch", "action=undo&chunk=" + quote(d["undo"]))
    assert r["code"] == 200 and _yaml(vault) == before


def test_327__same_name_twice_keep_one_merges_other(vault):
    h = sort_page.render_sort(vault, "perf-coach")
    pn = h.split('data-kind="twice"')[1].split("</section>")[0]
    m = re.search(r'name="id" value="([^"]*)"><input type="hidden" name="into" value="([^"]*)"', pn)
    gone, stay = m.groups()
    assert "Keep " in pn
    r = _post(vault, "/features/perf-coach/answer", f"id={gone}&answer=part&into={stay}")
    assert r["code"] == 200
    f = next(x for x in features_page.load(vault, "perf-coach") if x["id"] == gone)
    assert f["merged_into"] == stay and f["status"] == "dismissed"


def test_327__no_js_and_js_rules():
    js = (REPO / "site/assets/lookout.js").read_text()
    assert "innerHTML" not in js
