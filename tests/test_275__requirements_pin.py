from pathlib import Path
import re

REQ = Path(__file__).resolve().parent.parent / "requirements-mcp.txt"


def _lines():
    return [l.strip() for l in REQ.read_text().splitlines()
            if l.strip() and not l.startswith("#")]


def test_mcp_requirement_excludes_2x():
    mcp = [l for l in _lines() if re.match(r"mcp\b", l)]
    assert len(mcp) == 1
    assert re.search(r"<\s*2(\.0)?\b", mcp[0]), mcp[0]


def test_pyyaml_required():
    assert any(re.match(r"pyyaml\b", l, re.I) for l in _lines())
