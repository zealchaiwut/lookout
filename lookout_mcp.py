"""lookout_mcp: stdio MCP server over lookout_query. Needs the optional MCP SDK
(requirements-mcp.txt). Every tool is a thin call into lookout_query; no logic here."""
import lookout_query as q

INSTRUCTIONS = ("Lookout is a second brain for this codebase. Ask it before reading files: "
                "find_feature, then feature_context. Answers cite file:line and commit; "
                "'not confirmed' marks unverified suggestions.")


def _text(r) -> str:
    if isinstance(r, dict):
        return r.get("error") and f"Error: {r['error']}" or r.get("markdown") or _find_text(r)
    return str(r)


def _find_text(r: dict) -> str:
    lines = []
    for m in r.get("matches", []):
        note = " (not confirmed)" if m.get("note") else ""
        lines.append(f'{m["id"]}{note}: {m["label"]} [{m.get("commit")}] {m.get("why", "")}')
    return "\n".join(lines) or "no matches"


def _safe(fn, *a, **kw) -> str:
    """Errors come back as plain messages, never stack traces."""
    try:
        return _text(fn(*a, **kw))
    except Exception as exc:
        return f"Error: {type(exc).__name__}: {exc}"


def list_projects() -> str:
    return _safe(q.list_projects)


def find_feature(project: str, text: str, limit: int = 5) -> str:
    return _safe(q.find_feature, project, text, limit)


def feature_context(project: str, feature: str, budget: int = 3000) -> str:
    return _safe(q.feature_context, project, feature, budget)


def impact(project: str, target: str, budget: int = 2000) -> str:
    return _safe(q.impact, project, target, budget)


def trace(project: str, symptom: str, budget: int = 2500) -> str:
    return _safe(q.trace, project, symptom, budget)


def decisions(project: str, topic: str, limit: int = 5, budget: int = 2000) -> str:
    return _safe(q.decisions, project, topic, limit, budget)


def glossary(project: str, text: str = "", limit: int = 10) -> str:
    return _safe(q.glossary_terms, project, text, limit)


def refresh(project: str) -> str:
    return _safe(q.refresh, project)


def wiki_page(project: str, page: str) -> str:
    md = q.read_wiki(project, page)
    return md if md is not None else f"Error: no wiki page {page!r} in {project}"


TOOLS = {
    "list_projects": (list_projects, "List the projects Lookout knows. Call first when unsure of the project id."),
    "find_feature": (find_feature, "Find which feature a question or task belongs to. Call find_feature then feature_context before reading files."),
    "feature_context": (feature_context, "Context pack for one feature id (summary, entry points, files:lines, commit). Use after find_feature."),
    "impact": (impact, "What features a file, symbol, route or table touches. Call before changing it."),
    "trace": (trace, "Trace a bug symptom to the likely files and features. Use when debugging."),
    "decisions": (decisions, "Past decisions on a topic and why. Check before changing a design."),
    "glossary": (glossary, "What a project's own words mean (TSS, gold, BA...). Definitions link to docs; 'not confirmed' marks suggestions."),
    "refresh": (refresh, "Re-index one project (resync --fast) when answers say stale. Slow; the only tool that writes."),
}


def build_server():
    from mcp.server.fastmcp import FastMCP  # the only import of the MCP SDK
    app = FastMCP("lookout", instructions=INSTRUCTIONS)
    for name, (fn, desc) in TOOLS.items():
        app.tool(name=name, description=desc)(fn)

    @app.resource("wiki://{project}/{page}", description="A Lookout wiki page for a project.")
    def _wiki(project: str, page: str) -> str:
        return wiki_page(project, page)

    return app


def client_session():
    """Async context manager yielding an initialised client session on a fresh server
    process (used by scripts/mcp_smoke.py so this stays the only module touching the SDK)."""
    import contextlib
    import sys
    from pathlib import Path
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client
    here = Path(__file__).resolve().parent
    params = StdioServerParameters(command=sys.executable, args=[str(here / "lookout_mcp.py")], cwd=str(here))

    @contextlib.asynccontextmanager
    async def cm():
        async with stdio_client(params) as (r, w):
            async with ClientSession(r, w) as s:
                await s.initialize()
                yield s
    return cm()


def main():
    build_server().run()


if __name__ == "__main__":
    main()
