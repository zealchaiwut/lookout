"""#298: Home orders projects by urgency; one reason + one button per card. Recorded data only."""
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import project_home as ph  # noqa: E402
import render_site as rs  # noqa: E402

NOW = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)


def _proj(vault, name, age_h=1, resync=None, state=None, now=NOW):
    d = vault / "projects" / name
    ts = (now - timedelta(hours=age_h)).strftime("%Y-%m-%dT%H:%M:%SZ")
    snap = d / "raw" / ts
    snap.mkdir(parents=True)
    mf = {"timestamp": ts}
    if resync:
        mf["resync"] = resync
    (snap / "manifest.json").write_text(json.dumps(mf))
    if state is not None:
        (d / "state-checks.json").write_text(json.dumps(state))


def test_298__order_down_then_issues_then_stale_then_clear(tmp_path):
    v = tmp_path
    _proj(v, "clear")
    _proj(v, "stale", age_h=100)
    _proj(v, "issues")
    _proj(v, "down", state={"project": "down", "running": False, "ok": False})
    _proj(v, "failed", resync={"code_index": {"status": "failed"}})
    r = {n: ph.priority(v, n, 2 if n == "issues" else 0, now=NOW)["rank"]
         for n in ("clear", "stale", "issues", "down", "failed")}
    assert r == {"down": 0, "failed": 0, "issues": 1, "stale": 2, "clear": 3}


def test_298__reason_sentence_and_one_action(tmp_path):
    _proj(tmp_path, "stale", age_h=100)
    p = ph.priority(tmp_path, "stale", 0, now=NOW)
    assert p["reason"].endswith(".") and "4 days old" in p["reason"]
    assert p["action"] and p["href"]


def test_298__nothing_to_do_says_so(tmp_path):
    _proj(tmp_path, "ok")
    assert ph.priority(tmp_path, "ok", 0, now=NOW)["reason"] == "Nothing to do."


def test_298__landing_cards_ordered_no_pending_count(tmp_path):
    v = tmp_path / "vault"
    _proj(v, "aaa-clear", age_h=0, now=datetime.now(timezone.utc))
    _proj(v, "zzz-down", age_h=0, now=datetime.now(timezone.utc), state={"project": "zzz-down", "running": False, "ok": False})
    tree = {"projects": {}}
    h = rs._landing_body(tree, [], v, ["aaa-clear", "zzz-down"], tmp_path / "none.yaml")
    assert h.index("zzz-down") < h.index("aaa-clear")
    assert "Pending features" not in h and "pending" not in h.lower()
    cards = re.findall(r'<a class="card" data-fleet-card.*?</a>', h, re.S)
    assert len(cards) == 2
    for c in cards:
        assert c.count('class="btn fleet-action"') == 1 and 'class="fleet-reason"' in c
        assert 'class="fleet-counts"' in c
    assert "Nothing to do." in cards[1]
