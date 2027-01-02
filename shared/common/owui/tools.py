#!/usr/bin/env python3
"""Aggiorna (o crea) gli strumenti di Open WebUI dai file in owui/.

- immagini, musica, suoni: con le icone (icons.py)
- documenti (owui/documents.py) e web (owui/web.py)
Gli strumenti non sono legati ai modelli: li accendono gli interruttori di owui/functions.py.
Nome e descrizione dal frontmatter del file; indirizzi e chiavi da site_settings.py (che legge il .env)."""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import site_settings
from owui import api

HERE = site_settings.OWUI
TOOLS = site_settings.TOOLS

existing = {t["id"]: t for t in api("GET", "/api/v1/tools/")}
for tid, file, valves in TOOLS:
    if not os.path.exists(f"{HERE}/{file}"):
        print(f"⟦messages.not_there_skipped|tid=tid|file=file⟧")
        continue
    text = open(f"{HERE}/{file}").read()
    title = re.search(r"^title: (.*)$", text, re.M).group(1)
    descr = re.search(r"^description: (.*)$", text, re.M).group(1)
    form = {"id": tid, "name": title, "content": text, "meta": {"description": descr, "manifest": {}}}
    if tid in existing:
        r = api("POST", f"/api/v1/tools/id/{tid}/update", form)
    else:
        form["access_grants"] = []
        r = api("POST", "/api/v1/tools/create", form)
    if valves:
        current = api("GET", f"/api/v1/tools/id/{tid}/valves") or {}
        api("POST", f"/api/v1/tools/id/{tid}/valves/update", {**current, **valves})
    print(f"{tid}: {r['name']} {r['meta']['manifest'].get('version')} · ⟦!messages.functions⟧: {', '.join(s['name'] for s in r.get('specs', []))}")

# Strumenti tolti (sito.STRUMENTI_TOLTI): cancellati da Open WebUI
for tid in site_settings.REMOVED_TOOLS:
    if tid in existing:
        api("DELETE", f"/api/v1/tools/id/{tid}/delete")
        print(f"{tid}: ⟦!messages.cancellato⟧")

# La Machine del terminale (sito.MACCHINA) qui non si crea né si tocca: si dice solo se c'è
machines = (api("GET", "/api/v1/configs/machines") or {}).get("MACHINE_CONNECTIONS") or []
print("machine:", [(m.get("id"), m.get("name"), m.get("url")) for m in machines])
