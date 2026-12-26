"""sort_page.py (#326): <project>/features/sort/ asks one question per name: What is this?

Three answers, stored as before: A feature of its own (confirmed), Part of another feature
(dismissed + merged_into), Not a feature (dismissed, listed under Hidden). Works without
JavaScript (each name is a plain form); assets/lookout.js shows one name at a time.
"""
import html
from pathlib import Path

ESC = html.escape


def _pile(f, hint, rank, label_of):
    if rank and rank.get("group") == "not_feature":
        return "headings", "Look like headings, not features"
    if hint and hint["kind"] == "label":
        return "twice", "Same name twice"
    if hint:
        return "parts", "Look like parts of " + label_of.get(hint["into"], hint["into"])
    return "else", "Everything else"


def _guess(hint, rank, label_of):
    if rank and rank.get("group") == "not_feature":
        return "hidden", f"not a feature, because {rank['reason']}."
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
        ranks = catalog_rank.rank(live, *catalog_rank.context(vault, project, repo))
    except Exception:
        ranks = {}
    hnt = fp.hints(feats, vault, project)
    label_of = {f["id"]: str(f.get("label") or f["id"]) for f in feats}
    options = [(f["id"], label_of[f["id"]]) for f in fp.confirmed(feats)]
    todo = [f for f in live if f.get("status") == "candidate"]
    order = {"headings": 0, "twice": 1, "parts": 2, "else": 3}
    meta = {f["id"]: _pile(f, hnt.get(f["id"]), ranks.get(f["id"]), label_of) for f in todo}
    todo.sort(key=lambda f: (order[meta[f["id"]][0]], meta[f["id"]][1], -(ranks.get(f["id"], {}).get("score", 0))))
    piles, seen = [], {}
    for f in todo:
        k, title = meta[f["id"]]
        key = k if k != "parts" else title
        if key not in seen:
            seen[key] = {"key": key, "title": title, "ids": []}
            piles.append(seen[key])
        seen[key]["ids"].append(f["id"])
    by = {f["id"]: f for f in todo}
    nav = "".join(
        f'<a class="sort-pile" href="#n-{ESC(p["ids"][0])}" data-pile-key="{ESC(p["key"])}">'
        f'<b>{ESC(p["title"])}</b><b class="n">{len(p["ids"])}</b>'
        f'<span>{ESC(", ".join(label_of[i] for i in p["ids"][:3]))}{"…" if len(p["ids"]) > 3 else ""}</span></a>'
        for p in piles)
    hidden = fp.hidden_names(feats)
    nconf = len(fp.confirmed(feats))
    items = "".join(
        _item(project, by[i], meta[i][0] if meta[i][0] != "parts" else meta[i][1], _guess(hnt.get(i), ranks.get(i), label_of),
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
        f'<div class="sort-main">{items}<div class="sort-empty"{"" if not todo else " hidden"}>{done}</div></div></div></div>')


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
.js .sort-item:not(.cur) { display: none; }
.sort-empty[hidden] { display: none; }
.sort-toast { position: fixed; bottom: 1.5rem; left: 50%; transform: translateX(-50%); display: flex; gap: 1rem; align-items: center;
  background: #2d3142; color: #fff; padding: .8rem 1.1rem; border-radius: 12px; z-index: 50; max-width: calc(100vw - 2rem); }
.sort-toast button { min-height: 44px; padding: 0 1rem; background: transparent; color: inherit; border: 1px solid #fff; border-radius: 8px; font-weight: 600; cursor: pointer; }
@media (max-width: 1100px) { .sort-item { grid-template-columns: minmax(0, 1fr); } .sort-item > .sort-evidence { grid-column: 1; grid-row: auto; } }
@media (max-width: 800px) { .sort-piles { flex-basis: 100%; } .sort-keys { margin-left: 0; width: 100%; } }
"""
