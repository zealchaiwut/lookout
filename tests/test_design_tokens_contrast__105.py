"""Issue #105 — design tokens + contrast check."""
import importlib.util
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import render_site as site_mod  # noqa: E402

spec = importlib.util.spec_from_file_location("check_contrast", ROOT / "scripts/check_contrast.py")
cc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cc)

TOKENS = ["paper", "paper-2", "ink", "muted", "soft", "rule", "rule-solid", "accent",
          "accent-tint", "link", "series-1", "series-2", "series-3", "series-4", "series-5"]
TYPE = ["font-title", "font-node", "font-label"]


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    vault = tmp_path_factory.mktemp("v")
    (vault / "map.md").write_text("# Map\n\ntext\n")
    p = vault / "projects" / "a"
    p.mkdir(parents=True)
    (p / "situation.md").write_text("# Sit\n\ntext\n")
    out = tmp_path_factory.mktemp("o")
    site_mod.generate_site(vault, out)
    return out


def test_tokens_defined_light_and_dark():
    css = (ROOT / "site/assets/lookout.css").read_text()
    light, _, dark = css.partition("@media (prefers-color-scheme: dark)")
    for t in TOKENS + TYPE:
        assert f"--{t}:" in light
    for t in TOKENS:
        assert f"--{t}:" in dark


def test_fonts_named():
    css = (ROOT / "site/assets/lookout.css").read_text()
    for f in ("Instrument Serif", "Geist Mono", '"Geist"'):
        assert f in css


def test_every_page_links_lookout_css_and_fonts(built):
    pages = [p for p in built.rglob("*.html") if 'http-equiv="refresh"' not in p.read_text()]  # redirects have no shell
    assert pages
    for p in pages:
        h = p.read_text()
        assert re.search(r'href="(\.\./)*assets/lookout\.css"', h), p
        assert h.count("fonts.googleapis.com/css2") == 1
    assert (built / "assets/lookout.css").exists()


def test_check_contrast_passes():
    r = subprocess.run([sys.executable, str(ROOT / "scripts/check_contrast.py")],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


def test_check_contrast_fails_on_low_contrast(tmp_path):
    css = (ROOT / "site/assets/lookout.css").read_text()
    bad = tmp_path / "bad.css"
    bad.write_text(css.replace("--muted: #4f5d75;", "--muted: #cccccc;"))
    assert cc.main([str(bad)]) == 1


def test_no_hex_colours_in_render_site():
    src = (ROOT / "render_site.py").read_text()
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b", src.replace("&#", ""))


def test_docs_list_every_token():
    doc = (ROOT / "docs/design-system.md").read_text()
    for t in TOKENS + TYPE:
        assert f"`--{t}`" in doc


def test_notices():
    n = (ROOT / "THIRD_PARTY_NOTICES.md").read_text()
    for f in ("Instrument Serif", "Geist", "Geist Mono", "OFL"):
        assert f in n
