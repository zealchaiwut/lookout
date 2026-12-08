"""Issue #174 — missing diagram state and build one stage."""
import http.client
import re
import sys
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_173__diagrams_index import site as _site  # noqa: F401,E402
from test_173__diagrams_index import ROOT  # noqa: E402,F401

sys.path.insert(0, str(ROOT))
import serve_site as ss  # noqa: E402

site = _site


@pytest.fixture()
def server(site):
    vault = site.parent / "vault"
    h = type("H", (ss.Handler,), {"out_dir": site, "valid_targets": ["proj"], "vault_dir": vault,
                                  "targets_yaml": site.parent / "targets.yaml"})
    srv = ThreadingHTTPServer(("127.0.0.1", 0), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield srv.server_address[1]
    srv.shutdown()


def _req(port, method, path, headers=None):
    c = http.client.HTTPConnection("127.0.0.1", port)
    c.request(method, path, headers=headers or {})
    r = c.getresponse()
    r.read()
    return r


def test_174__missing_card_has_reason_and_button(site):
    h = (site / "proj" / "diagrams" / "index.html").read_text()
    m = re.search(r'<div class="dx-card dx-missing" id="([^"]+)".*?</div></div>', h, re.S)
    assert m and m.group(1) == "screen-frontend-pages-training-log-html-performance"
    card = m.group(0)
    assert "training-performance.js calls GET /api/nope" in card
    assert "could not resolve" in card
    assert "Build diagram" in card
    assert 'action="/build/diagram/proj/screen/frontend-pages-training-log-html-performance"' in card
    assert "dx-missing { border: 2px dashed" in (site / "style.css").read_text()


def test_174__missing_diagram_url_redirects_never_404(server):
    r = _req(server, "GET", "/proj/diagrams/screen-frontend-pages-training-log-html-performance.html")
    assert r.status == 302
    assert r.getheader("Location") == "/proj/diagrams/index.html#screen-frontend-pages-training-log-html-performance"
    assert _req(server, "GET", "/proj/diagrams/nope-at-all.html").status == 302


def test_174__build_rejects_cross_origin_and_non_local(server):
    p = "/build/diagram/proj/screen/frontend-pages-training-log-html-performance"
    h = {"Host": f"127.0.0.1:{server}"}
    assert _req(server, "POST", p, {**h, "Origin": "http://evil.example"}).status == 403
    assert _req(server, "POST", p, {"Host": "evil.example"}).status == 403


def test_174__build_rebuilds_only_requested(server, site):
    d = site / "proj" / "diagrams"
    log, plan = d / "screen-frontend-pages-training-log-html-log.html", d / "screen-frontend-pages-training-log-html-plan.html"
    log.write_text("STALE")
    plan.unlink()
    p = "/build/diagram/proj/screen/frontend-pages-training-log-html-plan"
    r = _req(server, "POST", p, {"Host": f"127.0.0.1:{server}", "Origin": f"http://127.0.0.1:{server}"})
    assert r.status == 303
    assert r.getheader("Location").endswith("#screen-frontend-pages-training-log-html-plan")
    assert plan.is_file()
    assert log.read_text() == "STALE"
    assert (d / "index.html").is_file()
    assert _req(server, "POST", "/build/diagram/proj/screen/bogus", {"Host": f"127.0.0.1:{server}"}).status == 404
