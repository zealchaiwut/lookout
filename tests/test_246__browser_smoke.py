"""#246: browser_smoke helpers and failure paths (no browser, no HTTP)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import browser_smoke as bs  # noqa: E402


def test_246__missing_code_index_detected(tmp_path):
    (tmp_path / "projects" / "perf-coach" / "raw" / "2026-01-01").mkdir(parents=True)
    assert not bs.has_code_index(tmp_path, "perf-coach")
    (tmp_path / "projects" / "perf-coach" / "raw" / "2026-01-01" / "code_index.json").write_text("{}")
    assert bs.has_code_index(tmp_path, "perf-coach")


def test_246__blank_svg_fails():
    assert bs.evaluate_svgs([]) 
    assert bs.evaluate_svgs([{"w": 100, "h": 50, "kids": 0}])
    assert bs.evaluate_svgs([{"w": 0, "h": 0, "kids": 5}])
    assert not bs.evaluate_svgs([{"w": 100, "h": 50, "kids": 3}])


def test_246__network_detection():
    assert bs.is_network("https://example.com/x.js")
    assert not bs.is_network("file:///a/b.html")
    assert not bs.is_network("data:image/png;base64,xx")


def test_246__viewports_and_min_font():
    assert [v[1] for v in bs.VIEWPORTS] == [1440, 390]
    assert bs.MIN_FONT_PX == 11


def test_246__no_playwright_exits_nonzero_clearly(monkeypatch, capsys):
    monkeypatch.setitem(sys.modules, "playwright.sync_api", None)
    assert bs.main(["--out", "/tmp/_x246"]) == 2
    assert "Playwright" in capsys.readouterr().out


def test_246__pages_cover_map_and_system():
    assert set(bs.PAGES) == {"map", "system"}
