"""#314: Home ranks on known issues new since the previous resync, not on all findings to triage."""
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import findings as fd  # noqa: E402
import project_home as ph  # noqa: E402

NOW = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)
DRIFT = "## Drift\n\n- {t}\n"


def _proj(v, name="p"):
    d = v / "projects" / name
    ts = (NOW - timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    (d / "raw" / ts).mkdir(parents=True)
    (d / "raw" / ts / "manifest.json").write_text(json.dumps({"timestamp": ts}))
    return d


def _fake(monkeypatch, ids):
    monkeypatch.setattr(fd, "build", lambda v, p, repo=None: [{"id": i} for i in ids])


def test_314__first_resync_everything_is_new(tmp_path, monkeypatch):
    _proj(tmp_path)
    _fake(monkeypatch, ["f-1", "f-2"])
    assert len(fd.new_since_resync(tmp_path, "p")) == 2


def test_314__old_issues_not_new_after_two_resyncs(tmp_path, monkeypatch):
    _proj(tmp_path)
    _fake(monkeypatch, ["f-1", "f-2"])
    fd.record_resync(tmp_path, "p")
    fd.record_resync(tmp_path, "p")  # same findings again: none are new
    assert fd.new_since_resync(tmp_path, "p") == []
    _fake(monkeypatch, ["f-1", "f-2", "f-3"])
    fd.record_resync(tmp_path, "p")
    assert [f["id"] for f in fd.new_since_resync(tmp_path, "p")] == ["f-3"]


def test_314__dismissed_new_issue_not_counted(tmp_path, monkeypatch):
    _proj(tmp_path)
    _fake(monkeypatch, ["f-1"])
    found = [{"id": "f-1", "status": "dismissed"}, {"id": "f-2", "status": "new"}]
    assert [f["id"] for f in fd.new_since_resync(tmp_path, "p", found=found)] == ["f-2"]


def test_314__priority_ranks_on_new_count_only(tmp_path):
    _proj(tmp_path)
    assert ph.priority(tmp_path, "p", 0, now=NOW)["rank"] == ph.PRIORITY_CLEAR
    r = ph.priority(tmp_path, "p", 1, now=NOW)
    assert r["rank"] == ph.PRIORITY_ISSUES and "1 new known issue " in r["reason"]


def test_314__home_card_uses_new_not_triage(tmp_path, monkeypatch):
    import render_site as rs
    _proj(tmp_path)
    monkeypatch.setattr(rs, "_fleet_card_facts", lambda v, n, t: {
        "desc": "", "confirmed": 0, "pending": 0, "triage": 9, "new_issues": 0, "capture": "", "resync": "OK"})
    html = rs._landing_body({"projects": {"p": {"notes": [], "atlas": []}}}, [], tmp_path, ["p"])
    assert 'data-priority="1"' not in html
