#!/bin/bash
# Completes a .parziale file by downloading the rest in N parallel pieces (curl with Range), then appends them in order.
# Usage: scarica-parallelo.sh URL FILE.parziale BYTE_TOTALI [N]
set -euo pipefail
url=$1; parziale=$2; totale=$3; n=${4:-16}
inizio=$(stat -c %s "$parziale")
resto=$((totale - inizio)); pezzo=$(( (resto + n - 1) / n ))
dir="$parziale.pezzi"; mkdir -p "$dir"; pid=()
echo "$(date +%T) già scaricati $inizio di $totale byte; il resto in $n pezzi da $((pezzo / 1048576)) MiB"
for i in $(seq 0 $((n - 1))); do
    a=$((inizio + i * pezzo)); b=$((a + pezzo - 1)); [ $b -ge $totale ] && b=$((totale - 1))
    [ $a -gt $b ] && continue
    atteso=$((b - a + 1)); f="$dir/$(printf %03d $i)"
    (
        for t in 1 2 3 4 5 6 7 8; do
            have=$(stat -c %s "$f" 2>/dev/null || echo 0)
            [ "$have" -ge "$atteso" ] && break
            curl -fsSL -r "$((a + have))-$b" "$url" >> "$f" || sleep 5
        done
        [ "$(stat -c %s "$f")" -eq "$atteso" ] || { echo "pezzo $i incompleto"; exit 1; }
    ) &
    pid+=($!)
done
male=0; for p in "${pid[@]}"; do wait "$p" || male=1; done
[ $male -eq 0 ] || { echo "$(date +%T) pezzi incompleti: rilanciare, riprende da qui"; exit 1; }
for f in "$dir"/*; do cat "$f" >> "$parziale"; rm "$f"; done
rmdir "$dir"
echo "$(date +%T) fatto: $(stat -c %s "$parziale") byte (attesi $totale)"
