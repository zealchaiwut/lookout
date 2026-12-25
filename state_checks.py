"""state_checks.py — per-project "Current state" for the Overview (#290).

targets.yaml, per project (all optional):

    uat: {base_url: http://localhost:8642, ...}      # the UAT app only (capture.check_allowed)
    state:
      deployed_commit: {url: /api/health, field: commit}   # compared with develop
      settings: [VR_AUTH_PASSWORD]                         # env var NAMES that must be set
      checks:
        - {url: /api/accounts, field: count, label: Accounts, limit: 1}   # limit = minimum
        - {url: /api/health, field: last_scrape, label: Data age, kind: date, limit: 7}  # days, maximum

Only GET requests. Secrets: only the *names* of settings are read; whether each is set is
checked with `name in env`/truthiness and the value is never stored or returned.
The fetcher is injectable (callable(url) -> (http_status, parsed_json | None)); tests use
recorded data, never live HTTP.
"""
from __future__ import annotations

import html
import json
from datetime import date, datetime, timezone
from pathlib import Path


def _cfg(project, targets_yaml):
    import yaml
    data = yaml.safe_load(Path(targets_yaml).read_text()) or {}
    return data, (data.get("targets") or {}).get(project) or {}


def http_fetcher(url, timeout=5):
    import urllib.error
    import urllib.request
    try:
        with urllib.request.urlopen(urllib.request.Request(url, method="GET"), timeout=timeout) as r:
            body = r.read(1_000_000)
            try:
                return r.status, json.loads(body)
            except ValueError:
                return r.status, None
    except urllib.error.HTTPError as e:
        return e.code, None
    except Exception:
        return None, None


def dig(obj, field):
    """Dotted-path lookup; None when absent."""
    for part in str(field or "").split("."):
        if part == "":
            continue
        if isinstance(obj, dict) and part in obj:
            obj = obj[part]
        else:
            return None
    return obj


def _parse_date(v):
    try:
        s = str(v).strip().replace("Z", "+00:00")
        d = datetime.fromisoformat(s)
        return d.date() if d.tzinfo is None else d.astimezone(timezone.utc).date()
    except (ValueError, TypeError):
        return None


def missing_settings(names, env) -> list:
    """Names (never values) of settings that are unset or empty."""
    return [n for n in (names or []) if not env.get(n)]


def run_checks(project, targets_yaml, fetcher=None, env=None, today=None, develop_commit="", prober=None):
    """-> state dict, or None when the project has no uat/state config."""
    import os
    import capture
    env = os.environ if env is None else env
    today = today or date.today()
    data, cfg = _cfg(project, targets_yaml)
    state_cfg = cfg.get("state") or {}
    if not state_cfg and not cfg.get("uat"):
        return None
    out = {"project": project, "checked": today.isoformat(), "running": None, "deployed": None,
           "missing_settings": [], "checks": [], "ok": True}
    declared = list(state_cfg.get("settings") or [])
    lg = (cfg.get("uat") or {}).get("login") or {}
    for k in ("token_env", "password_env"):
        if lg.get(k) and lg[k] not in declared:
            declared.append(lg[k])
    out["missing_settings"] = missing_settings(declared, env)
    try:
        uat = capture.check_allowed(data, cfg)
    except Exception as e:  # no uat block, or a production target: never fetch
        out["running"] = None
        out["note"] = str(e)
        out["ok"] = not out["missing_settings"]
        return out
    base = uat["base_url"].rstrip("/")
    fetch = fetcher or http_fetcher
    probe = prober or capture.http_prober
    out["running"] = bool(probe(base + (uat.get("start_page") or "/")))
    if not out["running"]:
        out["ok"] = False
        return out
    cache = {}

    def get(url):
        if url not in cache:
            cache[url] = fetch(base + url if url.startswith("/") else url)
        return cache[url]

    dc = state_cfg.get("deployed_commit")
    if dc:
        _, body = get(dc["url"])
        sha = dig(body, dc.get("field"))
        sha = str(sha) if sha else ""
        out["deployed"] = {"commit": sha[:7], "develop": (develop_commit or "")[:7],
                           "behind": bool(sha and develop_commit and not
                                          (develop_commit.startswith(sha) or sha.startswith(develop_commit)))}
    for c in state_cfg.get("checks") or []:
        status, body = get(c["url"])
        val = dig(body, c.get("field"))
        row = {"label": c.get("label") or c.get("field"), "url": c["url"], "ok": True, "value": None, "note": ""}
        if status is None or status >= 400 or val is None:
            row.update(ok=False, note=("route answered %s" % status) if status else "no answer")
            if status and status < 400:
                row["note"] = f"field '{c.get('field')}' missing"
        elif c.get("kind") == "date":
            d = _parse_date(val)
            if d is None:
                row.update(ok=False, note="not a date")
            else:
                age = (today - d).days
                row.update(value=d.isoformat(), age_days=age)
                if c.get("limit") is not None and age > float(c["limit"]):
                    row.update(ok=False, note=f"{age} days old, limit {c['limit']}")
        else:
            row["value"] = val
            if c.get("limit") is not None and isinstance(val, (int, float)) and val < float(c["limit"]):
                row.update(ok=False, note=f"{val} is below {c['limit']}")
        out["checks"].append(row)
    out["ok"] = (out["running"] is not False and not out["missing_settings"]
                 and not (out["deployed"] or {}).get("behind") and all(r["ok"] for r in out["checks"]))
    return out


def state_path(vault_dir, project):
    return Path(vault_dir) / "projects" / project / "state-checks.json"


def save(vault_dir, state):
    p = state_path(vault_dir, state["project"])
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(state, indent=2, sort_keys=True))


def load(vault_dir, project):
    try:
        return json.loads(state_path(vault_dir, project).read_text())
    except (OSError, ValueError):
        return None


def render(vault_dir, project) -> str:
    """Current state block; '' when no checks were recorded."""
    s = load(vault_dir, project)
    if not s:
        return ""
    esc = html.escape
    rows = []
    if s.get("running") is not None:
        rows.append(("Running", "yes" if s["running"] else "not running", s["running"]))
    d = s.get("deployed")
    if d:
        txt = f'{d["commit"] or "unknown"} vs develop {d["develop"] or "unknown"}'
        rows.append(("Deployed commit", txt + (" — behind develop" if d["behind"] else ""), not d["behind"]))
    for c in s.get("checks", []):
        val = "" if c["value"] is None else str(c["value"])
        if c.get("age_days") is not None:
            val = f'{val} ({c["age_days"]} days old)'
        rows.append((c["label"], (val + (" — " if val and c["note"] else "") + c["note"]) or "no data", c["ok"]))
    ms = s.get("missing_settings") or []
    rows.append(("Settings", ("missing: " + ", ".join(ms)) if ms else "all set", not ms))
    lis = "".join(f'<li class="ph-state {"ok" if ok else "bad"}"><b>{esc(k)}</b> {esc(v)}</li>'
                  for k, v, ok in rows)
    return (f'<section class="ph-current" id="current-state"><h2>Current state</h2><ul class="ph-src-list">{lis}</ul>'
            f'<p class="ph-hidden">Checked {esc(str(s.get("checked", "")))}.</p></section>')


def main(argv=None) -> int:
    """python state_checks.py <project> — run the checks against UAT and save for the Overview."""
    import sys
    args = list(sys.argv[1:] if argv is None else argv)
    if not args:
        print("usage: state_checks.py <project>")
        return 2
    root = Path(__file__).resolve().parent
    st = run_checks(args[0], root / "targets.yaml")
    if st is None:
        print("no uat/state config for", args[0])
        return 1
    save(root / "vault", st)
    print("ok" if st["ok"] else "attention needed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
