"""cli backend: `claude -p` (or LOOKOUT_CLAUDE_BIN, e.g. claude-ica)."""
import os
import shutil
import subprocess

from llm_backends import BackendError

ENV_BIN = "LOOKOUT_CLAUDE_BIN"
ENV_BIN_FALLBACK = "COMMANDER_CLAUDE_BIN"
DEFAULT_BIN = "claude"


def claude_bin() -> str:
    """CLI executable: LOOKOUT_CLAUDE_BIN, then COMMANDER_CLAUDE_BIN, then `claude`."""
    return (os.environ.get(ENV_BIN, "").strip()
            or os.environ.get(ENV_BIN_FALLBACK, "").strip()
            or DEFAULT_BIN)


class CliBackend:
    name = "cli"

    def available(self) -> bool:
        return shutil.which(claude_bin()) is not None

    def complete(self, prompt: str, model_id: str, timeout: int) -> str:
        binary = claude_bin()
        if shutil.which(binary) is None:
            raise BackendError(f"`{binary}` not found on PATH")
        try:
            result = subprocess.run(
                [binary, "-p", prompt, "--model", model_id],
                capture_output=True, text=True, timeout=timeout,
            )
        except subprocess.TimeoutExpired:
            raise BackendError(f"timed out after {timeout}s")
        except OSError as exc:
            raise BackendError(f"could not run claude ({exc})")
        if result.returncode != 0:
            err = (result.stderr or "").strip().splitlines()
            detail = err[-1] if err else f"exit {result.returncode}"
            raise BackendError(f"call failed ({detail})")
        text = (result.stdout or "").strip()
        if not text:
            raise BackendError("empty response")
        return text
