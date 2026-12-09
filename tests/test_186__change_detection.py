import datetime as dt
import io
import json
import sys
from pathlib import Path

import yaml
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent.parent))
import capture  # noqa: E402

INDEX = {"screens": [{"screen": "frontend/pages/home.html"}]}


def _yaml(tmp_path, **extra):
    uat = {"base_url": "http://localhost:3000", "routes": "auto",
           "pages_root": "frontend/pages", **extra}
    p = tmp_path / "targets.yaml"
    p.write_text(yaml.safe_dump({"targets": {"perf-coach": {"uat": uat}}}))
    return p


def png(box=None, size=(100, 100)):
    im = Image.new("RGB", size, "white")
    if box:
        im.paste((255, 0, 0), box)
    b = io.BytesIO()
    im.save(b, "PNG")
    return b.getvalue()


def run(tmp_path, n, data, **extra):
    now = dt.datetime(2026, 1, 1, tzinfo=dt.timezone.utc) + dt.timedelta(hours=n)
    return capture.capture("perf-coach", tmp_path, _yaml(tmp_path, **extra),
                           lambda u, w, h: data, INDEX, now=now)[1]


def test_186__unchanged_not_marked(tmp_path):
    run(tmp_path, 0, png())
    es = run(tmp_path, 1, png())
    assert all(e["changed"] is False and e["bbox"] is None for e in es)


def test_186__first_capture_not_changed(tmp_path):
    assert all(e["changed"] is False and e["previous"] is None for e in run(tmp_path, 0, png()))


def test_186__change_has_bbox_and_commits(tmp_path):
    pd = tmp_path / "projects" / "perf-coach"
    pd.mkdir(parents=True)
    (pd / "history.json").write_text(json.dumps({"project": [
        {"commit": "aaa", "title": "in", "timestamp": "2026-01-01T00:30:00+00:00", "issues": [1], "pr": None},
        {"commit": "bbb", "title": "out", "timestamp": "2026-01-01T05:00:00+00:00", "issues": [], "pr": None}]}))
    run(tmp_path, 0, png())
    es = run(tmp_path, 1, png((10, 20, 50, 60)))  # 40x40 = 16%
    e = es[0]
    assert e["changed"] is True and e["bbox"] == [10, 20, 50, 60]
    assert [c["commit"] for c in e["commits"]] == ["aaa"]
    saved = json.loads((tmp_path / "projects/perf-coach/screens/2026-01-01T01-00-00Z/screens.json").read_text())
    assert saved[0]["bbox"] == [10, 20, 50, 60]


def test_186__threshold_configurable(tmp_path):
    run(tmp_path, 0, png())
    small = png((0, 0, 4, 4))  # 25 px = 0.25%
    assert run(tmp_path, 1, small)[0]["changed"] is False
    run(tmp_path, 2, png())
    assert run(tmp_path, 3, small, change_threshold_pct=0.1)[0]["changed"] is True


def test_186__prune_keeps_10_per_route(tmp_path):
    for n in range(13):
        run(tmp_path, n, png())
    pngs = list((tmp_path / "projects/perf-coach/screens").rglob("*.png"))
    per = {}
    for f in pngs:
        per.setdefault(f.parent.name, []).append(f)
    assert all(len(v) == 10 for v in per.values()) and set(per) == {"desktop", "phone"}
    old = tmp_path / "projects/perf-coach/screens/2026-01-01T00-00-00Z"
    assert not list(old.rglob("*.png"))
    assert (tmp_path / "projects/perf-coach/screens/2026-01-01T12-00-00Z/desktop").is_dir()
