#!/bin/bash
# Downloads the Hugging Face rows of one manifest group with scarica-parallelo.sh (N connections per file), then checks the sha256
# (the size where the manifest has none) like scarica-manifest.py, renames the file and adds it to .sha256-verificati.
# Rows with a full address (Civitai needs a key) or without a size are left to scarica-manifest.py.
# Usage: scarica-gruppo-parallelo.sh MANIFESTO GRUPPO [N]
set -uo pipefail
man=$1; gruppo=$2; n=${3:-16}
base=$HOME/.local/share/ai; qui=$(dirname "$(readlink -f "$0")")
errori=0; lasciati=0
while IFS=$'\x1f' read -r g cart nome repo perc byte sha stato _; do   # not a tab: read would join the empty fields
    [ "$g" = "$gruppo" ] || continue
    case "$stato" in OK|RINOMINATO) ;; *) continue ;; esac
    d="$base/modelli/$cart"; mkdir -p "$d"; f="$d/$nome"
    if [ -f "$f" ] && grep -qF "  $nome" "$d/.sha256-verificati" 2>/dev/null; then echo "$(date +%T) già fatto $nome"; continue; fi
    if [[ "$repo" == http* || -z "$byte" ]]; then echo "$(date +%T) da fare con scarica-manifest.py: $nome"; lasciati=$((lasciati+1)); continue; fi
    [ -f "$f.parziale" ] || : > "$f.parziale"
    echo "$(date +%T) scarico $nome ($((byte / 1000000)) MB)"
    if [ "$(stat -c %s "$f.parziale")" -lt "$byte" ]; then
        bash "$qui/scarica-parallelo.sh" "https://huggingface.co/$repo/resolve/main/$perc" "$f.parziale" "$byte" "$n" </dev/null \
            || { echo "ERRORE scaricamento $nome"; errori=$((errori+1)); continue; }
    fi
    reale=$(sha256sum "$f.parziale" | cut -d' ' -f1)
    if [ -n "$sha" ] && [ "$reale" != "$sha" ]; then echo "$(date +%T) DIVERSO $nome: atteso $sha, reale $reale"; errori=$((errori+1)); continue; fi
    if [ "$(stat -c %s "$f.parziale")" -ne "$byte" ]; then echo "$(date +%T) DIMENSIONE DIVERSA $nome"; errori=$((errori+1)); continue; fi
    mv "$f.parziale" "$f"; echo "$reale  $nome" >> "$d/.sha256-verificati"; echo "$(date +%T) OK $nome"
done < <(tr '\t' '\037' < "$man")
echo "$(date +%T) FINE gruppo $gruppo: $errori errori, $lasciati per scarica-manifest.py"
[ $errori -eq 0 ] && [ $lasciati -eq 0 ] && mkdir -p "$base/log" && touch "$base/log/scaricati-$gruppo"
[ $errori -eq 0 ]
