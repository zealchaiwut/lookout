"""Issue #167 — Start here panel with live counts."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import project_home as ph  # noqa: E402


def _vault(tmp_path, cands=0, flags=0, oq=0, absent=0):
    p = tmp_path / "vault" / "projects" / "x"
    (p / "wiki").mkdir(parents=True)
    feats = "".join(f"  - id: f{i}\n    status: candidate\n" for i in range(cands)) + "  - id: c\n    status: confirmed\n"
    (p / "features.yaml").write_text("features:\n" + feats)
    (p / "drift.md").write_text("# Drift Report\n\n" + "".join(f"## Flag {i+1}: X\n\n" for i in range(flags))
                                if flags else "# Drift Report\n\n_No drift signals detected._\n")
    for i in range(oq):
        (p / "wiki" / f"w{i}.md").write_text("# W\n\n## Open questions\n\n- Step dropped.\n")
    (p / "wiki" / "clean.md").write_text("# C\n\n## Open questions\n\nNone.\n")
    snap = p / "raw" / "2026-01-01T00:00:00Z"
    snap.mkdir(parents=True)
    srcs = {f"s{i}": {"status": "absent"} for i in range(absent)}
    srcs["ok"] = {"status": "ok"}
    (snap / "manifest.json").write_text(json.dumps({"sources": srcs}))
    return tmp_path / "vault"


def test_167__counts_and_priority(tmp_path):
    v = _vault(tmp_path, cands=151, flags=2, oq=3, absent=1)
    acts = ph.next_actions(v, "x")
    assert [a["n"] for a in acts] == [151, 2, 3, 1]
    h = ph.render_start_here(v, "x")
    assert "Review 151 suggested features" in h and "Fix 1 missing source" in h
    assert h.count('class="ph-card accent"') == 1 and h.index("151") < h.index("missing")


def test_167__only_pending_cards_shown(tmp_path):
    acts = ph.next_actions(_vault(tmp_path, absent=2), "x")
    assert len(acts) == 1 and acts[0]["n"] == 2


def test_167__all_clear(tmp_path):
    h = ph.render_start_here(_vault(tmp_path), "x")
    assert "All clear" in h and "ph-cards" not in h


def test_167__real_perf_coach_counts():
    v = ROOT / "vault"
    if not (v / "projects/perf-coach/features.yaml").is_file():
        return
    acts = ph.next_actions(v, "perf-coach")
    assert acts[0]["n"] == 151 and "suggested feature" in acts[0]["text"]


def test_167__missing_sources_card_iff_non_ok(tmp_path):
    with_missing = ph.next_actions(_vault(tmp_path / "a", absent=1), "x")
    assert any("missing source" in a["text"] for a in with_missing)
    none_missing = ph.next_actions(_vault(tmp_path / "b", absent=0), "x")
    assert not any("missing source" in a["text"] for a in none_missing)


def test_167__real_perf_coach_no_missing_sources_card():
    v = ROOT / "vault"
    mans = sorted((v / "projects/perf-coach/raw").glob("*/manifest.json"))
    if not mans:
        return
    srcs = json.loads(mans[-1].read_text()).get("sources", {})
    bad = [s for s in srcs.values() if s.get("status") != "ok"]
    acts = ph.next_actions(v, "perf-coach")
    assert bool(bad) == any("missing source" in a["text"] for a in acts)
