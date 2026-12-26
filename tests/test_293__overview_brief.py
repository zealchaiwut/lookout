"""Issue #293 — Start here: a one-page brief. Recorded data only: no HTTP, GitHub or model calls."""
import datetime
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import findings  # noqa: E402
import llm  # noqa: E402
import overview_brief as ob  # noqa: E402
import project_discovery  # noqa: E402
import project_home as ph  # noqa: E402
import synthesize  # noqa: E402

TODAY = datetime.date(2026, 12, 24)
PRODUCT = ("# Product\n\nViral Radar is a personal tool that watches my feeds for trends.\n\n"
           "## Core User Flows\n\n1. **Collect** — pull posts.\n2. **Score** — rank them.\n3. **Review** — read the top.\n")
README = "# VR\n\nViral Radar helps creators and marketers grow audiences for their customers.\n"


def make(tmp_path, product=PRODUCT, readme=README, history=True, crawl=True):
    v = tmp_path / "vault"
    pd = v / "projects" / "vr"
    pd.mkdir(parents=True)
    local = tmp_path / "local"
    local.mkdir()
    if product is not None:
        (local / "PRODUCT.md").write_text(product)
    if readme is not None:
        (local / "README.md").write_text(readme)
    spec = pd / "spec"  # the collected spec pack: where findings and synthesize look without a targets file
    spec.mkdir()
    for name, text in (("PRODUCT.md", product), ("README.md", readme)):
        if text is not None:
            (spec / name).write_text(text)
    ty = tmp_path / "targets.yaml"
    ty.write_text(f"targets:\n  vr:\n    github: me/vr\n    local: {local}\n")
    if history:
        (pd / "history.json").write_text(json.dumps({"project": [
            {"title": "Added scoring", "date": "2026-12-20", "commit": "a"},
            {"title": "Old thing", "date": "2026-11-01", "commit": "b"}]}))
    if crawl:
        (pd / "screens").mkdir()
        (pd / "screens" / "crawl.json").write_text(json.dumps({"pages": [
            {"path": "/", "title": "Home", "how": "start page", "status": 200},
            {"path": "/settings", "title": "Settings", "how": "menu: Settings", "status": 200},
            {"path": "/gone", "title": "Gone", "how": "menu: Gone", "status": 404}]}))
        sd = pd / "screens" / "20261224T000000Z"
        sd.mkdir()
        (sd / "screens.json").write_text(json.dumps([
            {"route": "/", "viewport": "desktop", "screen": "desktop/home.png"}]))
    return v, ty


def test_293__product_md_is_authority_and_conflict_is_a_finding(tmp_path):
    v, ty = make(tmp_path)
    p = ob.purpose(v, "vr", ty)
    assert p["source"] == "PRODUCT.md" and "personal tool" in p["text"] and "creators" not in p["text"]
    assert p["conflict"]
    fs = findings.purpose_conflict_findings(v, "vr")
    assert fs and "disagree" in fs[0]["title"]


def test_293__readme_used_only_when_product_missing(tmp_path):
    v, ty = make(tmp_path, product=None)
    p = ob.purpose(v, "vr", ty)
    assert p["source"] == "README.md" and "creators" in p["text"] and not p["conflict"]


def test_293__same_purpose_on_every_page(tmp_path):
    v, ty = make(tmp_path)
    want = ob.purpose(v, "vr", ty)["text"]
    assert ph.description(v, "vr", ty)[0] == want
    assert project_discovery._one_liner(v / "projects" / "vr", "vr") == want
    assert synthesize._build_one_liner("vr", {}, {"description": "Other text."}, v / "projects" / "vr").find(
        want.split(".")[0][:30]) != -1
    import capability_card
    assert "personal tool" in capability_card._read_target_readme({"local": str(tmp_path / "local")})


def test_293__brief_has_all_parts_with_page_lines_and_screenshot_link(tmp_path, monkeypatch):
    monkeypatch.delenv(llm.ENV_ENABLE, raising=False)
    v, ty = make(tmp_path)
    h = ob.render_brief(v, "vr", ty, today=TODAY)
    for part in ("purpose", "loop", "pages", "changes"):
        assert f'data-ob="{part}"' in h
    assert "Collect" in h and "Score" in h and "Review" in h
    assert 'href="../projects/vr/screens/20261224T000000Z/desktop/home.png"' in h
    assert "Settings" in h and "Gone" not in h
    assert "Added scoring" in h or "1 change" in h
    assert "Old thing" not in h
    assert "data-ob-conflict" in h


def test_293__only_last_14_days(tmp_path):
    v, _ = make(tmp_path)
    ev = ob.recent_events(v, "vr", TODAY)
    assert [e["title"] for e in ev] == ["Added scoring"]


def test_293__plain_version_without_model(tmp_path, monkeypatch):
    monkeypatch.delenv(llm.ENV_ENABLE, raising=False)
    v, ty = make(tmp_path)
    h = ob.render_brief(v, "vr", ty, today=TODAY)
    assert "Plain version" in h and "Written by a model" not in h


def test_293__model_text_lists_sources_and_rewrites_only_on_change(tmp_path, monkeypatch):
    monkeypatch.setenv(llm.ENV_ENABLE, "1")
    calls = []

    def fake_ask(prompt, **kw):
        calls.append(prompt)
        return "Recorded model summary."
    monkeypatch.setattr(llm, "ask", fake_ask)
    v, ty = make(tmp_path)
    h = ob.render_brief(v, "vr", ty, today=TODAY)
    assert "Recorded model summary." in h and "Written by a model from: history.json" in h
    n = len(calls)
    assert n >= 1
    ob.render_brief(v, "vr", ty, today=TODAY)
    assert len(calls) == n  # sources unchanged: no rewrite
    hp = v / "projects" / "vr" / "history.json"
    d = json.loads(hp.read_text())
    d["project"].append({"title": "New feature", "date": "2026-12-23", "commit": "c"})
    hp.write_text(json.dumps(d))
    ob.render_brief(v, "vr", ty, today=TODAY)
    assert len(calls) > n  # a source changed: rewritten


def test_293__failed_model_call_falls_back(tmp_path, monkeypatch):
    monkeypatch.setenv(llm.ENV_ENABLE, "1")
    monkeypatch.setattr(llm, "ask", lambda *a, **k: "")
    v, ty = make(tmp_path)
    h = ob.render_brief(v, "vr", ty, today=TODAY)
    assert "Plain version" in h


def test_293__overview_page_contains_brief(tmp_path, monkeypatch):
    monkeypatch.delenv(llm.ENV_ENABLE, raising=False)
    v, ty = make(tmp_path)
    body = ph.render_body(v, "vr", None, ty)
    assert 'class="ob-brief"' not in body and "personal tool" in body  # #330: one description, no second brief
