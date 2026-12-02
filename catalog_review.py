"""catalog_review.py — human review actions on vault/projects/<target>/features.yaml.

Actions: confirm, merge (into another feature), rename, dismiss. Each edits only
the targeted entry's lines, so comments and other entries stay byte-identical,
and each is written only when explicitly called (the serve_site POST endpoints).

Merged and dismissed entries are both stored as status `dismissed`; a merge also
sets `merged_into`. Seeding keeps confirmed/dismissed entries verbatim, so both
survive a reseed.
"""
import datetime
from pathlib import Path

import yaml

import catalog_seed
import feature_catalog

ACTIONS = ("confirm", "merge", "rename", "dismiss")


class ReviewError(Exception):
    def __init__(self, msg, code=400):
        super().__init__(msg)
        self.code = code


def apply_action(text: str, fid: str, action: str, arg: str = "", today=None) -> str:
    if action not in ACTIONS:
        raise ReviewError(f"unknown action {action!r}", 404)
    today = today or datetime.date.today().isoformat()
    items = catalog_seed._item_slices(text)
    lines = text.splitlines(keepends=True)
    ids = {(d or {}).get("id") for _, _, d, _ in items}
    hit = next((i for i in items if (i[2] or {}).get("id") == fid), None)
    if hit is None:
        raise ReviewError(f"no feature {fid!r}", 404)
    start, end, d, col = hit
    d = {k: feature_catalog._norm(v) for k, v in d.items()}
    arg = (arg or "").strip()
    if action == "confirm":
        d["status"] = "confirmed"
        d.pop("merged_into", None)
    elif action == "dismiss":
        d["status"] = "dismissed"
    elif action == "rename":
        if not arg:
            raise ReviewError("rename needs a non-empty label")
        d["label"] = arg
    else:
        if not arg or arg == fid or arg not in ids:
            raise ReviewError(f"merge target {arg!r} is not another feature id")
        d["status"] = "dismissed"
        d["merged_into"] = arg
    d["updated"] = today
    chunk = catalog_seed._dump_entries([d], col)
    if end < len(lines) or lines[end - 1].endswith("\n"):
        pass
    return "".join(lines[:start]) + chunk + "".join(lines[end:])


def review(vault, target: str, fid: str, action: str, arg: str = "", today=None) -> None:
    path = Path(vault) / "projects" / target / "features.yaml"
    if not path.is_file():
        raise ReviewError("no features.yaml for target", 404)
    old = path.read_text(encoding="utf-8")
    new = apply_action(old, fid, action, arg, today)
    yaml.safe_load(new)  # never write something unparsable
    path.write_text(new, encoding="utf-8")
