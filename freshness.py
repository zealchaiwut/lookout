"""freshness.py — how old a page's data is, and whether it is behind develop (#285)."""
import datetime
import json
from pathlib import Path

STALE_HOURS = 48


def utcnow():
    return datetime.datetime.now(datetime.timezone.utc)


def compute(vault_dir: Path, project, mf: dict, now=None) -> dict:
    """{"age_hours", "stale", "behind"}. `behind`: the last refresh check saw a
    develop commit other than the one the notes were read from."""
    out: dict = {}
    ts = str(mf.get("timestamp") or "")
    try:
        t = datetime.datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc)
        out["age_hours"] = max(0, int(((now or utcnow()) - t).total_seconds() // 3600))
        out["stale"] = out["age_hours"] > STALE_HOURS
    except ValueError:
        pass
    try:
        state = json.loads((Path(vault_dir) / ".refresh-state.json").read_text(encoding="utf-8"))
        head = (state.get("remote_heads") or {}).get(project or "", "")
    except (OSError, ValueError):
        head = ""
    read = str(mf.get("read_commit") or "")
    out["behind"] = bool(head and read and head != read)
    return out


def age_text(hours: int) -> str:
    return f"{hours} h old" if hours < 48 else f"{hours // 24} days old"
