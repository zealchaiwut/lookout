import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import mcp_eval  # noqa: E402

FIX = Path(__file__).parent / "fixtures" / "mcp_eval"


def test_parses_tokens_minutes_and_files_before_first_edit():
    m = mcp_eval.parse_session(FIX / "with_mcp.jsonl")
    assert m == {"tokens": 4400, "minutes": 3.0, "files_before_edit": 1, "mcp_calls": 1}
    w = mcp_eval.parse_session(FIX / "without_mcp.jsonl")
    assert w["files_before_edit"] == 3 and w["minutes"] == 8.0 and w["mcp_calls"] == 0


def test_missing_log_is_none():
    assert mcp_eval.parse_session(FIX / "nope.jsonl") is None


def test_harness_writes_inbox_report(tmp_path, capsys):
    rc = mcp_eval.main(["question-1", "--with", str(FIX / "with_mcp.jsonl"),
                        "--without", str(FIX / "without_mcp.jsonl"), "--with-correct", "yes",
                        "--vault", str(tmp_path), "--date", "2026-12-18"])
    assert rc == 0
    text = (tmp_path / "inbox" / "mcp-eval-2026-12-18.md").read_text()
    assert "| tokens | 4400 | " in text and "files opened before first edit | 1 | 3" in text
    assert "| answer/fix right | yes | unjudged |" in text


def test_no_logs_fails(tmp_path):
    assert mcp_eval.main(["fix-1", "--with", "x", "--without", "y", "--vault", str(tmp_path)]) == 1
    assert not (tmp_path / "inbox").exists()
