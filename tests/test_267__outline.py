"""#267 F6: Outline view (layer cards, no lines): in the HTML without JS, same model as the SVG."""
import re
from html.parser import HTMLParser
from pathlib import Path

import diagram_model as dm
import diagram_render as dr
import map_view as mv
import trace_view as tv

ROOT = Path(__file__).resolve().parent.parent
VAULT = ROOT / "vault"
FEATURES = ["activity-sync-and-reconcile", "training-load", "week-board"]


def _g():
    return mv.load_graphs(VAULT, "perf-coach")


class _P(HTMLParser):
    def __init__(self):
        super().__init__()
        self.cards, self.chips, self.arrows, self._in = [], [], 0, None
        self.tags = set()

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        self.tags.add(tag)
        c = (a.get("class") or "").split()
        if "ol-card" in c:
            self.cards.append(a["data-layer"])
        if "ol-chip" in c:
            self._in = a["data-id"]
        if "ol-arrow" in c:
            self.arrows += 1

    def handle_data(self, d):
        if self._in:
            self.chips.append((self._in, d))
            self._in = None


def _outline(slug):
    graphs = _g()
    model = dm.build_diagram_model(dict(graphs[slug], slug=slug), {})
    p = _P()
    p.feed(dr.render_outline_html(model))
    return model, p


def test_267__one_card_per_band_arrows_between_no_lines():
    for slug in FEATURES:
        model, p = _outline(slug)
        assert p.cards == [l["id"] for l in dr._merge_start_layers(model["layers"])]   # #321: jobs join the first band
        assert p.arrows == len(p.cards) - 1
        html = dr.render_outline_html(model)
        assert "<svg" not in html and "<path" not in html and "<line" not in html


def test_267__every_item_present_modules_with_function_count():
    for slug in FEATURES:
        model, p = _outline(slug)
        got = dict(p.chips)
        for layer in model["layers"]:
            for it in layer["items"]:
                assert it["id"] in got, it["id"]
        for m in model["modules"]:
            n = len(m["functions"])
            note = "" if m["id"] in dr._traced_modules(model) else dr.NO_CALLER   # #321
            assert got[m["id"]] == f"{m['name']} · {n} function{'' if n == 1 else 's'}{note}"


def test_267__titles_numbered_with_icon_and_tint():
    model, _ = _outline("activity-sync-and-reconcile")
    html = dr.render_outline_html(model)
    for n, layer in enumerate(model["layers"], 1):
        assert dr._band_title(layer, n) in html
        tint, _ink, icon = dr.V6_BAND[layer["id"]]
        assert tint in html and icon in html


def test_267__map_and_trace_html_has_outline_without_js():
    graphs = _g()
    for slug in FEATURES:
        model = dm.build_diagram_model(dict(graphs[slug], slug=slug), mv._runtime_labels("perf-coach", None)[0])
        ids = {it["id"] for l in model["layers"] for it in l["items"]}
        for html in (mv.render_map_page("perf-coach", graphs, VAULT, only=slug),
                     tv.render_trace_feature("perf-coach", slug, graphs, VAULT)):
            p = _P()
            p.feed(html)
            if "data-trace-actions" in html:   # #329: one action at a time, steps listed in plain HTML
                assert 'class="ts-step"' in html and "<svg" in html
                continue
            assert ids <= {i for i, _ in p.chips}
            assert 'data-dg' in html and html.index("dg-outline") < html.index("<svg")


def test_267__toggle_and_phone_default_wired_in_assets():
    js = (ROOT / "site/assets/lookout.js").read_text()
    css = (ROOT / "site/assets/lookout.css").read_text()
    assert "Outline" in js and "localStorage" in js and "max-width: 600px" in js
    # svg hidden until JS reveals it; outline visible by default
    assert re.search(r"\.dg \.mp-diagram[^{]*\{\s*display:\s*none", css)
    assert re.search(r"\.dg\.dg-svg \.mp-diagram[^{]*\{\s*display:\s*block", css)
