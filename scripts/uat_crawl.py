#!/usr/bin/env python3
"""uat_crawl.py — crawl a built site for broken links and board placeholders (#191).

Usage: python3 scripts/uat_crawl.py [site_dir]
Exit 1 if any internal link (href/src) does not resolve to a file in site_dir,
or any page contains a board placeholder such as [N], [UAT url], [value].
Pure filesystem: no HTTP calls.
"""
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urldefrag, urlparse

PLACEHOLDERS = [re.compile(p) for p in (r"\[N\]", r"\[UAT url\]", r"\[value\]")]


class _Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links, self.text, self._skip = [], [], 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self._skip += 1
        for k, v in attrs:
            if k in ("href", "src") and v:
                self.links.append(v)

    def handle_endtag(self, tag):
        if tag in ("script", "style") and self._skip:
            self._skip -= 1

    def handle_data(self, data):
        if not self._skip:
            self.text.append(data)


def _resolve(root: Path, page: Path, link: str):
    link, _ = urldefrag(link)
    if not link:
        return True
    u = urlparse(link)
    if u.scheme or u.netloc or link.startswith(("mailto:", "javascript:", "data:")):
        return True  # external: not crawled (no live HTTP)
    path = unquote(u.path)
    base = root if path.startswith("/") else page.parent
    target = (base / path.lstrip("/")).resolve()
    if target.is_dir():
        target = target / "index.html"
    return target.is_file()


def crawl(root: Path):
    root = root.resolve()
    broken, placeholders = [], []
    for page in sorted(root.rglob("*.html")):
        p = _Links()
        p.feed(page.read_text(encoding="utf-8", errors="replace"))
        rel = str(page.relative_to(root))
        for link in p.links:
            if not _resolve(root, page, link):
                broken.append((rel, link))
        text = "".join(p.text)
        for rx in PLACEHOLDERS:
            if rx.search(text):
                placeholders.append((rel, rx.pattern))
    return broken, placeholders


def main(argv):
    root = Path(argv[1]) if len(argv) > 1 else Path(__file__).resolve().parent.parent / "site"
    broken, ph = crawl(root)
    for page, link in broken:
        print(f"404  {page} -> {link}")
    for page, pat in ph:
        print(f"placeholder  {page}: {pat}")
    print(f"{len(broken)} broken link(s), {len(ph)} placeholder(s)")
    return 1 if broken or ph else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
