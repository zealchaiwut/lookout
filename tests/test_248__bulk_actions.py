"""Issue #248 — bulk actions: checkboxes, bulk bar, one batch POST, one undo."""
import io
import json
import sys
from pathlib import Path
from urllib.parse import urlencode

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import catalog_review as cr  # noqa: E402
import features_page as fp  # noqa: E402
import serve_site  # noqa: E402

N = 119
YAML = "# header\nfeatures:\n" + "".join(
    f"- id: r{i}\n  label: R{i}\n  area: README.md\n  status: candidate\n  files: [a{i}.py]\n" for i in range(N)
) + "- id: keep\n  label: Keep\n  area: Racing\n  status: confirmed\n- id: o1\n  label: O1\n  area: Racing\n  status: candidate\n"
JS = (ROOT / "site" / "assets" / "lookout.js").read_text()


@pytest.fixture
def vault(tmp_path):
    p = tmp_path / "vault" / "projects" / "t"
    p.mkdir(parents=True)
    (p / "situation.md").write_text("# S\n")
    (p / "features.yaml").write_text(YAML)
    return tmp_path / "vault"


def post_batch(vault, data):
    body = urlencode(data, doseq=True).encode()
    sent = {}

    class H(serve_site.Handler):
        def __init__(self):
            self.vault_dir = vault
            self.valid_targets = ["t"]
            self.out_dir = vault.parent / "site"
            self.headers = {"Content-Length": str(len(body)), "Accept": "application/json"}
            self.rfile = io.BytesIO(body)
            self.wfile = io.BytesIO()

        def _regen_features(self):
            pass

        def _send(self, code, b, ct="text/html"):
            sent.update(code=code, body=b)

    H()._review("/features/t/batch")
    return sent


def test_248__dismiss_119_group_in_one_write_and_undo_byte_for_byte(vault, monkeypatch):
    path = vault / "projects" / "t" / "features.yaml"
    before = path.read_bytes()
    writes = []
    orig = Path.write_text
    monkeypatch.setattr(Path, "write_text", lambda self, *a, **k: (writes.append(self), orig(self, *a, **k))[1])
    r = post_batch(vault, {"action": "dismiss", "id": [f"r{i}" for i in range(N)]})
    assert r["code"] == 200
    assert writes.count(path) == 1
    text = path.read_text()
    assert text.count("status: dismissed") == N and "id: o1\n  label: O1\n  area: Racing\n  status: candidate" in text
    undo = json.loads(r["body"])["undo"]
    r2 = post_batch(vault, {"action": "undo", "chunk": undo})
    assert r2["code"] == 200 and path.read_bytes() == before


def test_248__confirm_and_merge_batch(vault):
    path = vault / "projects" / "t" / "features.yaml"
    assert post_batch(vault, {"action": "confirm", "id": ["r0", "r1"]})["code"] == 200
    assert path.read_text().count("status: confirmed") == 3
    assert post_batch(vault, {"action": "merge", "id": ["r2", "r3"], "into": "keep"})["code"] == 200
    assert path.read_text().count("merged_into: keep") == 2


def test_248__bad_batch_writes_nothing(vault):
    path = vault / "projects" / "t" / "features.yaml"
    before = path.read_bytes()
    assert post_batch(vault, {"action": "dismiss", "id": ["r0", "nope"]})["code"] == 404
    assert post_batch(vault, {"action": "merge", "id": ["r0"], "into": "r0"})["code"] == 400
    assert post_batch(vault, {"action": "dismiss"})["code"] == 400
    assert post_batch(vault, {"action": "undo", "chunk": "- id: x\n"})["code"] == 400
    assert path.read_bytes() == before


def test_248__page_has_checkboxes_and_bulk_bar(vault):
    h = fp.render_body(vault, ["t"], [])
    assert 'class="fp-checkgroup"' in h and "className='fp-check'" in JS  # row boxes are added by JS (page size cap, #202)
    for t in ("selected", "Dismiss", "Merge into", "Confirm"):
        assert t in h.split('class="fp-bulk"')[1]


def test_248__js_single_batch_call_and_undo():
    assert "_fpSend('batch'" in JS and "fp-bulk" in JS and "action:'undo'" in JS
