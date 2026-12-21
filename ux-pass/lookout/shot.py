"""Usage: .venv/bin/python ux-pass/lookout/shot.py URL_PATH OUT_PNG WIDTH [--base URL] [--nojs]
WIDTH is 1440 or 390. Full-page screenshot. Default base http://127.0.0.1:9150."""
import sys
from playwright.sync_api import sync_playwright

EXE = "/Users/zeal-server/Library/Caches/ms-playwright/chromium_headless_shell-1255/chrome-headless-shell-mac-x64/chrome-headless-shell"
argv = sys.argv[1:]
base = "http://127.0.0.1:9150"
if "--base" in argv:
    i = argv.index("--base")
    base = argv[i + 1]
    del argv[i:i + 2]
nojs = "--nojs" in argv
args = [x for x in argv if x != "--nojs"]
path, out, width = args[0], args[1], int(args[2])
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=EXE)
    ctx = b.new_context(viewport={"width": width, "height": 900}, java_script_enabled=not nojs)
    pg = ctx.new_page()
    pg.goto(base + path, wait_until="load", timeout=30000)
    pg.wait_for_timeout(500)
    pg.screenshot(path=out, full_page=True)
    b.close()
