import json
from datetime import date
from pathlib import Path

import pytest
import yaml

import project_home
import state_checks
import synthesize

REC = json.loads((Path(__file__).parent / "fixtures" / "state_checks_recorded.json").read_text())
SECRET = "s3cr3t-value-xyz"


def fetcher(url):
    r = REC["routes"].get(url)
    return (r[0], r[1]) if r else (None, None)


def make_yaml(tmp_path, checks, settings=("VR_AUTH_PASSWORD",), commit=True):
    state = {"settings": list(settings), "checks": checks}
    if commit:
        state["deployed_commit"] = {"url": "/api/health", "field": "commit"}
    d = {"production_ports": [8000], "targets": {"vr": {"uat": {
        "base_url": "http://localhost:8642", "start_page": "/",
        "login": {"account": "lookout-capture", "password_env": "VR_AUTH_PASSWORD"}}, "state": state}}}
    p = tmp_path / "targets.yaml"
    p.write_text(yaml.safe_dump(d))
    return p


def run(tmp_path, checks, env=None, **kw):
    y = make_yaml(tmp_path, checks, **kw)
    return state_checks.run_checks("vr", y, fetcher=fetcher, env=env or {}, today=date(2026, 12, 24),
                                   develop_commit=REC["develop"], prober=lambda u: True)


def test_targets_yaml_lists_checks_with_url_field_label_limit():
    d = yaml.safe_load((Path(__file__).parents[1] / "targets.yaml").read_text())
    checks = d["targets"]["viral-radar"]["state"]["checks"]
    assert {"url", "field", "label", "limit"} <= set(checks[0])
    for t in ("viral-radar", "perf-coach", "commander"):
        assert d["targets"][t]["state"]["checks"]


def test_data_age_missing_settings_commit_and_counts(tmp_path):
    s = run(tmp_path, [
        {"url": "/api/health", "field": "last_scrape", "label": "Data age", "kind": "date", "limit": 7},
        {"url": "/api/v2/nav-counts", "field": "accounts", "label": "Accounts", "limit": 1}])
    assert s["checks"][0]["age_days"] == 105 and not s["checks"][0]["ok"]
    assert not s["checks"][1]["ok"] and s["checks"][1]["value"] == 0
    assert s["missing_settings"] == ["VR_AUTH_PASSWORD"]
    assert s["deployed"]["behind"] and s["deployed"]["commit"] == "aaaaaaa"
    assert s["ok"] is False


def test_unknown_route_is_a_failed_check(tmp_path):
    s = run(tmp_path, [{"url": "/api/gone", "field": "x", "label": "Gone"}], env={"VR_AUTH_PASSWORD": "x"}, commit=False)
    assert not s["checks"][0]["ok"] and "404" in s["checks"][0]["note"]


def test_all_good_is_ok(tmp_path):
    s = run(tmp_path, [{"url": "/api/v2/nav-counts", "field": "posts", "label": "Posts", "limit": 1}],
            env={"VR_AUTH_PASSWORD": "x"}, commit=False)
    assert s["ok"] is True


def test_not_running(tmp_path):
    y = make_yaml(tmp_path, [])
    s = state_checks.run_checks("vr", y, fetcher=fetcher, env={}, prober=lambda u: False)
    assert s["running"] is False and s["ok"] is False


def test_secret_value_never_stored_or_rendered(tmp_path):
    s = run(tmp_path, [], env={"VR_AUTH_PASSWORD": SECRET}, commit=False)
    assert s["missing_settings"] == []
    state_checks.save(tmp_path / "vault", s)
    assert SECRET not in (tmp_path / "vault/projects/vr/state-checks.json").read_text()
    assert SECRET not in state_checks.render(tmp_path / "vault", "vr")


def test_overview_shows_current_state(tmp_path):
    s = run(tmp_path, [{"url": "/api/health", "field": "last_scrape", "label": "Data age", "kind": "date", "limit": 7}])
    state_checks.save(tmp_path / "vault", s)
    h = project_home.render_body(tmp_path / "vault", "vr", targets_yaml=tmp_path / "targets.yaml")
    assert "Current state" in h and "105 days old" in h and "missing: VR_AUTH_PASSWORD" in h
    assert "behind develop" in h


def test_health_not_ok_when_sources_fail():
    m = {"health": {"status": "ok"}}
    line = synthesize._build_one_liner("t", m, {"description": "A thing."}, None, sources_ok=False)
    assert "health: ok" not in line
    assert "health: ok" in synthesize._build_one_liner("t", m, {"description": "A thing."}, None, sources_ok=True)
