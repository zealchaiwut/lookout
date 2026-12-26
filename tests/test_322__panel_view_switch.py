"""#322: selected panel beside the diagram, Read about it / Map / Trace switch, phone list switch."""
import re
from pathlib import Path

import map_view
import trace_view

ROOT = Path(__file__).resolve().parent.parent
VAULT = ROOT / "vault"
JS = (ROOT / "site/assets/lookout.js").read_text()
CSS = (ROOT / "site/assets/lookout.css").read_text()
SLUG = "training-load"


def _graphs():
    return map_view.load_graphs(VAULT, "perf-coach")


def _map():
    return map_view.render_map_page("perf-coach", _graphs(), VAULT, only=SLUG)


def test_322__panel_beside_diagram_has_every_field_for_daily_update():
    html = _map()
    assert 'data-ref="map.panel"' in html
    panel = html.split('data-panel-node="daily_update"')[1].split('<div class="tp-panel"')[0]
    for lab in ("Called by", "Calls", "Reads", "Writes", "You see it", "Shared with",
                "Open code on GitHub", "Read about Training Load"):
        assert lab in panel, lab
    assert "daily_update" in panel and "training_load.py:" in panel   # code name with file:line
    assert "<p>" in panel


def test_322__also_part_of_card_is_gone_and_shared_with_is_in_the_panel():
    html = _map()
    assert "mp-also" not in html and "Also part of" not in html


def test_322__page_does_not_move_on_click_and_panel_opens_on_escape_rules():
    # the panel is a sibling of the diagram in one flex host; below 1600 px it is an overlay
    assert "data-panel-host" in _map()
    assert "min-width: 1600px" in CSS and "max-width: 1599px" in CSS
    assert re.search(r"\.tp-js \.tp \{[^}]*position: absolute", CSS)
    assert '"Escape"' in JS and "tp-open" in JS


def test_322__switch_keeps_the_same_feature_on_all_three_views():
    m = _map()
    sw = m.split('data-ref="feature.views"')[1].split("</div></div>")[0]
    assert f'href="../wiki/{SLUG}.html"' in sw and f'href="../map/{SLUG}.html"' in sw and f'href="../trace/{SLUG}.html"' in sw
    assert 'aria-current="page"' in sw.split("Map")[0].rsplit("<a", 1)[-1]
    t = trace_view.render_trace_feature("perf-coach", SLUG, _graphs(), VAULT)
    ts = t.split('data-ref="feature.views"')[1].split("</div></div>")[0]
    for v in ("wiki", "map", "trace"):
        assert f'href="../{v}/{SLUG}.html"' in ts


def test_322__missing_wiki_page_is_not_a_link_and_says_so():
    g = _graphs()
    sw = map_view.view_switch("perf-coach", "no-such-feature", VAULT, "map")
    assert "not written yet" in sw
    assert "wiki/no-such-feature" not in sw
    assert 'href="../map/no-such-feature.html"' in sw and 'href="../trace/no-such-feature.html"' in sw
    assert g


def test_322__trace_panel_has_code_name_shared_with_and_read_about():
    t = trace_view.render_trace_feature("perf-coach", SLUG, _graphs(), VAULT)
    assert "Read about" in t and "tp-code" in t   # Shared with is on the Map panel; Trace has a step panel (#329)
    assert "Shared with" in map_view.render_map_page("perf-coach", _graphs(), VAULT, only=SLUG)


def test_322__phone_has_list_diagram_switch_and_no_innerhtml():
    assert '"List", "Diagram"' in JS and "map.phone-switch" in JS
    assert "innerHTML" not in JS
