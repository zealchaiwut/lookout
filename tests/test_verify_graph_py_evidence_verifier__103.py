"""AC tests for issue #103 — verify_graph.py evidence verifier.

Behavioural: build a tiny target tree in tmp_path, run the verifier / CLI
in-process. No network.
"""
import json
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import verify_graph as vg  # noqa: E402


@pytest.fixture
def target(tmp_path):
    t = tmp_path / "tgt"
    (t / "app").mkdir(parents=True)
    (t / "prompts").mkdir()
    (t / "app" / "svc.py").write_text(
        "def send_digest():\n    return 1\n\nclass Mailer:\n    def deliver(self):\n        pass\n"
    )
    (t / "app" / "ui.js").write_text("function render() {}\nconst helper = () => 1;\n")
    (t / "prompts" / "p.md").write_text("hi")
    return t


def good_graph():
    return {
        "nodes": [
            {"id": "n_a", "file": "app/svc.py", "symbol": "send_digest", "line_start": 1, "line_end": 2},
            {"id": "n_b", "file": "app/svc.py", "symbol": "Mailer.deliver"},
            {"id": "n_js", "file": "app/ui.js", "symbol": "render"},
            {"id": "n_llm", "llm": {"prompt_file": "prompts/p.md"}},
        ],
        "edges": [{"from": "n_a", "to": "n_b"}],
    }


def run_cli(tmp_path, target, graph):
    ty = tmp_path / "targets.yaml"
    ty.write_text(yaml.safe_dump({"targets": {"t": {"local": str(target)}}}))
    gf = tmp_path / "g.json"
    gf.write_text(json.dumps(graph))
    return subprocess.run(
        [sys.executable, str(ROOT / "verify_graph.py"), "t", str(gf), "--targets-yaml", str(ty)],
        capture_output=True, text=True,
    )


def test_valid_fixture_passes(tmp_path, target):
    assert vg.verify_graph(good_graph(), target) == []
    r = run_cli(tmp_path, target, good_graph())
    assert r.returncode == 0, r.stdout + r.stderr


def test_missing_file_fails_naming_node(tmp_path, target):
    g = good_graph()
    g["nodes"][0]["file"] = "app/nope.py"
    f = vg.verify_graph(g, target)
    assert [x["node_id"] for x in f] == ["n_a"]
    assert "app/nope.py" in f[0]["reason"]
    r = run_cli(tmp_path, target, g)
    assert r.returncode == 1 and "n_a" in r.stdout


def test_unknown_symbol_fails_naming_node(tmp_path, target):
    g = good_graph()
    g["nodes"][1]["symbol"] = "Mailer.ghost"
    f = vg.verify_graph(g, target)
    assert [x["node_id"] for x in f] == ["n_b"]
    assert "ghost" in f[0]["reason"]
    g2 = good_graph()
    g2["nodes"][2]["symbol"] = "missingFn"
    f2 = vg.verify_graph(g2, target)
    assert [x["node_id"] for x in f2] == ["n_js"]
    r = run_cli(tmp_path, target, g)
    assert r.returncode == 1 and "n_b" in r.stdout


def test_dangling_edge_fails_naming_node(tmp_path, target):
    g = good_graph()
    g["edges"].append({"from": "n_a", "to": "n_missing"})
    f = vg.verify_graph(g, target)
    assert [x["node_id"] for x in f] == ["n_missing"]
    r = run_cli(tmp_path, target, g)
    assert r.returncode == 1 and "n_missing" in r.stdout


def test_missing_prompt_file_fails_naming_node(tmp_path, target):
    g = good_graph()
    g["nodes"][3]["llm"]["prompt_file"] = "prompts/gone.md"
    f = vg.verify_graph(g, target)
    assert [x["node_id"] for x in f] == ["n_llm"]
    assert "prompts/gone.md" in f[0]["reason"]
    r = run_cli(tmp_path, target, g)
    assert r.returncode == 1 and "n_llm" in r.stdout


def test_line_range_outside_file_fails(target):
    g = good_graph()
    g["nodes"][0]["line_end"] = 999
    f = vg.verify_graph(g, target)
    assert [x["node_id"] for x in f] == ["n_a"]


def test_commit_sha_reads_that_commit_not_worktree(tmp_path, target):
    env = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
           "GIT_COMMITTER_EMAIL": "t@t", "PATH": __import__("os").environ["PATH"]}
    run = lambda *a: subprocess.run(["git", "-C", str(target), *a], check=True, capture_output=True, text=True, env=env)
    run("init", "-q"); run("add", "."); run("commit", "-qm", "c1")
    sha = run("rev-parse", "HEAD").stdout.strip()
    (target / "app" / "svc.py").write_text("x = 1\n")  # symbol gone in worktree only
    g = good_graph()
    assert vg.verify_graph(g, target, commit_sha=sha) == []
    assert vg.verify_graph(g, target) != []
