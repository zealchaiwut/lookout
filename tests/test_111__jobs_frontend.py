"""Jobs + frontend adapters and the screens map (fixtures, no network)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from extractors import registry
from extractors.frontend import FrontendAdapter, fetch_calls


def _w(root, rel, text):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)


def _repo(tmp_path):
    _w(tmp_path, "backend/main.py", '''
from fastapi import FastAPI, APIRouter
app = FastAPI()
router = APIRouter()

@app.get("/api/training/month")
def month(): return 1

@router.get("/api/weekly-rollup")
def rollup(): return 1

@router.get("/api/training-log")
def log(): return 1

@router.get("/api/runs/{run_id}")
def run(run_id): return 1
''')
    _w(tmp_path, "backend/worker.py",
       "def main():\n    pass\n")
    _w(tmp_path, "backend/sched.py", '''
from apscheduler.schedulers.background import BackgroundScheduler
from backend.worker import main
sched = BackgroundScheduler()
sched.add_job(main, "interval", minutes=5)
''')
    _w(tmp_path, "ops/com.x.worker.plist", '''<?xml version="1.0"?>
<plist version="1.0"><dict>
<key>Label</key><string>com.x.worker</string>
<key>ProgramArguments</key><array><string>/usr/bin/python3</string>
<string>/opt/app/backend/worker.py</string></array>
<key>StartInterval</key><integer>600</integer>
</dict></plist>''')
    _w(tmp_path, "ops/crontab", "# c\n0 3 * * * python backend/worker.py --nightly\n")
    _w(tmp_path, "pyproject.toml",
       '[project.scripts]\nworker = "backend.worker:main"\n')
    _w(tmp_path, "frontend/training-log.html", '''<html><body>
<script src="js/log.js"></script>
<script>async function inline(){ await fetch('/api/nope'); }</script>
</body></html>''')
    _w(tmp_path, "frontend/js/log.js", '''
async function loadMonth() { const r = await fetch(`/api/training/month?m=${m}`); }
const loadRollup = async () => { return fetch("/api/weekly-rollup"); };
function loadLog() { return fetch('/api/training-log', {method: 'GET'}); }
function loadRun(id) { return fetch(`/api/runs/${id}`); }
''')
    return tmp_path


def test_111__screens_join(tmp_path):
    idx = registry.run_adapters(_repo(tmp_path))
    scr = {s["screen"]: s for s in idx["screens"]}
    s = scr["frontend/training-log.html"]
    assert s["scripts"] == ["frontend/js/log.js"]
    for r in ("/api/training/month", "/api/weekly-rollup", "/api/training-log"):
        assert r in s["api_routes"]
    assert "backend/main.py::month" in s["handlers"]
    by_fn = {c["function"]: c for c in s["api_calls"]}
    assert by_fn["loadRollup"]["route"]["handler"] == "rollup"
    assert by_fn["loadRun"]["route"]["path"] == "/api/runs/{run_id}"


def test_111__unmatched_not_dropped(tmp_path):
    idx = registry.run_adapters(_repo(tmp_path))
    um = idx["unmatched_calls"]
    assert [u["path"] for u in um] == ["/api/nope"]
    assert um[0]["function"] == "inline"
    assert um[0]["screen"] == "frontend/training-log.html"


def test_111__jobs_found(tmp_path):
    idx = registry.run_adapters(_repo(tmp_path))
    jobs = {j["kind"]: j for j in idx["jobs"]}
    assert jobs["launchd"]["target"] == "backend/worker.py::main"
    assert jobs["launchd"]["schedule"] == 600
    assert jobs["cron"]["target"] == "backend/worker.py::main"
    assert jobs["cron"]["schedule"] == "0 3 * * *"
    assert jobs["scheduler"]["target"] == "backend/sched.py::main"
    assert jobs["cli"]["target"] == "backend/worker.py::main"
    assert idx["adapter_errors"] == []


def test_111__fetch_method_and_function():
    calls = fetch_calls("function save(){ fetch('/api/x', {method: 'POST'}) }")
    assert calls[0]["method"] == "POST" and calls[0]["function"] == "save"


def test_111__no_html_not_detected(tmp_path):
    _w(tmp_path, "a.py", "x=1\n")
    assert not FrontendAdapter().detect(tmp_path)
