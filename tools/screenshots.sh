#!/bin/sh
# Regenerate the README pictures in docs/images/ (SVGs of terminal output).
set -eu
cd "$(dirname "$0")/.."
export PYTHONPATH="$PWD/src${PYTHONPATH:+:$PYTHONPATH}"
py=${PYTHON:-python3}
shot() { "$py" tools/termshot.py "$@"; }

shot docs/images/logo.svg --title bonsai --cols 72 -- "$py" -c 'from bonsai import ui
ui.logo([ui.style("bonsai", "leaf", "bold"), "", "a 27B coding agent on a 16 GB Mac",
         ui.muted("Ternary Bonsai 2.5 · llama.cpp · Kilo"), ui.muted("local · private · unattended")])'
shot docs/images/help.svg --title bonsai --cols 96 --animate --type bonsai --delay 0.04 -- "$py" -m bonsai
shot docs/images/task.svg --title "bonsai task" --cols 108 --animate --delay 0.45 --hold 15 -- "$py" tools/example_task.py
shot docs/images/task-end.svg --title "bonsai task" --cols 108 -- "$py" tools/example_end.py
echo "updated docs/images: logo.svg, help.svg (animated), task.svg (animated), task-end.svg"
