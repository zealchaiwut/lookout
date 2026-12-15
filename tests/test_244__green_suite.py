import importlib.util
from pathlib import Path

ROOT = Path(__file__).parent.parent


def test_244__ledger_parser_keeps_piped_wikilinks_in_one_cell():
    spec = importlib.util.spec_from_file_location("publish_digest", ROOT / "scripts" / "publish_digest.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    rows = m.parse_ideas_ledger("| Idea | Status |\n|---|---|\n| [[a|b]] | assessed |\n")
    assert rows == [{"idea": "[[a|b]]", "status": "assessed"}]


def test_244__spec_api_section_has_no_unresolvable_wikilinks():
    src = (ROOT / "project_spec_view.py").read_text()
    assert "spec/api|" not in src and "discovery#api-map|" not in src
