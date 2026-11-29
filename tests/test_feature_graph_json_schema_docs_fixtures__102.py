"""AC tests for issue #102 — feature graph JSON schema, docs, fixtures."""
import copy
import json
import re
from pathlib import Path

import pytest
import yaml
from jsonschema import Draft7Validator, FormatChecker
from jsonschema.exceptions import best_match

ROOT = Path(__file__).resolve().parent.parent
SCHEMA = json.loads((ROOT / "schemas" / "feature_graph.schema.json").read_text())
FIXTURES = sorted((ROOT / "tests" / "fixtures" / "feature-graph").glob("*.json"))
DOC = (ROOT / "docs" / "feature-graph.md").read_text()


def validator():
    return Draft7Validator(SCHEMA, format_checker=FormatChecker())


def load(p):
    return json.loads(p.read_text())


def llm_node(**over):
    n = {"id": "n_llm", "type": "llm", "title": "T", "runtime": "external", "summary": "s"}
    n.update(over)
    return n


def graph_with(node):
    g = copy.deepcopy(load(FIXTURES[0]))
    g["nodes"] = [node]
    g["entry_points"] = [node["id"]]
    g["edges"] = []
    return g


# AC1: schema validates with jsonschema
def test_schema_is_valid_draft7():
    Draft7Validator.check_schema(SCHEMA)


def test_schema_rejects_bad_documents():
    g = copy.deepcopy(load(FIXTURES[0]))
    del g["commit_sha"]
    assert list(validator().iter_errors(g))
    g = copy.deepcopy(load(FIXTURES[0]))
    g["nodes"][0]["type"] = "bogus"
    assert list(validator().iter_errors(g))
    g = copy.deepcopy(load(FIXTURES[0]))
    g["edges"][0]["kind"] = "bogus"
    assert list(validator().iter_errors(g))


def test_schema_node_and_edge_fields_match_spec():
    node = SCHEMA["$defs"]["node"]["properties"]
    assert set(node) == {"id", "type", "title", "runtime", "file", "symbol", "line_start",
                         "line_end", "reads", "writes", "summary", "llm"}
    assert set(node["type"]["enum"]) == {"ui", "api", "python", "llm", "db", "job", "external"}
    edge = SCHEMA["$defs"]["edge"]
    assert set(edge["properties"]) == {"from", "to", "kind"}
    assert set(edge["properties"]["kind"]["enum"]) == {"calls", "reads", "writes", "triggers", "renders"}
    assert set(SCHEMA["$defs"]["llm_config"]["properties"]) == {
        "model", "provider", "prompt_file", "output_schema", "guardrail"}


# AC2: docs has one full worked example, and it validates
def _doc_json_blocks():
    return re.findall(r"```json\n(.*?)```", DOC, re.S)


def test_docs_has_exactly_one_worked_example_that_validates():
    blocks = _doc_json_blocks()
    assert len(blocks) == 1
    graph = json.loads(blocks[0])
    errs = list(validator().iter_errors(graph))
    assert errs == [], [e.message for e in errs]
    assert graph["nodes"] and graph["edges"]


# AC3: two hand-written fixtures validate
def test_two_fixtures_exist():
    assert len(FIXTURES) == 2


@pytest.mark.parametrize("path", FIXTURES, ids=lambda p: p.name)
def test_fixture_validates(path):
    errs = list(validator().iter_errors(load(path)))
    assert errs == [], [e.message for e in errs]


@pytest.mark.parametrize("path", FIXTURES, ids=lambda p: p.name)
def test_fixture_referential_integrity(path):
    g = load(path)
    ids = {n["id"] for n in g["nodes"]}
    assert len(ids) == len(g["nodes"])
    assert set(g["entry_points"]) <= ids
    for e in g["edges"]:
        assert e["from"] in ids and e["to"] in ids


def test_fixtures_runtimes_declared_in_targets_yaml():
    targets = yaml.safe_load((ROOT / "targets.yaml").read_text())["targets"]
    for p in FIXTURES:
        g = load(p)
        declared = targets[g["target"]]["runtimes"]
        for n in g["nodes"]:
            assert n["runtime"] in declared, (p.name, n["id"], n["runtime"])


# AC4: llm node without llm object fails with a clear message
def test_llm_node_without_llm_object_fails_clearly():
    errs = list(validator().iter_errors(graph_with(llm_node())))
    assert errs
    msg = best_match(errs).message
    assert "'llm' is a required property" in msg


def test_llm_node_with_llm_object_passes():
    g = graph_with(llm_node(llm={"model": "claude-haiku-4-5", "provider": "anthropic"}))
    assert list(validator().iter_errors(g)) == []


def test_llm_node_llm_object_missing_model_fails():
    g = graph_with(llm_node(llm={"provider": "anthropic"}))
    assert any("'model' is a required property" in e.message for e in validator().iter_errors(g))


def test_non_llm_node_with_llm_object_fails():
    n = llm_node(type="python", llm={"model": "m", "provider": "p"})
    assert list(validator().iter_errors(graph_with(n)))


# targets.yaml optional runtimes map
def test_targets_yaml_runtimes_optional_map_of_strings():
    targets = yaml.safe_load((ROOT / "targets.yaml").read_text())["targets"]
    with_rt = [t for t in targets.values() if "runtimes" in t]
    assert with_rt
    for t in with_rt:
        assert isinstance(t["runtimes"], dict)
        assert all(isinstance(k, str) and isinstance(v, str) for k, v in t["runtimes"].items())
