import io
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import render_site as rs
import serve_site as ss
from test_182__wiki_page_layout import build, LOG


def _post(vault, path, body, extra=None, host="localhost:8899"):
    raw = body.encode()

    class H(ss.Handler):
        def __init__(self):
            self.client_address = ("127.0.0.1", 1)
            self.path = path
            self.headers = {"Host": host, "Content-Length": str(len(raw)), **(extra or {})}
            self.rfile = io.BytesIO(raw)
            self.wfile = io.BytesIO()
            self.sent = []
        def send_response(self, code, *a): self.sent.append(code)
        def send_header(self, *a): pass
        def end_headers(self): pass
        def _send(self, code, *a, **k): self.sent.append(code)
        def _regen_features(self): rs.generate_site(vault, vault.parent / "site")
    H.valid_targets = ["t"]
    H.vault_dir = vault
    h = H()
    h.do_POST()
    return h.sent


BODY = "feature=est&question=Is+it+newer+or+calibrated%3F&answer=Calibrated+wins"


def _page(tmp_path):
    return (tmp_path / "site/notes/projects/t/wiki/est.html").read_text()


def test_183__question_has_answer_form(tmp_path):
    page = build(tmp_path)
    assert page.count("Answer and record decision") == 2
    assert 'action="/questions/t/answer"' in page
    assert 'name="answer"' in page and 'name="supersedes"' in page


def test_183__answer_adds_one_decision_and_removes_question(tmp_path):
    build(tmp_path)
    vault = tmp_path / "vault"
    log = vault / "projects/t/decisions.md"
    before = log.read_text()
    assert _post(vault, "/questions/t/answer", BODY) == [303]
    after = log.read_text()
    assert after.startswith(before)  # nothing else changed
    added = after[len(before):]
    assert len(re.findall(r"^## ", added, re.M)) == 1
    assert "TXD1" in added and "Calibrated wins" in added
    assert "confirmed_from: question est" in added and "feature: est" in added
    page = _page(tmp_path)
    q = re.search(r'<section[^>]*id="questions".*?</section>', page, re.S).group(0)
    assert "Is it newer or calibrated?" not in q and "Second one?" in q
    assert "Calibrated wins" in re.search(r'<section[^>]*id="history".*?</section>', page, re.S).group(0)


def test_183__supersedes_recorded_and_validated(tmp_path):
    build(tmp_path)
    vault = tmp_path / "vault"
    assert _post(vault, "/questions/t/answer", BODY + "&supersedes=NOPE9") == [400]
    assert _post(vault, "/questions/t/answer", BODY + "&supersedes=TED1") == [303]
    assert "supersedes: TED1" in (vault / "projects/t/decisions.md").read_text()


def test_183__cross_origin_rejected(tmp_path):
    build(tmp_path)
    vault = tmp_path / "vault"
    before = (vault / "projects/t/decisions.md").read_text()
    assert _post(vault, "/questions/t/answer", BODY, {"Origin": "http://evil.example"}) == [403]
    assert (vault / "projects/t/decisions.md").read_text() == before == LOG
