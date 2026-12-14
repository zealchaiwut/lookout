"""#209: lookout.js declares nothing at top level (so a name like `doc` cannot leak or be missing)."""
import re
from pathlib import Path

JS = Path(__file__).resolve().parent.parent / "site" / "assets" / "lookout.js"


def _top_level_text(src):
    out, depth, i, n = [], 0, 0, len(src)
    while i < n:
        c = src[i]
        if src.startswith("//", i):
            i = src.find("\n", i); i = n if i < 0 else i; continue
        if src.startswith("/*", i):
            i = src.find("*/", i) + 2; continue
        if c in "\"'`":
            j = i + 1
            while j < n and src[j] != c:
                j += 2 if src[j] == "\\" else 1
            if depth == 0: out.append('""')
            i = j + 1; continue
        if c in "({[": depth += 1
        elif c in ")}]": depth -= 1
        elif depth == 0: out.append(c)
        i += 1
    return "".join(out)


def test_209__no_declarations_outside_iifes():
    top = _top_level_text(JS.read_text())
    assert not re.search(r"\b(var|let|const|function|class)\s+\w", top), top[:300]


def test_209__no_bare_doc_outside_declaring_iife():
    src = JS.read_text()
    # every use of the bare `doc.` identifier must sit in an IIFE that declares `var doc`
    for m in re.finditer(r"(?<![\w.])doc\.", src):
        before = src[:m.start()]
        start = before.rfind("\n(function")
        assert start >= 0 and re.search(r"\bvar doc\b", src[start:m.start()]), src[m.start()-40:m.start()+40]
