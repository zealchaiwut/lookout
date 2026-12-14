from playwright.sync_api import sync_playwright
EXE = "/Users/zeal-server/Library/Caches/ms-playwright/chromium_headless_shell-1255/chrome-headless-shell-mac-x64/chrome-headless-shell"
JS = """() => {
  const r = {};
  document.querySelectorAll('.step-meta a,.step-meta code,.wiki-links a').forEach(e => {
    const cs = getComputedStyle(e);
    const k = e.className + '|' + Math.round(e.getBoundingClientRect().height) + '|' + cs.display + '|' + cs.minHeight;
    r[k] = (r[k] || 0) + 1;
  });
  return r;
}"""
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=EXE)
    for w in (1440, 390):
        pg = b.new_page(viewport={"width": w, "height": 900})
        pg.goto("http://127.0.0.1:9164/perf-coach/wiki/race-finish-estimate.html")
        print(w, pg.evaluate(JS))
