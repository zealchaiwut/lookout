"""Issue #116 — Features home page and review flow."""
import io
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import catalog_review as cr  # noqa: E402
import catalog_seed as cs  # noqa: E402
import feature_catalog as fc  # noqa: E402
import render_site as rs  # noqa: E402
import serve_site as ss  # noqa: E402

YAML = """\
# human notes
features:
- id: login
  label: Login
  area: auth
  status: candidate
  files: [app/auth.py]
  evidence: ["README.md: feature table entry 'Login'"]
- id: signin
  label: Sign in
  area: auth
  status: candidate
  evidence: ['llm: grouped']
- id: pay
  label: Payments
  area: billing
  status: confirmed
  screens: [Checkout]
"""


@pytest.fixture
def vault(tmp_path):
    v = tmp_path / "vault"
    p = v / "projects" / "t"
    p.mkdir(parents=True)
    (p / "situation.md").write_text("# Sit\n")
    (p / "features.yaml").write_text(YAML)
    return v


def _feats(v):
    return {f["id"]: f for f in fc.parse_catalog(v / "projects" / "t" / "features.yaml")}


def _post(vault, path, body="", client="127.0.0.1", host="localhost:8899", tmp=None):
    class H(ss.Handler):
        def __init__(self):
            self.client_address = (client, 1)
            self.path = path
            self.headers = {"Host": host, "Content-Length": str(len(body))}
            self.rfile = io.BytesIO(body.encode())
            self.wfile = io.BytesIO()
            self.sent = []
        def send_response(self, code, *a): self.sent.append(code)
        def send_header(self, *a): pass
        def end_headers(self): pass
        def _regen_features(self): pass
    H.vault_dir = vault
    H.valid_targets = ["t"]
    h = H()
    h.do_POST()
    return h.sent[0]


def test_116__confirm_flips_status_and_survives_reseed(vault):
    assert _post(vault, "/features/t/confirm", "id=login") == 303
    assert _feats(vault)["login"]["status"] == "confirmed"
    seeds = [{"id": "login", "label": "Login", "area": "auth", "files": ["x.py"]}]
    new = cs.seed_text((vault / "projects/t/features.yaml").read_text(), seeds, today="2026-02-01")
    (vault / "projects/t/features.yaml").write_text(new)
    assert _feats(vault)["login"]["status"] == "confirmed"
    assert "# human notes" in new


def test_116__merge_sets_merged_into_and_hides(vault, tmp_path):
    assert _post(vault, "/features/t/merge", "id=signin&into=login") == 303
    f = _feats(vault)["signin"]
    assert f["merged_into"] == "login" and f["status"] == "dismissed"
    assert fc.lint_catalog(list(_feats(vault).values())) == []
    out = tmp_path / "o"
    rs.generate_site(vault, out)
    page = (out / "t" / "features" / "index.html").read_text()
    assert "Sign in" not in page and "Login" in page


def test_116__merge_into_unknown_rejected(vault):
    assert _post(vault, "/features/t/merge", "id=signin&into=nope") == 400
    assert _feats(vault)["signin"]["status"] == "candidate"


def test_116__rename_and_dismiss(vault):
    assert _post(vault, "/features/t/rename", "id=login&label=Log+in+now") == 303
    assert _feats(vault)["login"]["label"] == "Log in now"
    assert _post(vault, "/features/t/dismiss", "id=signin") == 303
    assert _feats(vault)["signin"]["status"] == "dismissed"
    assert _feats(vault)["pay"]["status"] == "confirmed"


def test_116__non_localhost_rejected_and_nothing_written(vault):
    before = (vault / "projects/t/features.yaml").read_text()
    assert _post(vault, "/features/t/confirm", "id=login", client="10.0.0.5") == 403
    assert _post(vault, "/features/t/confirm", "id=login", host="evil.example") == 403
    assert (vault / "projects/t/features.yaml").read_text() == before


def test_116__unknown_feature_404(vault):
    assert _post(vault, "/features/t/confirm", "id=ghost") == 404


def test_116__page_renders_with_disabled_review_buttons(vault, tmp_path):
    out = tmp_path / "o"
    rs.generate_site(vault, out)
    page = (out / "t" / "features" / "index.html").read_text()
    assert "2 features" not in page and "3 features · 2 areas" in page
    assert "Found by:" not in page and 'class="strip"' not in page  # #207: one muted line, no counter boxes
    assert 'class="detail"' in page and "Checkout" in page
    assert "Review queue" in page
    forms = page.count('class="rv"')
    assert forms == 8  # 2 candidates x 4 actions
    assert page.count(" disabled") >= forms
    assert 'aria-disabled="true"' not in page and 'class="tile' not in page  # #250: disabled tile row removed
    assert "ft-dot" in page


def test_116__served_page_enables_buttons(vault, tmp_path):
    out = tmp_path / "o"
    rs.generate_site(vault, out)
    raw = (out / "t" / "features" / "index.html").read_bytes()
    assert ss._DISABLED_MARK in raw
    assert ss._DISABLED_MARK not in raw.replace(ss._DISABLED_MARK, b"")


def test_116__sidebar_tree_fed_by_catalog(vault, tmp_path):
    out = tmp_path / "o"
    rs.generate_site(vault, out)
    t = (out / "notes/projects/t/situation.html").read_text()
    # #164: the sidebar lists confirmed features only; candidates are counted in the pending box
    assert "Payments" in t and "ft-dot candidate" not in t and "2 suggested features" in t
