# Design system

Tokens live in `site/assets/lookout.css` — the only file that holds colour
values. `render_site.py` links it on every page (plus Google Fonts and a
system-font fallback stack) and its own `style.css` refers to tokens only.
Values are derived from the `DESIGN.md` palette; light is on bare `:root`, dark
overrides under `prefers-color-scheme: dark`. `scripts/check_contrast.py`
enforces ≥ 4.5:1 on `--paper` for every text role in both schemes.

## Colour tokens

| Token | Role | Derived from | Used in |
|---|---|---|---|
| `--paper` | page background | DESIGN `--bg` | body, `.tree a:hover`, inputs (via `--bg`) |
| `--paper-2` | raised surface | DESIGN `--surface` | sidebar, tables, cards, frontmatter, code blocks (via `--surface`, `--code-bg`) |
| `--ink` | body text | DESIGN `--text` | prose, brand, headings (via `--text`) |
| `--muted` | secondary text | DESIGN `--text-muted` | provenance, breadcrumb, counts (via `--text-muted`) |
| `--soft` | tertiary / disabled; **not a text role** (decoration only, below 4.5:1) | no equivalent; tint between muted and rule | reserved |
| `--rule` | hairline borders | DESIGN `--border` | all 1px borders (via `--border`) |
| `--rule-solid` | stronger divider | no equivalent; shade of rule | reserved |
| `--accent` | emphasis, active state, arrowheads | DESIGN `--accent` | active tree item, focus rings, SVG arrowheads |
| `--accent-tint` | accent wash | no equivalent; tint of accent | reserved |
| `--link` | hyperlinks | no equivalent; darker shade of accent (light), lighter (dark) | reserved for links |
| `--series-1` | chart series 1 | accent | diagrams |
| `--series-2` | chart series 2 | new: warm brown | diagrams |
| `--series-3` | chart series 3 | new: green | diagrams |
| `--series-4` | chart series 4 | new: magenta | diagrams |
| `--series-5` | chart series 5 | new: olive | diagrams |

No DESIGN.md colour failed the contrast check, so none were adjusted. Series
2–5 and `--soft`, `--rule-solid`, `--accent-tint`, `--link` are new values
picked to sit with the existing palette.

## Legacy aliases

`render_site.py`'s `style.css` keeps the names DESIGN.md already documents and
maps them to tokens: `--bg`→`--paper`, `--surface`/`--code-bg`→`--paper-2`,
`--border`→`--rule`, `--text`→`--ink`, `--text-muted`→`--muted`, `--font`→
`--font-node`, `--mono`→`--font-label`.

## Type tokens

| Token | Role | Family |
|---|---|---|
| `--font-title` | titles | Instrument Serif, Georgia, serif |
| `--font-node` | node names (600) | Geist, system sans stack |
| `--font-label` | sublabels and eyebrows | Geist Mono, system mono stack |

Helper classes: `.type-title`, `.type-node-name`, `.type-sublabel`, `.type-eyebrow`.
