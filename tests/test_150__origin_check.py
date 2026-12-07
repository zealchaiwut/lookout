import io
import serve_site as ss


def _post(path, extra=None, host="localhost:8899"):
    class H(ss.Handler):
        def __init__(self):
            self.client_address = ("127.0.0.1", 1)
            self.path = path
            self.headers = {"Host": host, "Content-Length": "0", **(extra or {})}
            self.rfile = io.BytesIO(b"")
            self.wfile = io.BytesIO()
            self.sent = []
        def send_response(self, code, *a): self.sent.append(code)
        def send_header(self, *a): pass
        def end_headers(self): pass
        def _send(self, code, *a, **k): self.sent.append(code)
    H.valid_targets = ["t"]
    h = H()
    h.do_POST()
    return h.sent[0]


PATHS = ["/decisions/t/confirm", "/features/t/confirm", "/resync/zzz"]


def test_150__cross_origin_rejected():
    for p in PATHS:
        assert _post(p, {"Origin": "http://evil.com"}) == 403
        assert _post(p, {"Origin": "null"}) == 403
        assert _post(p, {"Referer": "http://evil.com/x"}) == 403
        assert _post(p, {"Origin": "http://localhost:9999"}) == 403


def test_150__same_origin_and_absent_allowed():
    for p in PATHS:
        assert _post(p) != 403
        assert _post(p, {"Origin": "http://localhost:8899"}) != 403
        assert _post(p, {"Referer": "http://localhost:8899/notes/x"}) != 403
