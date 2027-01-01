#!/bin/bash
# Prove su un'altra macchina: bash prove/su.sh DESTINAZIONE[:CARTELLA] PYTHON [argomenti di prova.py]
# Copia la versione unica in una cartella sua (predefinita: versione-unica/lavoro) e lancia lì le prove con quel Python.
set -e
cd "$(dirname "$0")/.."
host="${1%%:*}"; cartella="versione-unica/lavoro"; case "$1" in *:*) cartella="${1#*:}";; esac
python="$2"; shift 2
ssh "$host" "mkdir -p '$cartella'"
rsync -a --delete --exclude attrezzi --exclude __pycache__ ./ "$host:$cartella/"
ssh "$host" "cd '$cartella' && '$python' -B prove/prova.py $*"
