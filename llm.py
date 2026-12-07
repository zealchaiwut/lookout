"""
llm.py — the single gate through which Lookout may call a language model.

Every LLM call in this repository goes through `ask()`. Nothing imports an SDK
and nothing reads the Anthropic key env var. Backends: the `claude` CLI in print mode
(`cli`) or direct OpenAI-compatible ICA calls (`api`). See docs/llm-usage.md for the policy this file enforces.

Four guarantees:

  1. No metered Anthropic key — backends are `cli` (`claude -p`) or `api`
                            (ICA, OpenAI-compatible). No `anthropic`/`openai`
                            SDK, no Anthropic key.
  2. Cached               — responses are keyed by sha256(model + prompt) under
                            vault/.llm-cache/. Re-running a pipeline over
                            unchanged input costs nothing.
  3. Never fatal          — a missing binary, a non-zero exit, or a timeout
                            returns the caller's `fallback` string. This mirrors
                            gather.py, where an unreachable source is recorded
                            as "absent" and the run still exits 0.
  4. Off by default       — `ask()` returns `fallback` without spawning anything
                            unless LOOKOUT_LLM=1. The nightly `lookout --all`
                            sweep therefore stays fully deterministic; enrichment
                            is opt-in per run.

Usage
-----
    import llm

    text = llm.ask(
        "Summarise this project in one sentence:\\n" + readme,
        fallback="`asset-studio` is a project tracked by Lookout.",
        purpose="one-liner",
    )

CLI (for checking the wiring):
    python llm.py --status | --use cli|api | --ping
    LOOKOUT_LLM=1 python llm.py --ask "say hi"
"""
import hashlib
import os
import shutil
import subprocess  # noqa: F401  (tests patch llm.subprocess.run)
import sys
from pathlib import Path

from llm_backends import BackendError, get_backend
from llm_backends import cli as _cli

REPO_ROOT = Path(__file__).parent
DEFAULT_CACHE_DIR = REPO_ROOT / "vault" / ".llm-cache"

# Mechanical, well-bounded generation. Nothing Lookout asks for needs more.
DEFAULT_MODEL = "haiku"
DEFAULT_TIMEOUT = 120
# ICA-served model id used when the CLI is claude-ica and no model is configured.
ICA_DEFAULT_MODEL = "claude-sonnet-5-5"

ENV_ENABLE = "LOOKOUT_LLM"
ENV_MODEL = "LOOKOUT_LLM_MODEL"
ENV_TIMEOUT = "LOOKOUT_LLM_TIMEOUT"
ENV_BIN = _cli.ENV_BIN
ENV_BIN_FALLBACK = _cli.ENV_BIN_FALLBACK
DEFAULT_BIN = _cli.DEFAULT_BIN

# Populated by ask(); read by callers that want to report what a run did.
STATS = {"hits": 0, "misses": 0, "calls": 0, "failures": 0, "skipped": 0,
         "backend": "", "by_backend": {}}


def _bump(backend: str, field: str) -> None:
    """Count a call/failure against a backend (STATS['by_backend'])."""
    per = STATS["by_backend"].setdefault(backend, {"calls": 0, "failures": 0})
    per[field] += 1
    STATS["backend"] = backend


def enabled() -> bool:
    """True when LLM enrichment is switched on for this run."""
    return os.environ.get(ENV_ENABLE, "").strip() in ("1", "true", "yes", "on")


def claude_bin() -> str:
    """CLI executable (see llm_backends.cli.claude_bin)."""
    return _cli.claude_bin()


def default_model() -> str:
    """Model alias used when neither env nor config sets one.

    `haiku` is not served by ICA, so claude-ica defaults to an ICA-served id.
    """
    if Path(claude_bin()).name == "claude-ica":
        return ICA_DEFAULT_MODEL
    return DEFAULT_MODEL


def available() -> bool:
    """True when the configured Claude CLI is on PATH."""
    return shutil.which(claude_bin()) is not None


# --- configuration -----------------------------------------------------------

DEFAULT_BACKEND = "cli"
ENV_BACKEND = "LOOKOUT_LLM_BACKEND"
ENV_TARGETS = "LOOKOUT_TARGETS_YAML"
DEFAULT_MODELS = {
    "cli": {"haiku": "haiku", "sonnet": "sonnet"},
    "api": {
        "haiku": "global/anthropic.claude-haiku-4-5-20251001-v1:0",
        "sonnet": "global/anthropic.claude-sonnet-4-6",
    },
}
DEFAULT_API = {"base_url": "https://sg.ica.ibm.com/ica/apis/v3",
               "api_key_env": "OPENAI_API_KEY"}

_backend_override: str | None = None


def set_backend_override(name: str | None) -> None:
    """Per-run override (bin/lookout --llm-backend NAME); highest precedence."""
    global _backend_override
    _backend_override = (name or "").strip() or None


def load_config(targets_yaml: Path | None = None) -> dict:
    """The `llm:` block of targets.yaml (empty dict if absent/unreadable)."""
    path = targets_yaml or Path(os.environ.get(ENV_TARGETS) or REPO_ROOT / "targets.yaml")
    try:
        import yaml
        data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    except Exception:
        return {}
    block = data.get("llm") if isinstance(data, dict) else None
    return block if isinstance(block, dict) else {}


def resolve_backend(config: dict | None = None) -> str:
    """override > LOOKOUT_LLM_BACKEND > llm.backend > cli."""
    config = load_config() if config is None else config
    return (_backend_override
            or os.environ.get(ENV_BACKEND, "").strip()
            or str(config.get("backend") or "").strip()
            or DEFAULT_BACKEND)


def resolve_model_id(backend: str, alias: str, config: dict) -> str:
    models = dict(DEFAULT_MODELS.get(backend, {}))
    user = (config.get("models") or {})
    if isinstance(user, dict):
        scoped = user.get(backend)
        if isinstance(scoped, dict):  # models: {cli: {haiku: ..}, api: {..}}
            models.update(scoped)
    return str(models.get(alias, alias))


def _cache_key(model: str, prompt: str, backend: str = DEFAULT_BACKEND) -> str:
    # cli keeps the historical key so existing cache entries stay valid;
    # every other backend is namespaced so answers never cross backends.
    if backend == DEFAULT_BACKEND:
        return hashlib.sha256(f"{model}\n{prompt}".encode("utf-8")).hexdigest()
    return hashlib.sha256(f"{backend}\n{model}\n{prompt}".encode("utf-8")).hexdigest()


def _cache_path(cache_dir: Path, key: str) -> Path:
    return cache_dir / f"{key}.txt"


def _attempt(backend_name, prompt, alias, config, timeout, cache_dir, use_cache, label):
    """One backend try. Returns text, or raises BackendError."""
    backend = get_backend(backend_name)
    model_id = resolve_model_id(backend_name, alias, config)
    cached = _cache_path(cache_dir, _cache_key(model_id, prompt, backend_name))
    if use_cache and cached.exists():
        try:
            text = cached.read_text(encoding="utf-8")
            STATS["hits"] += 1
            return text
        except OSError:
            pass  # unreadable cache entry — regenerate
    ok = available() if backend_name == "cli" else backend.available()
    if not ok:
        STATS["failures"] += 1
        _bump(backend_name, "failures")
        raise BackendError(f"`{claude_bin()}` not found on PATH"
                           if backend_name == "cli" else f"{backend_name} backend unavailable")
    STATS["misses"] += 1
    STATS["calls"] += 1
    _bump(backend_name, "calls")
    shown = f"{claude_bin()} -p" if backend_name == "cli" else f"{backend_name} backend"
    print(f"llm: calling {shown} --model {model_id}{label} …", file=sys.stderr)
    try:
        text = backend.complete(prompt, model_id, timeout)
    except BackendError:
        STATS["failures"] += 1
        _bump(backend_name, "failures")
        raise
    if use_cache:
        try:
            cache_dir.mkdir(parents=True, exist_ok=True)
            cached.write_text(text, encoding="utf-8")
        except OSError:
            pass  # cache is an optimisation, never a requirement
    return text


def ask(
    prompt: str,
    *,
    fallback: str,
    model: str | None = None,
    purpose: str = "",
    cache_dir: Path | None = None,
    timeout: int | None = None,
    use_cache: bool = True,
) -> str:
    """Ask the model for `prompt`, returning `fallback` if anything prevents it.

    `purpose` is a short label used only in the log line printed on a live call,
    so a run's output shows which stage spent tokens.

    This function never raises and never propagates a non-zero exit.
    """
    if not enabled():
        STATS["skipped"] += 1
        return fallback

    config = load_config()
    alias = model or os.environ.get(ENV_MODEL) or str(config.get("model") or "") or default_model()
    cache_dir = cache_dir or DEFAULT_CACHE_DIR
    if timeout is None:
        raw = os.environ.get(ENV_TIMEOUT) or config.get("timeout") or DEFAULT_TIMEOUT
        try:
            timeout = int(raw)
        except (TypeError, ValueError):
            timeout = DEFAULT_TIMEOUT

    primary = resolve_backend(config)
    chain = [primary]
    fb = str(config.get("fallback_backend") or "").strip()
    if fb and fb != primary:
        chain.append(fb)
    label = f" ({purpose})" if purpose else ""

    for name in chain:
        try:
            return _attempt(name, prompt, alias, config, timeout, cache_dir, use_cache, label)
        except BackendError as exc:
            print(f"llm: {exc} — using fallback", file=sys.stderr)
    return fallback


def backend_source(config: dict | None = None) -> str:
    """Where the resolved backend name came from."""
    config = load_config() if config is None else config
    if _backend_override:
        return "--llm-backend override"
    if os.environ.get(ENV_BACKEND, "").strip():
        return f"env {ENV_BACKEND}"
    if str(config.get("backend") or "").strip():
        return "targets.yaml llm.backend"
    return "default"


def _api_settings(config: dict) -> dict:
    merged = dict(DEFAULT_API)
    block = config.get("api")
    if isinstance(block, dict):
        merged.update({k: v for k, v in block.items() if v is not None})
    return merged


def status() -> dict:
    """Snapshot of the current LLM configuration, for `--status` and runbooks.

    Makes no network calls and never includes a key value.
    """
    config = load_config()
    backend = resolve_backend(config)
    aliases = sorted(DEFAULT_MODELS.get(backend, {}))
    out = {
        "enabled": enabled(),
        "backend": backend,
        "backend_source": backend_source(config),
        "models": {a: resolve_model_id(backend, a, config) for a in aliases},
        "model": os.environ.get(ENV_MODEL) or str(config.get("model") or "") or DEFAULT_MODEL,
        "claude_bin": claude_bin(),
        "claude_on_path": available(),
        "cache_dir": str(DEFAULT_CACHE_DIR),
        "cache_entries": (
            len(list(DEFAULT_CACHE_DIR.glob("*.txt")))
            if DEFAULT_CACHE_DIR.exists() else 0
        ),
    }
    if backend == "api":
        api = _api_settings(config)
        env_name = str(api.get("api_key_env") or "")
        from llm_backends import openai_http
        is_set = openai_http.key_is_set(env_name)
        out["base_url"] = api["base_url"]
        out["api_key_env"] = env_name
        out["api_key_set"] = "yes" if is_set else "no"
        out["ready"] = "yes" if is_set else f"no — {env_name} is not set"
    elif backend == "cli":
        out["ready"] = ("yes" if out["claude_on_path"]
                        else f"no — `{out['claude_bin']}` not on PATH")
    else:
        out["ready"] = f"no — unknown backend '{backend}'"
    return out


def use_backend(name: str, targets_yaml: Path | None = None) -> None:
    """Rewrite only llm.backend in targets.yaml, leaving every other byte alone."""
    import re
    if name not in DEFAULT_MODELS:
        raise ValueError(f"unknown backend '{name}' (choose: {', '.join(DEFAULT_MODELS)})")
    path = Path(targets_yaml or os.environ.get(ENV_TARGETS) or REPO_ROOT / "targets.yaml")
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines(keepends=True)
    nl = "\r\n" if "\r\n" in text else "\n"
    llm_idx = next((i for i, l in enumerate(lines) if re.match(r"llm\s*:\s*(#.*)?$", l.rstrip("\r\n"))), None)
    if llm_idx is None:
        if lines and not lines[-1].endswith("\n"):
            lines[-1] += nl
        lines += [f"llm:{nl}", f"  backend: {name}{nl}"]
    else:
        end = llm_idx + 1
        while end < len(lines) and (not lines[end].strip() or lines[end][0] in " \t"):
            end += 1
        for j in range(llm_idx + 1, end):
            m = re.match(r"(\s+backend\s*:\s*)([^\s#]*)(.*)$", lines[j], re.S)
            if m:
                lines[j] = f"{m.group(1)}{name}{m.group(3)}"
                break
        else:
            lines.insert(llm_idx + 1, f"  backend: {name}{nl}")
    path.write_text("".join(lines), encoding="utf-8")


def ping() -> list[dict]:
    """Send a one-line prompt per model alias on the active backend (live call)."""
    import time
    config = load_config()
    backend_name = resolve_backend(config)
    results = []
    try:
        backend = get_backend(backend_name)
    except BackendError as exc:
        return [{"alias": a, "model": a, "ok": False, "error": str(exc)}
                for a in sorted(DEFAULT_MODELS.get(backend_name, {"?": 0}))]
    for alias in sorted(DEFAULT_MODELS.get(backend_name, {})):
        model_id = resolve_model_id(backend_name, alias, config)
        start = time.monotonic()
        try:
            backend.complete("Reply with the single word: pong", model_id, 60)
            results.append({"alias": alias, "model": model_id, "ok": True,
                            "latency_ms": int((time.monotonic() - start) * 1000)})
        except BackendError as exc:
            results.append({"alias": alias, "model": model_id, "ok": False,
                            "error": str(exc)})
    return results


def _print_status() -> None:
    for k, v in status().items():
        if k == "models":
            print("models:")
            for a, mid in v.items():
                print(f"  {a} -> {mid}")
        else:
            print(f"{k}: {v}")
    if status().get("api_key_set") == "no":
        print("note: API key env var is unset — api backend will fall back")


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(prog="llm.py")
    parser.add_argument("--status", action="store_true",
                        help="print LLM configuration and exit (no network)")
    parser.add_argument("--use", metavar="BACKEND", choices=sorted(DEFAULT_MODELS),
                        help="set llm.backend in targets.yaml")
    parser.add_argument("--ping", action="store_true",
                        help="send a one-line prompt per model alias on the active backend")
    parser.add_argument("--ask", metavar="PROMPT",
                        help="send a prompt (requires LOOKOUT_LLM=1)")
    parser.add_argument("--model", default=None)
    args = parser.parse_args()

    if args.use:
        use_backend(args.use)
        print(f"llm.backend set to {args.use}")
        return
    if args.ping:
        res = ping()
        for r in res:
            if r["ok"]:
                print(f"{r['alias']} ({r['model']}): ok {r['latency_ms']} ms")
            else:
                print(f"{r['alias']} ({r['model']}): FAILED {r['error']}")
        sys.exit(0 if all(r["ok"] for r in res) else 1)
    if args.status or not args.ask:
        _print_status()
        return

    print(ask(args.ask, fallback="(fallback — no LLM output)",
              model=args.model, purpose="cli"))


if __name__ == "__main__":
    main()
