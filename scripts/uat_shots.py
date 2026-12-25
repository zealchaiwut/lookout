import sys, os
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
site, out = sys.argv[1], sys.argv[2]
v="149.0.7827.155"; c=os.path.expanduser("~/.cache/selenium")
pages={"main":"crux/index.html","features":"features/index.html","screens":"screens/index.html","wiki":"index.html","diagrams":"diagrams/index.html","map":"map/index.html","trace":"trace/index.html","findings":"findings/index.html","resync":"resync.html"}
def drv(js=True):
    o=Options(); o.binary_location=f"{c}/chrome/mac-x64/{v}/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing"
    o.add_argument("--headless=new")
    if not js: o.add_experimental_option("prefs",{"profile.managed_default_content_settings.javascript":2})
    return webdriver.Chrome(service=Service(f"{c}/chromedriver/mac-x64/{v}/chromedriver"),options=o)
os.makedirs(out,exist_ok=True)
for js,sizes in ((True,((1440,"1440"),(390,"390"))),(False,((1440,"nojs"),(390,"nojs390")))):
    d=drv(js)
    for w,tag in sizes:
        d.set_window_size(w,844 if w==390 else 900)
        for n,p in pages.items():
            d.get("file://"+os.path.abspath(os.path.join(site,p)))
            h=d.execute_script("return document.documentElement.scrollHeight") if js else 2000
            d.set_window_size(w,min(max(h,844 if w==390 else 900),6000))
            d.save_screenshot(f"{out}/{n}-{tag}.png")
    d.quit()
