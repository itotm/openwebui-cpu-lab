#!/bin/bash
# Tests on another machine: bash tests/on.sh DESTINATION[:FOLDER] PYTHON [arguments of run.py]
# Copies the shared sources to a folder of their own (default: shared/work) and runs the tests there with that Python.
set -e
cd "$(dirname "$0")/.."
host="${1%%:*}"; folder="shared/work"; case "$1" in *:*) folder="${1#*:}";; esac
python="$2"; shift 2
ssh "$host" "mkdir -p '$folder'"
rsync -a --delete --exclude attrezzi --exclude __pycache__ ./ "$host:$folder/"
ssh "$host" "cd '$folder' && '$python' -B tests/run.py $*"
