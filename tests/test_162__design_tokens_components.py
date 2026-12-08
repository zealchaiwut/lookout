"""Issue #162 — v2 tokens, shared components, style guide."""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import render_site as site_mod  # noqa: E402

CSS = (ROOT / "site/assets/lookout.css").read_text()
CLASSES = ["page-title", "card", "panel", "chip", "filter-chip", "filter-chip--active",
           "filter-chip--warning", "btn-primary", "btn-secondary", "badge-to-review",
           "badge-confirmed", "badge-dismissed", "badge-verified", "badge-docs-disagree",
           "kind-doc", "kind-bug", "kind-contradiction", "empty-state", "missing-source",
           "mono-label", "footer-stamp"]


def _build(tmp_path):
    vault = tmp_path / "v"
    (vault / "projects" / "a").mkdir(parents=True)
    (vault / "map.md").write_text("# Map\n\ntext\n")
    (vault / "projects/a/situation.md").write_text("# Sit\n\n| t | v |\n|---|---|\n| x | #bf4520 |\n")
    out = tmp_path / "o"
    out.mkdir()
    site_mod.generate_site(vault, out)
    return out


def test_v2_token_values():
    for v in ("#f5f5f5", "#2d3142", "#4f5d75", "#d9dce3", "#bf4520", "#fbeee8", "#2e5aa8", "#1f6b3d"):
        assert v in CSS


def test_component_classes_defined():
    for c in CLASSES:
        assert f".{c}" in CSS, c


def test_contrast_lint_passes():
    r = subprocess.run([sys.executable, str(ROOT / "scripts/check_contrast.py")], capture_output=True)
    assert r.returncode == 0


def test_styleguide_renders_every_component(tmp_path):
    out = _build(tmp_path)
    h = (out / "_styleguide.html").read_text()
    for c in CLASSES:
        assert re.search(rf'class="[^"]*\b{re.escape(c)}\b', h), c


def test_no_inline_colours_and_pages_render(tmp_path):
    out = _build(tmp_path)
    assert (out / "index.html").exists()
    for p in out.rglob("*.html"):
        h = p.read_text()
        assert not re.search(r'style="[^"]*(#[0-9a-fA-F]{3,8}|rgb)', h), p


def test_header_comment_updated():
    src = (ROOT / "render_site.py").read_text()
    assert "drive interaction" in src and "JavaScript off" in src
