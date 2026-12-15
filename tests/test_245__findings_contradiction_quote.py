"""Issue #245 — contradiction verify command matches the original quote literally."""
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import findings  # noqa: E402

QUOTE = 'x = say("hi")   and  \'q\'  done'


def _finding(file):
    return findings._contradiction_finding(
        "feat", {"doc": {"file": "d.md", "line": 1}, "claim": "c",
                 "code": {"file": file, "line": 1, "quote": QUOTE}}, None)


def test_245__verify_matches_original_line(tmp_path):
    f = tmp_path / "a.py"
    f.write_text("other\n" + QUOTE + "\n")
    cmd = _finding(str(f))["verify"]
    out = subprocess.run(cmd, shell=True, capture_output=True, text=True).stdout
    assert QUOTE in out and "other" not in out
    f.write_text("unrelated\n")
    assert subprocess.run(cmd, shell=True, capture_output=True, text=True).stdout == ""


def test_245__page_and_export_snippets_identical(tmp_path):
    f = _finding(str(tmp_path / "a.py"))
    assert '"' not in findings._clean(f["verify"])
    assert findings._clean(f["verify"]) == f["verify"]


def test_245__clean_has_no_keep_quotes():
    import inspect
    assert list(inspect.signature(findings._clean).parameters) == ["text"]
