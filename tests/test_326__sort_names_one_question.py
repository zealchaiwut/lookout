"""#326: Sort names, one question. features/sort/ replaces the review queue."""
import io
import json
import shutil
from pathlib import Path

import pytest

import catalog_review
import features_page
import render_site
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
    class H(ss.Handler):
        def __init__(self):
            self.client_address = ("127.0.0.1", 1)
            self.path = path
            self.headers = {"Host": "localhost:8899", "Content-Length": str(len(body)), "Accept": "application/json"}
            self.rfile = io.BytesIO(body.encode())
            self.wfile = io.BytesIO()
            self.out = None

        def _regen_features(self):
            pass

        def _send(self, code, b, ct=""):
            self.out = (code, b)

        def send_response(self, code, *a):
            self.out = (code, b"")

        def send_header(self, *a):
            pass

        def end_headers(self):
            pass
    H.vault_dir = vault
    H.valid_targets = ["perf-coach"]
    h = H()
    h.do_POST()
    return h.out


def _tss(vault):
    feats = features_page.load(vault, "perf-coach")
    return next(f for f in feats if f["id"] == "tss")


def test_page_asks_one_question(vault):
    h = sort_page.render_sort(vault, "perf-coach")
    for ref in ("sort.piles", "sort.question", "sort.rename", "sort.evidence"):
        assert f'data-ref="{ref}"' in h
    assert "What is this?" in h and "A feature of its own" in h
    assert "Part of another feature" in h and "Not a feature" in h
    assert "Change name" in h and "Save name" in h and "Cancel" in h
    assert "Save and show next" in h and ">Skip<" in h and "Keys 1, 2, 3, then Enter" in h
    for old in (">Confirm<", "Merge into", ">Rename<", ">Dismiss<"):
        assert old not in h
    assert "<script" not in h and "innerHTML" not in (REPO / "site/assets/lookout.js").read_text()


def test_guess_preselected_only_when_there_is_one(vault):
    h = sort_page.render_sort(vault, "perf-coach")
    secs = h.split('<section class="sort-item"')[1:]
    assert secs
    for s in secs:
        has_guess = "Lookout’s guess:" in s
        assert has_guess == (" checked" in s.split("</fieldset>")[0])


def test_site_writes_sort_and_hidden_pages(vault, tmp_path):
    out = tmp_path / "site"
    render_site.generate_site(vault, out)
    assert (out / "perf-coach/features/sort/index.html").is_file()
    assert (out / "perf-coach/features/sort/hidden.html").is_file()


def test_part_of_lists_on_feature_page_and_undo_is_byte_exact(vault):
    before = _yaml(vault)
    code, body = _post(vault, "/features/perf-coach/answer", "id=tss&answer=part&into=training-load")
    assert code == 200
    d = json.loads(body)
    f = _tss(vault)
    assert f["status"] == "dismissed" and f["merged_into"] == "training-load"
    assert "TSS" in features_page.parts_of(features_page.load(vault, "perf-coach"), "training-load")
    home = features_page.render_home(vault, "perf-coach")
    assert "Includes:" in home and "TSS" in home
    code, _ = _post(vault, "/features/perf-coach/undo", "id=tss&chunk=" + __import__("urllib.parse").parse.quote(d["undo"]))
    assert code == 200
    assert _yaml(vault) == before


def test_own_and_hidden_answers_and_restore(vault):
    before = _yaml(vault)
    _post(vault, "/features/perf-coach/answer", "id=tss&answer=own")
    assert _tss(vault)["status"] == "confirmed"
    code, body = _post(vault, "/features/perf-coach/answer", "id=acwr-guardrail&answer=hidden")
    assert code == 200
    feats = features_page.load(vault, "perf-coach")
    assert any(f["id"] == "acwr-guardrail" for f in features_page.hidden_names(feats))
    assert "acwr-guardrail" in sort_page.render_hidden(vault, "perf-coach")
    _post(vault, "/features/perf-coach/restore", "id=acwr-guardrail")
    assert not any(f["id"] == "acwr-guardrail" for f in features_page.hidden_names(features_page.load(vault, "perf-coach")))
    assert next(f for f in features_page.load(vault, "perf-coach") if f["id"] == "acwr-guardrail")["status"] == "candidate"
    assert _yaml(vault) != before


def test_bad_answers_rejected(vault):
    before = _yaml(vault)
    assert _post(vault, "/features/perf-coach/answer", "id=tss&answer=part&into=nope")[0] == 400
    assert _post(vault, "/features/perf-coach/answer", "id=tss&answer=maybe")[0] == 400
    assert _yaml(vault) == before


def test_stored_values_unchanged():
    assert set(catalog_review.ANSWERS.values()) == {"confirm", "merge", "dismiss"}
    assert features_page.hidden_names([{"id": "a", "status": "dismissed"}, {"id": "b", "status": "dismissed", "merged_into": "a"}])[0]["id"] == "a"


def test_js_has_keys_undo_and_no_innerhtml():
    js = (REPO / "site/assets/lookout.js").read_text()
    assert "innerHTML" not in js
    assert '"1": "own"' in js and "Undo" in js and 'e.key === "Enter"' in js
