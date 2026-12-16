"""Issue #245 — generate_site clears the module-level render caches."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import render_site as rs  # noqa: E402


def test_245__caches_cleared_at_start_of_generate_site(tmp_path):
    v = tmp_path / "vault"
    (v / "projects" / "alpha").mkdir(parents=True)
    (v / "projects" / "alpha" / "situation.md").write_text("# Sit\n")
    rs.generate_site(v, tmp_path / "o1")
    rs._HREF_CACHE["stale-key"] = "stale"
    rs._INDEX_SCREENS_CACHE["stale-key"] = ["stale"]
    (v / "projects" / "alpha" / "situation.md").write_text("# Changed\n")
    rs.generate_site(v, tmp_path / "o2")
    assert "stale-key" not in rs._HREF_CACHE
    assert "stale-key" not in rs._INDEX_SCREENS_CACHE
