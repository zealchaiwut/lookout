"""Build a populated Screens page fixture (read-only use of screens_page.build) under ux-pass/lookout/screens/fixture/.
Run: .venv/bin/python ux-pass/lookout/screens/fixture.py
Serve: .venv/bin/python -m http.server 9160 --directory ux-pass/lookout/screens/fixture
"""
import json, re, sys
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
import screens_page  # noqa: E402

HERE = Path(__file__).resolve().parent
V = HERE / "fixture-vault2"
OUT = HERE / "fixture"
P = "perf-coach"
old, new = "2026-11-30T02-30-00Z", "2026-12-07T12-29-00Z"


def png(path, size, shade, bar=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    im = Image.new("RGB", size, (shade,) * 3)
    d = ImageDraw.Draw(im)
    for i in range(0, size[1], 60):
        d.rectangle([20, i + 10, size[0] - 20, i + 40], fill=(shade - 25,) * 3)
    if bar:
        d.rectangle(bar, fill=(200, 120, 90))
    im.save(path)


routes = ["/training/log", "/training/plan", "/training/performance", "/", "/body", "/plans/{plan_id}"]
ents = []
for stamp in (old, new):
    entries = []
    for r in routes:
        for vp, sz in (("desktop", (1280, 800)), ("phone", (390, 844))):
            if r == "/plans/{plan_id}":
                entries.append({"route": r, "viewport": vp, "screen": None, "reason": "missing sample plan_id"})
                continue
            rel = f"{vp}/{r.strip('/').replace('/', '_') or 'index'}.png"
            png(V / "projects" / P / "screens" / stamp / rel, sz, 235 if stamp == old else 228, (200, 300, 900, 360) if stamp == new else None)
            e = {"route": r, "viewport": vp, "screen": rel}
            if stamp == new and r.startswith("/training/") and r != "/training/performance":
                e.update(changed=True, previous=old, bbox=[200, 300, 900, 360],
                         commits=[{"commit": "37dc766abc", "title": "log: add row"}])
            entries.append(e)
    d = V / "projects" / P / "screens" / stamp
    d.mkdir(parents=True, exist_ok=True)
    (d / "screens.json").write_text(json.dumps(entries))
# vault layout used by latest_capture is vault/projects/<p>/screens
OUT.mkdir(exist_ok=True)
body = screens_page.build(V, P, OUT, targets_yaml=None)
page = (ROOT / "site" / P / "screens" / "index.html").read_text()
page = re.sub(r"(href|src)=\"\.\./\.\./(assets|style\.css)", r'\1="http://127.0.0.1:9163/\2', page)
page = re.sub(r'(<main class="content"><div class="inner">).*?(</div></main>)',
              lambda m: m.group(1) + '<div class="crumb">screens</div>' + body + m.group(2), page, flags=re.S)
(OUT / "index.html").write_text(page)
print("ok", len(body))
