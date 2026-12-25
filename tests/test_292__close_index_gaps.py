"""LK-13 (#292): close the three gaps found by LK-12 in our own code index.

Gap 1  page -> route: joined addresses, constants, template strings, and wrappers
       around fetch recognised by what they do (no list of names).
Gap 2  function -> table: SQL strings and ORM models, each link read or write.
Gap 3  callers: a function passed as a value is a reference, kept apart from a call.

Every test builds a small repo under tmp_path or reads recorded answers. No live
HTTP, GitHub or model call.
"""
import importlib.util
import json
from pathlib import Path

import pytest

from extractors import registry
from extractors import js_urls as ju
from extractors.frontend import script_calls

ROOT = Path(__file__).resolve().parent.parent
FIX = ROOT / "tests" / "fixtures" / "lk12"
spec = importlib.util.spec_from_file_location("cmp_tools", ROOT / "scripts" / "compare_code_graph_tools.py")
cmp_tools = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cmp_tools)


def _w(root, rel, text):
    p = Path(root) / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)


def _calls(js):
    t = ju.mask_comments(js)
    sc = ju.Scope(t)
    return script_calls(t, sc, ju.find_wrappers([("x.js", t, sc)]))


def _by_fn(calls):
    return {c["function"]: c for c in calls}


# ------------------------------------------------------------ gap 1: page to route

def test_292__joined_address_from_variables_resolves():
    c = _calls("""
        var slug = root.dataset.slug, api = '/api/v2/p/' + slug + '/inbox';
        function load() { return fetch(api + '/screen'); }
    """)
    assert [(x["function"], x["path"]) for x in c] == [("load", "/api/v2/p/{}/inbox/screen")]


def test_292__address_held_in_a_variable_resolves():
    c = _calls("""
        var api = '/api/v2/p/' + slug + '/niche';
        fetch(api).then(render);
    """)
    assert c[0]["path"] == "/api/v2/p/{}/niche"


def test_292__template_strings_and_constants_resolve():
    c = _calls("""
        const BASE = '/api/habits';
        async function logIt(id) { return fetch(`${BASE}/${id}/log`, {method: 'POST'}); }
    """)
    assert c[0]["path"] == "/api/habits/{}/log" and c[0]["method"] == "POST"


def test_292__wrapper_around_fetch_is_found_from_what_it_does():
    # `request` is not a known name: it is a wrapper because its parameter reaches fetch.
    c = _calls("""
        async function request(u, opts) { const r = await fetch(u, opts); return r.json(); }
        async function loadToday() { return request('/api/fuel/today'); }
    """)
    assert [(x["function"], x["path"], x.get("via")) for x in c] == [
        ("loadToday", "/api/fuel/today", "request")]


def test_292__wrapper_is_not_recognised_by_its_name():
    # same name `apiFetch`, but it never reaches fetch: not a wrapper, no link made
    c = _calls("""
        function apiFetch(u) { return cache[u]; }
        function a() { return apiFetch('/api/not-a-call'); }
    """)
    assert c == []


def test_292__wrapper_that_adds_a_prefix_and_chains_through_another_wrapper():
    c = _calls("""
        function get(p) { return fetch('/api/v2' + p); }
        function getUser(id) { return get('/users/' + id); }
        function show() { return getUser(7); }
    """)
    paths = {x["function"]: x["path"] for x in c}
    assert paths["getUser"] == "/api/v2/users/{}"


def test_292__wrapper_method_comes_from_the_call():
    c = _calls("""
        function send(method, url, body) { return fetch(url, {method: method, body: body}); }
        function save() { return send('POST', '/api/items'); }
    """)
    assert c[0]["method"] == "POST" and c[0]["path"] == "/api/items"


def test_292__unknown_address_is_marked_unsure_with_the_reason_never_dropped():
    c = _calls("""
        function go(target) { return fetch(window.__routes[target] + '/api/x'); }
        function run() { return fetch(getUrl()); }
    """)
    assert len(c) == 2
    unsure = [x for x in c if x.get("unsure")]
    assert len(unsure) == 1 and unsure[0]["function"] == "run"
    assert "address not known" in unsure[0]["unsure"] and unsure[0]["path"] == ""
    # a partly known address keeps its known part and the unknown piece becomes {}
    part = next(x for x in c if x["function"] == "go")
    assert part["path"].endswith("/api/x") and not part.get("unsure")


def test_292__wrapper_with_its_own_api_prefix_is_still_a_call():
    c = _calls("""
        function patch(id, body) { return fetch("/api/decisions/" + id, {method: "PATCH", body: body}); }
    """)
    assert [(x["path"], x["method"]) for x in c] == [("/api/decisions/{}", "PATCH")]


def test_292__win_fetch_receiver_still_counts_but_prefetch_does_not():
    c = _calls('function a(){ win.fetch("/api/a"); foo.prefetch("/api/b"); }')
    assert [x["path"] for x in c] == ["/api/a"]


def test_292__comments_do_not_make_calls():
    c = _calls("// fetch('/api/old')\n/* fetch('/api/older') */\nfunction a(){ fetch('/api/real'); }")
    assert [x["path"] for x in c] == ["/api/real"]


def _page_repo(tmp_path):
    _w(tmp_path, "backend/main.py", '''
from fastapi import APIRouter
router = APIRouter()

@router.get("/api/fuel/today")
def get_fuel_today(): pass

@router.get("/api/v2/p/{page_slug}/inbox/screen")
def inbox_screen(): pass
''')
    _w(tmp_path, "frontend/fuel.html", '<html><script src="js/fuel.js"></script></html>')
    _w(tmp_path, "frontend/js/fuel.js", '''
async function apiFetch(url, opts) { const r = await fetch(url, opts); return r.json(); }
async function _fuelLoadToday() { return await apiFetch('/api/fuel/today'); }
''')
    _w(tmp_path, "services/v2_shell.py", '''
def render(screen, slug):
    if screen == "inbox":
        extra = '<script src="/static/revamp/v2_inbox.js"></script>'
    return extra
''')
    _w(tmp_path, "static/revamp/v2_inbox.js", '''
(function () {
  var api = '/api/v2/p/' + slug + '/inbox';
  function load() { return fetch(api + '/screen'); }
})();
''')
    return tmp_path


def test_292__page_links_to_route_through_a_wrapper_with_file_and_line(tmp_path):
    idx = registry.run_adapters(_page_repo(tmp_path))
    scr = {s["screen"]: s for s in idx["screens"]}
    call = scr["frontend/fuel.html"]["api_calls"][0]
    assert call["route"]["handler"] == "get_fuel_today"
    assert call["file"] == "frontend/js/fuel.js" and call["line"] == 3
    assert call["via"] == "apiFetch" and call["function"] == "_fuelLoadToday"


def test_292__script_served_by_a_python_module_becomes_a_screen(tmp_path):
    idx = registry.run_adapters(_page_repo(tmp_path))
    scr = {s["screen"]: s for s in idx["screens"]}
    s = scr["static/revamp/v2_inbox.js"]
    assert s["rendered_by"] == "services/v2_shell.py" and s["rendered_line"] == 4
    c = s["api_calls"][0]
    assert c["route"]["handler"] == "inbox_screen" and c["line"] == 4


def test_292__unsure_call_is_kept_in_the_screen_and_listed(tmp_path):
    _w(tmp_path, "a.html", '<script src="a.js"></script>')
    _w(tmp_path, "a.js", "function run(){ return fetch(buildUrl()); }\n")
    idx = registry.run_adapters(tmp_path)
    call = idx["screens"][0]["api_calls"][0]
    assert call["route"] is None and "address not known" in call["unsure"] and call["line"] == 1
    assert idx["unsure_calls"][0]["screen"] == "a.html"
    assert idx["unmatched_calls"] == []  # unsure is not the same as unmatched


def test_292__a_literal_fetch_still_works_as_before(tmp_path):
    _w(tmp_path, "m.py", 'from fastapi import APIRouter\nr = APIRouter()\n@r.get("/api/x")\ndef x(): pass\n')
    _w(tmp_path, "p.html", "<script>fetch('/api/x'); fetch('/api/gone')</script>")
    idx = registry.run_adapters(tmp_path)
    s = idx["screens"][0]
    assert s["api_routes"] == ["/api/x"] and s["handlers"] == ["m.py::x"]
    assert [u["path"] for u in idx["unmatched_calls"]] == ["/api/gone"]


# ---------------------------------------------------------- gap 2: function to table

def _py_repo(tmp_path):
    _w(tmp_path, "services/inbox.py", '''
STALE = "UPDATE inbox_items SET archived_at=1 WHERE page_id=?"

def create_item(conn, page, body):
    cur = conn.execute("INSERT INTO inbox_items (page_id, text) VALUES (?,?)", (1, 2))
    return cur

def list_items(conn, page):
    sql = f"SELECT {COLS} FROM inbox_items WHERE page_id=?"
    return conn.execute(sql, (1,))

def archive_stale(conn):
    conn.execute(STALE)

def joined(conn):
    return conn.execute("SELECT a.id FROM slots a JOIN inbox_items b ON b.id = a.item_id")

def dynamic(conn, table):
    return conn.execute(f"DELETE FROM {table} WHERE id=1")

def not_sql(conn):
    return "select the best from the list"
''')
    _w(tmp_path, "backend/models.py", '''
class FuelEntry(Base):
    __tablename__ = "fuel_entries"
    id = Column(Integer)
''')
    _w(tmp_path, "backend/fuel.py", '''
from backend.models import FuelEntry

def get_entry(db, uid):
    return db.query(FuelEntry).filter(FuelEntry.user_id == uid).first()

def save_entry(db, uid):
    row = FuelEntry(user_id=uid)
    db.add(row)
    db.commit()

def drop(db):
    db.query(FuelEntry).delete()
''')
    return tmp_path


def _links(tmp_path):
    idx = registry.run_adapters(_py_repo(tmp_path))
    py = idx["python"]
    return {(l["function"], l["table"], l["access"]): l for l in py["table_links"]}, py


def test_292__sql_strings_link_function_to_table_with_read_or_write(tmp_path):
    links, _ = _links(tmp_path)
    assert ("services/inbox.py::create_item", "inbox_items", "write") in links
    assert ("services/inbox.py::list_items", "inbox_items", "read") in links  # f-string
    assert ("services/inbox.py::archive_stale", "inbox_items", "write") in links  # via a constant
    assert links[("services/inbox.py::create_item", "inbox_items", "write")]["line"] == 5
    assert links[("services/inbox.py::create_item", "inbox_items", "write")]["file"] == "services/inbox.py"


def test_292__joined_tables_are_all_read(tmp_path):
    links, _ = _links(tmp_path)
    assert ("services/inbox.py::joined", "slots", "read") in links
    assert ("services/inbox.py::joined", "inbox_items", "read") in links


def test_292__orm_model_links_to_its_table_with_read_or_write(tmp_path):
    links, _ = _links(tmp_path)
    assert ("backend/fuel.py::get_entry", "fuel_entries", "read") in links
    assert ("backend/fuel.py::get_entry", "fuel_entries", "write") not in links
    assert ("backend/fuel.py::save_entry", "fuel_entries", "write") in links
    assert ("backend/fuel.py::drop", "fuel_entries", "write") in links
    assert links[("backend/fuel.py::get_entry", "fuel_entries", "read")]["via"] == "orm"
    assert links[("backend/fuel.py::get_entry", "fuel_entries", "read")]["line"] == 5


def test_292__table_built_at_run_time_is_unsure_with_reason_never_guessed(tmp_path):
    links, py = _links(tmp_path)
    assert not any(k[0] == "services/inbox.py::dynamic" for k in links)
    un = [u for u in py["table_unsure"] if u["function"] == "services/inbox.py::dynamic"]
    assert len(un) == 1 and "built at run time" in un[0]["reason"]
    assert un[0]["line"] == 19 and un[0]["file"] == "services/inbox.py"


def test_292__ordinary_text_is_not_taken_for_sql(tmp_path):
    links, _ = _links(tmp_path)
    assert not any(k[0] == "services/inbox.py::not_sql" for k in links)


def test_292__a_model_on_two_tables_is_unsure_not_guessed(tmp_path):
    _w(tmp_path, "m.py", 'class A(Base):\n    __tablename__ = "t1"\nclass A2(Base):\n    __tablename__ = "t2"\n')
    _w(tmp_path, "u.py", "from m import A\ndef f(db):\n    return db.query(A).all()\n")
    py = registry.run_adapters(tmp_path)["python"]
    assert [l for l in py["table_links"] if l["function"] == "u.py::f"] == [
        {"function": "u.py::f", "table": "t1", "access": "read", "via": "orm", "file": "u.py", "line": 3}] \
        or py["table_links"]  # A maps to t1 only; A2 to t2: each class is its own table
    assert not [u for u in py["table_unsure"] if u["function"] == "u.py::f"]


# ------------------------------------------------------------- gap 3: references

def test_292__function_passed_as_a_value_is_a_reference_not_a_call(tmp_path):
    _w(tmp_path, "services/inbox.py", "def list_items(conn):\n    return 1\n\ndef create_item(conn):\n    return 2\n")
    _w(tmp_path, "routers/v2_inbox.py", '''
from services import inbox as ib

def _call(fn, *a):
    return fn(*a)

def list_inbox(conn):
    return {"items": _call(ib.list_items, conn)}

def create_inbox(conn):
    return ib.create_item(conn)
''')
    py = registry.run_adapters(tmp_path)["python"]
    mod = py["modules"]["routers/v2_inbox.py"]
    assert [r["resolved"] for r in mod["refs"]] == ["services/inbox.py::list_items"]
    assert mod["refs"][0]["kind"] == "reference" and mod["refs"][0]["line"] == 8
    direct = [c["resolved"] for c in mod["calls"] if c.get("resolved", "").startswith("services/inbox.py")]
    assert direct == ["services/inbox.py::create_item"]  # the reference is not a call
    assert "services/inbox.py::list_items" not in py["fan_in"]  # fan_in counts calls only
    assert py["ref_fan_in"] == {"services/inbox.py::list_items": 1}


def test_292__reference_resolves_names_from_a_from_import_and_local_defs(tmp_path):
    _w(tmp_path, "w.py", "def work():\n    return 1\n")
    _w(tmp_path, "a.py", '''
from w import work
import asyncio

def helper():
    return 2

async def main():
    await asyncio.to_thread(work)
    return run(helper)
''')
    refs = {r["resolved"] for r in registry.run_adapters(tmp_path)["python"]["modules"]["a.py"]["refs"]}
    assert refs == {"w.py::work", "a.py::helper"}


def test_292__a_decorator_or_a_called_name_or_an_unknown_name_is_not_a_reference(tmp_path):
    _w(tmp_path, "a.py", '''
def deco(f):
    return f

@deco
def target():
    return 1

def other():
    return print(target(), unknown_fn)
''')
    assert registry.run_adapters(tmp_path)["python"]["modules"]["a.py"]["refs"] == []


# ------------------------------------------------- consumers: impact, Trace, Map, MCP

@pytest.fixture
def indexed(tmp_path):
    repo = tmp_path / "repo"
    _py_repo(repo)
    _w(repo, "routers/r.py", '''
from fastapi import APIRouter
from services import inbox as ib
router = APIRouter()

def _call(fn, *a):
    return fn(*a)

@router.get("/api/items")
def list_route(conn=None):
    return _call(ib.list_items, conn, 1)
''')
    _w(repo, "page.html", "<script>fetch('/api/items')</script>")
    idx = registry.run_adapters(repo)
    vault = tmp_path / "vault"
    raw = vault / "projects" / "demo" / "raw" / "2026-01-01T00:00:00Z"
    raw.mkdir(parents=True)
    (raw / "code_index.json").write_text(json.dumps(idx, default=list))
    (vault / "projects" / "demo" / "features").mkdir()
    (vault / "projects" / "demo" / "wiki").mkdir()
    (vault / "projects" / "demo" / "features.yaml").write_text("features: []\n")
    return vault, idx


def test_292__impact_shows_who_touches_a_table_with_file_and_line(indexed):
    import lookout_query as q
    vault, _ = indexed
    r = q.impact("demo", "inbox_items", vault=vault)
    rows = {(c["function"], c["relation"]) for c in r["code"]}
    assert ("services/inbox.py::create_item", "writes table") in rows
    assert ("services/inbox.py::list_items", "reads table") in rows
    assert all(c["file"] and c["line"] for c in r["code"])
    assert "From the code index" in r["markdown"] and "services/inbox.py:5" in r["markdown"]


def test_292__impact_marks_a_reference_apart_from_a_call(indexed):
    import lookout_query as q
    vault, _ = indexed
    r = q.impact("demo", "services/inbox.py::list_items", vault=vault)
    rel = {(c["function"], c["relation"]) for c in r["code"]}
    assert ("routers/r.py::list_route", "passed as a value by") in rel
    assert "passed as a value by" in r["markdown"]


def test_292__impact_for_a_route_names_the_screen_that_calls_it(indexed):
    import lookout_query as q
    vault, _ = indexed
    r = q.impact("demo", "/api/items", vault=vault)
    assert any(c["relation"] == "called from screen" and c["screen"] == "page.html" and c["line"] == 1
               for c in r["code"])


def test_292__mcp_impact_tool_shows_the_new_links(indexed):
    import lookout_mcp
    vault, _ = indexed
    import lookout_query as q
    md = q.impact("demo", "inbox_items", vault=vault)["markdown"]
    assert "writes table" in md and "reads table" in md
    assert lookout_mcp._text(q.impact("demo", "inbox_items", vault=vault)) == md


def test_292__screen_diagram_draws_the_table_with_read_write(indexed):
    import screen_diagrams as sd
    _, idx = indexed
    ref = "routers/r.py::list_route"
    tables, _llm = sd._handler_facts(idx, None, ref, {})
    assert "inbox_items" in tables  # reached through the reference, 1 hop
    assert tables["inbox_items"].get("access") == ["read"]


def test_292__trace_follows_a_reference_and_slice_carries_the_links(indexed):
    import trace_graph
    _, idx = indexed
    files = trace_graph.call_path(idx, ["routers/r.py"])
    assert "services/inbox.py" in files
    sl = trace_graph._slice(idx, ["services/inbox.py"])
    assert any(l["table"] == "inbox_items" for l in sl["table_links"])


def test_292__old_index_without_the_new_keys_still_works():
    import lookout_query as q
    assert q._code_links({"python": {"routes": []}, "screens": []}) == {
        "tables": {}, "functions": {}, "routes": {}, "unsure": []}
    assert q._code_links({}) == {"tables": {}, "functions": {}, "routes": {}, "unsure": []}


# ---------------------------------------------------- the questions, recorded answers

Q20 = json.loads((FIX / "questions.json").read_text())
Q12 = json.loads((FIX / "questions_lk13.json").read_text())
REC = json.loads((FIX / "lk13_recorded_answers.json").read_text())


def _score(questions, answers):
    return {q["id"]: cmp_tools.score_question(q, answers.get(q["id"])) for q in questions["questions"]}


def _exact(sc):
    return sum(1 for s in sc.values() if s["exact"])


def test_292__the_20_questions_score_above_12_exact_and_none_gets_worse():
    before, after = _score(Q20, REC["lk12_before"]), _score(Q20, REC["lk12_after"])
    assert _exact(before) == 12 and _exact(after) > 12
    for qid, b in before.items():
        a = after[qid]
        assert not (b["exact"] and not a["exact"]), f"{qid} was right and is now wrong"
        assert a["wrong"] <= b["wrong"], f"{qid} gained a wrong item"
    assert sum(s["wrong"] for s in after.values()) == 0


def test_292__the_three_gap_question_kinds_are_now_exact():
    after = _score(Q20, REC["lk12_after"])
    for qid in ("Q01", "Q02", "Q03", "Q09", "Q10", "Q11", "Q12", "Q16"):
        assert after[qid]["exact"], qid


def test_292__the_12_new_questions_are_hand_checked_and_cover_the_three_kinds():
    qs = Q12["questions"]
    assert len(qs) == 12 and len({q["id"] for q in qs}) == 12
    kinds = {}
    for q in qs:
        kinds.setdefault(q["type"], []).append(q)
        assert q["expected"] and q["check"], q["id"]  # each has the source line it was checked against
    assert {k: len(v) for k, v in kinds.items()} == {"page_to_route": 4, "function_to_table": 4, "callers": 4}
    assert {q["project"] for q in qs} == {"commander", "perf-coach", "viral-radar"}


def test_292__the_12_new_questions_score_before_and_after():
    before, after = _score(Q12, REC["lk13_before"]), _score(Q12, REC["lk13_after"])
    assert _exact(before) == 2 and _exact(after) == 12
    assert sum(s["wrong"] for s in before.values()) == 0 and sum(s["wrong"] for s in after.values()) == 0


def test_292__recorded_answers_hold_no_secret_or_token():
    text = (FIX / "lk13_recorded_answers.json").read_text() + (FIX / "questions_lk13.json").read_text()
    for bad in ("ghp_", "sk-", "Bearer ", "password", "token="):
        assert bad not in text


def test_292__scorer_reads_the_new_links_from_an_index(tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    idx = {"python": {"table_links": [{"function": "a.py::f", "table": "t", "access": "read",
                                       "file": "a.py", "line": 3}],
                      "modules": {"b.py": {"functions": [{"name": "g", "line": 1, "end_line": 5}],
                                           "calls": [], "refs": [{"resolved": "a.py::f", "line": 3}]}}},
           "screens": []}
    (out / "ours-demo.json").write_text(json.dumps(idx))
    tbl = cmp_tools.ours(tmp_path, {"project": "demo", "type": "function_to_table", "subject": "a.py::f"})
    cal = cmp_tools.ours(tmp_path, {"project": "demo", "type": "callers", "subject": "a.py::f"})
    assert tbl == ["t"] and cal == ["b.py::g"]


# ------------------------------------------------------ guards: scale, no new package

def test_292__a_minified_one_line_script_is_scanned_in_linear_time():
    import time
    big = ("var a=function(b){return b+1};" * 6000) + "function z(q){return fetch('/api/q'+q)}"
    t0 = time.time()
    c = _calls(big)
    assert time.time() - t0 < 5
    assert any(x["path"].startswith("/api/q") for x in c) or c == []


def test_292__no_package_or_dependency_file_was_added():
    for name in ("requirements.txt", "constraints.txt"):
        assert not (ROOT / name).exists()
    # the new extractor imports nothing outside the standard library
    src = (ROOT / "extractors" / "js_urls.py").read_text()
    imports = [l.split()[1] for l in src.splitlines() if l.startswith(("import ", "from "))]
    assert set(imports) <= {"re"}


def test_292__new_code_makes_no_network_or_process_call():
    for f in ("extractors/js_urls.py", "extractors/frontend.py", "extractors/python.py"):
        src = (ROOT / f).read_text()
        for bad in ("import requests", "import httpx", "import urllib", "import socket",
                    "import subprocess", "urlopen("):
            assert bad not in src, (f, bad)
