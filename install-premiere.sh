#!/usr/bin/env bash
# One command: installs Smart Clean (if needed) and adds its panel to Premiere Pro.
HERE="$(cd "$(dirname "$0")" && pwd)"
if [ ! -f "$HERE/.venv/.smart-clean-ready-1.1" ]; then
  "$HERE/install.sh" "$@" || exit 1
fi
exec "$HERE/.venv/bin/python" "$HERE/premiere-panel/install_panel.py" "$@"
