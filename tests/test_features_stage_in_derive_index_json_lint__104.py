"""AC tests for issue #104 — features stage in derive + index.json + lint family.

Behavioural: build a tiny git-backed target + vault in tmp_path, run derive /
features_index / the lint CLI in-process or as a subprocess. No network.
"""
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import derive  # noqa: E402
import features_index  # noqa: E402

LINT = ROOT / ".claude" / "skills" / "lookout" / "scripts" / "lint.py"
TARGET = "tgt"


def git(cwd, *args):
    return subprocess.run(
        ["git", "-C", str(cwd), "-c", "user.name=t", "-c", "user.email=t@t", *args],
        capture_output=True, text=True, check=True,
    ).stdout.strip()


@pytest.fixture
def src(tmp_path):
    """Git-backed target source tree with one commit."""
    s = tmp_path / "src"
    (s / "app").mkdir(parents=True)
    (s / "prompts").mkdir()
    (s / "app" / "svc.py").write_text("def a():\n    return 1\n\ndef b():\n    return 2\n")
    (s / "prompts" / "p.md").write_text("hi")
    git(s, "init", "-q")
    git(s, "add", "-A")
    git(s, "commit", "-q", "-m", "c1")
    return s


def graph(slug, sha, *, llm=False, bad=False):
    nodes = [{"id": "n_a", "type": "python", "title": "A", "file": "app/svc.py",
              "symbol": "missing_fn" if bad else "a", "line_start": 1, "line_end": 2}]
    if llm:
        nodes.append({"id": "n_llm", "type": "llm", "title": "L", "runtime": "external",
                      "llm": {"prompt_file": "prompts/p.md"}})
    return {"schema_version": "1", "target": TARGET, "slug": slug, "title": f"Title {slug}",
            "traced_at": "2026-11-29T10:00:00Z", "commit_sha": sha,
            "nodes": nodes, "edges": [], "entry_points": ["n_a"]}


@pytest.fixture
def env(tmp_path, src, monkeypatch):
    sha = git(src, "rev-parse", "HEAD")
    vault = tmp_path / "vault"
    fdir = vault / "projects" / TARGET / "features"
    fdir.mkdir(parents=True)
    (fdir / "good.json").write_text(json.dumps(graph("good", sha, llm=True)))
    (fdir / "plain.json").write_text(json.dumps(graph("plain", sha)))
    monkeypatch.setattr(features_index, "_target_local_path", lambda *a, **k: src)
    return vault, fdir, src, sha


def add_snapshot(vault):
    snap = vault / "projects" / TARGET / "raw" / "2026-11-29"
    snap.mkdir(parents=True)
    (snap / "manifest.json").write_text("{}")


def run_lint(vault):
    return subprocess.run([sys.executable, str(LINT), "--vault", str(vault)],
                          capture_output=True, text=True)


# AC1: derive on a target with two fixture graphs writes a correct index.json
def test_derive_writes_correct_index_json(env):
    vault, fdir, _, _ = env
    add_snapshot(vault)
    results = derive.derive_target(TARGET, vault)
    stage = [r for r in results if r["stage"] == "features_index"]
    assert stage and stage[0]["status"] == derive.OK
    idx = json.loads((fdir / "index.json").read_text())
    assert [e["slug"] for e in idx] == ["good", "plain"]
    good = idx[0]
    assert good == {"slug": "good", "title": "Title good", "node_count": 2,
                    "llm_node_count": 1, "verified": True,
                    "traced_at": "2026-11-29T10:00:00Z", "stale": False}
    plain = idx[1]
    assert plain["node_count"] == 1 and plain["llm_node_count"] == 0
    assert plain["verified"] is True and plain["stale"] is False


def test_index_json_has_exactly_spec_fields(env):
    vault, fdir, _, _ = env
    features_index.generate_features_index(TARGET, vault)
    for e in json.loads((fdir / "index.json").read_text()):
        assert set(e) == {"slug", "title", "node_count", "llm_node_count",
                          "verified", "traced_at", "stale"}


def test_index_not_listed_as_feature_on_rerun(env):
    vault, fdir, _, _ = env
    features_index.generate_features_index(TARGET, vault)
    features_index.generate_features_index(TARGET, vault)
    assert len(json.loads((fdir / "index.json").read_text())) == 2


# AC2: corrupted fixture -> verified false; lint exits non-zero naming the feature
def test_corrupted_graph_marked_unverified_and_lint_fails(env):
    vault, fdir, _, sha = env
    (fdir / "broken.json").write_text(json.dumps(graph("broken", sha, bad=True)))
    features_index.generate_features_index(TARGET, vault)
    idx = {e["slug"]: e for e in json.loads((fdir / "index.json").read_text())}
    assert idx["broken"]["verified"] is False
    assert idx["good"]["verified"] is True
    r = run_lint(vault)
    assert r.returncode != 0
    assert "broken" in r.stdout and "unverified" in r.stdout
    assert f"{TARGET}/good" not in r.stdout.split("Feature graph verified")[1].split("[")[0]


def test_unparseable_graph_json_is_unverified(env):
    vault, fdir, _, _ = env
    (fdir / "garbage.json").write_text("{not json")
    features_index.generate_features_index(TARGET, vault)
    idx = {e["slug"]: e for e in json.loads((fdir / "index.json").read_text())}
    assert idx["garbage"]["verified"] is False
    assert run_lint(vault).returncode != 0


def test_lint_passes_when_all_verified(env):
    vault, _, _, _ = env
    features_index.generate_features_index(TARGET, vault)
    r = run_lint(vault)
    assert "[PASS] Feature graph verified" in r.stdout


# Stale: >30 commits behind HEAD is a warning, not an error
def test_stale_when_more_than_30_commits_behind(env):
    vault, fdir, src, sha = env
    features_index.generate_features_index(TARGET, vault)
    base = run_lint(vault)  # not stale yet
    for i in range(31):
        git(src, "commit", "-q", "--allow-empty", "-m", f"c{i}")
    features_index.generate_features_index(TARGET, vault)
    idx = {e["slug"]: e for e in json.loads((fdir / "index.json").read_text())}
    assert idx["good"]["stale"] is True
    r = run_lint(vault)
    assert "[WARN] Feature graph stale" in r.stdout
    assert f"{TARGET}/good" in r.stdout
    assert "[PASS] Feature graph verified" in r.stdout
    assert r.returncode == base.returncode  # warning only: exit code unchanged


def test_not_stale_at_exactly_30_commits_behind(env):
    vault, fdir, src, _ = env
    for i in range(30):
        git(src, "commit", "-q", "--allow-empty", "-m", f"c{i}")
    features_index.generate_features_index(TARGET, vault)
    idx = json.loads((fdir / "index.json").read_text())
    assert all(e["stale"] is False for e in idx)


# AC3: existing derive stages and lint families still pass
def test_existing_derive_stages_still_run(env):
    vault, _, _, _ = env
    add_snapshot(vault)
    names = [r["stage"] for r in derive.derive_target(TARGET, vault)]
    for s in ("capability_card", "drift", "features_index"):
        assert s in names
    assert names[-1] == "features_index"


def test_existing_lint_families_still_listed_and_run(env):
    vault, _, _, _ = env
    features_index.generate_features_index(TARGET, vault)
    out = run_lint(vault).stdout
    for fam in ("Wikilink check", "Index/folder check", "Shipped with open issues",
                "Feature graph verified", "Feature graph stale"):
        assert fam in out


def test_lint_skips_projects_without_index(tmp_path):
    (tmp_path / "vault" / "projects" / "p" / "features").mkdir(parents=True)
    r = run_lint(tmp_path / "vault")
    assert "[FAIL] Feature graph verified" not in r.stdout


def test_atlas_markdown_untouched(env):
    vault, _, _, _ = env
    atlas = vault / "projects" / TARGET / "atlas"
    atlas.mkdir()
    (atlas / "a.md").write_text("# atlas\n")
    features_index.generate_features_index(TARGET, vault)
    assert (atlas / "a.md").read_text() == "# atlas\n"
    assert [p.name for p in atlas.iterdir()] == ["a.md"]
