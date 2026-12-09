#!/bin/bash
# Downloads the downloadable rows of one manifest group with scarica-parallelo.sh (N connections per file),
# then checks the sha256 like scarica-manifest.py, renames the file and adds it to .sha256-verificati.
# Usage: scarica-gruppo-parallelo.sh MANIFESTO GRUPPO [N]
set -uo pipefail
man=$1; gruppo=$2; n=${3:-16}
radice=/home/user/.local/share/ai/modelli
errori=0
while IFS=$'\t' read -r g cart nome repo perc byte sha stato _; do
    [ "$g" = "$gruppo" ] || continue
    case "$stato" in OK|RINOMINATO) ;; *) continue ;; esac
    d="$radice/$cart"; mkdir -p "$d"; f="$d/$nome"
    if [ -f "$f" ] && grep -q "  $nome\$" "$d/.sha256-verificati" 2>/dev/null; then echo "$(date +%T) già fatto $nome"; continue; fi
    [ -f "$f.parziale" ] || : > "$f.parziale"
    url="https://huggingface.co/$repo/resolve/main/$perc"
    echo "$(date +%T) scarico $nome ($((byte / 1000000)) MB)"
    if [ "$(stat -c %s "$f.parziale")" -lt "$byte" ]; then
        /home/user/.local/share/ai/bin/scarica-parallelo.sh "$url" "$f.parziale" "$byte" "$n" || { echo "ERRORE scaricamento $nome"; errori=$((errori+1)); continue; }
    fi
    reale=$(sha256sum "$f.parziale" | cut -d' ' -f1)
    if [ "$reale" != "$sha" ]; then echo "$(date +%T) DIVERSO $nome: atteso $sha, reale $reale"; errori=$((errori+1)); continue; fi
    mv "$f.parziale" "$f"; echo "$reale  $nome" >> "$d/.sha256-verificati"; echo "$(date +%T) OK $nome"
done < "$man"
echo "$(date +%T) FINE gruppo $gruppo: $errori errori"
[ $errori -eq 0 ] && touch "/home/user/.local/share/ai/log/scaricati-$gruppo"
