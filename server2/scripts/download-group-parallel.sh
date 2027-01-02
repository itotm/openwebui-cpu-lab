#!/bin/bash
# Downloads the Hugging Face rows of one manifest group with download-parallel.sh (N connections per file), then checks the sha256
# (the size where the manifest has none) like download-manifest.py, renames the file and adds it to .sha256-verified.
# Rows with a full address (Civitai needs a key) or without a size are left to download-manifest.py.
# Usage: download-group-parallel.sh MANIFEST GROUP [N]
set -uo pipefail
man=$1; group=$2; n=${3:-16}
base=$HOME/.local/share/ai; here=$(dirname "$(readlink -f "$0")")
errors=0; left=0
while IFS=$'\x1f' read -r g folder name repo path size sha state _; do   # not a tab: read would join the empty fields
    [ "$g" = "$group" ] || continue
    case "$state" in OK|RENAMED) ;; *) continue ;; esac
    d="$base/models/$folder"; mkdir -p "$d"; f="$d/$name"
    if [ -f "$f" ] && grep -qF "  $name" "$d/.sha256-verified" 2>/dev/null; then echo "$(date +%T) already done $name"; continue; fi
    if [[ "$repo" == http* || -z "$size" ]]; then echo "$(date +%T) left to download-manifest.py: $name"; left=$((left+1)); continue; fi
    [ -f "$f.part" ] || : > "$f.part"
    echo "$(date +%T) downloading $name ($((size / 1000000)) MB)"
    if [ "$(stat -c %s "$f.part")" -lt "$size" ]; then
        bash "$here/download-parallel.sh" "https://huggingface.co/$repo/resolve/main/$path" "$f.part" "$size" "$n" </dev/null \
            || { echo "DOWNLOAD ERROR $name"; errors=$((errors+1)); continue; }
    fi
    actual=$(sha256sum "$f.part" | cut -d' ' -f1)
    if [ -n "$sha" ] && [ "$actual" != "$sha" ]; then echo "$(date +%T) DIFFERENT $name: expected $sha, actual $actual"; errors=$((errors+1)); continue; fi
    if [ "$(stat -c %s "$f.part")" -ne "$size" ]; then echo "$(date +%T) DIFFERENT SIZE $name"; errors=$((errors+1)); continue; fi
    mv "$f.part" "$f"; echo "$actual  $name" >> "$d/.sha256-verified"; echo "$(date +%T) OK $name"
done < <(tr '\t' '\037' < "$man")
echo "$(date +%T) END of group $group: $errors errors, $left left to download-manifest.py"
[ $errors -eq 0 ] && [ $left -eq 0 ] && mkdir -p "$base/log" && touch "$base/log/downloaded-$group"
[ $errors -eq 0 ]
