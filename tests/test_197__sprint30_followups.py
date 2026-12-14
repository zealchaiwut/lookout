import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import findings as fd  # noqa: E402


def _vault(tmp_path, commits=()):
    p = tmp_path / "v" / "projects" / "x"
    (p / "wiki").mkdir(parents=True)
    body = "\n".join(f"  - `{s}` {d} c" for s, d in commits)
    (p / "wiki" / "feat.md").write_text(
        "# F\n\n## Debug\n\n### Stale docs\n\n"
        f"- `README.md` — last edited 2026-08-05; {len(commits)} later commit(s) touched this feature's files:\n{body}\n"
        "\n### Contradiction candidates (unconfirmed)\n\n- Candidate: c\n"
        '  - doc: "d" — a.md:1\n  - code: "CAP = 0.10" — p.py:2\n')
    (p / "drift.md").write_text("# Drift Report\n\n## Flag 1: Removed Feature\n\n**Claim:** gone\n\n"
                                "**Evidence:** a/b.md\n\n**Suggested fix:** fix\n")
    return tmp_path / "v", p


def test_197__compare_link_uses_oldest_of_all_commits(tmp_path):
    commits = [(f"aaaa{i}", f"2026-08-0{i}") for i in range(1, 6)]
    vault, _ = _vault(tmp_path, commits)
    fs = fd.load(vault, "x", None)
    stale = next(f for f in fs if f["kind"] == "Doc out of date")
    assert stale["oldest_sha"] == "aaaa1"
    html = fd._row("x", {**stale, "commits": stale["commits"][:3], "more_commits": 2}, "o/r")
    assert "compare/aaaa1...HEAD" in html


def test_197__verify_snippet_identical_on_page_and_in_export(tmp_path):
    vault, _ = _vault(tmp_path)
    c = next(f for f in fd.build(vault, "x") if f["verify"])
    assert '"' not in c["verify"] and "CAP = 0.10" in c["verify"]
    assert c["verify"] in fd.finding_prompt(c)


def test_197__drift_findings_have_feature_and_since(tmp_path):
    vault, _ = _vault(tmp_path)
    d = next(f for f in fd.build(vault, "x") if f["feature"] == "drift")
    assert d["since"]
