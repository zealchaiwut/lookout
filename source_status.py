"""
source_status.py — one status per data source, and the words that explain it.

Every source in a snapshot manifest carries:
    status   ok | not_configured | unreachable | timed_out | failed
    error    short description, empty when ok
    checked  the URL or path that was read
    at       UTC time of the check

Legacy snapshots wrote "absent"; `normalise` maps that onto the new vocabulary
so old and new manifests read the same way.
"""
import json
from datetime import datetime, timezone
from pathlib import Path

OK = "ok"
NOT_CONFIGURED = "not_configured"
UNREACHABLE = "unreachable"
TIMED_OUT = "timed_out"
FAILED = "failed"
STATUSES = (OK, NOT_CONFIGURED, UNREACHABLE, TIMED_OUT, FAILED)

_LABEL = {
    OK: "ok", NOT_CONFIGURED: "not configured", UNREACHABLE: "unreachable",
    TIMED_OUT: "timed out", FAILED: "failed",
}


def label(status: str) -> str:
    return _LABEL.get(status, status)


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def classify_exception(exc: BaseException) -> str:
    """Map a requests exception onto a status without importing requests here."""
    names = {c.__name__ for c in type(exc).__mro__}
    if "Timeout" in names:
        return TIMED_OUT
    if "ConnectionError" in names:
        return UNREACHABLE
    return FAILED


def normalise(entry: dict) -> str:
    """Return the new-vocabulary status for a manifest source entry."""
    st = (entry or {}).get("status", "")
    if st in STATUSES:
        return st
    if st == "absent":
        err = str(entry.get("error") or "").lower()
        if "not configured" in err or "not set" in err:
            return NOT_CONFIGURED
        if "timed out" in err or "timeout" in err:
            return TIMED_OUT
        if "connection" in err or "refused" in err:
            return UNREACHABLE
        return FAILED
    return FAILED


def reason_and_next(name: str, entry: dict) -> tuple[str, str]:
    """(reason, one next step) for a source that is not ok."""
    st = normalise(entry)
    checked = entry.get("checked") or ""
    where = f" at {checked}" if checked else ""
    err = str(entry.get("error") or "")
    if st == NOT_CONFIGURED:
        return f"{name} is not configured.", "Add it to sources in targets.yaml, then Resync."
    if st == UNREACHABLE:
        return (f"{name} is unreachable{where}.",
                "Start it or fix the URL in targets.yaml, then Resync.")
    if st == TIMED_OUT:
        return (f"{name} timed out{where} after retries.",
                "Check that it is not overloaded, then Resync.")
    detail = f": {err[:80]}" if err else ""
    return f"{name} failed{where}{detail}.", "Open the run log for the error, then Resync."


def last_good(project_dir: Path, source: str, before: str = "") -> str:
    """Timestamp of the newest snapshot whose manifest has *source* ok, or ''."""
    raw = Path(project_dir) / "raw"
    if not raw.is_dir():
        return ""
    for d in sorted((p for p in raw.iterdir() if p.is_dir()), reverse=True):
        if before and d.name >= before:
            continue
        try:
            m = json.loads((d / "manifest.json").read_text())
        except (OSError, ValueError):
            continue
        src = (m.get("sources") or {}).get(source)
        if isinstance(src, dict) and src.get("status") == OK:
            return m.get("timestamp") or d.name
    return ""


def last_good_text(project_dir: Path, source: str) -> str:
    ts = last_good(project_dir, source)
    return f"last good data: {ts[:10]}" if ts else "no good data on record"


_MARK = "<!-- lookout:stale -->"


def _split_fm(text: str) -> tuple[str, str]:
    """(frontmatter incl. closing fence + newline, body); frontmatter may be ''."""
    if text.startswith("---\n"):
        end = text.find("\n---", 4)
        if end != -1:
            nl = text.find("\n", end + 1)
            cut = len(text) if nl == -1 else nl + 1
            return text[:cut], text[cut:]
    return "", text


def _strip_body(body: str) -> str:
    if body.startswith(_MARK):
        return "\n".join(body.split("\n")[2:]).lstrip("\n")
    return body


def strip_banner(text: str) -> str:
    fm, body = _split_fm(text)
    return fm + _strip_body(body)


def mark_stale(path: Path, reason: str, last_good_date: str = "") -> bool:
    """Put a stale banner under any frontmatter. Returns True if it changed."""
    path = Path(path)
    if not path.is_file():
        return False
    fm, body = _split_fm(path.read_text())
    if body.startswith(_MARK):
        return False  # already stale: keep the original last-good date
    lg = last_good_date or datetime.fromtimestamp(
        path.stat().st_mtime, timezone.utc).strftime("%Y-%m-%d")
    banner = f"{_MARK}\n> **Stale:** {reason} Last good data: {lg}.\n\n"
    path.write_text(fm + banner + body)
    return True


def clear_stale(path: Path) -> None:
    path = Path(path)
    if path.is_file():
        t = path.read_text()
        if _MARK in t:
            path.write_text(strip_banner(t))
