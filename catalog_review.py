"""catalog_review.py — human review actions on vault/projects/<target>/features.yaml.

Actions: confirm, merge (into another feature), rename, dismiss. Each edits only
the targeted entry's lines, so comments and other entries stay byte-identical,
and each is written only when explicitly called (the serve_site POST endpoints).

Merged and dismissed entries are both stored as status `dismissed`; a merge also
sets `merged_into`. Seeding keeps confirmed/dismissed entries verbatim, so both
survive a reseed.
"""
import datetime
import re
from pathlib import Path

import yaml

import catalog_seed
import feature_catalog

ACTIONS = ("confirm", "merge", "rename", "dismiss", "undo", "restore", "answer")
ANSWERS = {"own": "confirm", "part": "merge", "hidden": "dismiss"}  # #326: the one question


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
    if action == "undo":
        return _restore(lines, start, end, fid, arg)
    arg = (arg or "").strip()
    if action == "answer":
        raise ReviewError("answer is mapped to confirm, merge or dismiss before it is applied")
    if action == "restore":  # bring a hidden name back to the names left to sort
        chunk = _set(_set("".join(lines[start:end]), "status", "candidate"), "merged_into", None)
        chunk = _set(chunk, "updated", today)
        return "".join(lines[:start]) + chunk + "".join(lines[end:])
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
    chunk = "".join(lines[start:end])
    if action == "confirm":
        chunk = _set(chunk, "status", "confirmed")
        chunk = _set(chunk, "merged_into", None)
    elif action == "dismiss":
        chunk = _set(chunk, "status", "dismissed")
    elif action == "rename":
        chunk = _set(chunk, "label", arg)
    else:
        chunk = _set(chunk, "status", "dismissed")
        chunk = _set(chunk, "merged_into", arg)
    chunk = _set(chunk, "updated", today)
    return "".join(lines[:start]) + chunk + "".join(lines[end:])


def _scalar(v) -> str:
    return yaml.safe_dump(str(v), default_style=None, width=10**6).split("\n...")[0].rstrip("\n")


def _set(chunk: str, key: str, value) -> str:
    """Set (or with None, drop) one top-level scalar key inside a single entry's text,
    touching only that line so every other byte of the entry is preserved."""
    ls = chunk.splitlines(keepends=True)
    pat = re.compile(r"^(\s*(?:- )?)" + re.escape(key) + r":(?:\s|$)")
    idx = next((i for i, l in enumerate(ls) if pat.match(l)), None)
    if value is None:
        if idx is not None:
            del ls[idx]
        return "".join(ls)
    text = _scalar(value) if key != "updated" else f"'{value}'"
    if idx is not None:
        m = pat.match(ls[idx])
        nl = "\n" if ls[idx].endswith("\n") else ""
        ls[idx] = f"{m.group(1)}{key}: {text}{nl}"
        return "".join(ls)
    first = ls[0]
    indent = " " * (len(first) - len(first.lstrip(" ")) + (2 if first.lstrip().startswith("- ") else 0))
    if not ls[-1].endswith("\n"):
        ls[-1] += "\n"
    ls.append(f"{indent}{key}: {text}\n")
    return "".join(ls)


def entry_chunk(text: str, fid: str) -> str:
    """The verbatim source lines of one feature entry (used as the undo token)."""
    lines = text.splitlines(keepends=True)
    for start, end, d, _ in catalog_seed._item_slices(text):
        if (d or {}).get("id") == fid:
            return "".join(lines[start:end])
    raise ReviewError(f"no feature {fid!r}", 404)


def _restore(lines, start, end, fid, chunk) -> str:
    try:
        parsed = yaml.safe_load(chunk or "")
    except yaml.YAMLError:
        raise ReviewError("undo token is not valid yaml") from None
    if not (isinstance(parsed, list) and len(parsed) == 1 and isinstance(parsed[0], dict)
            and parsed[0].get("id") == fid):
        raise ReviewError("undo token does not match this feature")
    return "".join(lines[:start]) + chunk + "".join(lines[end:])


def review(vault, target: str, fid: str, action: str, arg: str = "", today=None):
    if action == "answer":  # arg is "own", "part:<id>" or "hidden"
        kind, _, into = (arg or "").partition(":")
        if kind not in ANSWERS:
            raise ReviewError(f"unknown answer {kind!r}")
        action, arg = ANSWERS[kind], into
    path = Path(vault) / "projects" / target / "features.yaml"
    if not path.is_file():
        raise ReviewError("no features.yaml for target", 404)
    old = path.read_text(encoding="utf-8")
    new = apply_action(old, fid, action, arg, today)
    yaml.safe_load(new)  # never write something unparsable
    path.write_text(new, encoding="utf-8")
    return entry_chunk(old, fid) if action != "undo" else None


BATCH_ACTIONS = ("confirm", "dismiss", "merge")


def review_batch(vault, target: str, ids, action: str, arg: str = "", today=None):
    """Apply confirm/dismiss/merge to many entries as ONE read and ONE write.

    Returns the whole original file text, which is the undo token (restore_batch)."""
    if action not in BATCH_ACTIONS:
        raise ReviewError(f"unknown batch action {action!r}", 404)
    ids = list(dict.fromkeys(i for i in ids if i))
    if not ids:
        raise ReviewError("no features selected")
    if action == "merge" and (arg or "").strip() in ids:
        raise ReviewError("merge target cannot be one of the selected features")
    path = Path(vault) / "projects" / target / "features.yaml"
    if not path.is_file():
        raise ReviewError("no features.yaml for target", 404)
    old = path.read_text(encoding="utf-8")
    new = old
    for fid in ids:  # all in memory; nothing is written unless every id applies
        new = apply_action(new, fid, action, arg, today)
    yaml.safe_load(new)
    path.write_text(new, encoding="utf-8")
    return old


def restore_batch(vault, target: str, token: str) -> None:
    """Undo a batch: put back the exact pre-batch file text."""
    path = Path(vault) / "projects" / target / "features.yaml"
    if not path.is_file():
        raise ReviewError("no features.yaml for target", 404)

    def _ids(text):
        try:
            return sorted(str((d or {}).get("id")) for _, _, d, _ in catalog_seed._item_slices(text))
        except Exception:
            raise ReviewError("undo token is not valid yaml") from None

    try:
        yaml.safe_load(token or "")
    except yaml.YAMLError:
        raise ReviewError("undo token is not valid yaml") from None
    if not token or _ids(token) != _ids(path.read_text(encoding="utf-8")):
        raise ReviewError("undo token does not match this catalog")
    path.write_text(token, encoding="utf-8")
