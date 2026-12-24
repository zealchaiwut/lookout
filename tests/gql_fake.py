"""In-process fake for `gh api graphql` (no network). Serves recorded PR/issue data."""
import re


def _vars(args):
    out = {}
    for i, a in enumerate(args):
        if a == "-f" and "=" in args[i + 1]:
            k, v = args[i + 1].split("=", 1)
            out[k] = v
    return out


def _pr_node(p):
    return {
        "number": p["number"], "title": p.get("title", ""), "body": p.get("body", ""),
        "mergedAt": p.get("mergedAt"), "updatedAt": p["updatedAt"],
        "baseRefName": p.get("baseRefName", ""), "headRefName": p.get("headRefName", ""),
        "mergeCommit": p.get("mergeCommit") or None,
        "files": {"nodes": [{"path": f["path"] if isinstance(f, dict) else f}
                            for f in p.get("files", [])]},
        "labels": {"nodes": [{"name": l["name"] if isinstance(l, dict) else l}
                             for l in p.get("labels", [])]},
        "closingIssuesReferences": {"nodes": [
            {"number": r["number"]} for r in p.get("closingIssuesReferences", [])]},
    }


class FakeGql:
    """prs: list of REST-shaped PR dicts; issues: {number: [label,...]}; page: page size."""

    def __init__(self, prs, issues, issue_updated=None, page=100):
        self.prs, self.issues, self.page = prs, issues, page
        self.issue_updated = issue_updated or {}
        self.calls = []

    def __call__(self, args):
        self.calls.append(args)
        assert args[:2] == ["api", "graphql"], args
        q = next(a for a in args if a.startswith("query="))
        v = _vars(args)
        if "pullRequests(" in q:
            return self._page(sorted(self.prs, key=lambda p: p["updatedAt"], reverse=True),
                              v, "pullRequests", _pr_node)
        if "issues(" in q:
            since = v.get("since")
            items = [{"number": n, "updatedAt": self.issue_updated.get(n, "2026-01-01T00:00:00Z"),
                      "labels": {"nodes": [{"name": l} for l in ls]}}
                     for n, ls in self.issues.items()]
            items = [i for i in items if not since or i["updatedAt"] >= since]
            items.sort(key=lambda i: i["updatedAt"], reverse=True)
            return self._page(items, v, "issues", lambda x: x)
        nums = [int(n) for n in re.findall(r"i(\d+): issue", q)]
        repo = {}
        for n in nums:
            if n in self.issues:
                repo[f"i{n}"] = {"number": n,
                                 "labels": {"nodes": [{"name": l} for l in self.issues[n]]}}
            else:
                repo[f"i{n}"] = None
        return {"data": {"repository": repo}}

    def _page(self, items, v, field, conv):
        start = int(v.get("after") or 0)
        chunk = items[start:start + self.page]
        more = start + self.page < len(items)
        return {"data": {"repository": {field: {
            "pageInfo": {"hasNextPage": more, "endCursor": str(start + self.page)},
            "nodes": [conv(x) for x in chunk]}}}}
