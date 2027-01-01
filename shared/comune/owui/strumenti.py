#!/usr/bin/env python3
"""Aggiorna (o crea) gli strumenti di Open WebUI dai file in owui/.

- immagini, musica, suoni: con le icone (icone.py)
- documenti (owui/documenti.py) e web (owui/web.py)
Gli strumenti non sono legati ai modelli: li accendono gli interruttori di owui/funzioni.py.
Nome e descrizione dal frontmatter del file; indirizzi e chiavi da sito.py (che legge il .env)."""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sito
from owui import api

QUI = sito.OWUI
STRUMENTI = sito.STRUMENTI

esistenti = {t["id"]: t for t in api("GET", "/api/v1/tools/")}
for tid, file, valvole in STRUMENTI:
    if not os.path.exists(f"{QUI}/{file}"):
        print(f"⟦messaggi.non_c_e_saltato|tid=tid|file=file⟧")
        continue
    testo = open(f"{QUI}/{file}").read()
    titolo = re.search(r"^title: (.*)$", testo, re.M).group(1)
    descr = re.search(r"^description: (.*)$", testo, re.M).group(1)
    form = {"id": tid, "name": titolo, "content": testo, "meta": {"description": descr, "manifest": {}}}
    if tid in esistenti:
        r = api("POST", f"/api/v1/tools/id/{tid}/update", form)
    else:
        form["access_grants"] = []
        r = api("POST", "/api/v1/tools/create", form)
    if valvole:
        attuali = api("GET", f"/api/v1/tools/id/{tid}/valves") or {}
        api("POST", f"/api/v1/tools/id/{tid}/valves/update", {**attuali, **valvole})
    print(f"{tid}: {r['name']} {r['meta']['manifest'].get('version')} · ⟦!messaggi.funzioni_esposte⟧: {', '.join(s['name'] for s in r.get('specs', []))}")

# Strumenti tolti (sito.STRUMENTI_TOLTI): cancellati da Open WebUI
for tid in sito.STRUMENTI_TOLTI:
    if tid in esistenti:
        api("DELETE", f"/api/v1/tools/id/{tid}/delete")
        print(f"{tid}: ⟦!messaggi.cancellato⟧")

# La Machine del terminale (sito.MACCHINA) qui non si crea né si tocca: si dice solo se c'è
macchine = (api("GET", "/api/v1/configs/machines") or {}).get("MACHINE_CONNECTIONS") or []
print("machine:", [(m.get("id"), m.get("name"), m.get("url")) for m in macchine])
