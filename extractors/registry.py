"""Run every detected adapter and merge results into code_index.json."""
import json
from pathlib import Path

from extractors.profile import ProfileAdapter
from extractors.python import PythonAdapter
from extractors.jobs import JobsAdapter
from extractors.frontend import FrontendAdapter

ADAPTERS = [ProfileAdapter(), PythonAdapter(), JobsAdapter(), FrontendAdapter()]


def run_adapters(repo_path, adapters=None) -> dict:
    """Run adapters whose detect() is true; merge their dicts.

    An adapter that raises (in detect or extract) is recorded under
    ``adapter_errors`` and never aborts the run.
    """
    repo = Path(repo_path)
    index = {}
    used, errors = [], []
    for adapter in (ADAPTERS if adapters is None else adapters):
        try:
            if not adapter.detect(repo):
                continue
            result = (adapter.extract(repo, index)
                      if getattr(adapter, "uses_index", False)
                      else adapter.extract(repo))
            index.update(result or {})
            used.append(adapter.name)
        except Exception as exc:
            errors.append({"adapter": adapter.name, "error": str(exc)})
    index["adapters_used"] = used
    index["adapter_errors"] = errors
    return index


def _json_default(o):
    """Constants may be sets/tuples (e.g. status sets); emit sorted lists."""
    if isinstance(o, (set, frozenset)):
        return sorted(o, key=repr)
    if isinstance(o, tuple):
        return list(o)
    raise TypeError(f"Object of type {o.__class__.__name__} is not JSON serializable")


def write_code_index(repo_path, out_dir, adapters=None) -> dict:
    index = run_adapters(repo_path, adapters)
    Path(out_dir, "code_index.json").write_text(json.dumps(index, indent=2, default=_json_default))
    return index
