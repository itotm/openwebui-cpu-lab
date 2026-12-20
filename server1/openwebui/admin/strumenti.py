#!/usr/bin/env python3
"""Creates or updates the Open WebUI tools from the files in ~/owui: Images, Retouch, Lettering, Music, Remix, Sounds,
Video, Faces, Documents (converter in the open-terminal container) and Web (SearXNG).
Tools are not bound to models: they are switched on by the 🧰 Auto tools filter, by the toggles of funzioni.py or from
+ → Tools. Name and description come from each file's frontmatter; addresses, keys and the valves of the image catalogue
from sito.py (which reads the .env)."""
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
        print(f"{tid}: {file} non c'è, saltato")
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
    print(f"{tid}: {r['name']} {r['meta']['manifest'].get('version')} · funzioni: {', '.join(s['name'] for s in r.get('specs', []))}")

# Strumenti tolti (sito.STRUMENTI_TOLTI): cancellati da Open WebUI
for tid in getattr(sito, "STRUMENTI_TOLTI", []):
    if tid in esistenti:
        api("DELETE", f"/api/v1/tools/id/{tid}/delete")
        print(f"{tid}: cancellato")

macchine = (api("GET", "/api/v1/configs/machines") or {}).get("MACHINE_CONNECTIONS") or []
print("machine:", [(m.get("id"), m.get("name"), m.get("url")) for m in macchine])
