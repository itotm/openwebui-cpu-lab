#!/bin/bash
# Completes a .part file by downloading the rest in N parallel pieces (curl with Range), then appends them in order.
# Usage: download-parallel.sh URL FILE.part TOTAL_BYTES [N]
set -euo pipefail
url=$1; partial=$2; total=$3; n=${4:-16}
start=$(stat -c %s "$partial")
rest=$((total - start)); piece=$(( (rest + n - 1) / n ))
dir="$partial.pieces"; mkdir -p "$dir"; pid=()
echo "$(date +%T) already here $start of $total bytes; the rest in $n pieces of $((piece / 1048576)) MiB"
for i in $(seq 0 $((n - 1))); do
    a=$((start + i * piece)); b=$((a + piece - 1)); [ $b -ge $total ] && b=$((total - 1))
    [ $a -gt $b ] && continue
    expected=$((b - a + 1)); f="$dir/$(printf %03d $i)"
    (
        for t in 1 2 3 4 5 6 7 8; do
            have=$(stat -c %s "$f" 2>/dev/null || echo 0)
            [ "$have" -ge "$expected" ] && break
            curl -fsSL -r "$((a + have))-$b" "$url" >> "$f" || sleep 5
        done
        [ "$(stat -c %s "$f")" -eq "$expected" ] || { echo "piece $i is incomplete"; exit 1; }
    ) &
    pid+=($!)
done
bad=0; for p in "${pid[@]}"; do wait "$p" || bad=1; done
[ $bad -eq 0 ] || { echo "$(date +%T) incomplete pieces: run it again, it goes on from here"; exit 1; }
for f in "$dir"/*; do cat "$f" >> "$partial"; rm "$f"; done
rmdir "$dir"
echo "$(date +%T) done: $(stat -c %s "$partial") bytes (expected $total)"
