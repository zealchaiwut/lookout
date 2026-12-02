"""Python adapter (ast only): routes, models, constants, calls, fan-in, LLM sites."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from extractors import registry
from extractors.python import PythonAdapter


def _w(root, rel, text):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)


def _repo(tmp_path):
    _w(tmp_path, "backend/services/race.py",
       "def estimate_race_finish(x):\n    return x\n\ndef helper():\n    return estimate_race_finish(1)\n")
    for i in range(4):
        _w(tmp_path, f"backend/services/user{i}.py",
           "from backend.services.race import estimate_race_finish\n"
           "def f():\n    return estimate_race_finish(2)\n")
    _w(tmp_path, "backend/services/viamod.py",
       "from backend.services import race\n"
       "def g():\n    return race.estimate_race_finish(3)\n")
    _w(tmp_path, "tests/test_race.py",
       "from backend.services.race import estimate_race_finish\n"
       "def test_x():\n    estimate_race_finish(1)\n")
    _w(tmp_path, "backend/main.py", '''
import os
import sqlalchemy
from dotenv import load_dotenv
from fastapi import FastAPI, APIRouter
from backend.services.race import estimate_race_finish
app = FastAPI()
router = APIRouter()
MODEL_NAME = "gpt-x"
LIMIT = 5

@app.get("/api/training/month")
def month():
    load_dotenv()
    sqlalchemy.create_engine("x")
    return estimate_race_finish(1)

@router.get("/api/weekly-rollup")
async def rollup():
    return 1

@router.post("/api/races/{race_id}/readiness")
def readiness(race_id):
    return 1
''')
    _w(tmp_path, "backend/models.py", '''
from sqlalchemy import Column, Integer, String
class Race(Base):
    __tablename__ = "races"
    id = Column(Integer, primary_key=True)
    name = Column(String)
class Plain:
    x = 1
''')
    _w(tmp_path, "backend/services/coach_week_photo.py", '''
import anthropic
def run():
    c = anthropic.Anthropic()
    return c.messages.create(model="claude-x", messages=[])
def run2():
    return anthropic.Anthropic().messages.create(model="claude-y")
def wrapped():
    return complete_structured("p", model="m1")
''')
    _w(tmp_path, "broken.py", "def (:\n")
    return tmp_path


def _idx(tmp_path):
    return PythonAdapter().extract(_repo(tmp_path))["python"]


def test_routes_from_app_and_router(tmp_path):
    r = {x["path"]: x for x in _idx(tmp_path)["routes"]}
    assert r["/api/training/month"]["handler"] == "month"
    assert r["/api/training/month"]["method"] == "GET"
    assert r["/api/training/month"]["file"] == "backend/main.py"
    assert r["/api/training/month"]["line"] > 0
    assert r["/api/weekly-rollup"]["handler"] == "rollup"
    assert r["/api/races/{race_id}/readiness"]["method"] == "POST"


def test_models_constants(tmp_path):
    i = _idx(tmp_path)
    assert i["models"] == [{"class": "Race", "table": "races",
                            "columns": ["id", "name"],
                            "file": "backend/models.py", "line": 3}]
    c = {x["name"]: x for x in i["constants"] if x["file"] == "backend/main.py"}
    assert c["MODEL_NAME"]["value"] == "gpt-x" and c["LIMIT"]["value"] == 5
    assert c["LIMIT"]["line"] > 0


def test_fan_in_counts_distinct_non_test_modules(tmp_path):
    i = _idx(tmp_path)
    # caller modules: main, user0-3, viamod = 6 (race.py itself and tests excluded)
    assert i["fan_in"]["backend/services/race.py::estimate_race_finish"] == 6
    fns = {f["name"]: f for f in i["modules"]["backend/services/race.py"]["functions"]}
    assert fns["estimate_race_finish"]["fan_in"] == 6
    assert fns["estimate_race_finish"]["end_line"] >= fns["estimate_race_finish"]["line"]


def test_llm_call_sites(tmp_path):
    sites = [s for s in _idx(tmp_path)["llm_call_sites"]
             if s["file"] == "backend/services/coach_week_photo.py"]
    assert sites
    models = {s["model"] for s in sites}
    assert {"claude-y", "m1"} <= models
    assert any(s["kind"] == "wrapper" for s in sites)


def test_external_calls_never_unresolved(tmp_path):
    i = _idx(tmp_path)
    calls = i["modules"]["backend/main.py"]["calls"]
    ext = {c["external"] for c in calls if "external" in c}
    assert {"sqlalchemy", "dotenv"} <= ext
    assert not any("unresolved" in c for c in calls)
    assert all(("resolved" in c) or ("external" in c) for c in calls)


def test_registered_and_syntax_errors_skipped(tmp_path):
    idx = registry.run_adapters(_repo(tmp_path))
    assert "python" in idx["adapters_used"] and not idx["adapter_errors"]
    assert "broken.py" not in idx["python"]["modules"]


def test_detect_false_without_python(tmp_path):
    _w(tmp_path, "a.js", "x")
    assert not PythonAdapter().detect(tmp_path)
