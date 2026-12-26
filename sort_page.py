"""sort_page.py (#326): <project>/features/sort/ asks one question per name: What is this?

Three answers, stored as before: A feature of its own (confirmed), Part of another feature
(dismissed + merged_into), Not a feature (dismissed, listed under Hidden). Works without
JavaScript (each name is a plain form); assets/lookout.js shows one name at a time.
"""
import html
import re
from pathlib import Path

ESC = html.escape


MIN_PART_PILE = 5  # a "looks like a part of X" pile needs this many names, else they go to Everything else
_WORDS = (("setup", "Setup guide"), ("guide", "User guide"), ("reference", "Reference page"),
          ("architecture", "Architecture notes"))


def _heads(product: str) -> set:
    """Section headings of PRODUCT.md, lower-cased."""
    return {m.group(1).strip().lower() for m in re.finditer(r"^#{1,6}\s+(.+?)\s*#*\s*$", product or "", re.M)}


def _heading_reason(f, rank, heads):
    """Why a name looks like a heading, in plain words; "" when it does not (fixed rules, no LLM)."""
    import catalog_rank
    if rank and rank.get("group") == "likely" or f.get("screens"):
        return ""
    low = str(f.get("label") or f["id"]).lower().strip()
    if low in catalog_rank._ARCH:
        return "Architecture notes"
    for w, why in _WORDS:
        if w in low:
            return why
    if low in heads:
        return "Heading in PRODUCT.md"
    return ""


def _pile(f, hint, rank, label_of, heads=frozenset()):
    if _heading_reason(f, rank, heads):
        return "headings", "Look like headings, not features"
    if hint and hint["kind"] == "label":
        return "twice", "Same name twice"
    if hint:
        return "parts", "Look like parts of " + label_of.get(hint["into"], hint["into"])
    return "else", "Everything else"


def _guess(hint, rank, label_of, why=""):
    if why:
        return "hidden", f"not a feature, because it looks like a heading ({why.lower()})."
    if hint:
        return "part", f"part of {label_of.get(hint['into'], hint['into'])}, because {hint['reason']}."
    return "", ""


def _answer(n, key, title, text, extra, checked):
    return (f'<label class="sort-answer"><input type="radio" name="answer" value="{key}"{" checked" if checked else ""}>'
            f'<span class="sa-body"><b>{title}</b><span class="sa-text">{text}</span>{extra}</span>'
            f'<kbd>{n}</kbd></label>')


def _item(project, f, pile, guess, evidence, options, first, into=""):
    fid, label = f["id"], str(f.get("label") or f["id"])
    gkey, gtext = guess
    sel = "".join(f'<option value="{ESC(i)}"{" selected" if i == into else ""}>{ESC(l)}</option>' for i, l in options if i != fid)
    picker = (f'<select class="field" name="into" aria-label="Which feature">{sel}</select>' if sel else
              '<span class="sa-text">No confirmed feature to join yet.</span>')
    guessbox = (f'<p class="sort-guess" data-ref="sort.guess"><b>Lookout’s guess:</b> {ESC(gtext)}</p>' if gtext else "")
    ans = (_answer(1, "own", "A feature of its own",
                   "It joins the feature list. The next Resync draws its map and writes its page.", "", gkey == "own")
           + _answer(2, "part", "Part of another feature",
                     "It shows inside that feature and gets no page of its own.", picker, gkey == "part")
           + _answer(3, "hidden", "Not a feature",
                     "A heading, a setup guide or a leftover. It gets hidden.", "", gkey == "hidden"))
    base = f"/features/{ESC(project)}"
    return (
        f'<section class="sort-item" id="n-{ESC(fid)}" data-id="{ESC(fid)}" data-pile="{pile}" data-ref="sort.question"'
        f'{" data-first" if first else ""}>'
        f'<div class="sort-pos" data-pos></div>'
        f'<div class="sort-title" data-ref="sort.rename"><h2 data-name>{ESC(label)}</h2>'
        f'<details class="sort-rename"><summary>Change name</summary>'
        f'<form class="sort-rename-form" method="post" action="{base}/rename">'
        f'<input type="hidden" name="id" value="{ESC(fid)}"><label class="sort-rename-label">Name shown in Lookout'
        f'<input class="field" name="label" value="{ESC(label)}"></label>'
        f'<button type="submit" class="btn btn-secondary">Save name</button>'
        f'<button type="reset" class="btn sort-cancel">Cancel</button></form></details></div>'
        f'{guessbox}'
        f'<form class="sort-form" method="post" action="{base}/answer"><input type="hidden" name="id" value="{ESC(fid)}">'
        f'<fieldset><legend>What is this?</legend>{ans}</fieldset>'
        f'<div class="sort-buttons"><button type="submit" class="btn btn-primary">Save and show next</button>'
        f'<button type="button" class="btn btn-secondary sort-skip">Skip</button>'
        f'<span class="sort-keys">Keys 1, 2, 3, then Enter</span></div></form>'
        f'<aside class="sort-evidence">{evidence}</aside></section>')


def _panel(project, pl, by, label_of, why, hnt, fp):
    base = f"/features/{ESC(project)}"
    n = len(pl["ids"])
    if pl["kind"] == "headings":
        rows = "".join(
            f'<label class="sort-row"><input type="checkbox" name="id" value="{ESC(i)}" checked>'
            f'<b>{ESC(label_of[i])}</b><span class="sort-why">{ESC(why[i])}</span>'
            f'<a href="#n-{ESC(i)}" aria-label="Look at {ESC(label_of[i])}">Look</a></label>' for i in pl["ids"])
        return (f'<section class="sort-panel" id="{pl["slug"]}" data-slug="{pl["slug"]}" data-ref="sort.pile" data-kind="headings">'
                f'<form class="sort-pile-form" method="post" action="{base}/batch"><input type="hidden" name="action" value="dismiss">'
                f'<div class="sort-panel-head"><div><h2>Are these just headings?</h2>'
                f'<p class="muted">{n} names that look like document sections, not things the app does.</p></div>'
                f'<button type="submit" class="btn btn-primary" data-hide>Hide these {n}</button></div>{rows}</form></section>')
    def tag(i):  # two names with the very same words are told apart by their id
        lab = label_of.get(i, i)
        return f"{lab} ({i})" if sum(1 for v in label_of.values() if v == lab) > 1 else lab

    def keep(gone, stay):  # keeping `stay` merges `gone` into it (stored as dismissed + merged_into)
        return (f'<form class="sort-keep-form" method="post" action="{base}/answer"><input type="hidden" name="answer" value="part">'
                f'<input type="hidden" name="id" value="{ESC(gone)}"><input type="hidden" name="into" value="{ESC(stay)}">'
                f'<button type="submit" class="btn btn-secondary" data-gone="{ESC(gone)}">Keep {ESC(tag(stay))}</button></form>')
    rows = ""
    for i in pl["ids"]:
        o = hnt[i]["into"]
        rows += (f'<div class="sort-twice" data-id="{ESC(i)}"><div class="sort-twice-names"><b>{ESC(tag(i))}</b>'
                 f'<span class="sort-why">same name as {ESC(tag(o))}</span></div>'
                 f'<div class="sort-twice-keep">{keep(o, i) if o in by else ""}{keep(i, o)}</div></div>')
    return (f'<section class="sort-panel" id="{pl["slug"]}" data-slug="{pl["slug"]}" data-ref="sort.pile" data-kind="twice">'
            f'<div class="sort-panel-head"><div><h2>Is this the same name twice?</h2>'
            f'<p class="muted">{n} names that match another name. Keep one and the other joins it.</p></div></div>{rows}</section>')


def render_sort(vault, project, targets_yaml=None) -> str:
    import catalog_rank
    import features_page as fp
    vault = Path(vault)
    feats = fp.load(vault, project)
    live = [f for f in feats if not f.get("merged_into")]
    repo, github = fp._repo_info(project, targets_yaml)
    try:
        cindex = fp.feature_catalog.latest_code_index(vault, project)
    except Exception:
        cindex = None
    try:
        ctx = catalog_rank.context(vault, project, repo)
        ranks = catalog_rank.rank(live, *ctx)
        heads = _heads(ctx[1])
    except Exception:
        ranks, heads = {}, set()
    hnt = fp.hints(feats, vault, project)
    label_of = {f["id"]: str(f.get("label") or f["id"]) for f in feats}
    options = [(f["id"], label_of[f["id"]]) for f in fp.confirmed(feats)]
    todo = [f for f in live if f.get("status") == "candidate"]
    why = {f["id"]: _heading_reason(f, ranks.get(f["id"]), heads) for f in todo}
    meta = {f["id"]: _pile(f, hnt.get(f["id"]), ranks.get(f["id"]), label_of, heads) for f in todo}
    sizes = {}
    for k, t in meta.values():
        sizes[t] = sizes.get(t, 0) + 1
    for i, (k, t) in list(meta.items()):  # a parts pile needs 5 or more names
        if k == "parts" and sizes[t] < MIN_PART_PILE:
            meta[i] = ("else", "Everything else")
    order = {"headings": 0, "twice": 1, "parts": 2, "else": 3}
    todo.sort(key=lambda f: (order[meta[f["id"]][0]], meta[f["id"]][1], -(ranks.get(f["id"], {}).get("score", 0))))
    piles, seen = [], {}
    for f in todo:
        k, title = meta[f["id"]]
        key = k if k != "parts" else title
        if key not in seen:
            seen[key] = {"key": key, "kind": k, "title": title, "ids": []}
            piles.append(seen[key])
        seen[key]["ids"].append(f["id"])
    by = {f["id"]: f for f in todo}
    for n, pl in enumerate(piles):
        pl["slug"] = f"pile-{n}"
    nav = "".join(
        f'<a class="sort-pile" href="#{pl["slug"] if pl["kind"] in ("headings", "twice") else "n-" + ESC(pl["ids"][0])}" '
        f'data-pile-key="{ESC(pl["key"])}"{" data-panel=" + chr(34) + pl["slug"] + chr(34) if pl["kind"] in ("headings", "twice") else ""}>'
        f'<b>{ESC(pl["title"])}</b><b class="n">{len(pl["ids"])}</b>'
        f'<span>{ESC(", ".join(label_of[i] for i in pl["ids"][:3]))}{"…" if len(pl["ids"]) > 3 else ""}</span></a>'
        for pl in piles)
    panels = "".join(_panel(project, pl, by, label_of, why, hnt, fp) for pl in piles if pl["kind"] in ("headings", "twice"))
    hidden = fp.hidden_names(feats)
    nconf = len(fp.confirmed(feats))
    items = "".join(
        _item(project, by[i], meta[i][0] if meta[i][0] != "parts" else meta[i][1], _guess(hnt.get(i), ranks.get(i), label_of, why.get(i, "")),
              fp._evidence_panel(by[i], repo, github, cindex).replace("Code it points to", "Where it is in the code"),
              options, n == 0, (hnt.get(i) or {}).get("into", ""))
        for n, i in enumerate(f["id"] for f in todo))
    done = ('<p class="sort-done">Nothing left to sort. <a href="../">Back to Features</a></p>')
    return (
        f'<div class="sort" data-project="{ESC(project)}">'
        f'<div class="sort-head"><div><a href="../">Features</a><h1 class="page-title">Sort names</h1></div>'
        f'<div class="sort-progress"><span><b data-left>{len(todo)}</b> left</span>'
        f'<span class="muted"><b data-feats>{nconf}</b> features so far</span>'
        f'<progress max="{max(1, len(todo) + nconf)}" value="{nconf}"></progress></div></div>'
        f'<div class="sort-cols"><nav class="sort-piles" aria-label="Piles" data-ref="sort.piles">{nav}'
        f'<p class="muted">Nothing is deleted. Anything you hide stays under '
        f'<a href="hidden.html">Hidden (<span data-hidden>{len(hidden)}</span>)</a>.</p></nav>'
        f'<div class="sort-main">{panels}{items}<div class="sort-empty"{"" if not todo else " hidden"}>{done}</div></div></div></div>')


def render_hidden(vault, project) -> str:
    import features_page as fp
    feats = fp.load(Path(vault), project)
    hidden = fp.hidden_names(feats)
    rows = "".join(
        f'<li data-id="{ESC(f["id"])}"><span>{ESC(str(f.get("label") or f["id"]))}</span>'
        f'<form method="post" action="/features/{ESC(project)}/restore"><input type="hidden" name="id" value="{ESC(f["id"])}">'
        f'<button type="submit" class="btn btn-secondary">Bring back</button></form></li>' for f in hidden)
    body = (f'<ul class="sort-hidden-list">{rows}</ul>' if hidden else '<p>No names are hidden.</p>')
    return (f'<div class="sort"><a href="../">Features</a><h1 class="page-title">Hidden names</h1>'
            f'<p class="muted">Nothing is deleted. A name you bring back returns to the names left to sort. '
            f'<a href="./">Back to Sort names</a></p>{body}</div>')


CSS = """
.sort-head { display: flex; align-items: flex-end; justify-content: space-between; gap: 1.2rem; flex-wrap: wrap; margin-bottom: 1.2rem; }
.sort-progress { width: min(100%, 19rem); display: flex; flex-wrap: wrap; justify-content: space-between; gap: .3rem; }
.sort-progress progress { width: 100%; height: 8px; accent-color: #2d3142; }
.sort-cols { display: flex; gap: 1.25rem; align-items: flex-start; flex-wrap: wrap; }
.sort-piles { flex: 0 0 20rem; display: flex; flex-direction: column; gap: .5rem; }
.sort-pile { display: grid; grid-template-columns: 1fr auto; gap: 2px .8rem; padding: .85rem 1rem; border-radius: 11px;
  background: #fff; border: 1px solid var(--border, #d9dce3); text-decoration: none; color: inherit; }
.sort-pile.on { border: 2px solid #2d3142; } .sort-pile span { grid-column: 1 / -1; color: #4f5d75; font-size: .9rem; }
.sort-main { flex: 1 1 28rem; min-width: 0; display: flex; flex-direction: column; gap: 1.2rem; }
.sort-item { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 23rem); gap: 1rem 1.25rem; align-items: start;
  background: #fff; border: 1px solid var(--border, #d9dce3); border-radius: 12px; padding: 1.4rem; }
.sort-item > .sort-pos, .sort-item > .sort-title, .sort-item > .sort-guess, .sort-item > .sort-form { grid-column: 1; }
.sort-item > .sort-evidence { grid-column: 2; grid-row: 1 / span 4; }
.sort-pos { color: #4f5d75; font-size: .9rem; }
.sort-title { display: flex; align-items: center; flex-wrap: wrap; gap: .3rem .8rem; }
.sort-title h2 { margin: 0; font-family: 'Instrument Serif', serif; font-weight: 400; font-size: 2.3rem; line-height: 1.1; }
.sort-rename summary { cursor: pointer; color: var(--link, #2e5aa8); text-decoration: underline; min-height: 40px; display: inline-flex; align-items: center; }
.sort-rename[open] summary { display: none; }
.sort-title:has(.sort-rename[open]) h2 { display: none; }
.sort-rename-form { display: flex; flex-wrap: wrap; align-items: flex-end; gap: .6rem; }
.sort-rename-label { display: flex; flex-direction: column; gap: .2rem; font-size: .9rem; color: #4f5d75; }
.sort-rename-form .field { min-width: 15rem; font-size: 1.1rem; }
.sort-cancel { background: transparent; border-color: transparent; }
.sort-guess { margin: 0; padding: .8rem 1rem; border-radius: 10px; background: #eef1f7; }
.sort-form fieldset { border: 0; margin: 0; padding: 0; display: flex; flex-direction: column; gap: .6rem; }
.sort-form legend { font-weight: 600; font-size: 1.15rem; margin-bottom: .6rem; padding: 0; }
.sort-answer { display: flex; gap: .9rem; padding: 1rem 1.1rem; border-radius: 11px; border: 1px solid #c9cdd6; background: #fff; cursor: pointer; }
.sort-answer:has(input:checked) { border: 2px solid #2d3142; padding: calc(1rem - 1px) calc(1.1rem - 1px); background: #f7f8fc; }
.sort-answer input[type=radio] { width: 20px; height: 20px; margin: 2px 0 0; accent-color: #2d3142; flex: none; }
.sa-body { flex: 1; display: flex; flex-direction: column; gap: .15rem; min-width: 0; }
.sa-text { color: #4f5d75; } .sa-body .field { margin-top: .6rem; max-width: 19rem; min-height: 44px; }
.sort-answer kbd { align-self: flex-start; font: 13px 'Geist Mono', monospace; color: #4f5d75; border: 1px solid #c9cdd6; border-radius: 5px; padding: 2px 8px; }
.sort-buttons { display: flex; flex-wrap: wrap; align-items: center; gap: .6rem; margin-top: 1rem; }
.sort-keys { margin-left: auto; color: #4f5d75; font-size: .9rem; }
.sort-evidence .evidence-panel { background: transparent; }
.sort-evidence .why { display: none; }
.content a.sort-pile, .content a.sort-pile:hover { color: #2d3142; }
.sort-hidden-list { list-style: none; padding: 0; display: flex; flex-direction: column; gap: .5rem; max-width: 40rem; }
.sort-hidden-list li { display: flex; justify-content: space-between; align-items: center; gap: 1rem; padding: .6rem 1rem; background: #fff; border: 1px solid var(--border, #d9dce3); border-radius: 10px; }
.js .sort-item:not(.cur), .js .sort-panel:not(.cur) { display: none; }
.sort-panel { background: #fff; border: 1px solid var(--border, #d9dce3); border-radius: 12px; }
.sort-panel-head { display: flex; align-items: center; justify-content: space-between; gap: 1.2rem; flex-wrap: wrap; padding: 1.2rem 1.1rem; }
.sort-panel-head h2 { margin: 0; font-family: 'Instrument Serif', serif; font-weight: 400; font-size: 1.9rem; line-height: 1.1; }
.sort-panel-head p { margin: .25rem 0 0; }
.sort-row, .sort-twice { display: flex; align-items: center; gap: .9rem; min-height: 46px; padding: .3rem 1.1rem; border-top: 1px solid #eceef2; }
.sort-row b { flex: 1; font-weight: 500; min-width: 0; } .sort-row input { width: 20px; height: 20px; accent-color: #2d3142; flex: none; }
.sort-why { color: #4f5d75; } .sort-row .sort-why { width: min(17.5rem, 35%); }
.sort-row a { min-height: 44px; display: inline-flex; align-items: center; padding: 0 .4rem; }
.sort-twice-names { flex: 1; display: flex; flex-direction: column; min-width: 0; } .sort-twice-keep, .sort-keep-form { display: flex; flex-wrap: wrap; gap: .5rem; }
.sort-twice { padding-top: .5rem; padding-bottom: .5rem; flex-wrap: wrap; }
@media (max-width: 800px) { .sort-row { flex-wrap: wrap; } .sort-row .sort-why { width: auto; order: 3; flex-basis: 100%; padding-left: 2.1rem; } }
.sort-empty[hidden], .sort-row[hidden], .sort-twice[hidden] { display: none; }
.sort-toast { position: fixed; bottom: 1.5rem; left: 50%; transform: translateX(-50%); display: flex; gap: 1rem; align-items: center;
  background: #2d3142; color: #fff; padding: .8rem 1.1rem; border-radius: 12px; z-index: 50; max-width: calc(100vw - 2rem); }
.sort-toast button { min-height: 44px; padding: 0 1rem; background: transparent; color: inherit; border: 1px solid #fff; border-radius: 8px; font-weight: 600; cursor: pointer; }
@media (max-width: 1100px) { .sort-item { grid-template-columns: minmax(0, 1fr); } .sort-item > .sort-evidence { grid-column: 1; grid-row: auto; } }
@media (max-width: 800px) { .sort-piles { flex-basis: 100%; } .sort-keys { margin-left: 0; width: 100%; } }
"""
