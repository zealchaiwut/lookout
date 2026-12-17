"""#252: Diagrams hidden behind targets.yaml ui.show_diagrams (default false); old URLs redirect to Map."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import project_urls  # noqa: E402
import render_site  # noqa: E402
import uat_crawl  # noqa: E402

T = "snapshot_branch: develop\n{ui}targets:\n  alpha:\n    github: x/alpha\n"


def _build(tmp_path, ui=""):
    vault = tmp_path / "vault"
    (vault / "projects").mkdir(parents=True)
    (tmp_path / "targets.yaml").write_text(T.format(ui=ui))
    out = tmp_path / "site"
    render_site.generate_site(vault, out, tmp_path / "targets.yaml")
    project_urls.set_show_diagrams(None)
    return out


def _links(out):
    bad = []
    for p in out.rglob("*.html"):
        if "/diagrams/" in p.as_posix():
            continue
        if re.search(r'href="[^"]*diagrams/', p.read_text(errors="replace")):
            bad.append(p.as_posix())
    return bad


def test_252__default_is_off(tmp_path):
    out = _build(tmp_path)
    assert _links(out) == []


def test_252__old_url_redirects_to_map(tmp_path):
    out = _build(tmp_path)
    assert "../map/index.html" in (out / "alpha" / "diagrams" / "index.html").read_text()


def test_252__crawler_still_passes(tmp_path):
    out = _build(tmp_path)
    assert {k: v for k, v in uat_crawl.static_checks(out).items() if v} == {}


def test_252__setting_on_shows_nav(tmp_path):
    out = _build(tmp_path, "ui:\n  show_diagrams: true\n")
    try:
        assert ">Diagrams<" in (out / "alpha" / "index.html").read_text()
    finally:
        project_urls.set_show_diagrams(None)


def test_252__server_redirects(tmp_path):
    import serve_site
    src = (ROOT / "serve_site.py").read_text()
    assert "show_diagrams()" in src and '"map", absolute=True' in src
