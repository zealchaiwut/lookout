"""Issue #329 — Trace follows one action at a time (no LLM, no HTTP)."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import map_view  # noqa: E402
import trace_view as tv  # noqa: E402

VAULT = ROOT / "vault"
GRAPHS = map_view.load_graphs(VAULT, "perf-coach")


def _html(slug="week-board"):
    return tv.render_trace_feature("perf-coach", slug, GRAPHS, VAULT)


def _first_svg(h):
    return re.search(r'<figure class="trace-diagram".*?</figure>', h, re.S).group(0)


def test_329__layout_picker_steps_diagram_panel_in_order():
    h = _html()
    assert "What did you do in the app?" in h
    assert h.index('data-ref="trace.steps"') < h.index('data-ref="trace.viewer"') < h.index('aria-label="Selected step"')
    assert 'data-action-pick' in h and "data-step-prev" in h and "data-step-next" in h
    assert "Previous step" in h and "Next step" in h


def test_329__every_step_number_appears_once_on_the_diagram():
    h = _html()
    first = re.search(r'data-action-steps="0".*?</ol>', h, re.S).group(0)
    steps = [int(x) for x in re.findall(r'class="ts-step" data-step="(\d+)"', first)]
    assert len(steps) >= 2 and steps == list(range(1, len(steps) + 1))
    badges = [int(x) for x in re.findall(r'class="step-badge" data-step="(\d+)"', _first_svg(h))]
    assert sorted(badges) == steps


def test_329__every_action_diagram_numbers_match_its_steps():
    h = _html()
    tpl = {i: t for i, t in re.findall(r'<template data-action-diagram="(\d+)">(.*?)</template>', h, re.S)}
    assert len(tpl) >= 3
    for i, svg in tpl.items():
        lst = re.search(rf'data-action-steps="{i}".*?</ol>', h, re.S).group(0)
        steps = sorted(int(x) for x in re.findall(r'class="ts-step" data-step="(\d+)"', lst))
        assert sorted(int(x) for x in re.findall(r'class="step-badge" data-step="(\d+)"', svg)) == steps


def test_329__next_walks_from_first_to_last_step_panel():
    h = _html()
    n = len(re.findall(r'data-action-panel="0" data-step-panel="\d+"', h))
    first = re.search(r'data-action-steps="0".*?</ol>', h, re.S).group(0)
    assert n == len(re.findall(r'class="ts-step"', first)) >= 2
    assert f"Step 1 of {n}" in h and f"Step {n} of {n}" in h


def test_329__unused_boxes_greyed_and_extra_functions_collapse():
    svg = _first_svg(_html())
    assert 'class="shape dim ' in svg
    assert re.search(r"\+ \d+ more", svg)


def test_329__no_call_tree_copy_steps_kept():
    h = _html()
    assert "trace-tree" not in h and "Call tree" not in h and "data-tree-node" not in h
    assert "Copy steps as text" in h and "data-copy-steps" in h
    src = re.search(r'id="trace-copy-week-board-0"[^>]*>(.*?)</textarea>', h, re.S).group(1)
    lines = src.split("\n")
    assert re.match(r"1\. ", lines[1]) and re.match(r"2\. ", lines[2])


def test_329__steps_are_in_the_page_without_js_and_phone_button_is_js_only():
    h = _html()
    assert 'class="ts-step"' in h and "<noscript" not in h
    js = (ROOT / "site/assets/lookout.js").read_text()
    assert "Show the diagram" in js and "innerHTML" not in js
    assert "Show the diagram" not in h


def test_329__box_click_and_step_click_wired_in_script():
    js = (ROOT / "site/assets/lookout.js").read_text()
    assert "data-trace-actions" in js and ".step-badge" in js and "setStep" in js


def test_329__feature_without_actions_still_shows_diagram():
    h = _html("coach-week-import")
    assert "<svg" in h
