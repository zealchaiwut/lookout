"""Issue #280 — per-source status, retries, missing brief, stale notes, partial exit."""
import json
import sys
from pathlib import Path

import pytest
import requests

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import derive  # noqa: E402
import drift  # noqa: E402
import gather as g  # noqa: E402
import project_home as ph  # noqa: E402
import source_status as ss  # noqa: E402

REC = json.loads((ROOT / "tests/fixtures/recorded_sources.json").read_text())


class _Resp:
    def __init__(self, data, code=200):
        self._d, self.status_code, self.ok = data, code, code < 400

    def json(self):
        return self._d


def _fake_get(script, calls):
    def get(url, timeout=None):
        calls.append((url, timeout))
        item = script.pop(0)
        if isinstance(item, Exception):
            raise item
        return item
    return get


def _gather(monkeypatch, tmp_path, get):
    repo = tmp_path / "repo"
    repo.mkdir()
    cfg = {"targets": {"t": {"local": str(repo)}},
           "sources": {"commander_api": "http://localhost:1"}}
    monkeypatch.setattr(g, "_load_targets", lambda: cfg)
    monkeypatch.setattr(g, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(g.requests, "get", get)
    for n in ("_collect_git", "_collect_docs_manifest"):
        monkeypatch.setattr(g, n, lambda *a, **k: {})
    monkeypatch.setattr(g, "_collect_endpoints", lambda *a, **k: {"status": "ok", "error": "", "count": 0})
    monkeypatch.setattr(g, "_collect_spec", lambda *a, **k: {"status": "ok"})
    monkeypatch.setattr(g, "_collect_code_index", lambda *a, **k: {"status": "ok"})
    g.gather("t")
    out = next((tmp_path / "vault/projects/t/raw").iterdir())
    return json.loads((out / "manifest.json").read_text()), out


def test_280__refused_is_unreachable_with_url_and_time(monkeypatch, tmp_path):
    exc = requests.exceptions.ConnectionError(REC["errors"]["refused"])
    calls = []
    get = lambda url, timeout=None: (calls.append(url), (_ for _ in ()).throw(exc))[1]  # noqa: E731
    m, _ = _gather(monkeypatch, tmp_path, get)
    b = m["sources"]["brief"]
    assert b["status"] == "unreachable"
    assert b["checked"] == "http://localhost:1/api/projects/t/brief"
    assert b["at"] == m["timestamp"]


def test_280__ok_source_has_checked_and_time(monkeypatch, tmp_path):
    calls = []
    get = lambda url, timeout=None: _Resp(REC["brief"])  # noqa: E731
    m, _ = _gather(monkeypatch, tmp_path, get)
    assert m["sources"]["brief"]["status"] == "ok"
    assert m["sources"]["brief"]["checked"].endswith("/brief")


def test_280__timeout_retried_twice_with_longer_limit(monkeypatch):
    calls = []
    script = [requests.exceptions.ReadTimeout(REC["errors"]["timeout"])] * 3
    monkeypatch.setattr(g.requests, "get", _fake_get(script, calls))
    data, err = g._safe_get("http://x/api")
    assert data is None and len(calls) == 3
    assert all(t > g._TIMEOUT for _, t in calls)
    assert g._LAST_GET["http://x/api"]["status"] == "timed_out"


def test_280__retry_recovers(monkeypatch):
    calls = []
    script = [requests.exceptions.ReadTimeout("slow"), _Resp({"a": 1})]
    monkeypatch.setattr(g.requests, "get", _fake_get(script, calls))
    assert g._safe_get("http://x/ok") == ({"a": 1}, "")
    assert len(calls) == 2


def test_280__http_error_is_failed_not_retried(monkeypatch):
    calls = []
    monkeypatch.setattr(g.requests, "get", _fake_get([_Resp({}, 500)], calls))
    g._safe_get("http://x/500")
    assert len(calls) == 1 and g._LAST_GET["http://x/500"]["status"] == "failed"


def test_280__legacy_absent_maps():
    assert ss.normalise({"status": "absent", "error": "not configured"}) == "not_configured"
    assert ss.normalise({"status": "absent", "error": "Read timed out"}) == "timed_out"
    assert ss.normalise({"status": "ok"}) == "ok"


def test_280__drift_accepts_missing_brief():
    for brief in (None, {}, []):
        assert drift.detect_drift({"files": []}, "", brief) == []


def test_280__drift_cli_with_null_brief(tmp_path):
    snap = tmp_path / "projects/t/raw/2026-01-01T00:00:00Z"
    snap.mkdir(parents=True)
    (snap / "brief.json").write_text(json.dumps({"brief": None, "sprints_history": []}))
    (snap / "manifest.json").write_text(json.dumps({"timestamp": "x", "sources": {
        "brief": {"status": "timed_out", "error": "Read timed out", "checked": "http://c/brief"}}}))
    out = drift._run_cli("t", tmp_path)
    text = out.read_text()
    assert "Partial" in text and "timed out" in text and "http://c/brief" in text
    assert "no good data on record" in text


def test_280__stage_failure_marks_note_stale_with_date(tmp_path):
    note = tmp_path / "drift.md"
    note.write_text("# Drift Report\nold\n")

    def boom():
        raise RuntimeError("kaboom")
    r = derive._run_stage_noted("drift", boom, note)
    assert r["status"] == derive.ERROR
    t = note.read_text()
    assert "Stale" in t and "kaboom" in t and "Last good data: 20" in t and "old" in t
    # a second failure does not stack banners; success clears it
    derive._run_stage_noted("drift", boom, note)
    assert note.read_text().count("Stale:") == 1
    derive._run_stage_noted("drift", lambda: "ok", note)
    assert "Stale" not in note.read_text()


def test_280__last_good_date_from_older_snapshot(tmp_path):
    p = tmp_path / "raw"
    for ts, st in (("2026-12-01T00:00:00Z", "ok"), ("2026-12-02T00:00:00Z", "timed_out")):
        d = p / ts
        d.mkdir(parents=True)
        (d / "manifest.json").write_text(json.dumps(
            {"timestamp": ts, "sources": {"brief": {"status": st}}}))
    assert ss.last_good_text(tmp_path, "brief") == "last good data: 2026-12-01"


def test_280__derive_partial_exit_nonzero_on_stage_error():
    assert derive.any_error([{"stage": "a", "status": derive.ERROR}])
    src = (ROOT / "bin/lookout").read_text()
    assert "PARTIAL run" in src and "sys.exit(1)" in src


def test_280__overview_shows_reason_url_and_next_step(tmp_path):
    p = tmp_path / "vault/projects/x"
    snap = p / "raw/2026-01-01T00:00:00Z"
    snap.mkdir(parents=True)
    down = {"status": "unreachable", "error": REC["errors"]["refused"],
            "checked": "http://localhost:1/api/projects/x/brief", "at": "2026-01-01T00:00:00Z"}
    (snap / "manifest.json").write_text(json.dumps(
        {"timestamp": "2026-01-01T00:00:00Z", "sources": {"brief": down, "sprints_history": down}}))
    h = ph.render_data_sources(tmp_path / "vault", "x")
    assert "unreachable at http://localhost:1/api/projects/x/brief" in h
    assert "then Resync" in h


def test_280__stale_banner_keeps_frontmatter(tmp_path):
    note = tmp_path / "situation.md"
    note.write_text("---\ntype: situation\n---\n# Body\n")
    ss.mark_stale(note, "synthesize failed.")
    t = note.read_text()
    assert t.startswith("---\ntype: situation\n---\n") and "Stale" in t
    ss.clear_stale(note)
    assert note.read_text() == "---\ntype: situation\n---\n# Body\n"
