#!/usr/bin/env bash
# Build the static site from the local vault, then serve it in the foreground.
set -euo pipefail
cd "$(dirname "$0")/../.."
PORT="${PORT:-9150}"
PY=.venv/bin/python
"$PY" render_site.py >/dev/null
exec "$PY" serve_site.py --port "$PORT" --bind 127.0.0.1
