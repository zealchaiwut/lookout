"""Issue #180: findings model — plain titles, kinds, review status. No network."""
import io
import json
import subprocess

import pytest

import findings as fd
import serve_site as ss

ENV = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
       "GIT_COMMITTER_EMAIL": "t@t", "PATH": "/usr/bin:/bin:/usr/local/bin:/opt/homebrew/bin"}


def _commit(r, name, body, msg):
    (r / name).write_text(body)
    subprocess.run(["git", "-C", str(r), "add", "-A"], check=True, env=ENV)
    subprocess.run(["git", "-C", str(r), "commit", "-qm", msg], check=True, env=ENV, capture_output=True)
    return subprocess.run(["git", "-C", str(r), "rev-parse", "--short=8", "HEAD"],
                          capture_output=True, text=True).stdout.strip()


@pytest.fixture
def world(tmp_path):
    r = tmp_path / "repo"
    subprocess.run(["git", "init", "-q", "-b", "main", str(r)], check=True)
    shas = [_commit(r, f"f{n}.py", "x\n" * n, f"change {n}") for n in (1, 30, 5, 100, 2)]
    vault = tmp_path / "vault"
    p = vault / "projects" / "perf-coach"
    (p / "wiki").mkdir(parents=True)
    commits = "\n".join(f"  - `{s}` 2026-08-0{i + 1} change {i}" for i, s in enumerate(shas))
    (p / "wiki" / "plan-matching.md").write_text(
        "# Plan matching\n\n## Debug\n\n### Stale docs\n\n"
        f"- `README.md` — last edited 2026-08-05; 5 later commit(s) touched this feature's files:\n{commits}\n"
        "\n### Contradiction candidates (unconfirmed)\n\n"
        "- Candidate: docs say cap is 5%, code uses 10%\n"
        '  - doc: "cap is 5%" — docs/p.md:12\n'
        '  - code: "CAP = 0.10" — proj.py:40\n')
    (p / "drift.md").write_text("# Drift Report\n\n_No drift signals detected._\n")
    return vault, r, shas


def test_180__plain_titles_kinds_and_three_commit_cap(world):
    vault, repo, shas = world
    fs = fd.load(vault, "perf-coach", repo)
    kinds = {f["kind"] for f in fs}
    assert kinds == {"Doc out of date", "Code contradicts doc"}
    stale = next(f for f in fs if f["kind"] == "Doc out of date")
    assert stale["title"] == "README.md is 5 commits behind the code"
    assert len(stale["commits"]) == 3 and stale["more_commits"] == 2
    # biggest by changed lines: 100, 30, 5 lines
    assert [c["sha"] for c in stale["commits"]] == [shas[3], shas[1], shas[2]]
    assert stale["feature"] == "plan-matching" and stale["since"] == "2026-08-05"
    assert stale["links"][0]["file"] == "README.md"
    c = next(f for f in fs if f["kind"] == "Code contradicts doc")
    assert c["verify"] and "CAP = 0.10" in c["verify"]
    assert [l["line"] for l in c["links"]] == [12, 40]
    assert all(f["status"] == "new" and f["kind"] in fd.KINDS for f in fs)


def test_180__ids_stable_across_runs(world):
    vault, repo, _ = world
    a = [f["id"] for f in fd.load(vault, "perf-coach", repo)]
    b = [f["id"] for f in fd.load(vault, "perf-coach", None)]
    assert a == b and len(set(a)) == len(a)


def _post(vault, path, client="127.0.0.1", host="localhost:8899"):
    class H(ss.Handler):
        def __init__(self):
            self.client_address = (client, 1)
            self.path = path
            self.headers = {"Host": host, "Content-Length": "0"}
            self.rfile = io.BytesIO(b"")
            self.wfile = io.BytesIO()
            self.sent = []
        def send_response(self, code, *a): self.sent.append(code)
        def send_header(self, *a): pass
        def end_headers(self): pass
    H.vault_dir = vault
    H.valid_targets = ["perf-coach"]
    h = H()
    h.do_POST()
    return h.sent[0]


def test_180__confirm_and_dismiss_write_one_line_and_survive_resync(world):
    vault, repo, _ = world
    a, b = [f["id"] for f in fd.load(vault, "perf-coach", repo)]
    assert _post(vault, f"/findings/perf-coach/{a}/confirm") == 200
    assert _post(vault, f"/findings/perf-coach/{b}/dismiss") == 200
    rp = fd.review_path(vault, "perf-coach")
    assert rp.read_text().splitlines() == [f"{a}: confirmed", f"{b}: dismissed"]
    # re-confirming does not add a line
    _post(vault, f"/findings/perf-coach/{a}/confirm")
    assert len(rp.read_text().splitlines()) == 2
    # resync: regenerate the findings file; review file untouched, dismissed never 'new'
    before = rp.read_text()
    fd.main(["perf-coach", "--vault", str(vault)])
    st = {f["id"]: f["status"] for f in fd.load(vault, "perf-coach")}
    assert st == {a: "confirmed", b: "dismissed"} and rp.read_text() == before


def test_180__post_guards(world):
    vault, repo, _ = world
    a = fd.load(vault, "perf-coach")[0]["id"]
    assert _post(vault, "/findings/perf-coach/f-0000000000/confirm") == 404
    assert _post(vault, "/findings/nope/%s/confirm" % a) == 404
    assert _post(vault, f"/findings/perf-coach/{a}/explode") == 404
    assert _post(vault, f"/findings/perf-coach/{a}/confirm", client="10.0.0.5") == 403
    assert _post(vault, f"/findings/perf-coach/{a}/confirm", host="evil.com") == 403
    assert not fd.review_path(vault, "perf-coach").exists()
