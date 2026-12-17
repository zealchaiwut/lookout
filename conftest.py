import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))


# Tests of the retained Diagrams code run with ui.show_diagrams on (ticket 252 hides it by default).
_DIAGRAM_TESTS = ("106", "107", "108", "163", "168", "173", "174", "175", "182", "203", "204", "214", "215")

import pytest  # noqa: E402


@pytest.fixture(autouse=True, scope="module")
def _diagrams_on_for_diagram_tests(request):
    mod = request.module.__name__
    if not any(mod.startswith(f"test_{n}__") for n in _DIAGRAM_TESTS):
        yield
        return
    import project_urls
    import render_site
    mp = pytest.MonkeyPatch()
    orig = render_site.load_targets_config

    def patched(*a, **k):
        cfg = dict(orig(*a, **k) or {})
        cfg["ui"] = {"show_diagrams": True}
        return cfg
    mp.setattr(render_site, "load_targets_config", patched)
    project_urls.set_show_diagrams(True)
    yield
    mp.undo()
    project_urls.set_show_diagrams(None)
