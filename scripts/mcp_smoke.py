"""Start lookout_mcp over stdio, call every tool on a project, print sizes and timings.
Usage: python scripts/mcp_smoke.py [project] [feature] [--no-refresh]"""
import asyncio
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


async def main(project, feature, do_refresh):
    import lookout_mcp
    calls = [("list_projects", {}),
             ("find_feature", {"project": project, "text": feature.replace("-", " ")}),
             ("feature_context", {"project": project, "feature": feature}),
             ("impact", {"project": project, "target": "app/main.py"}),
             ("trace", {"project": project, "symptom": feature.replace("-", " ")}),
             ("decisions", {"project": project, "topic": feature.replace("-", " ")})]
    if do_refresh:
        calls.append(("refresh", {"project": project}))
    bad = 0
    async with lookout_mcp.client_session() as s:
        if True:
            names = {t.name for t in (await s.list_tools()).tools}
            print("tools:", ", ".join(sorted(names)))
            for name, args in calls:
                t0 = time.perf_counter()
                res = await s.call_tool(name, args)
                dt = time.perf_counter() - t0
                text = "".join(c.text for c in res.content if hasattr(c, "text"))
                ok = not res.isError and not text.startswith("Error:")
                bad += not ok
                print(f"{'ok ' if ok else 'FAIL'} {name:16} {len(text):6} chars ~{len(text)//4:5} tok {dt*1000:8.0f} ms")
            for res in (await s.list_resource_templates()).resourceTemplates:
                print("resource:", res.uriTemplate)
    return bad


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    sys.exit(1 if asyncio.run(main(a[0] if a else "perf-coach", a[1] if len(a) > 1 else "training-load",
                                   "--no-refresh" not in sys.argv)) else 0)
