"""project_urls.py — the one place that builds a link to a project tab (#204).

Scheme (one folder per project):
  <project>/index.html                    Overview
  <project>/<tab>/index.html              features, screens, wiki, diagrams, map, trace, findings
  <project>/<tab>/<item>.html             a wiki / map / trace page of one feature
"""
import posixpath

TABS = ("features", "screens", "wiki", "diagrams", "map", "trace", "findings")


def project_url(project: str, tab: str, item: str | None = None, *, frag: str = "",
                rel_to: str | None = None, absolute: bool = False) -> str:
    """Site-relative path of a project tab page (or of one item on it).

    tab "overview"/"" is the project home. `frag` is appended as #frag. `rel_to` is the
    site-relative path of the page the link is written on: the result is then relative to
    it (works from file:// too). `absolute` gives a leading-slash URL for server redirects.
    """
    if not project:
        raise ValueError("project_url needs a project")
    if tab in ("", "overview"):
        path = f"{project}/index.html"
    elif tab in TABS:
        path = f"{project}/{tab}/{item}.html" if item else f"{project}/{tab}/index.html"
    else:
        raise ValueError(f"unknown tab {tab!r}")
    if rel_to is not None:
        path = posixpath.relpath(path, posixpath.dirname(str(rel_to)) or ".")
    elif absolute:
        path = "/" + path
    return path + (f"#{frag}" if frag else "")
