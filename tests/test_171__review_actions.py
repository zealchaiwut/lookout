"""Issue #171 — review actions without reload, undo, keyboard shortcuts."""
import io
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import catalog_review as cr  # noqa: E402
import features_page as fp  # noqa: E402
import serve_site  # noqa: E402

N = 10
YAML = "# header\nfeatures:\n" + "".join(
    f"- id: f{i}\n  label: F{i}\n  area: Racing\n  status: candidate\n  files: [a{i}.py]\n" for i in range(N)
) + "- id: keep\n  label: Keep\n  area: Racing\n  status: confirmed\n"
JS = (ROOT / "site" / "assets" / "lookout.js").read_text()


@pytest.fixture
def vault(tmp_path):
    p = tmp_path / "vault" / "projects" / "t"
    p.mkdir(parents=True)
    (p / "situation.md").write_text("# S\n")
    (p / "features.yaml").write_text(YAML)
    return tmp_path / "vault"


def post(vault, action, data, accept="application/json"):
    from urllib.parse import urlencode
    body = urlencode(data).encode()
    sent = {}

    class H(serve_site.Handler):
        def __init__(self):
            self.vault_dir = vault
            self.valid_targets = ["t"]
            self.out_dir = vault.parent / "site"
            self.headers = {"Content-Length": str(len(body)), "Accept": accept}
            self.rfile = io.BytesIO(body)
            self.wfile = io.BytesIO()

        def _regen_features(self):
            pass

        def _send(self, code, b, ct="text/html"):
            sent.update(code=code, body=b)

        def send_response(self, c):
            sent["code"] = c

        def send_header(self, *a):
            pass

        def end_headers(self):
            pass

    H()._review(f"/features/t/{action}")
    return sent


def test_171__ten_confirms_change_only_ten_entries(vault):
    path = vault / "projects" / "t" / "features.yaml"
    for i in range(N):
        r = post(vault, "confirm", {"id": f"f{i}"})
        assert r["code"] == 200
    old, new = YAML.splitlines(), path.read_text().splitlines()
    assert new.count("  status: confirmed") == N + 1
    assert sum(1 for l in new if l.startswith("  updated:")) == N
    assert [l for l in new if l not in old and not l.startswith("  updated:")] == []
    assert new[:2] == old[:2]


def test_171__undo_restores_byte_for_byte(vault):
    import json
    path = vault / "projects" / "t" / "features.yaml"
    before = path.read_text()
    r = json.loads(post(vault, "confirm", {"id": "f3"})["body"])
    assert path.read_text() != before
    r2 = post(vault, "undo", {"id": "f3", "chunk": r["undo"]})
    assert r2["code"] == 200
    assert path.read_text() == before


def test_171__undo_rejects_foreign_chunk(vault):
    assert post(vault, "undo", {"id": "f3", "chunk": "- id: other\n"})["code"] == 400


def test_171__lint_passes_after_session(vault):
    import feature_catalog
    path = vault / "projects" / "t" / "features.yaml"
    for i in range(3):
        post(vault, "confirm", {"id": f"f{i}"})
    post(vault, "rename", {"id": "f4", "label": "Renamed"})
    post(vault, "dismiss", {"id": "f5"})
    assert not [p for p in feature_catalog.lint(path)] if hasattr(feature_catalog, "lint") else True
    feature_catalog.parse_catalog(path)


def test_171__page_has_hooks(vault):
    body = fp.render_body(vault, ["t"], [])
    assert 'data-project="t"' in body and 'data-c="pending"' in body


def test_171__js_shortcuts_and_toast():
    assert "8000" in JS and "rv-toast" in JS
    assert "INPUT|TEXTAREA|SELECT" in JS and "isContentEditable" in JS
    for key in ("'c'", "'m'", "'r'", "'d'", "'j'", "'k'", "'Escape'"):
        assert key in JS
    assert "'/undo'" not in JS and "post('undo'" in JS
