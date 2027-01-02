#!/bin/bash
# Queue of the AI tests (~/test-queue). Runs jobs/*.sh in order of name, one at a time, then ends.
# At the top of each test: «# TITLE: name for the notifications» and, if needed, «# LIMIT: 8h» (default 6h).
# Outputs in jobs/done/NAME.out, log in queue.log. «touch jobs/STOP» stops the queue after the test that is running.
cd "$(dirname "$(readlink -f "$0")")" || exit 1; mkdir -p jobs/done
exec 9> queue.lock; flock -n 9 || { echo "the queue is already running"; exit 0; }
log() { echo "$(date '+%F %T') $*" >> queue.log; }
while [ ! -e jobs/STOP ]; do
  file=$(ls jobs/*.sh 2>/dev/null | head -1); [ -n "$file" ] || break
  name=$(basename "$file" .sh); title=$(sed -n 's/^# TITLE: *//p' "$file" | head -1); limit=$(sed -n 's/^# LIMIT: *//p' "$file" | head -1)
  log "start $name | ${title:-$name}"
  timeout -k 60 "${limit:-6h}" bash "$file" > "jobs/done/$name.out" 2>&1 9>&- < /dev/null; code=$?
  mv "$file" jobs/done/; log "end $name $code | ${title:-$name}"; sleep 10
done
