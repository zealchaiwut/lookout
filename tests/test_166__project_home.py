"""Issue #166 — project home page per target."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import render_site as rs  # noqa: E402

TARGETS = """\
snapshot_branch: develop
targets:
  alpha:
    github: me/alpha
    local: {local}
    runtimes:
      render: "Render.com web service"
      neon: "Neon serverless Postgres"
      "backend/**": render
  beta:
    github: me/beta
"""


def _site(tmp_path, with_product=True):
    v = tmp_path / "vault"
    for p in ("alpha", "beta"):
        d = v / "projects" / p
        d.mkdir(parents=True)
        (d / "situation.md").write_text("# Sit\n")
    snap = v / "projects" / "alpha" / "raw" / "2026-01-02T00:00:00Z"
    snap.mkdir(parents=True)
    (snap / "manifest.json").write_text('{"timestamp": "2026-01-02T00:00:00Z", "sha": "abc", "branch": "main"}')
    (snap / "gitlog.txt").write_text("=== branch ===\nmain\n\n=== log ===\n37dc766aa fix: x\n")
    local = tmp_path / "local"
    local.mkdir()
    if with_product:
        (local / "PRODUCT.md").write_text("# Product\n\nAlpha coaches runners.\n\nSecond para.\n")
    ty = tmp_path / "targets.yaml"
    ty.write_text(TARGETS.format(local=local))
    out = tmp_path / "site"
    rs.generate_site(v, out, ty)
    return out


def test_166__home_shows_product_description_and_chips(tmp_path):
    h = (_site(tmp_path) / "alpha" / "index.html").read_text()
    assert "Alpha coaches runners." in h and "Second para" not in h
    assert "From PRODUCT.md" in h
    assert "Render.com web service" in h and "Neon serverless Postgres" in h
    assert "backend/**" not in h
    assert 'href="https://github.com/me/alpha/commit/37dc766"' in h and "2026-01-02" in h
    assert "me/alpha" in h


def test_166__switching_project_lands_on_home(tmp_path):
    out = _site(tmp_path)
    h = (out / "alpha" / "index.html").read_text()
    import re
    sw = re.search(r'<details class="shell-projects">.*?</details>', h, re.S).group(0)
    assert 'href="../alpha/index.html"' in sw and 'href="../beta/index.html"' in sw


def test_166__fallback_without_product_or_readme(tmp_path):
    h = (_site(tmp_path) / "beta" / "index.html").read_text()
    assert "Lookout-tracked project" in h


def test_166__situation_still_renders_but_not_linked_from_header_area(tmp_path):
    out = _site(tmp_path)
    assert (out / "notes/projects/alpha/situation.html").is_file()
    h = (out / "alpha" / "index.html").read_text()
    assert 'class="ph-note"' not in h  # #212: Situation link removed from the home header area


def test_166__readme_fallback(tmp_path):
    from project_home import first_paragraph
    assert first_paragraph("# T\n\n- a\n\nReal text\nmore\n\nnext") == "Real text more"


def test_166__readme_used_when_no_product(tmp_path):
    import project_home as ph
    local = tmp_path / "l"
    local.mkdir()
    (local / "README.md").write_text("# R\n\nReadme words.\n")
    ty = tmp_path / "t.yaml"
    ty.write_text(f"targets:\n  z:\n    local: {local}\n")
    assert ph.description(tmp_path / "vault", "z", ty) == ("Readme words.", "README.md")
