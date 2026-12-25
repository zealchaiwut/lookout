from pathlib import Path
import render_site
ROOT = Path(__file__).resolve().parent.parent


def _phone():
    css = render_site.SHELL_CSS
    return css[css.index("@media (max-width: 720px)"):]


def test_315__mask_only_applies_when_js_marks_strip():
    phone = _phone()
    for line in phone.splitlines():
        if "mask-image: linear-gradient" in line:
            break
    block = phone[phone.index("mask-image: linear-gradient") - 200:phone.index("mask-image: linear-gradient") + 120]
    assert ".shell-nav.has-more" in block
    # no unconditional mask on plain .shell-nav
    nav_rule = [l for l in phone.splitlines() if l.strip().startswith(".shell-nav {")][0]
    assert "mask" not in nav_rule


def test_315__js_sets_has_more():
    js = (ROOT / "site/assets/lookout.js").read_text()
    assert 'classList.add("has-more")' in js


def test_315__uat_shots_covers_390_without_js():
    src = (ROOT / "scripts/uat_shots.py").read_text()
    assert '(False,((1440,"nojs"),(390,"nojs390")))' in src.replace(" ", "")
