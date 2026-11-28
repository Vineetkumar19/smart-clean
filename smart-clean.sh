#!/usr/bin/env bash
# Usage:  ./smart-clean.sh ["video.mp4" | folder] [options]     (installs itself on first run)
HERE="$(cd "$(dirname "$0")" && pwd)"
if [ ! -f "$HERE/.venv/.smart-clean-ready-1.1" ]; then
  "$HERE/install.sh" || exit 1
fi
export SMART_CLEAN_HOME="$HERE"
export PYTHONPATH="$HERE${PYTHONPATH:+:$PYTHONPATH}"
exec "$HERE/.venv/bin/python" -m smart_clean "$@"
