#!/bin/bash
# Coda delle prove AI (~/coda-prove). Esegue coda/*.sh in ordine di nome, uno alla volta, poi esce.
# In testa a ogni prova: «# TITOLO: nome per le notifiche» e, se serve, «# LIMITE: 8h» (predefinito 6h).
# Uscite in coda/fatti/NOME.out, registro in coda.log. «touch coda/FERMA» ferma la coda dopo la prova in corso.
cd "$(dirname "$(readlink -f "$0")")" || exit 1; mkdir -p coda/fatti
exec 9> coda.lock; flock -n 9 || { echo "coda già in funzione"; exit 0; }
reg() { echo "$(date '+%F %T') $*" >> coda.log; }
while [ ! -e coda/FERMA ]; do
  f=$(ls coda/*.sh 2>/dev/null | head -1); [ -n "$f" ] || break
  n=$(basename "$f" .sh); t=$(sed -n 's/^# TITOLO: *//p' "$f" | head -1); l=$(sed -n 's/^# LIMITE: *//p' "$f" | head -1)
  reg "inizio $n | ${t:-$n}"
  timeout -k 60 "${l:-6h}" bash "$f" > "coda/fatti/$n.out" 2>&1 9>&- < /dev/null; u=$?
  mv "$f" coda/fatti/; reg "fine $n $u | ${t:-$n}"; sleep 10
done
