"""classify_graph.py — deterministic runtime / node-type classification.

Runs after the LLM trace pass and never calls the LLM:

* runtime: from the target's `runtimes` map in targets.yaml. Entries whose key
  looks like a path pattern (contains "/", "*" or ".") map a glob to a label
  (`"web/**": browser`); plain keys are known labels (descriptions as values).
  First matching pattern wins and overrides whatever the LLM said. With no
  match the LLM's label is kept if it is a known label, else ui -> browser,
  external -> external, else "unknown". Every node ends up with a runtime.
* type llm: only for nodes whose file/line range contains an LLM call site in
  the code index; model/provider/prompt come from the index, not LLM text. An
  LLM-claimed llm node with no call site is downgraded to python, and a
  warning is appended to open_questions.
* type db: nodes whose range holds a model with a table, or that read/write one.

Usage: python3 classify_graph.py <target> <feature-id> [--vault D] [--targets-yaml F]
Relabels features/<id>.json in place from the stored graph; no LLM call.
"""
import argparse
import fnmatch
import json
import sys
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).parent
_PATTERN_CHARS = ("/", "*", ".")
_PROVIDERS = (("claude", "anthropic"), ("gpt", "openai"), ("o1", "openai"),
              ("llama", "groq"), ("gemini", "google"), ("mistral", "mistral"))


def load_runtimes(target: str, targets_yaml) -> dict:
    p = Path(targets_yaml)
    if not p.is_file():
        return {}
    data = yaml.safe_load(p.read_text()) or {}
    rt = ((data.get("targets") or {}).get(target) or {}).get("runtimes")
    return rt if isinstance(rt, dict) else {}


def _glob(path: str, pat: str) -> bool:
    if fnmatch.fnmatch(path, pat):
        return True
    if pat.endswith("/**") or pat.endswith("/"):
        return path.startswith(pat.rstrip("*/") + "/")
    return False


def _in_range(node: dict, file: str, line) -> bool:
    if node.get("file") != file:
        return False
    s, e = node.get("line_start"), node.get("line_end")
    if not isinstance(s, int) or not isinstance(line, int):
        return True
    return s <= line <= (e if isinstance(e, int) else s)


def _provider(site: dict) -> str:
    kind = site.get("kind")
    if kind in ("anthropic", "openai", "groq", "cerebras"):
        return kind
    model = (site.get("model") or "").lower()
    for frag, prov in _PROVIDERS:
        if frag in model:
            return prov
    return "unknown"


def runtime_for(node: dict, patterns: list, labels: set) -> str:
    f = node.get("file")
    if f:
        for pat, label in patterns:
            if _glob(f, pat):
                return label
    cur = node.get("runtime")
    if cur and (not labels or cur in labels):
        return cur
    return {"ui": "browser", "external": "external"}.get(node.get("type"), "unknown")


def classify(graph: dict, index: dict, runtimes: dict = None) -> dict:
    """Return graph with runtime/type/llm fixed in place. No LLM involved."""
    runtimes = runtimes or {}
    patterns = [(k, str(v)) for k, v in runtimes.items()
                if any(c in str(k) for c in _PATTERN_CHARS)]
    labels = {k for k in runtimes if not any(c in str(k) for c in _PATTERN_CHARS)}
    labels |= {v for _, v in patterns}
    py = (index or {}).get("python") or {}
    sites = py.get("llm_call_sites") or []
    models = [m for m in py.get("models") or [] if m.get("table")]
    warnings = []
    for n in graph.get("nodes") or []:
        site = next((s for s in sites if _in_range(n, s.get("file"), s.get("line"))), None)
        tables = {t for m in models for t in (m["table"], m.get("class"))}
        is_db = any(_in_range(n, m["file"], m.get("line")) for m in models) or \
            bool(tables & set((n.get("reads") or []) + (n.get("writes") or [])))
        claimed = n.get("type")
        if site:
            n["type"] = "llm"
            cfg = {"model": site.get("model") or "unknown",
                   "provider": _provider(site)}
            prompt = site.get("prompt_file") or site.get("prompt")
            if prompt:
                cfg["prompt_file"] = prompt
            n["llm"] = cfg
        else:
            if claimed == "llm":
                n["type"] = "python"
                warnings.append(
                    f"Node {n.get('id')!r} was claimed to be an LLM node but no LLM "
                    "call site in the code index matches it; downgraded to python.")
            if is_db and n.get("type") in (None, "python", "api", "llm"):
                n["type"] = "db"
            n.pop("llm", None)
        n["runtime"] = runtime_for(n, patterns, labels)
    oq = graph.setdefault("open_questions", [])
    for w in warnings:
        if w not in oq:
            oq.append(w)
    return graph


def reclassify(target, feature_id, vault, targets_yaml) -> dict:
    """Relabel the stored graph from the current runtimes map; no LLM call."""
    import feature_catalog
    path = Path(vault) / "projects" / target / "features" / f"{feature_id}.json"
    graph = json.loads(path.read_text())
    index = feature_catalog.latest_code_index(Path(vault), target) or {}
    classify(graph, index, load_runtimes(target, targets_yaml))
    path.write_text(json.dumps(graph, indent=2))
    return graph


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("target")
    ap.add_argument("feature_id")
    ap.add_argument("--vault", default=str(REPO_ROOT / "vault"))
    ap.add_argument("--targets-yaml", default=str(REPO_ROOT / "targets.yaml"))
    a = ap.parse_args(argv)
    g = reclassify(a.target, a.feature_id, a.vault, a.targets_yaml)
    print(f"reclassified {len(g['nodes'])} nodes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
