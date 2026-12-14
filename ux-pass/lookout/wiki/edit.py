p = "wiki_page.py"
s = open(p).read()


def rep(a, b):
    global s
    assert a in s, a
    s = s.replace(a, b)


rep('<main class="wiki-main">{head}{calc_sec}{settings}{api_sec}{hist_sec}{q_sec}{i_sec}</main></div>',
    '<div class="wiki-main">{head}{calc_sec}{settings}{api_sec}{hist_sec}{q_sec}{i_sec}</div></div>')
rep('f\'<a class="step-num" href="#step-{s["n"]}">{s["n"]}</a>',
    'f\'<a class="step-num" href="#step-{s["n"]}" aria-label="Step {s["n"]}">{s["n"]}</a>')
rep('what = f\'Used in step {used["n"]}: {used["title"]}\'', 'what = f\'Step {used["n"]}: {used["title"]}\'')
rep('what = f\'Tunes the calculation in step {near["n"]}: {near["title"]}\'', 'what = f\'Near step {near["n"]}: {near["title"]}\'')
rep('what = f"Tuning value defined in {Path(file).name}"', 'what = f"Defined in {Path(file).name}"')
rep('<span>No screen shows this feature directly.</span>',
    '<span>No screen links to this feature, so there is no capture to show. Screens that use it appear here once the capture config names it.</span>')
HIST = "<p>No history recorded for this feature yet. Decisions you record under Open questions land here.</p>"
rep('return body + "<p>No history recorded for this feature yet.</p>"', 'return body + "' + HIST + '"')
rep('or "<p>No history recorded for this feature yet.</p>"', 'or "' + HIST + '"')
rep('else "<p>None.</p>"\n    q_sec', 'else "<p>No open questions. Every step was checked against the code.</p>"\n    q_sec')
rep('else "<p>None.</p>") + "</section>")', 'else "<p>No known issues for this feature.</p>") + "</section>")')
rep("A step that couldn\\'t be checked becomes an open question.</p>'",
    "{bad_note}A step that couldn\\'t be checked becomes an open question.</p>'")
rep("""    calc_sec = ('<section class="wiki-section" id="calc" aria-labelledby="calc-h"><h2 id="calc-h">How it is calculated</h2>'
                '<p class="muted">""", """    calc_sec = ('<section class="wiki-section" id="calc" aria-labelledby="calc-h"><h2 id="calc-h">How it is calculated</h2>'
                f'<p class="muted">""")
rep("    calc = \"\".join(_step_card",
    "    nbad = len(flagged)\n"
    "    bad_note = (f'{nbad} of {len(steps)} step{\"\" if nbad == 1 else \"s\"} disagree with the docs. ' if nbad else '')\n"
    "    calc = \"\".join(_step_card")
rep('''               + render_md(api_md) + "</section>")''',
    '''               + re.sub(r"(<p>Access: [^<]*Columns:)(.*?)(</p>)", _fold_columns, render_md(api_md), flags=re.S)
               + "</section>")''')
rep("def _setting_rows", '''def _fold_columns(m) -> str:
    """Long column lists fold into a details; the names stay in the DOM without JS."""
    cols = re.findall(r"<code>.*?</code>", m.group(2), flags=re.S)
    if len(cols) <= 8:
        return m.group(0)
    return (f'{m.group(1)} {"".join(cols[:8])} <details class="cols-more"><summary>{len(cols) - 8} more columns</summary>'
            f'{"".join(cols[8:])}</details>{m.group(3)}')


def _setting_rows''')
open(p, "w").write(s)
