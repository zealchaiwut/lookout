"""Issue #125: decision candidates from commit/PR text + confirm/dismiss. No network, fake LLM."""
import io
import json
import subprocess

import pytest

import decision_candidates as dc
import llm
import serve_site as ss

ENV = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
       "GIT_COMMITTER_EMAIL": "t@t", "PATH": "/usr/bin:/bin:/usr/local/bin:/opt/homebrew/bin"}

TAPER_BODY = (
    "Operator flagged the 1:54:21 half estimate as PB-territory implausible.\n\n"
    "New projection.TAPER_MAX_FORM_FACTOR = 1.05 + capped_form_factor(), applied in the "
    "finish-estimate chain only.\n")
TAPER_SUBJ = "fix(projection): cap the race-day taper bonus at +5% — 1:54 half was freshness inflation"
TAPER_QUOTE = "cap the race-day taper bonus at +5% — 1:54 half was freshness inflation"


def _commit(r, msg, name):
    (r / name).write_text(msg)
    subprocess.run(["git", "-C", str(r), "add", "-A"], check=True, env=ENV)
    subprocess.run(["git", "-C", str(r), "commit", "-qm", msg], check=True, env=ENV,
                   capture_output=True)
    return subprocess.run(["git", "-C", str(r), "rev-parse", "--short=8", "HEAD"],
                          capture_output=True, text=True).stdout.strip()


@pytest.fixture
def repo(tmp_path):
    r = tmp_path / "repo"
    subprocess.run(["git", "init", "-q", "-b", "main", str(r)], check=True)
    taper = _commit(r, TAPER_SUBJ + "\n\n" + TAPER_BODY, "a.py")
    plain = _commit(r, "chore: bump deps\n\nUpdated lockfile and reformatted imports.", "b.py")
    return r, taper, plain


@pytest.fixture
def fake_llm(monkeypatch):
    monkeypatch.setenv("LOOKOUT_LLM", "1")
    calls = []

    def ask(prompt, **kw):
        calls.append(prompt)
        if "cap the race-day taper" in prompt:
            return json.dumps({"decisions": [
                {"quote": TAPER_QUOTE, "title": "Cap taper bonus at +5%"},
                {"quote": "Operator flagged the 1:54:21 half estimate as PB-territory implausible.",
                 "title": "Half estimate was implausible"},
                {"quote": "this sentence is invented by the model", "title": "hallucinated"}]})
        return '{"decisions": []}'
    monkeypatch.setattr(llm, "ask", ask)
    return calls


def _run(tmp_path, repo, cap=20):
    vault = tmp_path / "vault"
    (vault / "projects" / "perf-coach").mkdir(parents=True, exist_ok=True)
    srcs = dc.sources(repo, vault / "projects" / "perf-coach")
    return vault, dc.propose(vault, "perf-coach", srcs, cap, log=lambda m: None)


def test_125__taper_commit_yields_quoted_candidate(tmp_path, repo, fake_llm):
    r, taper, _ = repo
    vault, res = _run(tmp_path, r)
    data = json.loads((vault / "projects/perf-coach/decisions_candidates.json").read_text())
    c = [c for c in data["candidates"] if c["source"]["id"] == taper]
    assert c and c[0]["source"]["kind"] == "commit"
    assert "+5%" in c[0]["quote"] and "1:54" in c[0]["quote"]
    assert len(c[0]["quote"].split()) < 30
    assert c[0]["id"].startswith("PED")
    assert all(x["quote"] != "this sentence is invented by the model" for x in data["candidates"])
    assert any("not verbatim" in d["reason"] for d in res["dropped"])


def test_125__commit_without_decision_language_yields_none(tmp_path, repo, fake_llm):
    r, taper, plain = repo
    vault, _ = _run(tmp_path, r)
    data = json.loads((vault / "projects/perf-coach/decisions_candidates.json").read_text())
    assert not [c for c in data["candidates"] if c["source"]["id"] == plain]


def test_125__never_writes_decision_log(tmp_path, repo, fake_llm):
    vault, _ = _run(tmp_path, repo[0])
    assert not (vault / "projects/perf-coach/decisions.md").exists()
    assert not (vault / "decisions.md").exists()


def test_125__llm_unset_skips_pass(tmp_path, repo, monkeypatch):
    monkeypatch.delenv("LOOKOUT_LLM", raising=False)
    boom = lambda *a, **k: pytest.fail("llm called")  # noqa: E731
    monkeypatch.setattr(llm, "ask", boom)
    vault, res = _run(tmp_path, repo[0])
    assert res["skipped"] and res["calls"] == 0 and not res["added"]
    assert not (vault / "projects/perf-coach/decisions_candidates.json").exists()
    assert dc.run("perf-coach", vault)["skipped"]


def test_125__cap_limits_calls(tmp_path, repo, fake_llm):
    _, res = _run(tmp_path, repo[0], cap=1)
    assert res["calls"] == 1 and len(fake_llm) == 1


def test_125__pr_body_is_mined(tmp_path, fake_llm, monkeypatch):
    vault = tmp_path / "vault"
    p = vault / "projects" / "perf-coach"
    (p / "raw" / "2026-01-01T00:00:00Z").mkdir(parents=True)
    (p / "raw" / "2026-01-01T00:00:00Z" / "facts.json").write_text(json.dumps(
        {"prs": [{"number": 7, "title": "t", "body": "we cap the race-day taper at 5 percent"}]}))
    srcs = dc.sources(None, p)
    assert [(s["kind"], s["id"]) for s in srcs] == [("pr", "7")]
    monkeypatch.setattr(llm, "ask", lambda *a, **k: json.dumps({"decisions": [
        {"quote": "we cap the race-day taper at 5 percent", "title": "Cap"}]}))
    res = dc.propose(vault, "perf-coach", srcs, log=lambda m: None)
    assert res["added"][0]["source"] == {"kind": "pr", "id": "7"}


def test_125__dismissed_never_reproposed(tmp_path, repo, fake_llm):
    r, taper, _ = repo
    vault, res = _run(tmp_path, r)
    cid = res["added"][0]["id"]
    dc.review(vault, "perf-coach", cid, "dismiss")
    # a fresh run (even with the scanned memo gone) must not bring it back
    path = vault / "projects/perf-coach/decisions_candidates.json"
    data = json.loads(path.read_text())
    data["scanned"] = []
    path.write_text(json.dumps(data))
    srcs = dc.sources(r, vault / "projects/perf-coach")
    res2 = dc.propose(vault, "perf-coach", srcs, log=lambda m: None)
    assert res2["added"] == []
    data = json.loads(path.read_text())
    assert [c["status"] for c in data["candidates"] if c["id"] == cid] == ["dismissed"]
    assert len([c for c in data["candidates"] if c["quote"] == res["added"][0]["quote"]]) == 1


def test_125__confirm_appends_with_confirmed_from(tmp_path, repo, fake_llm):
    r, taper, _ = repo
    vault, res = _run(tmp_path, r)
    lp = vault / "projects/perf-coach/decisions.md"
    lp.write_text("# Decisions\n\n## PED1 — human entry\n\nkeep me\n")
    cand = next(c for c in res["added"] if c["source"]["id"] == taper and "+5%" in c["quote"])
    dc.review(vault, "perf-coach", cand["id"], "confirm")
    text = lp.read_text()
    assert text.startswith("# Decisions\n\n## PED1 — human entry\n\nkeep me\n")
    assert f"confirmed_from: commit {taper}" in text and TAPER_QUOTE in text
    assert cand["id"] in text
    with pytest.raises(dc.CandidateError):
        dc.review(vault, "perf-coach", cand["id"], "confirm")


def test_125__review_unknown_candidate_404(tmp_path):
    with pytest.raises(dc.CandidateError) as e:
        dc.review(tmp_path, "t", "TED9", "confirm")
    assert e.value.code == 404


def _post(vault, path, body="", client="127.0.0.1", host="localhost:8899"):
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
    H.vault_dir = vault
    H.valid_targets = ["perf-coach"]
    h = H()
    h.do_POST()
    return h.sent[0]


def test_125__serve_site_confirm_and_dismiss(tmp_path, repo, fake_llm):
    vault, res = _run(tmp_path, repo[0])
    a, b = res["added"][0], res["added"][1]
    assert _post(vault, "/decisions/perf-coach/confirm", f"id={a['id']}") == 303
    assert "confirmed_from:" in (vault / "projects/perf-coach/decisions.md").read_text()
    assert _post(vault, "/decisions/perf-coach/dismiss", f"id={b['id']}") == 303
    st = {c["id"]: c["status"] for c in dc.load(vault, "perf-coach")["candidates"]}
    assert st[a["id"]] == "confirmed" and st[b["id"]] == "dismissed"
    assert _post(vault, "/decisions/perf-coach/confirm", f"id={a['id']}") == 409
    assert _post(vault, "/decisions/perf-coach/confirm", "id=PED99") == 404
    assert _post(vault, "/decisions/nope/confirm", "id=x") == 404
    assert _post(vault, "/decisions/perf-coach/confirm", "id=x", client="10.0.0.5") == 403
    assert _post(vault, "/decisions/perf-coach/confirm", "id=x", host="evil.com") == 403
