# Feature catalog

`vault/projects/<target>/features.yaml` is a **human-owned** file: the pipeline
never writes it. It lists one entry per feature under a top-level `features:` key.

| field | notes |
|---|---|
| `id` | unique slug |
| `label` | display name |
| `area` | grouping |
| `status` | `confirmed`, `candidate` or `dismissed` |
| `merged_into` | id of the feature this one was folded into |
| `screens` | screen files |
| `entry_points` | routes (`GET /x`), job names, or `file.py::function` symbols |
| `files` | source files |
| `evidence` | list of source strings |
| `created`, `updated` | dates |

Schema: `schemas/feature_catalog.schema.json`. Parser and lint: `feature_catalog.py`.

## Lint rules

- `unknown-status` — status not in the list above.
- `duplicate-id` — two entries share an id.
- `missing-merged-into` — `merged_into` names an id not in the catalog.
- `missing-entry-point` — an entry point is absent from the latest
  `code_index.json` under `vault/projects/<target>/raw/`.

Each finding names the feature id and offending value:
`python3 feature_catalog.py <target>` (exit 1 on findings).
