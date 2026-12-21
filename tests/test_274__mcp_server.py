import asyncio
import json
import re
import time
from pathlib import Path

import pytest
import yaml

import lookout_mcp as m
import lookout_query as q

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def vault(tmp_path, monkeypatch):
    v = tmp_path / "vault"
    p = v / "projects" / "demo"
    (p / "features").mkdir(parents=True)
    (p / "wiki").mkdir()
    (p / "wiki" / "sync.md").write_text("# Sync\nSyncs activities.\n")
    (tmp_path / "secret.md").write_text("outside")
    (p / "features.yaml").write_text(yaml.safe_dump({"features": [
        {"id": "sync", "label": "Activity sync", "status": "confirmed", "entry_points": []}]}))
    (p / "features" / "sync.json").write_text(json.dumps({
        "commit_sha": "abc123", "title": "Sync", "summary": "syncs activities", "entry_points": ["a"],
        "nodes": [{"id": "a", "type": "python", "title": "run", "symbol": "run_sync", "file": "svc.py",
                   "line_start": 1, "line_end": 2, "runtime": "render", "summary": "x"}], "edges": []}))
    monkeypatch.setenv("LOOKOUT_VAULT", str(v))
    monkeypatch.setenv("LOOKOUT_TARGETS", str(tmp_path / "none.yaml"))
    return v


def test_every_tool_is_registered_with_a_use_when_description():
    assert set(m.TOOLS) == {"list_projects", "find_feature", "feature_context", "impact",
                            "trace", "decisions", "refresh"}
    assert all(len(d) < 200 for _, d in m.TOOLS.values())
    assert "find_feature then feature_context" in m.TOOLS["find_feature"][1]


def test_tools_answer_from_the_query_module_quickly(vault):
    calls = [m.list_projects(), m.find_feature("demo", "activity sync"),
             m.feature_context("demo", "sync"), m.impact("demo", "svc.py"),
             m.trace("demo", "sync fails"), m.decisions("demo", "sync")]
    t0 = time.perf_counter()
    m.feature_context("demo", "sync")
    assert time.perf_counter() - t0 < 1
    assert "demo" in calls[0] and "sync" in calls[1] and "svc.py:1" in calls[2]


def test_errors_are_plain_messages(vault):
    for out in (m.feature_context("demo", "nope"), m.feature_context("ghost", "x"),
                m.refresh("ghost"), m.wiki_page("demo", "../../secret")):
        assert out.startswith("Error:") and "Traceback" not in out


def test_unexpected_exception_is_not_a_stack_trace(monkeypatch):
    monkeypatch.setattr(q, "list_projects", lambda: 1 / 0)
    out = m.list_projects()
    assert out.startswith("Error:") and "Traceback" not in out


def test_wiki_pages_are_readable_and_confined(vault):
    assert q.wiki_pages("demo") == ["sync"]
    assert "Syncs activities" in m.wiki_page("demo", "sync")
    assert q.read_wiki("demo", "../../secret") is None
    assert q.read_wiki("demo", "..") is None


def snapshot(root):
    return {str(p): p.read_bytes() for p in root.rglob("*") if p.is_file()}


def test_read_tools_write_nothing(vault):
    before = snapshot(vault.parent)
    m.list_projects(); m.find_feature("demo", "sync"); m.feature_context("demo", "sync")
    m.impact("demo", "svc.py"); m.trace("demo", "sync"); m.decisions("demo", "sync")
    m.wiki_page("demo", "sync")
    assert snapshot(vault.parent) == before


def test_refresh_writes_only_inside_the_project_folder(vault):
    before = snapshot(vault.parent)
    out = m.refresh("demo")
    assert "Traceback" not in out
    changed = {k for k, v in snapshot(vault.parent).items() if before.get(k) != v}
    assert all("/projects/demo/" in k for k in changed)


def test_only_lookout_mcp_imports_the_sdk():
    pat = re.compile(r"^\s*(import|from)\s+mcp\b", re.M)
    hits = [p.relative_to(ROOT).as_posix() for p in ROOT.rglob("*.py")
            if "tests" not in p.relative_to(ROOT).parts and "__pycache__" not in p.parts
            and "venv" not in p.parts and pat.search(p.read_text(encoding="utf-8"))]
    assert hits == ["lookout_mcp.py"]


def test_stdio_server_lists_tools_and_resources():
    async def go():
        async with m.client_session() as s:
            tools = {t.name for t in (await s.list_tools()).tools}
            tpl = [r.uriTemplate for r in (await s.list_resource_templates()).resourceTemplates]
            return tools, tpl
    tools, tpl = asyncio.run(asyncio.wait_for(go(), 30))
    assert tools == set(m.TOOLS)
    assert any(t.startswith("wiki://") for t in tpl)
