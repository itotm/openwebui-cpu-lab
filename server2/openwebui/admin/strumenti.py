#!/usr/bin/env python3
"""Creates or updates the Open WebUI tools from the files in this folder (Images, Retouch, Lettering, Music,
Remix, Sounds, Documents, Web) and the Machine connection to the Open Terminal container `strumenti`.
Tools are not bound to models: Images follows the Image button of the chat; Retouch, Lettering, Documents and Web
have their own toggles in the "+" menu (funzioni.py); the others are switched on per chat from the Tools submenu, the
terminal from the Machine entry of the "+" menu.
Name and description come from each file's frontmatter; addresses, keys and valves from sito.py (which reads the .env)."""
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

# Machine (Open Terminal): la usa l'interruttore 💻 Terminal (body["machine_id"])
macchine = (api("GET", "/api/v1/configs/machines") or {}).get("MACHINE_CONNECTIONS") or []
altre = [m for m in macchine if m.get("id") != sito.MACCHINA]
nuova = {"id": sito.MACCHINA, "name": f"💻 {sito.MACCHINA}", "enabled": True, "url": sito.TERMINALE_URL, "path": "/openapi.json",
         "key": sito.TERMINALE_CHIAVE, "auth_type": "bearer", "config": {}}
r = api("POST", "/api/v1/configs/machines", {"MACHINE_CONNECTIONS": altre + [nuova]})
print("machine:", [(m.get("id"), m.get("name"), m.get("url")) for m in r.get("MACHINE_CONNECTIONS", [])])
