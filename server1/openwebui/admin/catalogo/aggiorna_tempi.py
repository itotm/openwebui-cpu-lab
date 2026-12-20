#!/usr/bin/env python3
"""Copies the times measured by miniature.py (esempi.json, field "secondi") into tempi.json, rounded to 5 s and written as
"45s" or "1m30". Key: the entry ("img-…") or "entry·Style name". The menu names change with the times: afterwards write
the aliases again in the llama-swap configuration (catalogo_immagini.alias_voce) and run strumenti_immagini.py,
strumenti.py, connessioni.py and pubblica.sh.
Usage: python3 ~/owui/catalogo/aggiorna_tempi.py ESEMPI.json"""
import json
import os
import sys

QUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, QUI)
import catalogo_immagini as v  # noqa: E402


def fmt(s):
    s = max(5, int(round(s / 5.0)) * 5)
    if s < 60:
        return f"{s}s"
    m, r = divmod(s, 60)
    return f"{m}m{r:02d}" if r else f"{m}m"


f = os.path.join(QUI, "tempi.json")
t = json.load(open(f, encoding="utf-8"))
fatti = json.load(open(sys.argv[1], encoding="utf-8"))
cambiati = []
for k, d in fatti.items():
    if not d.get("secondi"):
        continue
    chiave = k if k in v.IMMAGINI else f"{v._stile(k)[0]}·{v._stile(k)[2]}"
    nuovo = fmt(float(d["secondi"]))
    if t.get(chiave) != nuovo:
        cambiati.append(f"{chiave}: {t.get(chiave, '-')} → {nuovo}")
        t[chiave] = nuovo
json.dump(t, open(f, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"tempi.json: {len(fatti)} misure, {len(cambiati)} tempi cambiati")
for c in cambiati:
    print("  " + c)
