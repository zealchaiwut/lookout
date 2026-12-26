"""
render_site.py — render the vault to a static HTML site with a tree sidebar.

Static pages, not a web app: no server, no build step, no client framework, no
network at runtime. The output opens with `file://`.

JavaScript rule
---------------
One script is still allowed: `assets/lookout.js`, loaded with `defer`. It may
now drive interaction (panels, filters, keyboard shortcuts, saving without a
reload), provided every page's content renders with JavaScript off. Why: v2
pages need interaction, but the file:// and parse-the-HTML guarantees stay, and
a single script keeps the surface auditable. All colours live in
`assets/lookout.css`; page builders emit class names, never inline colours.

The vault holds a few hundred markdown files and the only way to read them is a
text editor or GitHub. Neither lets you sit down, see the whole fleet, and
click from map.md into a project's situation.md into one of its atlas notes.
That browse-and-follow motion is what this produces.

Markdown scope
--------------
This is deliberately **not** a CommonMark implementation. No markdown library is
installed and the project keeps to the standard library, which is affordable
here only because the vault is machine-generated and therefore emits a small,
fixed subset: headings, bullet and ordered lists, tables, blockquotes, fenced
code, inline emphasis/code/links, wikilinks, and HTML sentinel comments.

Anything outside that subset is escaped and emitted as plain text. It is never
guessed at and never silently dropped.

Output layout
-------------
    site/index.html                      landing page (generated)
    site/notes/<vault-relative>.html     one page per vault markdown file

Notes live under `notes/` so the generated landing page and the vault's own
`index.md` do not collide on `site/index.html`.

Named `render_site` rather than `site` because `site` is a standard-library
module that Python imports at startup — a `site.py` at the repository root
shadows it, and `import site` from a test resolves to the stdlib one.

Usage
-----
    python3 render_site.py [--vault <dir>] [--out <dir>]
"""
import argparse
import html
import os
import re
import sys
from pathlib import Path


def show_diagrams() -> bool:
    return __import__("project_urls").show_diagrams()


def set_show_diagrams(v) -> None:
    __import__("project_urls").set_show_diagrams(v)


def project_url(*args, **kw) -> str:
    """The one builder of tab links (project_urls.py); imported lazily like the other page modules."""
    return __import__("project_urls").project_url(*args, **kw)


REPO_ROOT = Path(__file__).parent

# Project notes read in pipeline order, not alphabetical — that is the order a
# reader wants them, and the order the derive stages produce them in.
_PROJECT_NOTE_ORDER = [
    "discovery", "spec", "decisions-view", "situation", "capability", "flow",
    "changelog", "drift", "todo-view", "notes", "decisions",
]

_FM_RE = re.compile(r"^---\n(.*?)\n---\n", re.DOTALL)
_WIKILINK_RE = re.compile(r"\[\[([^\]|]+)(?:\|([^\]]*))?\]\]")
_MD_LINK_RE = re.compile(r"\[([^\]]+)\]\(([^)]*)\)")
_INLINE_CODE_RE = re.compile(r"`([^`]+)`")
_BOLD_RE = re.compile(r"\*\*([^*]+)\*\*")
_ITALIC_RE = re.compile(r"(?<![\w*])\*([^*\n]+)\*(?![\w*])")
_ITALIC_US_RE = re.compile(r"(?<![\w_])_([^_\n]+)_(?![\w_])")
_HEADING_RE = re.compile(r"^(#{1,6})\s+(.*)$")
_BULLET_RE = re.compile(r"^(\s*)[-*]\s+(.*)$")
_ORDERED_RE = re.compile(r"^(\s*)\d+\.\s+(.*)$")
_TABLE_SEP_RE = re.compile(r"^\s*\|[\s:|-]+\|\s*$")
_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)
_HEX_RE = re.compile(r"#(?:[0-9A-Fa-f]{3}|[0-9A-Fa-f]{6}|[0-9A-Fa-f]{8})\b")


def _slugify_heading(text: str) -> str:
    """Stable HTML id from a heading (matches Spec Hub TOC anchors)."""
    plain = re.sub(r"[*_`\[\]()]", "", text)
    plain = plain.strip().lower()
    plain = re.sub(r"[^a-z0-9]+", "-", plain)
    return plain.strip("-") or "section"


# Ownership sentinel patterns (from vault/agents.md conventions)
_SENTINEL_MACHINE_ASSESS_RE = re.compile(r"<!--\s*BEGIN MACHINE ASSESSMENT\s*-->")
_SENTINEL_MACHINE_ANY_RE = re.compile(r"<!--\s*BEGIN MACHINE\b")
_SENTINEL_HUMAN_RE = re.compile(r"<!--\s*BEGIN HUMAN ([A-Z][A-Z ]+?)\s*-->")

# File stems that vault/agents.md lists as machine-owned types
_MACHINE_STEMS = frozenset([
    "situation", "drift", "todo-view", "index", "flow", "changelog", "discovery",
    "spec", "spec-view", "decisions-view",
])

# File stems / path conditions that agents.md lists as human-owned types
_HUMAN_STEMS = frozenset(["agents", "decisions"])
_HUMAN_TOP_DIRS = frozenset(["learning"])

# A whole-line `_(source: …)_` provenance marker. It is metadata about where a
# section came from, not prose, and is rendered muted and smaller.
_SOURCE_LINE_RE = re.compile(r"^_\((?:source|sources):.*\)_$")

_PLACEHOLDER = "\x00%d\x00"

# ---------------------------------------------------------------------------
# Mermaid → inline SVG (supported subset: flowchart LR only)
# ---------------------------------------------------------------------------

_MM_NODE_RECT_RE = re.compile(r"^\s*(\w+)\[([^\]]*)\]\s*$")
_MM_NODE_CYL_RE = re.compile(r"^\s*(\w+)\[\(([^)]*)\)\]\s*$")
_MM_EDGE_RE = re.compile(r"^\s*(\w+)\s*-->\s*(\w+)\s*$")
_MM_LONE_RE = re.compile(r"^\s*(\w+)\s*$")
_MM_COMMENT_RE = re.compile(r"^\s*%%")
# Layout constants (all integers — SVG coordinates stay whole pixels)
_MM_NW = 180   # default node width (widens further for long labels)
_MM_NH = 48    # default node height (grows with wrapped lines)
_MM_EH = 10    # cylinder ellipse half-height
_MM_CG = 48    # column gap (horizontal space between layers)
_MM_RG = 24    # row gap (vertical space between nodes in same layer)
_MM_PAD = 24   # SVG padding (all sides)
_MM_CHAR_W = 7  # approx mono 12px glyph width
_MM_LINE_H = 15
_MM_MAX_CHARS = 18
_MM_MAX_LINES = 3


def _mm_hash(s: str) -> str:
    """Deterministic 32-bit polynomial hash, returned as a hex string."""
    h = 0
    for c in s:
        h = (h * 31 + ord(c)) & 0xFFFFFFFF
    return format(h, "x")


def _mm_wrap_label(label: str, max_chars: int = _MM_MAX_CHARS) -> list[str]:
    """Word-wrap a node label into at most _MM_MAX_LINES lines."""
    words = (label or "").split()
    if not words:
        return [""]
    lines: list[str] = []
    cur: list[str] = []
    remaining = list(words)
    while remaining:
        word = remaining[0]
        trial = " ".join(cur + [word])
        if cur and len(trial) > max_chars:
            lines.append(" ".join(cur))
            cur = []
            if len(lines) == _MM_MAX_LINES - 1:
                rest = " ".join(remaining)
                if len(rest) > max_chars:
                    rest = rest[: max_chars - 1].rstrip() + "…"
                lines.append(rest)
                return lines
            continue
        cur.append(word)
        remaining.pop(0)
    if cur:
        lines.append(" ".join(cur))
    return lines[:_MM_MAX_LINES]


def _mm_node_box(label: str, shape: str) -> tuple[int, int, list[str]]:
    """Return (width, height, wrapped_lines) sized to fit the label."""
    lines = _mm_wrap_label(label)
    longest = max((len(ln) for ln in lines), default=1)
    nw = max(_MM_NW, min(240, longest * _MM_CHAR_W + 28))
    nh = max(_MM_NH, 18 + len(lines) * _MM_LINE_H)
    if shape == "cyl":
        nh = max(nh, 56)
    return nw, nh, lines


def _mermaid_to_svg(nodes: dict, node_order: list, edges: list, svg_id: str) -> str:
    """Generate inline SVG from parsed mermaid flowchart LR data."""
    CG, RG, PAD = _MM_CG, _MM_RG, _MM_PAD
    EH = _MM_EH

    # Per-node box sizes so long labels are not clipped.
    sizes: dict = {}
    for nid in node_order:
        sizes[nid] = _mm_node_box(nodes[nid]["label"], nodes[nid]["shape"])

    # Build predecessor / successor maps
    preds: dict = {nid: [] for nid in nodes}
    succs: dict = {nid: [] for nid in nodes}
    for src, dst in edges:
        succs[src].append(dst)
        preds[dst].append(src)

    # BFS layer assignment (longest path from any root)
    layer: dict = {}
    roots = [nid for nid in node_order if not preds[nid]]
    if not roots:
        roots = [node_order[0]]
    for nid in roots:
        layer[nid] = 0
    queue = list(roots)
    visited: set = set(roots)
    qi = 0
    while qi < len(queue):
        nid = queue[qi]
        for dst in succs[nid]:
            new_l = layer[nid] + 1
            if dst not in layer or layer[dst] < new_l:
                layer[dst] = new_l
            if dst not in visited:
                visited.add(dst)
                queue.append(dst)
        qi += 1
    for nid in node_order:
        if nid not in layer:
            layer[nid] = 0

    # Group by layer, preserving insertion order within each layer
    by_layer: dict = {}
    for nid in node_order:
        by_layer.setdefault(layer[nid], []).append(nid)

    # Column x from cumulative max width per layer
    layer_widths = {
        li: max(sizes[nid][0] for nid in nids)
        for li, nids in by_layer.items()
    }
    layer_x: dict = {}
    x_cursor = PAD
    for li in sorted(by_layer):
        layer_x[li] = x_cursor
        x_cursor += layer_widths[li] + CG

    # Compute node positions (top-left of each box)
    positions: dict = {}
    for layer_idx, nids in by_layer.items():
        y_cursor = PAD
        for nid in nids:
            positions[nid] = (layer_x[layer_idx], y_cursor)
            y_cursor += sizes[nid][1] + RG

    W = x_cursor - CG + PAD
    H = PAD * 2 + max(
        (
            sum(sizes[nid][1] for nid in nids) + RG * (len(nids) - 1)
            for nids in by_layer.values()
        ),
        default=_MM_NH,
    )

    marker_id = f"mm-a-{svg_id}"
    out = []
    out.append(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}"'
        f' width="100%"'
        f' style="max-width:{W}px;height:auto;display:block;margin:.8rem 0;">'
    )
    out.append(
        f'<defs>'
        f'<marker id="{marker_id}" markerWidth="10" markerHeight="7"'
        f' refX="10" refY="3.5" orient="auto" markerUnits="userSpaceOnUse">'
        f'<polygon points="0,0 10,3.5 0,7" style="fill:var(--accent);"/>'
        f'</marker>'
        f'</defs>'
    )

    # Edges — drawn first so nodes render on top
    for src, dst in edges:
        sx, sy = positions[src]
        dx, dy = positions[dst]
        snw, snh, _ = sizes[src]
        dnw, dnh, _ = sizes[dst]
        x1, y1 = sx + snw, sy + snh // 2
        x2, y2 = dx, dy + dnh // 2
        mx = (x1 + x2) // 2
        out.append(
            f'<path d="M{x1},{y1} C{mx},{y1} {mx},{y2} {x2},{y2}"'
            f' style="fill:none;stroke:var(--border);stroke-width:1.5;"'
            f' marker-end="url(#{marker_id})"/>'
        )

    # Nodes
    for nid in node_order:
        x, y = positions[nid]
        nw, nh, text_lines = sizes[nid]
        shape = nodes[nid]["shape"]
        cx = x + nw // 2

        if shape == "cyl":
            by_y = y + EH
            bh = nh - 2 * EH
            out.append(
                f'<g>'
                f'<rect x="{x}" y="{by_y}" width="{nw}" height="{bh}"'
                f' style="fill:var(--surface);stroke:var(--border);stroke-width:1;"/>'
                f'<ellipse cx="{cx}" cy="{by_y}" rx="{nw // 2}" ry="{EH}"'
                f' style="fill:var(--surface);stroke:var(--border);stroke-width:1;"/>'
                f'<ellipse cx="{cx}" cy="{y + nh - EH}" rx="{nw // 2}" ry="{EH}"'
                f' style="fill:none;stroke:var(--border);stroke-width:1;"/>'
            )
            text_block = _mm_text_tspans(cx, y, nh, text_lines)
            out.append(text_block)
            out.append("</g>")
        else:
            out.append(
                f'<rect x="{x}" y="{y}" width="{nw}" height="{nh}" rx="3"'
                f' style="fill:var(--surface);stroke:var(--border);stroke-width:1;"/>'
            )
            out.append(_mm_text_tspans(cx, y, nh, text_lines))

    out.append("</svg>")
    return "".join(out)


def _mm_text_tspans(cx: int, y: int, nh: int, lines: list[str]) -> str:
    """Centered multi-line label inside a node box."""
    n = max(len(lines), 1)
    block_h = n * _MM_LINE_H
    start_y = y + (nh - block_h) // 2 + _MM_LINE_H - 3
    parts = [
        f'<text x="{cx}" y="{start_y}" text-anchor="middle" font-size="12"'
        f' style="fill:var(--text);font-family:var(--mono);">'
    ]
    for i, line in enumerate(lines):
        dy = 0 if i == 0 else _MM_LINE_H
        parts.append(
            f'<tspan x="{cx}" dy="{dy}">{html.escape(line)}</tspan>'
        )
    parts.append("</text>")
    return "".join(parts)


def _render_mermaid(body: str):
    """Parse a mermaid block; return inline SVG string, or None if unsupported."""
    lines = body.strip().splitlines()

    # First non-empty, non-comment line must be exactly 'flowchart LR'
    non_empty = [line.strip() for line in lines if line.strip() and not _MM_COMMENT_RE.match(line)]
    if not non_empty or non_empty[0] != "flowchart LR":
        return None

    nodes: dict = {}
    node_order: list = []
    edges: list = []

    past_header = False
    for line in lines:
        stripped = line.strip()
        if not stripped or _MM_COMMENT_RE.match(line):
            continue
        if not past_header:
            past_header = True
            continue  # skip the validated 'flowchart LR' header

        # Cylinder node: id[(label)]  — must try before rect to avoid partial match
        m = _MM_NODE_CYL_RE.match(line)
        if m:
            nid, label = m.group(1), m.group(2)
            if nid not in nodes:
                node_order.append(nid)
                nodes[nid] = {"label": label, "shape": "cyl"}
            continue

        # Rect node: id[label]
        m = _MM_NODE_RECT_RE.match(line)
        if m:
            nid, label = m.group(1), m.group(2)
            if nid not in nodes:
                node_order.append(nid)
                nodes[nid] = {"label": label, "shape": "rect"}
            continue

        # Edge: src --> dst
        m = _MM_EDGE_RE.match(line)
        if m:
            src, dst = m.group(1), m.group(2)
            for nid in (src, dst):
                if nid not in nodes:
                    node_order.append(nid)
                    nodes[nid] = {"label": nid, "shape": "rect"}
            edges.append((src, dst))
            continue

        # Lone node id (already declared → no-op; undeclared → implicit rect)
        m = _MM_LONE_RE.match(line)
        if m:
            nid = m.group(1)
            if nid not in nodes:
                node_order.append(nid)
                nodes[nid] = {"label": nid, "shape": "rect"}
            continue

        # Unrecognised line → unsupported construct → caller shows fallback
        return None

    if not nodes:
        return None

    return _mermaid_to_svg(nodes, node_order, edges, _mm_hash(body))


# ---------------------------------------------------------------------------
# Vault model
# ---------------------------------------------------------------------------

class Note:
    """One vault markdown file and where it lands in the output."""

    def __init__(self, path: Path, vault_dir: Path):
        self.path = path
        self.rel = path.relative_to(vault_dir)          # e.g. projects/crux/situation.md
        self.out_rel = Path("notes") / self.rel.with_suffix(".html")
        p = self.rel.parts
        if len(p) == 4 and p[0] == "projects" and p[2] == "wiki" and p[3].endswith(".md") and path.stem != "index":
            # Wiki pages live in the project's own folder; notes/.../wiki/ gets a redirect.
            self.old_out_rel = self.out_rel
            self.out_rel = Path(p[1]) / "wiki" / f"{path.stem}.html"
        self.stem = path.stem
        self._frontmatter = None

    @property
    def frontmatter(self) -> dict:
        if self._frontmatter is None:
            try:
                text = self.path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                self._frontmatter = {}
                return self._frontmatter
            m = _FM_RE.match(text)
            parsed: dict = {}
            if m:
                for line in m.group(1).splitlines():
                    if ":" not in line:
                        continue
                    key, _, val = line.partition(":")
                    parsed[key.strip()] = val.strip()
            self._frontmatter = parsed
        return self._frontmatter

    @property
    def title(self) -> str:
        if self.rel.parts and self.rel.parts[0] == "ideas" and self.stem != "index":
            slug = self.frontmatter.get("slug")
            if slug:
                return slug
        return self.stem.replace("-", " ")

    def idea_targets(self) -> list[str]:
        raw = self.frontmatter.get("targets", "")
        if not raw or raw in ("[]", "null", "~"):
            return []
        inner = raw.strip()
        if inner.startswith("[") and inner.endswith("]"):
            inner = inner[1:-1].strip()
        if not inner:
            return []
        return [x.strip().strip("'\"") for x in inner.split(",") if x.strip()]


def resolve_ownership(note: "Note", text: str) -> dict:
    """Return {"state": "machine"|"human"|"mixed", "editable": str|None}.

    Priority:
    1. Sentinel comments in the file content → mixed (split files)
    2. File path/stem patterns matching agents.md machine types → machine
    3. File path/stem patterns matching agents.md human types → human
    4. Fallback → machine (the safer default; AC9)
    """
    parts = note.rel.parts
    stem = note.stem

    # Strip inline code spans so mentions of sentinels in prose (e.g. in
    # agents.md documentation) are not confused with actual sentinel comments.
    text_no_code = _INLINE_CODE_RE.sub("", text)

    # 1. Sentinel detection — strongest signal for mixed ownership
    if _SENTINEL_MACHINE_ASSESS_RE.search(text_no_code):
        # Idea notes: machine assessment below sentinel, human freeform top above
        return {"state": "mixed", "editable": "freeform top"}

    hm = _SENTINEL_HUMAN_RE.search(text_no_code)
    if hm and _SENTINEL_MACHINE_ANY_RE.search(text_no_code):
        # Files with both machine and human sentinel blocks (e.g. map.md)
        section = hm.group(1).strip().title()
        return {"state": "mixed", "editable": f"{section} section"}

    # 2. Machine-owned types (from vault/agents.md § Machine-Owned File Types)
    if stem in _MACHINE_STEMS:
        return {"state": "machine", "editable": None}
    if "atlas" in parts:
        return {"state": "machine", "editable": None}
    if parts[0] in ("packs", "inbox"):
        return {"state": "machine", "editable": None}
    if "capability" in stem.lower():
        return {"state": "machine", "editable": None}

    # 3. Human-owned types (from vault/agents.md § Human-Owned File Types)
    if stem in _HUMAN_STEMS:
        return {"state": "human", "editable": None}
    if parts[0] in _HUMAN_TOP_DIRS:
        return {"state": "human", "editable": None}

    # 4. Fallback — machine is the safer default (AC9)
    return {"state": "machine", "editable": None}


def _render_ownership_badge(ownership: dict, source_href: str) -> str:
    """Render the ownership badge and source link as a single metadata line."""
    state = ownership["state"]
    editable = ownership.get("editable")

    if state == "machine":
        icon = "⚙"  # ⚙
        label = "Machine-generated"
        detail = "edits are overwritten on the next run"
    elif state == "human":
        icon = "✎"  # ✎
        label = "Human-owned"
        detail = "safe to edit freely"
    else:  # mixed
        icon = "◐"  # ◐
        label = "Mixed"
        region = html.escape(editable) if editable else "human region"
        detail = f"the {region} is editable; machine block is overwritten"

    src_name = html.escape(Path(source_href).name)
    src = f'<a class="source-link" href="{html.escape(source_href)}">{src_name}</a>'

    if state == "mixed":
        detail_html = html.escape(f"the {editable} is editable; machine block is overwritten") if editable else html.escape(detail)
    else:
        detail_html = html.escape(detail)

    return (
        f'<div class="ownership-badge">'
        f'<span class="badge-icon" aria-hidden="true">{icon}</span>'
        f'<span class="badge-label">{html.escape(label)}</span>'
        f'<span class="badge-detail">— {detail_html}</span>'
        f'{src}'
        f'</div>'
    )


def _idea_belongs_banner(note: "Note", link_index: dict) -> str:
    """One-line 'this idea belongs to X' for idea notes, empty otherwise."""
    if not note.rel.parts or note.rel.parts[0] != "ideas" or note.stem == "index":
        return ""
    targets = note.idea_targets()
    status = note.frontmatter.get("status", "")
    if targets:
        bits = []
        for name in targets:
            href_note = (link_index or {}).get(name) or (link_index or {}).get(
                f"projects/{name}/situation"
            )
            if href_note is not None:
                href = _relative_href(note.out_rel, href_note.out_rel)
                bits.append(f'<a href="{html.escape(href)}">{html.escape(name)}</a>')
            else:
                bits.append(html.escape(name))
        where = ", ".join(bits)
    else:
        where = "no registered project (fleet-wide)"
    status_html = html.escape(status) if status else "unknown"
    return (
        f'<p class="idea-belongs">This idea belongs to {where} '
        f"· status <strong>{status_html}</strong>.</p>\n"
    )


def collect_notes(vault_dir: Path) -> list:
    """Every vault markdown file except raw/ snapshots, sorted by path."""
    notes = []
    for p in sorted(vault_dir.rglob("*.md")):
        if "raw" in p.relative_to(vault_dir).parts:
            continue
        notes.append(Note(p, vault_dir))
    return notes


def build_link_index(notes: list, vault_dir: Path) -> dict:
    """Map wikilink targets to notes, mirroring lint.py's resolution rules.

    lint indexes each note by bare stem and by vault-relative path without
    suffix, and also indexes directories. A directory target has no page of its
    own, so it resolves to that directory's index.md when one exists.
    """
    index: dict = {}
    for note in notes:
        index.setdefault(note.stem, note)
        index[str(note.rel.with_suffix(""))] = note

    for d in sorted(vault_dir.rglob("*")):
        if not d.is_dir() or "raw" in d.relative_to(vault_dir).parts:
            continue
        # A directory has no page of its own. Prefer its index.md; for a
        # project directory there is none, so prefer discovery.md (start here),
        # then situation.md — the note a reader following [[perf-coach]] wants.
        target = None
        for candidate in ("index.md", "discovery.md", "situation.md"):
            f = d / candidate
            if f.exists():
                target = next((n for n in notes if n.path == f), None)
                if target is not None:
                    break
        if target is None:
            continue
        index.setdefault(d.name, target)
        index.setdefault(str(d.relative_to(vault_dir)), target)
    return index


# ---------------------------------------------------------------------------
# Inline rendering
# ---------------------------------------------------------------------------

_HREF_CACHE: dict = {}


def _relative_href(from_out_rel: Path, to_out_rel: Path) -> str:
    """POSIX relative href between two output paths, for file:// browsing."""
    key = (from_out_rel, to_out_rel)
    hit = _HREF_CACHE.get(key)
    if hit is None:
        # Anchoring both paths at "/" keeps relpath from calling getcwd() for every link.
        rel = os.path.relpath("/" + to_out_rel.as_posix(), start="/" + from_out_rel.parent.as_posix())
        hit = _HREF_CACHE[key] = rel.replace("\\", "/")
    return hit


def render_inline(text: str, note=None, link_index=None) -> str:
    """Render inline markdown in `text`, escaping everything else.

    Code spans are extracted before any other rule so their contents are never
    reinterpreted as emphasis or links.
    """
    if link_index is None:
        link_index = {}

    spans: list = []

    def _stash(rendered: str) -> str:
        spans.append(rendered)
        return _PLACEHOLDER % (len(spans) - 1)

    def _code(m):
        return _stash(f"<code>{html.escape(m.group(1))}</code>")

    text = _INLINE_CODE_RE.sub(_code, text)

    def _wiki(m):
        target = m.group(1).strip()
        label = (m.group(2) or target).strip()
        dest = link_index.get(target)
        if dest is None:
            # lint already guarantees resolution; this is the safety net. A dead
            # href is worse than visible plain text, so emit the latter.
            return _stash(
                f'<span class="wikilink-unresolved" '
                f'title="unresolved: {html.escape(target)}">{html.escape(label)}</span>'
            )
        href = _relative_href(note.out_rel, dest.out_rel) if note else dest.out_rel.as_posix()
        return _stash(f'<a href="{html.escape(href)}">{html.escape(label)}</a>')

    text = _WIKILINK_RE.sub(_wiki, text)

    def _link(m):
        label, url = m.group(1), m.group(2)
        if note is not None and url and not re.match(r"^([a-z][a-z0-9+.-]*:|//|#|/)", url, re.I):
            # Relative link written against the vault tree (issue 191): point it at
            # the rendered page, or show plain text when the target is not a
            # vault note (a file in the target repo, a bare directory).
            path, _, frag = url.partition("#")
            norm = os.path.normpath((note.rel.parent / path).as_posix()).replace("\\", "/")
            dest = link_index.get(norm[:-3]) if norm.endswith(".md") else None
            if dest is not None and hasattr(dest, "out_rel"):
                href = _relative_href(note.out_rel, dest.out_rel) + (f"#{frag}" if frag else "")
                return _stash(f'<a href="{html.escape(href, quote=True)}">{html.escape(label)}</a>')
            return _stash(f'<span class="link-unresolved" title="not in the vault: '
                          f'{html.escape(url, quote=True)}">{html.escape(label)}</span>')
        return _stash(f'<a href="{html.escape(url, quote=True)}">{html.escape(label)}</a>')

    text = _MD_LINK_RE.sub(_link, text)

    text = html.escape(text)
    text = _BOLD_RE.sub(r"<strong>\1</strong>", text)
    text = _ITALIC_RE.sub(r"<em>\1</em>", text)
    text = _ITALIC_US_RE.sub(r"<em>\1</em>", text)

    for i, span in enumerate(spans):
        text = text.replace(_PLACEHOLDER % i, span)
    return text


# ---------------------------------------------------------------------------
# Block rendering
# ---------------------------------------------------------------------------

def _render_frontmatter(fm_body: str, note=None, link_index=None) -> str:
    rows = []
    for line in fm_body.splitlines():
        if ":" not in line:
            continue
        key, _, val = line.partition(":")
        key = key.strip()
        val = val.strip()
        label = "projects" if key == "targets" else key
        if key == "targets" and link_index:
            names = []
            inner = val
            if inner.startswith("[") and inner.endswith("]"):
                inner = inner[1:-1].strip()
            for raw in inner.split(",") if inner else []:
                name = raw.strip().strip("'\"")
                if not name:
                    continue
                target = f"projects/{name}/situation"
                href_note = (link_index or {}).get(target) or (link_index or {}).get(name)
                if href_note is not None and note is not None:
                    href = _relative_href(note.out_rel, href_note.out_rel)
                    names.append(f'<a href="{html.escape(href)}">{html.escape(name)}</a>')
                else:
                    names.append(html.escape(name))
            val_html = ", ".join(names) if names else "—"
        else:
            val_html = html.escape(val) if val else "—"
        rows.append(
            f"<div><dt>{html.escape(label)}</dt>"
            f"<dd>{val_html}</dd></div>"
        )
    if not rows:
        return ""
    return '<dl class="frontmatter">' + "".join(rows) + "</dl>"


def _render_table(rows: list, note, link_index) -> str:
    """Render a markdown table. rows excludes the separator line."""
    def cells(line):
        line = line.strip()
        if line.startswith("|"):
            line = line[1:]
        if line.endswith("|"):
            line = line[:-1]
        return [c.strip() for c in line.split("|")]

    def cell_html(c: str) -> str:
        inner = render_inline(c, note, link_index)
        # Color swatch before hex values (DESIGN palette tables).
        if _HEX_RE.search(c):
            def _swatch(m):
                hx = m.group(0)
                return (
                    f'<span class="swatch" title="{html.escape(hx)}"></span> '
                    f"<code>{html.escape(hx)}</code>"
                )
            # Replace escaped hex codes that render_inline wrapped in nothing special
            # Re-build from raw cell for hex detection only.
            parts = []
            last = 0
            for m in _HEX_RE.finditer(c):
                before = c[last:m.start()]
                if before:
                    parts.append(render_inline(before, note, link_index))
                parts.append(_swatch(m))
                last = m.end()
            after = c[last:]
            if after:
                parts.append(render_inline(after, note, link_index))
            return "".join(parts) if parts else inner
        return inner

    head = cells(rows[0])
    body = [cells(r) for r in rows[1:]]
    out = ['<div class="table-wrap"><table><thead><tr>']
    out += [f"<th>{render_inline(c, note, link_index)}</th>" for c in head]
    out.append("</tr></thead><tbody>")
    for row in body:
        out.append("<tr>")
        out += [f"<td>{cell_html(c)}</td>" for c in row]
        out.append("</tr>")
    out.append("</tbody></table></div>")
    return "".join(out)


def _render_palette_fence(raw: str) -> str:
    """Render ```palette lines of token|hex|use as a swatch strip."""
    chips = []
    for line in raw.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = [p.strip() for p in line.split("|")]
        if len(parts) < 2:
            continue
        token, hx = parts[0], parts[1]
        use = parts[2] if len(parts) > 2 else ""
        if not _HEX_RE.match(hx):
            continue
        title = html.escape(f"{token} {hx}" + (f" — {use}" if use else ""))
        chips.append(
            f'<span class="palette-chip" title="{title}">'
            f'<span class="swatch swatch-lg"></span>'
            f'<span class="palette-label"><code>{html.escape(token)}</code></span>'
            f"</span>"
        )
    if not chips:
        return ""
    return '<div class="palette-strip">' + "".join(chips) + "</div>"


def render_markdown(text: str, note=None, link_index=None) -> str:
    """Render the vault's markdown subset to HTML."""
    if link_index is None:
        link_index = {}

    parts: list = []

    fm = _FM_RE.match(text)
    if fm:
        parts.append(_render_frontmatter(fm.group(1), note, link_index))
        text = text[fm.end():]

    # Sentinel comments mark machine/human ownership regions. They are structure
    # for the generators, not content, and must not reach the page.
    text = _COMMENT_RE.sub("", text)

    lines = text.splitlines()
    i = 0
    para: list = []

    def flush_para():
        if not para:
            return
        joined = " ".join(para).strip()
        para.clear()
        if not joined:
            return
        if _SOURCE_LINE_RE.match(joined):
            inner = joined[1:-1]
            parts.append(f'<p class="provenance">{render_inline(inner, note, link_index)}</p>')
        else:
            parts.append(f"<p>{render_inline(joined, note, link_index)}</p>")

    while i < len(lines):
        line = lines[i]

        if not line.strip():
            flush_para()
            i += 1
            continue

        if line.startswith("```"):
            flush_para()
            lang = line[3:].strip()
            body: list = []
            i += 1
            while i < len(lines) and not lines[i].startswith("```"):
                body.append(lines[i])
                i += 1
            i += 1
            raw = chr(10).join(body)
            if lang == "mermaid":
                svg = _render_mermaid(raw)
                if svg is not None:
                    parts.append(svg)
                    continue
            if lang == "palette":
                strip = _render_palette_fence(raw)
                if strip:
                    parts.append(strip)
                    continue
            cls = f' class="lang-{html.escape(lang)}"' if lang else ""
            parts.append(
                f"<pre{cls}><code>{html.escape(raw)}</code></pre>"
            )
            continue

        if _SOURCE_LINE_RE.match(line.strip()):
            flush_para()
            inner = line.strip()[1:-1]
            parts.append(
                f'<p class="provenance">{render_inline(inner, note, link_index)}</p>'
            )
            i += 1
            continue

        m = _HEADING_RE.match(line)
        if m:
            flush_para()
            # The page <h1> is the note title, so note headings start at <h2>.
            # Clamping rather than shifting avoids skipping a level.
            level = min(max(len(m.group(1)), 2), 6)
            title = m.group(2).strip()
            slug = _slugify_heading(title)
            parts.append(
                f'<h{level} id="{html.escape(slug)}">'
                f"{render_inline(title, note, link_index)}</h{level}>"
            )
            i += 1
            continue

        if line.lstrip().startswith(">"):
            flush_para()
            quote: list = []
            while i < len(lines) and lines[i].lstrip().startswith(">"):
                quote.append(lines[i].lstrip()[1:].lstrip())
                i += 1
            inner = render_inline(" ".join(quote), note, link_index)
            parts.append(f"<blockquote><p>{inner}</p></blockquote>")
            continue

        if line.strip().startswith("|"):
            flush_para()
            table: list = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                if not _TABLE_SEP_RE.match(lines[i]):
                    table.append(lines[i])
                i += 1
            if table:
                parts.append(_render_table(table, note, link_index))
            continue

        if _BULLET_RE.match(line) or _ORDERED_RE.match(line):
            flush_para()
            ordered = bool(_ORDERED_RE.match(line))
            items: list = []
            while i < len(lines):
                m2 = _ORDERED_RE.match(lines[i]) if ordered else _BULLET_RE.match(lines[i])
                if not m2:
                    break
                items.append(render_inline(m2.group(2), note, link_index))
                i += 1
            tag = "ol" if ordered else "ul"
            parts.append(f"<{tag}>" + "".join(f"<li>{it}</li>" for it in items) + f"</{tag}>")
            continue

        para.append(line.strip())
        i += 1

    flush_para()
    return "\n".join(p for p in parts if p)


# ---------------------------------------------------------------------------
# Sidebar tree
# ---------------------------------------------------------------------------

def _project_note_sort_key(note):
    try:
        return (0, _PROJECT_NOTE_ORDER.index(note.stem), note.stem)
    except ValueError:
        return (1, 0, note.stem)


_SIDEBAR_HIDDEN_STEMS = frozenset({
    "spec-view",
})


def _sidebar_hidden_project_note(note) -> bool:
    """Hide clutter from the project sidebar (pages still render if linked)."""
    parts = note.rel.parts
    if not parts or parts[0] != "projects":
        return False
    if note.stem in _SIDEBAR_HIDDEN_STEMS:
        return True
    # Pack workspace markdown (PRODUCT/DESIGN/…) — Spec Hub covers these
    if len(parts) >= 3 and parts[2] == "spec":
        return True
    if len(parts) >= 3 and parts[2] == "raw":
        return True
    return False


def build_tree(notes: list) -> dict:
    """Group notes into the sidebar's sections."""
    overview, ideas, journal = [], [], []
    projects: dict = {}

    for note in notes:
        parts = note.rel.parts
        if parts[0] == "projects" and len(parts) >= 2:
            proj = projects.setdefault(
                parts[1],
                {"notes": [], "atlas": [], "decisions": [], "ideas": []},
            )
            if "atlas" in parts:
                proj["atlas"].append(note)
            elif len(parts) >= 3 and parts[2] == "decisions":
                # Individual ADR files — nested under Decisions, not the main list
                if note.stem.upper() in ("README", "TEMPLATE"):
                    continue
                proj["decisions"].append(note)
            elif _sidebar_hidden_project_note(note):
                continue
            else:
                proj["notes"].append(note)
        elif parts[0] == "ideas":
            ideas.append(note)
        elif parts[0] == "journal":
            journal.append(note)
        else:
            overview.append(note)

    for note in ideas:
        if note.stem == "index":
            continue
        for name in note.idea_targets():
            if name in projects:
                projects[name]["ideas"].append(note)

    for proj in projects.values():
        proj["notes"].sort(key=_project_note_sort_key)
        proj["atlas"].sort(key=lambda n: ("" if n.stem == "index" else n.stem))
        proj["decisions"].sort(key=lambda n: n.stem, reverse=True)
        proj["ideas"].sort(key=lambda n: n.stem)

    return {
        "overview": sorted(overview, key=lambda n: n.stem),
        "projects": dict(sorted(projects.items())),
        "ideas": sorted(ideas, key=lambda n: n.stem),
        "journal": sorted(journal, key=lambda n: n.stem),
    }


def _link(note, active, from_note) -> str:
    href = _relative_href(from_note.out_rel, note.out_rel) if from_note else note.out_rel.as_posix()
    cur = ' aria-current="page"' if active else ""
    cls = ' class="active"' if active else ""
    return f'<li{cls}><a href="{html.escape(href)}"{cur}>{html.escape(note.title)}</a></li>'


def _details(summary: str, body: str, open_: bool, count=None) -> str:
    label = html.escape(summary)
    if count is not None:
        label += f' <span class="count">({count})</span>'
    return (
        f'<details{" open" if open_ else ""}>'
        f"<summary>{label}</summary>{body}</details>"
    )


def _scoped_tree(tree: dict, project: str) -> dict:
    """The tree with only one project, so a project's pages never link to another project."""
    return dict(tree, projects={k: v for k, v in tree["projects"].items() if k == project})


def render_sidebar(tree: dict, current, from_note) -> str:
    """Render the full tree, expanding only the current page's ancestors.

    The whole tree ships in every page so each page stands alone under file://.
    Collapsing is native <details>/<summary> — no JavaScript.

    Ideas and Journal are fleet-wide (they are not a child of one project), so
    they sit under a Fleet group rather than as siblings of Projects.
    """
    def items(notes):
        return "<ul>" + "".join(_link(n, n is current, from_note) for n in notes) + "</ul>"

    out = ['<nav class="tree" aria-label="Vault">']

    in_overview = current in tree["overview"]
    out.append(_details("Overview", items(tree["overview"]), in_overview))

    proj_body = []
    any_project = False
    for name, proj in tree["projects"].items():
        proj_notes = proj["notes"]
        atlas = proj["atlas"]
        decisions = proj.get("decisions") or []
        proj_ideas = proj.get("ideas") or []
        active_here = (
            current in proj_notes
            or current in atlas
            or current in decisions
            or current in proj_ideas
        )
        any_project = any_project or active_here
        body = items(proj_notes)
        if decisions:
            body += _details(
                "decisions",
                items(decisions),
                current in decisions,
                count=len(decisions),
            )
        if atlas:
            feature_count = sum(1 for n in atlas if n.stem != "index")
            body += _details(
                "atlas", items(atlas), current in atlas, count=feature_count
            )
        if proj_ideas:
            body += _details(
                "ideas", items(proj_ideas), current in proj_ideas, count=len(proj_ideas)
            )
        proj_body.append(_details(name, body, active_here))
    out.append(_details("Projects", "".join(proj_body), any_project))

    fleet_open = (
        (current in tree["ideas"] if tree["ideas"] else False)
        or (current in tree["journal"] if tree["journal"] else False)
    )
    fleet_bits = []
    if tree["ideas"]:
        fleet_bits.append(_details(
            "Ideas", items(tree["ideas"]),
            current in tree["ideas"] if current else False,
            count=len(tree["ideas"]),
        ))
    if tree["journal"]:
        fleet_bits.append(_details(
            "Journal", items(tree["journal"]),
            current in tree["journal"] if current else False,
        ))
    if fleet_bits:
        out.append(_details("Fleet", "".join(fleet_bits), fleet_open))

    out.append("</nav>")
    return "".join(out)


# ---------------------------------------------------------------------------
# Page assembly
# ---------------------------------------------------------------------------

FONTS_URL = (
    "https://fonts.googleapis.com/css2?family=Geist+Mono&family=Geist:wght@400;500;600;700"
    "&family=Instrument+Serif&display=swap"
)
TOKENS_SRC = REPO_ROOT / "site" / "assets" / "lookout.css"

CSS = """\
:root {
  --bg: var(--paper);
  --surface: var(--paper-2);
  --border: var(--rule);
  --text: var(--ink);
  --text-muted: var(--muted);
  --code-bg: var(--paper-2);
  --font: var(--font-node);
  --mono: var(--font-label);
}
@media (prefers-color-scheme: dark) {
  :root {
    --bg: var(--paper);
    --surface: var(--paper-2);
    --border: var(--rule);
    --text: var(--ink);
    --text-muted: var(--muted);
    --code-bg: var(--paper-2);
  }
}
* { box-sizing: border-box; }
body {
  margin: 0; background: var(--bg); color: var(--text);
  font-family: var(--font); font-size: 15px; line-height: 1.55;
}
.layout { display: flex; align-items: flex-start; }
.sidebar {
  width: 17rem; flex: 0 0 17rem; background: var(--paper);
  border-right: 1px solid var(--rule);
  height: 100vh; position: sticky; top: 0; overflow-y: auto;
  padding: 1rem 0.75rem 3rem;
}
.tree ul { list-style: none; margin: 0; padding-left: .85rem; }
.tree li { margin: 0; }
.tree a {
  display: block; padding: .18rem .5rem; color: var(--text);
  text-decoration: none; border-radius: 3px;
  border-left: 2px solid transparent; font-size: 13.5px;
}
.tree a:hover { background: var(--bg); }
.tree li.active > a {
  border-left-color: var(--accent); color: var(--accent);
  font-weight: 600; background: var(--bg);
}
.tree summary {
  cursor: pointer; padding: .2rem .4rem; font-size: 13.5px;
  font-weight: 600; border-radius: 3px; user-select: none;
}
.tree summary:hover { background: var(--bg); }
.tree details details { margin-left: .5rem; }
.count { color: var(--text-muted); font-weight: 400; }
.content { flex: 1 1 auto; min-width: 0; padding: 2rem clamp(24px, 2.5vw, 40px) 6rem; }
.inner > *:not(.table-wrap):not(.fp):not(.wiki-layout):not(.sc-grid):not(.dx-grid):not([class^="ph-"]):not(.trace-feature):is(p, ul, ol, blockquote, h1, h2, h3) { max-width: 72ch; }
.content { max-width: none; }
.inner > .table-wrap, .inner > table { max-width: 100%; }
.sidebar-toggle { display: none; }
.drawer-backdrop { display: none; }
.crumb {
  font-family: var(--mono); font-size: 12.5px; color: var(--text-muted);
  margin-bottom: .35rem;
}
h1, .page-title {
  font-family: var(--font-title); font-weight: 400; font-size: 44px; line-height: 1.1;
  letter-spacing: normal; color: var(--ink); margin: 0 0 .75rem;
}
.page-title--sm { font-size: 36px; }
h2 {
  font-size: 1.12rem; margin: 2rem 0 .6rem; padding-bottom: .3rem;
  border-bottom: 1px solid var(--rule);
}
h3 { font-size: 1rem; margin: 1.4rem 0 .4rem; }
p { margin: .6rem 0; }
a { color: var(--accent); }
ul, ol { margin: .6rem 0; padding-left: 1.4rem; }
li { margin: .18rem 0; }
code {
  font-family: var(--mono); font-size: 13px;
  background: var(--code-bg); padding: .1em .32em; border-radius: 3px;
}
pre {
  background: var(--code-bg); border: 1px solid var(--rule); border-radius: 4px;
  padding: .8rem 1rem; overflow-x: auto; font-size: 13px; line-height: 1.45;
}
pre code { background: none; padding: 0; font-size: inherit; }
blockquote {
  margin: .8rem 0; padding: .1rem 1rem; border-left: 3px solid var(--rule);
  color: var(--text-muted);
}
.table-wrap { overflow-x: auto; margin: .8rem 0; max-width: 100%; }
table { border-collapse: collapse; font-size: 13.5px; line-height: 1.35; }
th, td {
  border: 1px solid var(--rule); padding: .32rem .6rem;
  text-align: left; vertical-align: top;
}
th { background: var(--paper); font-weight: 600; }
td code, th code { white-space: pre-wrap; word-break: break-word; }
.swatch {
  display: inline-block; width: 0.85em; height: 0.85em;
  border-radius: 2px; border: 1px solid var(--rule);
  vertical-align: -0.1em; margin-right: 0.25em;
}
.swatch-lg { width: 1.4em; height: 1.4em; border-radius: 3px; margin-right: 0; }
.hl { background: var(--accent-tint); }
.palette-strip {
  display: flex; flex-wrap: wrap; gap: 0.65rem 1rem;
  margin: 0.8rem 0 1rem; padding: 0.75rem 0;
  border-bottom: 1px solid var(--rule);
}
.palette-chip {
  display: inline-flex; flex-direction: column; align-items: center;
  gap: 0.3rem; min-width: 4.5rem;
}
.palette-label { font-size: 11.5px; color: var(--text-muted); }
.palette-label code { font-size: 11px; background: transparent; padding: 0; }
.idea-belongs {
  background: var(--paper); border: 1px solid var(--rule); border-radius: 4px;
  padding: .6rem .8rem; font-size: 14px; margin: 0 0 1.25rem;
}
.provenance { color: var(--text-muted); font-size: 12.5px; margin-top: -.25rem; }
.ownership-badge {
  display: flex; align-items: baseline; flex-wrap: wrap; gap: .15rem .4rem;
  font-size: 12.5px; font-family: var(--mono);
  color: var(--text-muted); margin: 0 0 1.25rem;
}
.badge-icon { font-style: normal; }
.badge-label { font-weight: 600; color: var(--text); }
.source-link { margin-left: .3rem; }
.frontmatter {
  display: grid; grid-template-columns: max-content 1fr; gap: .1rem .9rem;
  background: var(--paper); border: 1px solid var(--rule); border-radius: 4px;
  padding: .7rem .9rem; margin: 0 0 1.5rem; font-family: var(--mono); font-size: 12.5px;
}
.frontmatter > div { display: contents; }
.frontmatter dt { color: var(--text-muted); }
.frontmatter dd { margin: 0; }
.wikilink-unresolved { color: var(--text-muted); border-bottom: 1px dotted var(--rule); }
.cards { display: grid; gap: .75rem; grid-template-columns: repeat(auto-fill, minmax(15rem, 1fr)); }
.card {
  border: 1px solid var(--rule); border-radius: 4px; padding: .8rem 1rem;
  background: var(--paper); text-decoration: none; display: block;
}
.card:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
.card h3 { margin: 0 0 .3rem; color: var(--accent); }
.card p { margin: 0; color: var(--text-muted); font-size: 13px; }
.fleet-cards .fleet-desc { margin-bottom: .6rem; }
.fleet-cards .fleet-reason { color: var(--text); font-size: 14px; margin-bottom: .6rem; }
.fleet-cards .fleet-action { display: inline-flex; align-items: center; min-height: 44px; padding: 0 .9rem; border: 1px solid var(--accent); border-radius: 4px; color: var(--accent); text-decoration: none; }
.fleet-cards .fleet-counts { margin-top: .6rem; font-size: 12px; }
.fleet-facts { margin: 0; display: grid; gap: .15rem; font-size: 13px; }
.fleet-facts div { display: flex; justify-content: space-between; gap: 1rem; }
.fleet-facts dt { color: var(--text-muted); }
.fleet-facts dd { margin: 0; font-variant-numeric: tabular-nums; }
.fleet-vault { margin-top: 1.5rem; font-size: 13px; }
@media (max-width: 720px) {
  .sidebar {
    width: auto; flex: none; height: auto; position: static;
    border-right: none; border-bottom: 1px solid var(--rule);
  }
  .content { padding: .75rem 1rem 4rem; }
  h1, .page-title { font-size: 34px; }
  .page-title--sm { font-size: 30px; }
  /* Content first: the sidebar follows it (no JS) or becomes a drawer (JS). */
  .layout { display: block; }
  .layout { display: flex; flex-direction: column; align-items: stretch; }
  .sidebar { order: 2; border-bottom: 0; border-top: 1px solid var(--rule); }
  .sidebar .tree a, .sidebar .tree summary, .sidebar .feature-tree summary,
  .feature-tree .ft-pending a, .feature-tree .ft-badge, .feature-tree .ft-leaf > a,
  .feature-tree .wiki-write button, .feature-tree .ft-suggested a {
    display: flex; align-items: center; min-height: 44px; box-sizing: border-box;
  }
  .feature-tree .ft-badge { justify-content: center; min-width: 44px; }
  .feature-tree .ft-leaf { flex-wrap: wrap; }
  .inner, .inner > * { max-width: 100%; min-width: 0; }
  .inner img, .inner svg, .inner pre, .inner table { max-width: 100%; }
  .inner { overflow-wrap: anywhere; }
  /* With JS the sidebar becomes a drawer opened by the Features button; without JS it stays inline. */
  .js-drawer .sidebar-toggle {
    display: inline-flex; align-items: center; min-height: 44px; margin: 10px 12px 0; padding: 0 16px;
    border: 1px solid var(--rule-solid); border-radius: 8px; background: var(--paper-2); color: var(--ink);
    font: 600 14px var(--font-node); cursor: pointer;
  }
  .js-drawer .sidebar {
    position: fixed; z-index: 40; top: 0; bottom: 0; left: 0; width: min(300px, 86vw); height: 100%;
    overflow-y: auto; border-right: 1px solid var(--rule); transform: translateX(-102%); visibility: hidden;
    transition: transform .18s ease, visibility 0s .18s;
  }
  .js-drawer .sidebar.open { transform: none; visibility: visible; transition: transform .18s ease; }
  .js-drawer .drawer-backdrop.open { display: block; position: fixed; inset: 0; z-index: 35; background: color-mix(in srgb, var(--ink) 45%, transparent); }
}
"""


# ---------------------------------------------------------------------------
# Shared page shell: nav, project switcher, search, version stamp (issue 106)
# ---------------------------------------------------------------------------

NAV_ITEMS = [
    ("overview", "Overview", ""),
    ("features", "Features", ""),
    ("screens", "Screens", ""),
    ("wiki", "Wiki", ""),
    ("diagrams", "Diagrams", ""),
    ("map", "Map", ""),
    ("trace", "Trace", ""),
    ("findings", "Findings", ""),
]  # tab paths come from project_urls.project_url
# Shared pages of the previous layout; each now only redirects to the landing page.
OLD_SHARED_PAGES = ["features", "screens", "map", "trace", "findings", "diagrams"]
NAV_TYPES = [k for k, _, _ in NAV_ITEMS]
NAV_LABELS = {k: label for k, label, _ in NAV_ITEMS}
TARGETS_YAML = REPO_ROOT / "targets.yaml"


def load_targets_config(targets_yaml: Path | None = None) -> dict:
    path = Path(targets_yaml) if targets_yaml else TARGETS_YAML
    # Line-based read keeps render_site.py stdlib-only (no PyYAML).
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return {"snapshot_branch": "", "targets": []}
    m = re.search(r"^snapshot_branch:\s*['\"]?([^'\"\s#]+)", text, re.M)
    block = re.search(r"^targets:\s*\n((?:[ \t]+.*\n?|\s*\n)*)", text, re.M)
    names = re.findall(r"^  ([A-Za-z0-9_.-]+):", block.group(1), re.M) if block else []
    return {"snapshot_branch": m.group(1) if m else "", "targets": names}


def _manifest_field(text: str, key: str) -> str:
    m = re.search(r'"%s"\s*:\s*"([^"]*)"' % re.escape(key), text)
    return m.group(1) if m else ""


def latest_manifest(vault_dir: Path, project: str | None = None) -> dict:
    """Newest raw manifest for `project`, or across all projects. Never the clock."""
    root = vault_dir / "projects"
    names = [project] if project else (
        sorted(d.name for d in root.iterdir() if d.is_dir()) if root.is_dir() else []
    )
    best: dict = {}
    for name in names:
        raw = root / name / "raw"
        if not raw.is_dir():
            continue
        for snap in sorted(raw.iterdir(), reverse=True):
            mf = snap / "manifest.json"
            if not mf.is_file():
                continue
            try:
                text = mf.read_text(encoding="utf-8")
            except OSError:
                continue
            data = {"timestamp": _manifest_field(text, "timestamp"),
                    "sha": _manifest_field(text, "sha"),
                    "branch": _manifest_field(text, "branch"),
                    "read_commit": _manifest_field(text, "read_commit")}
            if not data["timestamp"]:
                continue
            if data["timestamp"] > best.get("timestamp", ""):
                best = data
            break
    return best


def version_stamp_parts(vault_dir: Path, project: str | None, config: dict) -> dict:
    mf = latest_manifest(vault_dir, project) or (latest_manifest(vault_dir) if project else {})
    ts = str(mf.get("timestamp", ""))
    return {
        "branch": str(mf.get("branch") or config.get("snapshot_branch") or ""),
        "sha": str(mf.get("sha") or "")[:12],
        "date": ts[:10],
    }


def _freshness():
    return __import__("freshness")


def _diagrams_index():
    return __import__("diagrams_index")


def _screens_page():
    return __import__("screens_page")


def build_section_map(vault_dir: Path, notes: list, tree: dict, config: dict) -> dict:
    """{(project, page_type): site-relative path} for every target x nav item.

    Every project owns every tab: /<project>/<tab>/index.html. A project without
    data for a tab still gets the page, with an empty state that says what to run.
    """
    projects = list(config.get("targets", [])) or sorted(tree["projects"])
    return {(p, t): project_url(p, t) for p in projects for t, _, _ in NAV_ITEMS
            if t != "diagrams" or show_diagrams()}


_CARET = ('<svg class="caret" width="14" height="14" viewBox="0 0 14 14" aria-hidden="true">'
          '<path d="M3 5 L7 9 L11 5"/></svg>')
_RESYNC_ICON = ('<svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true">'
                '<path d="M13 8 A5 5 0 1 1 11.5 4.5"/><path d="M12 1.5 L12 5 L8.5 5"/></svg>')
_SEARCH_ICON = ('<svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true">'
                '<circle cx="7" cy="7" r="5"/><path d="M11 11 L14 14"/></svg>')


def _resync_forms(project: str | None, n_projects: int = 1) -> str:
    """The Resync form (scope, options, start, step list); live only under serve_site."""
    resync = __import__("resync")
    esc = html.escape
    marker = ' disabled data-needs-server="1"'
    p = esc(project or "")
    action = f"/resync/{p}" if project else "/resync"
    steps = "".join(
        f'<li class="rs-step rs-pending" data-step="{k}" data-n="{i}"><span class="rs-mark" aria-hidden="true">{i}</span>'
        f'<span class="rs-label">{esc(l)}</span><span class="rs-note"></span></li>'
        for i, (k, l) in enumerate(resync.STEPS, 1))
    this = (f'<label class="rs-opt rs-scope"><input type="radio" name="scope" value="project" checked> '
            f'{p} only <span class="rs-est">{resync.estimate(1)}</span></label>') if project else ""
    return (
        f'<form class="rs-form" method="post" action="{action}" data-project="{p}" data-all-action="/resync">'
        f'<fieldset><legend>What to resync</legend>{this}'
        f'<label class="rs-opt rs-scope"><input type="radio" name="scope" value="all"{"" if project else " checked"}> '
        f'All {n_projects} projects <span class="rs-est">{resync.estimate(n_projects)}</span></label></fieldset>'
        '<fieldset><legend>Options</legend>'
        '<label class="rs-opt resync-capture"><input type="checkbox" name="capture" value="1" checked data-resync-capture> '
        '<span><b>Capture screens from UAT</b><br><span class="rs-sub">Opens the UAT app in a headless browser. '
        'Never production.</span></span></label>'
        '<label class="rs-opt rs-indent"><input type="checkbox" name="sizes" value="1" checked> '
        'Desktop and phone sizes<input type="hidden" name="sizes_present" value="1"></label>'
        '<span class="rs-signin" data-signin><span class="rs-signin-head"><span class="rs-dot" data-signin-dot aria-hidden="true"></span>'
        '<b data-signin-label>Sign-in state is checked when a run starts</b></span>'
        '<span class="rs-sub">UAT test login via LOOKOUT_UAT_TOKEN. If it is not set, Lookout uses your saved session.</span>'
        f'<button type="submit" class="btn btn-secondary" formaction="/login/{p}" data-login{marker}>Log in to UAT</button>'
        '<span class="rs-sub">Opens a Chrome window on this Mac. Log in there, then close it.</span></span>'
        '<label class="rs-opt"><input type="checkbox" name="llm" value="1"> <span><b>Run LLM steps</b><br>'
        '<span class="rs-sub">Naming, wiki narrative, decision suggestions. Uses the ICA API.</span></span></label>'
        '</fieldset>'
        f'<button type="submit" class="btn btn-primary rs-start" data-start{marker}>Start resync</button>'
        '<p class="rs-status" role="status" aria-live="polite" data-rs-status></p>'
        f'<ol class="rs-steps" aria-label="Progress">{steps}</ol>'
        '<p class="rs-fail-note">If a step fails, the rest still runs. The project home shows what failed and how to fix it, '
        'for example: <b>UAT session expired: Log in to UAT, or set LOOKOUT_UAT_TOKEN.</b></p>'
        '</form>'
    )


def render_shell_header(page_type: str, prefix: str, config: dict, stamp: dict | None = None,
                        current_project: str | None = None, sections: dict | None = None) -> str:
    """Top bar (TopBar.dc.html). `stamp` is accepted for compatibility; it renders in the footer."""
    esc = html.escape
    targets = list(config.get("targets", []))
    project = current_project  # taken from the page's own path; None outside any project

    def href(proj, ptype):
        """That project's page of this type (every project owns every tab)."""
        if not proj:
            return prefix + "index.html"
        if sections and (proj, ptype) in sections:
            return prefix + sections[(proj, ptype)]
        if sections and (proj, "overview") in sections:  # no such tab page: that project's Overview
            return prefix + sections[(proj, "overview")]
        return prefix + project_url(proj, ptype)

    items = []
    for key, label, _ in NAV_ITEMS:
        if project is None and key != "overview":
            continue
        if key == "diagrams" and not show_diagrams():
            continue
        target = href(project, key)
        if key == page_type:
            items.append(f'<a class="active" href="{esc(target)}" aria-current="true">{esc(label)}</a>')
        else:
            items.append(f'<a href="{esc(target)}">{esc(label)}</a>')
    projects = "".join(
        f'<li><a href="{esc(href(t, page_type))}"'
        + (' aria-current="true"' if t == project else "")
        + f">{esc(t)}</a></li>"
        for t in targets
    )
    return (
        '<header class="shell">'
        f'<a class="shell-brand" href="{esc(prefix)}index.html">lookout</a>'
        '<details class="shell-projects"><summary class="shell-projects-toggle" '
        f'aria-label="Switch project, current {esc(project) if project else "none chosen"}">'
        f'<span class="dot"></span><span>{esc(project or "Choose a project")}</span>{_CARET}</summary>'
        f'<ul>{projects}</ul></details>'
        f'<nav class="shell-nav" aria-label="Sections">{"".join(items)}</nav>'
        '<div class="shell-tools">'
        f'<form class="shell-search" role="search" action="{esc(prefix)}search.html" method="get" '
        f'data-search-index="{esc(prefix + project + "/search-index.json") if project else ""}" data-prefix="{esc(prefix)}"'
        f'{" data-glossary=" + chr(34) + esc(prefix + project + "/glossary.json") + chr(34) if project else ""}'
        f' data-search-project="{esc(project or "")}" data-search-projects="{esc(",".join(targets))}">'
        f'{_SEARCH_ICON}<input type="search" name="q" placeholder="{esc("Search " + project if project else "Search all projects")}" '
        'aria-label="Search">'
        f'{"<label class=" + chr(34) + "search-scope" + chr(34) + "><input type=" + chr(34) + "checkbox" + chr(34) + " name=" + chr(34) + "scope" + chr(34) + " value=" + chr(34) + "all" + chr(34) + "> All projects</label>" if project else ""}'
        '</form>'
        f'<a class="shell-resync" href="{esc(prefix)}resync.html" aria-label="Resync" aria-controls="resync-panel" aria-expanded="false" data-resync-toggle>'
        f'{_RESYNC_ICON}<span class="shell-resync-label">Resync</span>{_CARET}</a>'
        '</div>'
        '<div class="resync-backdrop" data-resync-close></div>'
        '<div class="resync-panel" id="resync-panel" role="dialog" aria-modal="true" aria-labelledby="resync-title">'
        '<span class="resync-head"><h2 id="resync-title" class="resync-title">Resync</h2>'
        '<button type="button" class="resync-close" data-resync-close aria-label="Close Resync panel">&times;</button></span>'
        f'{_resync_forms(project, len(targets))}'
        '<p class="resync-hint">Re-reads the code and the running app, then rebuilds these pages. Localhost only.</p></div>'
        '</header>'
    )


def render_shell_footer(stamp: dict, fresh: dict | None = None) -> str:
    esc = html.escape
    # Only fields the build actually recorded: an empty sha or date is left out, never filled with a dash.
    parts = [stamp.get(k) for k in ("branch", "sha", "date") if stamp.get(k)]
    if not parts:
        return '<footer class="shell-footer"></footer>'
    banner = ""
    fresh = fresh or {}
    if "age_hours" in fresh:
        fm = _freshness()
        warn = []
        if fresh.get("stale"):
            warn.append(f"Data is over {fm.STALE_HOURS} hours old")
        if fresh.get("behind"):
            warn.append("Behind develop: the project has newer commits than these pages")
        text = f"Data {fm.age_text(fresh['age_hours'])}" + (f" · commit {stamp['sha']}" if stamp.get("sha") else "")
        if warn:
            banner = (f'<p class="freshness freshness--warn" role="alert"><strong>Out of date.</strong> '
                      f'{esc(" · ".join(warn))}. {esc(text)}</p>')
        else:
            banner = f'<p class="freshness">{esc(text)}</p>'
    return ('<footer class="shell-footer">' + banner + '<span class="version-stamp" title="branch · sha · snapshot date">'
            + " · ".join(esc(x) for x in parts) + '</span></footer>')


def _shell(page_type, prefix, config, vault_dir, project, sections):
    stamp = version_stamp_parts(vault_dir, project, config)
    mf = latest_manifest(vault_dir, project) or (latest_manifest(vault_dir) if project else {})
    fresh = _freshness().compute(vault_dir, project, mf)
    return (render_shell_header(page_type, prefix, config, stamp, project, sections),
            render_shell_footer(stamp, fresh))


def render_resync_page_body(project: str | None, n_projects: int = 1) -> str:
    return ('<h1 class="page-title page-title--sm">Resync</h1><p>Re-reads the code and the running app, then rebuilds these pages.</p>'
            f'<div class="resync-page">{_resync_forms(project, n_projects)}</div>'
            '<p class="resync-hint">These buttons work when the site is served with '
            '<code>serve_site.py</code> (localhost only); on a static copy they stay disabled.</p>')


def render_go_body(project: str, page_type: str, index_href: str) -> str:
    label = NAV_LABELS[page_type]
    return (f'<h1 class="page-title">{html.escape(label)}</h1><div class="empty-state">'
            f'There is no {html.escape(label)} page for <strong>{html.escape(project)}</strong> yet.<br>'
            f'<a href="{html.escape(index_href)}">Go to the {html.escape(project)} index</a></div>')


def page_type_for(note) -> str:
    parts = note.rel.parts
    if note.rel.as_posix() == "map.md":
        return "map"
    if len(parts) == 3 and parts[0] == "projects" and parts[2] == "discovery.md":
        return "overview"
    if len(parts) > 2 and parts[0] == "projects" and parts[2] == "atlas":
        return "diagrams"
    return "wiki"


SHELL_CSS = """\
html, body { max-width: 100%; overflow-x: hidden; }
.shell {
  display: flex; flex-wrap: wrap; align-items: center; gap: 10px 16px;
  padding: 12px 24px; border-bottom: 1px solid var(--rule);
  background: var(--paper-2); font-family: var(--font-node); color: var(--ink); position: relative;
}
.shell svg { fill: none; stroke: currentColor; stroke-width: 1.6; flex: none; }
.shell-brand { font-family: var(--font-title); font-size: 26px; color: var(--ink); text-decoration: none; }
.shell-projects { position: relative; }
.shell-projects summary {
  list-style: none; display: flex; align-items: center; gap: 10px; min-height: 44px; padding: 0 14px;
  border: 1.5px solid var(--accent); border-radius: var(--radius); background: var(--accent-tint);
  font-weight: 600; font-size: 16px; cursor: pointer;
}
.shell-projects summary::-webkit-details-marker { display: none; }
.shell-projects .dot { width: 10px; height: 10px; border-radius: 5px; background: var(--accent); }
.shell-projects ul {
  position: absolute; z-index: 10; margin: 4px 0 0; padding: 6px; min-width: 100%;
  list-style: none; background: var(--paper-2); border: 1px solid var(--rule);
  border-radius: var(--radius);
}
.shell-projects li a { display: flex; align-items: center; min-height: 44px; box-sizing: border-box; padding: 0 10px; color: var(--ink); text-decoration: none; border-radius: 6px; white-space: nowrap; }
.shell-projects li a:hover, .shell-projects li a[aria-current] { background: var(--accent-tint); }
.shell-nav { display: flex; flex-wrap: wrap; gap: 4px; flex: 1 1 520px; }
.shell-nav a {
  display: flex; align-items: center; min-height: 44px; padding: 0 12px; border-radius: 8px;
  font-size: 15px; font-weight: 500; text-decoration: none; color: var(--ink);
}
.shell-nav a.active { background: var(--ink); color: var(--on-ink); font-weight: 600; }
.shell-tools { display: flex; align-items: center; gap: 8px; flex: 0 1 460px; min-width: min(280px, 100%); }
.shell-search { position: relative; }
.search-results { position: absolute; top: 100%; left: 0; right: 0; z-index: 30; max-height: 70vh; overflow: auto;
  background: var(--paper); border: 1px solid var(--rule); border-radius: 6px; padding: 4px; }
.search-hit mark { background: var(--accent-tint); color: inherit; font-weight: 600; border-radius: 2px; }
.search-scope { display: flex; align-items: center; gap: 4px; font-size: 12px; white-space: nowrap; margin-left: 8px; }
.search-kind { font-size: 11px; text-transform: uppercase; opacity: .6; padding: 6px 8px 2px; }
.search-hit { display: block; padding: 4px 8px; border-radius: 4px; text-decoration: none; color: inherit; }
.search-hit.active, a.search-hit:hover { background: var(--accent-tint); }
.shell-search {
  flex: 1 1 auto; display: flex; align-items: center; gap: 8px; min-height: 44px; padding: 0 12px;
  border: 1px solid var(--rule-ctl); border-radius: var(--radius); background: var(--paper-2); color: var(--muted);
}
.shell-search input {
  flex: 1; min-width: 0; max-width: 100%; border: 0; background: transparent;
  font: 15px var(--font-node); color: var(--ink);
}
.shell-resync {
  display: flex; align-items: center; gap: 8px; min-height: 44px; padding: 0 14px; white-space: nowrap;
  border: 1px solid var(--rule-solid); border-radius: var(--radius); background: var(--paper-2);
  color: var(--ink); font-size: 15px; font-weight: 500; text-decoration: none;
}
.shell-resync-label { display: inline; }
.shell-footer { display: flex; justify-content: flex-end; padding: 12px 16px; border-top: 1px solid var(--rule); }
.freshness { margin: 0 auto 0 0; font-size: 13px; color: var(--muted); }
.freshness--warn { color: var(--ink); font-weight: 600; border-left: 4px solid currentColor; padding-left: 8px; }
.version-stamp { font-family: var(--font-label); font-size: 12px; color: var(--muted); overflow-wrap: anywhere; }
@media (min-width: 1100px) {
  .shell { flex-wrap: nowrap; gap: 10px 12px; }
  .shell-brand, .shell-projects { flex: none; }
  .shell-nav { flex: 0 0 auto; flex-wrap: nowrap; gap: 2px; }
  .shell-nav a { padding: 0 10px; font-size: 14px; white-space: nowrap; }
  .shell-tools { flex: 1 1 200px; min-width: 0; }
  .shell-search { min-width: 0; }
  .shell-resync { flex: none; }
}
@media (max-width: 720px) {
  /* Row 1: brand, project switcher, Resync icon. Row 2: search, full width. Then the section strip. */
  .shell { padding: 10px 12px; gap: 8px 10px; }
  .shell-brand { order: 1; }
  .shell-projects { order: 2; min-width: 0; flex: 1 1 auto; }
  .shell-projects summary { min-height: 44px; padding: 0 10px; font-size: 15px; }
  .shell-tools { flex-basis: 100%; display: contents; }
  .shell-resync { order: 3; margin-left: auto; width: 44px; padding: 0; justify-content: center; }
  .shell-resync-label, .shell-resync .caret { display: none; }
  .shell-search { order: 4; flex: 1 1 100%; min-width: 0; }
  .shell-nav { order: 5; flex: 1 1 100%; flex-wrap: nowrap; overflow-x: auto; min-width: 0; scrollbar-width: none; }
  /* The fade is a JS hint (has-more); without JS the last tab stays fully visible. */
  .shell-nav.has-more {
    -webkit-mask-image: linear-gradient(to right, black calc(100% - 36px), transparent);
    mask-image: linear-gradient(to right, black calc(100% - 36px), transparent); }
  .shell-nav.has-more.at-end { -webkit-mask-image: none; mask-image: none; }
  .shell-nav::-webkit-scrollbar { display: none; }
  .shell-nav a { white-space: nowrap; flex: none; }
  .resync-panel { padding: 16px; }
}
"""


def load_feature_entries(vault_dir: Path, project: str) -> list:
    """features/index.json entries for a project ([] if absent or malformed)."""
    path = vault_dir / "projects" / project / "features" / "index.json"
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return []
    # Flat objects of scalar fields; regex keeps render_site.py within its import allowlist.
    entries = []
    for obj in re.findall(r"\{[^{}]*\}", text):
        e = {k: _json_unescape(v) for k, v in re.findall(r'"(\w+)"\s*:\s*"((?:[^"\\]|\\.)*)"', obj)}
        if e.get("slug"):
            fw = __import__("feature_words")
            e["title"] = fw.display_name(vault_dir, project, e["slug"], e.get("title") or "")
            entries.append(e)
    return entries


def _catalog_entries(vault_dir: Path, project: str) -> list:
    """Entries from features.yaml (issue 116); features_page owns the YAML dependency."""
    if not (vault_dir / "projects" / project / "features.yaml").is_file():
        return []
    try:
        # __import__ keeps this module's import allowlist stdlib-only (see tests).
        return __import__("features_page").catalog_entries(vault_dir, project)
    except Exception:
        return []


_INDEX_SCREENS_CACHE: dict = {}


def _index_screens(vault_dir: Path, project: str) -> list:
    """Screen names from the latest code index `screens` map ([] when there is none).

    Called once per page, so the (large) index is parsed once per file version."""
    try:
        raw = Path(vault_dir) / "projects" / project / "raw"
        files = sorted(raw.glob("*/code_index.json"), reverse=True) if raw.is_dir() else []
        if not files:
            return []
        st = files[0].stat()
        key = (str(files[0]), st.st_mtime_ns, st.st_size)
        if key not in _INDEX_SCREENS_CACHE:
            idx = __import__("feature_catalog").latest_code_index(vault_dir, project) or {}
            _INDEX_SCREENS_CACHE[key] = [str(s["screen"]) for s in idx.get("screens") or []
                                         if s.get("screen")]
        return list(_INDEX_SCREENS_CACHE[key])
    except Exception:
        return []


def _json_unescape(v: str) -> str:
    return re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m.group(1), 16)),
                  v.replace('\\"', '"').replace("\\\\", "\\"))


def render_feature_tree(project: str, entries: list, notes: list, current, vault_dir: Path,
                        code_tree: str = "", screens=None) -> str:
    """No-JS feature sidebar: By area / By screen / By code, all present as <details> (area open).

    Only confirmed features are listed; the rest are counted in the pending box.
    Badges W/D/T/M link only to pages that exist.
    """
    esc = html.escape
    by_rel = {n.rel.as_posix(): n for n in notes}
    cur_slug = None
    if current is not None and current.rel.parts[:2] == ("projects", project):
        cur_slug = current.stem if "atlas" in current.rel.parts else None
        if cur_slug not in {e["slug"] for e in entries}:
            cur_slug = None

    if wiki_mode0 := (current is not None and current.out_rel.parts[:2] == (project, "wiki")):
        cur_slug = current.out_rel.stem

    def href_to(note):
        return esc(_relative_href(current.out_rel, note.out_rel) if current else note.out_rel.as_posix())

    def badges(slug):
        base = f"projects/{project}"
        wiki = by_rel.get(f"{base}/atlas/{slug}.md")
        diagram = None
        if wiki is not None:
            try:
                if "```mermaid" in wiki.path.read_text(encoding="utf-8", errors="replace"):
                    diagram = wiki
            except OSError:
                pass
        trace = by_rel.get(f"{base}/trace/{slug}.md")
        fmap = by_rel.get(f"{base}/map/{slug}.md")
        out = []
        for letter, label, target in (("W", "Wiki", wiki), ("D", "Diagram", diagram if show_diagrams() else None),
                                      ("T", "Trace", trace), ("M", "Map", fmap)):
            if target is not None:
                out.append(f'<a class="ft-badge" href="{href_to(target)}" title="{label}">{letter}</a>')
        return "".join(out)

    wiki_mode = current is not None and current.out_rel.parts[:2] == (project, "wiki")
    wiki_stem = current.out_rel.stem if wiki_mode else None

    def wiki_leaf(e):
        wp = __import__("wiki_page")
        slug, title = e["slug"], esc(str(e.get("title") or e["slug"]))
        if wp.is_written(vault_dir, project, slug):
            is_cur = slug == wiki_stem
            cur = ' aria-current="page"' if is_cur else ""
            return (f'<li class="{"ft-leaf current" if is_cur else "ft-leaf"}" data-slug="{esc(slug)}">'
                    f'<span class="ft-dot" title="confirmed"></span><a class="ft-title" href="{esc(slug)}.html"{cur}>'
                    f'{title}</a></li>')
        return (f'<li class="ft-leaf ft-unwritten" data-slug="{esc(slug)}"><span class="ft-dot" title="confirmed"></span>'
                f'<span class="ft-title">{title}</span>'
                f'<span class="ft-reason">Not written yet: needs an LLM resync</span>'
                f'<form class="wiki-write" method="post" action="/wiki/{esc(project)}/{esc(slug)}/write">'
                f'<button type="submit" class="btn btn-sm" disabled data-needs-server="1" '
                f'data-write-wiki="{esc(slug)}">Write it</button></form></li>')

    def leaf(e):
        if wiki_mode:
            return wiki_leaf(e)
        slug = e["slug"]
        is_cur = slug == cur_slug
        status = e.get("status", "confirmed")
        dot = "ft-dot" if status == "confirmed" else "ft-dot candidate"
        title = esc(str(e.get("title") or slug))
        cur_attr = ' aria-current="page"' if is_cur else ""
        cls = "ft-leaf current" if is_cur else "ft-leaf"
        return (f'<li class="{cls}" data-slug="{esc(slug)}"><span class="{dot}" '
                f'title="{esc(status)}"></span><span class="ft-title"{cur_attr}>{title}</span>'
                f'{badges(slug)}</li>')

    confirmed = [e for e in entries if e.get("status", "confirmed") == "confirmed"]
    pending = len(entries) - len(confirmed)

    def group_details(groups):
        body = []
        for name in sorted(groups):
            items = groups[name]
            open_ = any(e["slug"] == cur_slug for e in items)
            inner = "<ul>" + "".join(leaf(e) for e in items) + "</ul>" if items else '<p class="ft-none">No features yet.</p>'
            body.append(_details(name, inner, open_, count=len(items)))
        return "".join(body)

    def empty_state():
        resync = esc(_relative_href(current.out_rel, Path("resync.html")) if current else "resync.html")
        return ('<p class="ft-empty">No confirmed features yet. Lookout suggests features from your docs '
                'and code each time it syncs; confirm the ones you want and they show here. '
                f'<a href="{resync}">Resync</a> to get suggestions.</p>')

    area_groups: dict = {}
    for e in confirmed:
        area_groups.setdefault(str(e.get("area") or "Uncategorized"), []).append(e)
    screen_groups: dict = {n: [] for n in (screens or [])}
    for e in confirmed:
        names = e.get("screens") or ([e["screen"]] if e.get("screen") else [])
        for n in names or ["Unassigned"]:
            screen_groups.setdefault(str(n), []).append(e)

    def tab(vid, label, body, open_):
        return (f'<details id="{vid}" class="ft-variant" data-tab="{vid}"{" open" if open_ else ""}>'
                f'<summary>{label}</summary>{body}</details>')

    area_body = (f'<div class="ft-heading">Confirmed · {len(confirmed)}</div>' + group_details(area_groups)
                 if confirmed else empty_state())
    if wiki_mode:
        review_page = esc(project_url(project, "features", rel_to=current.out_rel.as_posix()))
        sug = __import__("wiki_page").suggested_topics(vault_dir, project)
        if sug:
            lis = "".join(
                f'<li class="{"current" if f["id"] == wiki_stem else ""}"><a href="{esc(f["id"])}.html"'
                f'{" aria-current=\"page\"" if f["id"] == wiki_stem else ""}>{esc(str(f.get("label") or f["id"]))}</a></li>'
                for f in sug)
            area_body += (f'<div class="ft-heading ft-suggested-h">Suggested · {len(sug)}</div>'
                          f'<p class="ft-none">Drafts from docs/calculations. Open one to confirm or dismiss it.</p><ul class="ft-suggested">{lis}</ul>')
    elif pending:
        review = esc(("/".join([".."] * (len(current.out_rel.parts) - 1)) + "/" if current else "")
                     + project_url(project, "features"))
        area_body += (f'<div class="ft-pending"><b>{pending} suggested features</b> are waiting for review. '
                      f'They show here once confirmed.<div><a href="{review}">Review suggestions →</a></div></div>')
    return (
        '<div class="feature-tree" data-sidebar-tabs data-project="' + esc(project) + '"><nav aria-label="Features">'
        '<div class="ft-tabs" role="tablist">'
        '<button type="button" role="tab" data-ft-tab="ft-logic">By area</button>'
        '<button type="button" role="tab" data-ft-tab="ft-screen">By screen</button>'
        '<button type="button" role="tab" data-ft-tab="ft-code">By code</button></div>'
        + tab("ft-logic", "By area", area_body, True)
        + tab("ft-screen", "By screen", group_details(screen_groups) or '<p class="ft-none">No screens found.</p>', False)
        + tab("ft-code", "By code", code_tree, False)
        + "</nav></div>"
    )


FEATURE_TREE_CSS = """\
.feature-tree { margin: .6rem 0; font-size: 13px; }
.feature-tree ul { list-style: none; margin: 0; padding-left: .8rem; }
.feature-tree .ft-leaf { display: flex; align-items: center; gap: .4rem; padding: .1rem 0; }
.feature-tree .ft-leaf.current { background: var(--accent-tint); font-weight: 600; }
.feature-tree .ft-tabs { display: none; gap: 4px; margin-bottom: 16px; background: var(--accent-tint); border-radius: 8px; padding: 3px; }
.feature-tree.ft-js .ft-tabs { display: flex; }
.feature-tree .ft-tabs button { flex: 1; min-height: 36px; border: 0; border-radius: 6px; background: transparent; font: 500 13px var(--sans, inherit); cursor: pointer; }
.feature-tree .ft-tabs button[aria-selected="true"] { background: var(--paper); font-weight: 600; }
.feature-tree.ft-js .ft-variant > summary { display: none; }
.feature-tree .ft-heading { font: 500 12px var(--mono); text-transform: uppercase; letter-spacing: .06em; margin: 0 0 8px 4px; }
.feature-tree .ft-pending { margin-top: 20px; padding: 12px; border: 1px solid var(--rule-solid); border-radius: 8px; background: var(--paper-2); font-size: 13px; line-height: 1.45; }
.feature-tree .ft-pending a { display: inline-flex; align-items: center; min-height: 44px; }
.feature-tree .ft-empty, .feature-tree .ft-none { font-size: 13px; line-height: 1.45; }
.feature-tree .ft-unwritten { flex-wrap: wrap; }
.feature-tree .ft-reason { flex-basis: 100%; font-size: 12px; color: var(--text-muted); padding-left: 1rem; }
.feature-tree .ft-suggested-h { margin-top: 16px; }
.feature-tree .wiki-write { margin-left: auto; }
.feature-tree .ft-title[aria-current] { color: var(--ink); }
.ft-dot { width: .6rem; height: .6rem; border-radius: 50%; background: var(--accent); flex: none; }
.ft-dot.candidate { background: transparent; border: 1.5px solid var(--accent); }
.ft-badge { font-family: var(--mono); font-size: 11px; padding: 0 .3rem; border: 1px solid var(--rule); border-radius: 3px; text-decoration: none; }
"""


def _page(title: str, crumb: str, body: str, sidebar: str, css_href: str, home_href: str,
          header: str = "", footer: str = "") -> str:
    # No sidebar content: no empty aside and no Features button. No crumb text: no crumb line.
    side_toggle = ('<button type="button" class="sidebar-toggle" data-sidebar-toggle aria-expanded="false">Features</button>\n'
                   '<div class="drawer-backdrop" data-sidebar-close></div>\n') if sidebar.strip() else ""
    side_aside = f'<aside class="sidebar">\n{sidebar}\n</aside>\n' if sidebar.strip() else ""
    crumb_html = f'<div class="crumb">{html.escape(crumb)}</div>\n' if crumb else ""
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="{FONTS_URL}">
<link rel="stylesheet" href="{html.escape(css_href.replace("style.css", "assets/lookout.css"))}">
<link rel="stylesheet" href="{html.escape(css_href)}">
<script src="{html.escape(css_href.replace("style.css", "assets/lookout.js"))}" defer></script>
</head>
<body>
{header}
{side_toggle}<div class="layout">
{side_aside}<main class="content"><div class="inner">
{crumb_html}{body}
</div></main>
</div>
{footer}
</body>
</html>
"""


def _fleet_card_facts(vault_dir: Path, project: str, targets_yaml: Path | None) -> dict:
    """Real numbers for one project card; every field degrades to a plain 'none yet'."""
    facts = {"desc": "", "confirmed": 0, "pending": 0, "triage": 0, "capture": "", "resync": "Not run yet"}
    try:
        ph = __import__("project_home")
        facts["desc"] = ph.description(vault_dir, project, targets_yaml)[0]
    except Exception:
        ph = None
    try:
        feats = __import__("features_page").visible(__import__("features_page").load(vault_dir, project))
        facts["confirmed"] = sum(1 for f in feats if f.get("status") == "confirmed")
        facts["pending"] = len(feats) - facts["confirmed"]
    except Exception:
        pass
    try:
        fd = __import__("findings")
        loc = (ph._target(project, targets_yaml) or {}).get("local") if ph else None
        found = fd.load(vault_dir, project, Path(str(loc)).expanduser() if loc else None)
        facts["triage"] = sum(1 for f in found if f.get("status") == "new")
        facts["new_issues"] = len(fd.new_since_resync(vault_dir, project, found=found))
    except Exception:
        pass
    try:
        cap = __import__("screens_page").latest_capture(vault_dir, project)
        t = __import__("capture")._stamp_time(cap[0]) if cap else None
        facts["capture"] = t.strftime("%Y-%m-%d") if t else ""
    except Exception:
        pass
    try:
        snap = ph._latest_snap(vault_dir, project) if ph else None
        if snap:
            rs = __import__("json").loads(ph._read(snap / "manifest.json")).get("resync") or {}
            failed = [k for k, v in rs.items() if isinstance(v, dict) and v.get("status") == "failed"]
            facts["resync"] = f"Failed: {', '.join(sorted(failed))}" if failed else "OK"
    except Exception:
        pass
    return facts


def _landing_body(tree: dict, notes: list, vault_dir: Path | None = None, projects: list | None = None,
                  targets_yaml: Path | None = None, vault_href: str = "") -> str:
    esc = html.escape
    names = projects if projects is not None else list(tree["projects"])
    ph = __import__("project_home")
    items = []
    for idx, name in enumerate(names):
        f = _fleet_card_facts(vault_dir, name, targets_yaml) if vault_dir else \
            {"desc": "", "confirmed": 0, "pending": 0, "triage": 0, "capture": "", "resync": "Not run yet"}
        try:
            pr = ph.priority(vault_dir, name, f.get("new_issues", 0)) if vault_dir else \
                {"rank": 3, "reason": "Nothing to do.", "action": "Open overview", "href": project_url(name, "overview")}
        except Exception:
            pr = {"rank": 3, "reason": "Nothing to do.", "action": "Open overview", "href": project_url(name, "overview")}
        items.append((pr["rank"], idx, name, f, pr))
    cards = []
    for rank, _i, name, f, pr in sorted(items, key=lambda t: (t[0], t[1])):
        proj = tree["projects"].get(name)
        counts = f'{f["confirmed"]} confirmed features · {f["triage"]} known issues'
        notes_line = ""
        if proj:
            n_atlas = sum(1 for n in proj["atlas"] if n.stem != "index")
            notes_line = f'<p class="fleet-counts">{len(proj["notes"])} notes · {n_atlas} atlas</p>'
        cards.append(
            f'<a class="card" data-fleet-card data-priority="{rank}" href="{esc(pr["href"])}">'
            f"<h3>{esc(name)}</h3>"
            f'<p class="fleet-reason">{esc(pr["reason"])}</p>'
            f'<span class="btn fleet-action">{esc(pr["action"])}</span>'
            f'<p class="fleet-counts">{esc(counts)}</p>'
            + notes_line
            + "</a>"
        )
    vault = f'<p class="fleet-vault"><a href="{esc(vault_href)}">Vault</a></p>' if vault_href else ""
    return (
        "<h1>lookout</h1>"
        "<p>Pick a project to open its overview.</p>"
        '<div class="cards fleet-cards">' + "".join(cards) + "</div>" + vault
    )


def _styleguide_body() -> str:
    badges = "".join(f'<span class="badge badge-{c}">{t}</span> ' for c, t in (
        ("to-review", "To review"), ("confirmed", "Confirmed"), ("dismissed", "Dismissed"),
        ("verified", "Verified"), ("docs-disagree", "Docs disagree")))
    kinds = "".join(f'<span class="kind kind-{c}">{t}</span> ' for c, t in (
        ("doc", "Doc out of date"), ("bug", "Possible bug"), ("contradiction", "Code contradicts doc")))
    return f"""<h1 class="page-title">Style guide</h1>
<p class="mono-label">every shared component, from assets/lookout.css</p>
<h2>Cards and panels</h2>
<div class="card">Card</div><br><div class="panel">Panel</div>
<h2>Chips</h2>
<span class="chip">Chip</span> <a class="filter-chip" href="#">Filter</a>
<a class="filter-chip filter-chip--active" href="#">Active</a>
<a class="filter-chip filter-chip--warning" href="#">Warning</a>
<h2>Buttons</h2>
<button class="btn btn-primary" type="button">Primary</button>
<button class="btn btn-secondary" type="button">Secondary</button>
<h2>Status badges</h2>
<p>{badges}</p>
<h2>Kind badges</h2>
<p>{kinds}</p>
<h2>Empty state</h2>
<div class="empty-state">Nothing to show yet.</div>
<h2>Missing source</h2>
<p class="missing-source">Source not found. Check the path in targets.yaml.</p>
<h2>Mono label</h2>
<p class="mono-label">MONO LABEL</p>
<h2>Footer stamp</h2>
<div class="footer-stamp">main · abc1234 · 2026-01-01 00:00</div>
"""


def rel_prefix(rel: str) -> str:
    return "../" * (len(Path(rel).parts) - 1)


def _redirect_page(to_href: str, label: str) -> str:
    """A tiny page that sends old bookmarks on: meta refresh plus a plain link (works without JS)."""
    esc = html.escape(to_href)
    return ('<!doctype html>\n<html lang="en"><head><meta charset="utf-8">'
            f'<meta http-equiv="refresh" content="0; url={esc}"><title>Moved — lookout</title>'
            f'<link rel="canonical" href="{esc}"></head><body>'
            f'<p>This page moved. <a href="{esc}">{html.escape(label)}</a></p></body></html>\n')


def _write_redirect(out_dir: Path, rel: str, to_rel: str, label: str) -> None:
    dest = out_dir / rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    href = os.path.relpath(out_dir / to_rel, dest.parent).replace("\\", "/")
    dest.write_text(_redirect_page(href, label), encoding="utf-8")


def _write_fallback_pages(out_dir: Path, vault_dir: Path, config: dict, sections: dict) -> None:
    """resync.html, plus a redirect at each old shared URL (the landing page) so bookmarks work."""
    targets = list(config.get("targets", []))
    dest = out_dir / "resync.html"
    header, footer = _shell("overview", "", config, vault_dir, targets[0] if targets else None, sections)
    page = _page("Resync — lookout", "",
                 render_resync_page_body(targets[0] if targets else None, len(targets)), "",
                 "style.css", "index.html", header, footer)
    dest.write_text(page.replace("<body>", "<body data-shell-fallback>", 1), encoding="utf-8")
    for name in OLD_SHARED_PAGES:
        old = out_dir / name
        if old.is_dir():  # a stale shared page from an earlier build
            for f in old.rglob("*.html"):
                f.unlink()
        _write_redirect(out_dir, f"{name}/index.html", "index.html", "Go to the project picker")
    go = out_dir / "go"
    if go.is_dir():
        for f in go.rglob("*.html"):
            f.unlink()


class _HomeStub:
    """Stands in for `current` when rendering <project>/index.html (not a vault note)."""

    def __init__(self, project: str, out_rel: str | None = None):
        self.rel = Path("projects") / project / "index.md"
        self.out_rel = Path(out_rel) if out_rel else Path(project) / "index.html"


def make_sidebar_fn(vault_dir: Path, notes: list, tree: dict):
    """sidebar_for(project, out_rel): the By area / By screen / By code sidebar for a project page."""
    cache: dict = {}

    def sidebar_for(proj, out_rel):
        if proj not in cache:
            cache[proj] = (_catalog_entries(vault_dir, proj) or load_feature_entries(vault_dir, proj),
                           _index_screens(vault_dir, proj), _scoped_tree(tree, proj))
        entries, screens, scoped = cache[proj]
        stub = _HomeStub(proj, out_rel)
        return render_feature_tree(proj, entries, notes, stub, vault_dir,
                                   code_tree=render_sidebar(scoped, stub, stub), screens=screens)
    return sidebar_for


def write_diagrams(vault_dir, out_dir, config, sections, proj, targets_yaml=None, only=None, sidebar_fn=None) -> bool:
    """Write <proj>/diagrams/: the index plus every page, or with only=(kind, id) the
    index plus that one diagram page."""
    di = _diagrams_index()
    if not di.has_content(vault_dir, proj, targets_yaml):
        return False
    dbody, dpages = di.build(vault_dir, proj, targets_yaml, only=only)
    ddir = out_dir / proj / "diagrams"
    ddir.mkdir(parents=True, exist_ok=True)
    shell = _shell("diagrams", "../../", config, vault_dir, proj, sections)
    for fname, (ptitle, pbody) in [("index.html", ("Diagrams", dbody))] + sorted(dpages.items()):
        if fname != "index.html":
            pbody = (f'<p><a href="index.html">← Diagrams</a></p><h1 class="page-title">{html.escape(ptitle)}</h1>' + pbody)
        (ddir / fname).write_text(_page(
            f"{ptitle} — {proj} — lookout", "", pbody,
            sidebar_fn(proj, f"{proj}/diagrams/{fname}") if sidebar_fn else "",
            "../../style.css", "../../index.html", *shell), encoding="utf-8")
    return True


def generate_site(vault_dir: Path, out_dir: Path, targets_yaml: Path | None = None) -> int:
    """Render the vault to `out_dir`. Returns the number of HTML files written."""
    _HREF_CACHE.clear()
    _INDEX_SCREENS_CACHE.clear()
    notes = collect_notes(vault_dir)
    link_index = build_link_index(notes, vault_dir)
    tree = build_tree(notes)
    config = load_targets_config(targets_yaml)
    set_show_diagrams(((config or {}).get("ui") or {}).get("show_diagrams", False))
    sections = build_section_map(vault_dir, notes, tree, config)

    out_dir.mkdir(parents=True, exist_ok=True)
    try:
        features_css = __import__("features_page").CSS
    except Exception:
        features_css = ""
    wiki_css = __import__("wiki_page").CSS
    home_css = __import__("project_home").CSS + __import__("overview_brief").CSS + __import__("diagrams_index").CSS + __import__("screens_page").CSS
    (out_dir / "style.css").write_text(CSS + SHELL_CSS + FEATURE_TREE_CSS + features_css + wiki_css + home_css,
                                       encoding="utf-8")
    tokens_dest = out_dir / "assets" / "lookout.css"
    tokens_dest.parent.mkdir(parents=True, exist_ok=True)
    if tokens_dest.resolve() != TOKENS_SRC.resolve():
        tokens_dest.write_text(TOKENS_SRC.read_text(encoding="utf-8"), encoding="utf-8")

    js_src = TOKENS_SRC.with_name("lookout.js")
    js_dest = out_dir / "assets" / "lookout.js"
    if js_dest.resolve() != js_src.resolve():
        js_dest.write_text(js_src.read_text(encoding="utf-8"), encoding="utf-8")

    written = 0
    for note in notes:
        text = note.path.read_text(encoding="utf-8", errors="replace")
        wp = __import__("wiki_page")
        if wp.is_wiki_note(note):
            try:
                _gh = str(__import__("project_home")._target(note.rel.parts[1], targets_yaml).get("github") or "")
            except Exception:
                _gh = ""
            body = wp.render_page(vault_dir, note, lambda t: render_markdown(t, note, link_index), _gh)
        else:
            body = render_markdown(text, note, link_index)
        sidebar = render_sidebar(tree, note, note)
        crumb = " / ".join(note.rel.with_suffix("").parts)
        project = note.rel.parts[1] if note.rel.parts[0] == "projects" else None
        title = f"{note.title} — {project} — lookout" if project else f"{note.title} — lookout"
        if project:
            entries = _catalog_entries(vault_dir, project) or load_feature_entries(vault_dir, project)
            sidebar = render_feature_tree(project, entries, notes, note, vault_dir,
                                          code_tree=render_sidebar(_scoped_tree(tree, project), note, note), screens=_index_screens(vault_dir, project))
        depth = len(note.out_rel.parts) - 1
        css_href = "../" * depth + "style.css"
        home_href = "../" * depth + "index.html"
        ownership = resolve_ownership(note, text)
        html_dir = out_dir / note.out_rel.parent
        source_href = os.path.relpath(note.path, html_dir).replace("\\", "/")
        badge = _render_ownership_badge(ownership, source_href)
        extra = _idea_belongs_banner(note, link_index)
        prefix = "../" * depth
        header, footer = _shell(page_type_for(note), prefix, config, vault_dir, project, sections)
        page = _page(
            title, "" if wp.is_wiki_note(note) else crumb,
            body if wp.is_wiki_note(note) else f"<h1>{html.escape(note.title)}</h1>\n{badge}\n{extra}{body}",
            sidebar, css_href, home_href, header, footer,
        )
        dest = out_dir / note.out_rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(page, encoding="utf-8")
        written += 1
        if getattr(note, "old_out_rel", None):  # old notes/projects/<p>/wiki/<id>.html bookmarks
            _write_redirect(out_dir, note.old_out_rel.as_posix(), note.out_rel.as_posix(), "Go to the wiki page")

    all_projects = list(config.get("targets", [])) + [p for p in sorted(tree["projects"]) if p not in config.get("targets", [])]

    sidebar_for = make_sidebar_fn(vault_dir, notes, tree)

    def write_tab(proj, tab, fname, title, body, depth_extra=0):
        """<proj>/<tab>/<fname>: one page of one project's tab, on the shared shell."""
        dest = out_dir / proj / tab / fname
        dest.parent.mkdir(parents=True, exist_ok=True)
        pre = "../" * (2 + depth_extra)
        dest.write_text(_page(f"{title} — {proj} — lookout", "", body, sidebar_for(proj, f"{proj}/{tab}/{fname}"), pre + "style.css", pre + "index.html",
                              *_shell(tab, pre, config, vault_dir, proj, sections)), encoding="utf-8")

    def empty(label, proj, what):
        return (f'<h1>{html.escape(label)}</h1><div class="empty-state">No {html.escape(label)} data for '
                f'<strong>{html.escape(proj)}</strong> yet. {what}</div>')

    for proj in all_projects:
        try:
            fp = __import__("features_page")
            fbody = fp.render_body(vault_dir, [proj], notes, targets_yaml) if fp.load(vault_dir, proj) else empty(
                "Features", proj, f"Run <code>python3 catalog_seed.py {html.escape(proj)}</code> to suggest features.")
            if fp.load(vault_dir, proj):
                write_tab(proj, "features", "sort.html", "Sort names", fbody)
                sort_page = __import__("sort_page")
                write_tab(proj, "features", "sort/index.html", "Sort names",
                          sort_page.render_sort(vault_dir, proj, targets_yaml), depth_extra=1)
                write_tab(proj, "features", "sort/hidden.html", "Hidden names",
                          sort_page.render_hidden(vault_dir, proj), depth_extra=1)
                fbody = fp.render_home(vault_dir, proj, notes, targets_yaml)
            write_tab(proj, "features", "index.html", "Features", fbody)
        except Exception as exc:  # a broken catalog must not cost the site
            print(f"render_site: features page skipped for {proj}: {exc}", file=sys.stderr)

        try:
            wp = __import__("wiki_page")
            write_tab(proj, "wiki", "index.html", "Wiki", wp.render_index(vault_dir, proj))
            for f in wp.suggested_topics(vault_dir, proj):
                fid = f["id"]
                if (vault_dir / "projects" / proj / "wiki" / f"{fid}.md").is_file():
                    continue  # a written wiki page wins
                _note = type("N", (), {"rel": Path("projects") / proj / "wiki" / f"{fid}.md",
                                    "out_rel": Path(proj) / "wiki" / f"{fid}.html", "path": Path(f"{fid}.md"),
                                    "title": fid})()
                write_tab(proj, "wiki", f"{fid}.html", str(f.get("label") or fid),
                          wp.render_draft(vault_dir, proj, f, lambda t, n=_note: render_markdown(t, n, link_index), targets_yaml))
        except Exception as exc:
            print(f"render_site: wiki index skipped for {proj}: {exc}", file=sys.stderr)

    for proj in all_projects:
        if not show_diagrams():  # ticket 252: no diagrams pages; old URLs bounce to the map
            _map = "../" + project_url(proj, "map").split("/", 1)[1]
            _rdir = out_dir / proj / "diagrams"
            _rdir.mkdir(parents=True, exist_ok=True)
            (_rdir / "index.html").write_text(
                '<!doctype html><meta charset="utf-8"><title>Moved</title>'
                '<meta http-equiv="refresh" content="0; url=' + _map + '">'
                '<p><a href="' + _map + '">Open the map</a></p>', encoding="utf-8")
            continue
        try:
            if not write_diagrams(vault_dir, out_dir, config, sections, proj, targets_yaml,
                                sidebar_fn=sidebar_for):
                write_tab(proj, "diagrams", "index.html", "Diagrams", empty(
                    "Diagrams", proj, "Diagrams are drawn from screens and confirmed features. Confirm features, "
                    f"then run <code>python3 trace_graph.py {html.escape(proj)} &lt;feature-id&gt;</code>."))
        except Exception as exc:  # a broken diagram must not cost the site
            print(f"render_site: diagrams index skipped for {proj}: {exc}", file=sys.stderr)

    try:
        for proj in all_projects:
            _screens_page().publish(vault_dir, proj, out_dir)
    except Exception as exc:  # screenshots are optional
        print(f"render_site: screenshot copy skipped: {exc}", file=sys.stderr)

    for proj in all_projects:
        try:
            sp = _screens_page()
            sdir = out_dir / proj / "screens"
            sdir.mkdir(parents=True, exist_ok=True)
            write_tab(proj, "screens", "index.html", "Screens", sp.build(vault_dir, proj, sdir, targets_yaml))
        except Exception as exc:  # a broken capture must not cost the site
            print(f"render_site: screens page skipped for {proj}: {exc}", file=sys.stderr)

    graph_projects = set()
    for proj in all_projects:
        try:
            mv = __import__("map_view")
            tv = __import__("trace_view")
            fd = __import__("findings")
            graphs = mv.load_graphs(vault_dir, proj)
            _tc = __import__("project_home")._target(proj, targets_yaml)
            _loc = Path(str(_tc["local"])).expanduser() if _tc.get("local") else None
            found = fd.load(vault_dir, proj, _loc)
            if graphs:
                graph_projects.add(proj)
                write_tab(proj, "map", "index.html", "Map", mv.render_map_page(proj, graphs, vault_dir, targets_yaml))
                for slug in sorted(graphs):
                    write_tab(proj, "map", f"{slug}.html", f"Map — {graphs[slug].get('title') or slug}",
                              mv.render_map_page(proj, graphs, vault_dir, targets_yaml, only=slug))
                write_tab(proj, "trace", "index.html", "Trace", tv.render_trace_html(proj, graphs, vault_dir))
                for slug in sorted(graphs):
                    write_tab(proj, "trace", f"{slug}.html", f"Trace — {graphs[slug].get('title') or slug}",
                              tv.render_trace_feature(proj, slug, graphs, vault_dir))
                notes_html = tv.render_findings_html(proj, tv.collect_findings(vault_dir, proj, graphs))
            else:
                write_tab(proj, "map", "index.html", "Map", mv.render_map_empty(proj))
                write_tab(proj, "trace", "index.html", "Trace", tv.render_trace_empty(proj))
                notes_html = ""
            write_tab(proj, "findings", "index.html", "Findings",
                      fd.render_page(proj, found, str(_tc.get("github") or ""), notes_html, linked=set(graphs)))
        except Exception as exc:  # a broken graph must not cost the site
            print(f"render_site: map/trace/findings pages skipped for {proj}: {exc}", file=sys.stderr)

    try:
        ph = __import__("project_home")
        _mv = __import__("map_view")
        for proj in all_projects:
            sit = next((n for n in notes if n.rel.as_posix() == f"projects/{proj}/situation.md"), None)
            stub = _HomeStub(proj)
            sit_href = _relative_href(stub.out_rel, sit.out_rel) if sit else None
            entries = _catalog_entries(vault_dir, proj) or load_feature_entries(vault_dir, proj)
            side = render_feature_tree(proj, entries, notes, stub, vault_dir,
                                       code_tree=render_sidebar(_scoped_tree(tree, proj), stub, stub),
                                       screens=_index_screens(vault_dir, proj))
            hdest = out_dir / proj / "index.html"
            hdest.parent.mkdir(parents=True, exist_ok=True)
            hdest.write_text(_page(
                f"{proj} — lookout", "", ph.render_body(vault_dir, proj, sit_href, targets_yaml,
                                                   trace_page=bool(_mv.load_graphs(vault_dir, proj))),
                side, "../style.css", "../index.html",
                *_shell("overview", "../", config, vault_dir, proj, sections),
            ).replace("<body>", "<body data-shell-fallback>", 1), encoding="utf-8")
    except Exception as exc:  # a broken home page must not cost the site
        print(f"render_site: project home skipped: {exc}", file=sys.stderr)

    (out_dir / "_styleguide.html").write_text(_page(
        "Style guide — lookout", "styleguide", _styleguide_body(), "",
        "style.css", "index.html",
        *_shell("wiki", "", config, vault_dir, None, sections),
    ), encoding="utf-8")

    try:
        gl = __import__("glossary")
        for proj in all_projects:
            gl.write_json(vault_dir, out_dir, proj)
            (out_dir / proj / "glossary.html").write_text(_page(
                f"Glossary — {proj} — lookout", "", gl.render_page(vault_dir, proj), "", "../style.css", "../index.html",
                *_shell("overview", "../", config, vault_dir, proj, sections)).replace("<body>", "<body data-shell-fallback>", 1), encoding="utf-8")
    except Exception as exc:  # a broken glossary must not cost the site
        print(f"render_site: glossary skipped: {exc}", file=sys.stderr)

    indexes = {}
    try:
        si = __import__("search_index")
        for proj in sorted(tree["projects"]):
            indexes[proj] = si.write_index(vault_dir, out_dir, proj)
        (out_dir / "search.html").write_text(_page(
            "Search — lookout", "", si.render_search_body(indexes), "", "style.css", "index.html",
            *_shell("wiki", "", config, vault_dir, None, sections),
        ).replace("<body>", "<body data-shell-fallback>", 1), encoding="utf-8")
    except Exception as exc:  # a broken index must not cost the site
        print(f"render_site: search skipped: {exc}", file=sys.stderr)

    _write_fallback_pages(out_dir, vault_dir, config, sections)

    _vi = next((n for n in notes if n.rel.as_posix() == "index.md"), None)
    _vault_href = _vi.out_rel.as_posix() if _vi else ""
    landing = _page(
        "lookout", "",
        _landing_body(tree, notes, vault_dir, all_projects, targets_yaml, _vault_href),
        "",
        "style.css", "index.html",
        *_shell("overview", "", config, vault_dir, None, sections),
    )
    (out_dir / "index.html").write_text(landing, encoding="utf-8")
    written += 1
    return written


def main() -> None:
    parser = argparse.ArgumentParser(prog="render_site.py", description=__doc__)
    parser.add_argument("--vault", default=str(REPO_ROOT / "vault"))
    parser.add_argument("--out", default=str(REPO_ROOT / "site"))
    args = parser.parse_args()

    vault_dir = Path(args.vault)
    if not vault_dir.is_dir():
        print(f"render_site: vault not found: {vault_dir}", file=sys.stderr)
        sys.exit(1)

    out_dir = Path(args.out)
    count = generate_site(vault_dir, out_dir)
    print(f"render_site: wrote {count} pages to {out_dir}")
    print(f"render_site: open {out_dir / 'index.html'}")


if __name__ == "__main__":
    main()
