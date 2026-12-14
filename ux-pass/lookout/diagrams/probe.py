import re, sys, tempfile, pathlib
sys.path.insert(0, "tests"); sys.path.insert(0, ".")
import test_173__diagrams_index as t


class F:
    def mktemp(self, n):
        return pathlib.Path(tempfile.mkdtemp())


h = t._html(t.site.__wrapped__(F()))
print(re.findall(r'data-dx-filter="\w+">([^<]*)', h))
