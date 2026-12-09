#!/usr/bin/env python3
"""Installs or updates the global ⏱ Timings filter (id tempi_risposta) in Open WebUI, from
owui/filtri/tempi_risposta.py (source in openwebui/functions/), and makes it active and global. The other filters are
installed by funzioni.py.
Usage: python3 ~/.local/share/ai/owui/filtri/installa_tempi.py   (first: python3 ~/.local/share/ai/owui/owui.py backup)"""
import re, sys
sys.path.insert(0, "/home/user/.local/share/ai/owui")
from owui import api

FID = "tempi_risposta"
testo = open(f"/home/user/.local/share/ai/owui/filtri/{FID}.py").read()
form = {"id": FID, "name": re.search(r"^title: (.*)$", testo, re.M).group(1), "content": testo,
        "meta": {"description": re.search(r"^description: (.*)$", testo, re.M).group(1), "manifest": {}}}
if FID in {f["id"] for f in api("GET", "/api/v1/functions/")}:
    api("POST", f"/api/v1/functions/id/{FID}/update", form)
else:
    api("POST", "/api/v1/functions/create", form)
f = api("GET", f"/api/v1/functions/id/{FID}")
if not f.get("is_active"):
    api("POST", f"/api/v1/functions/id/{FID}/toggle")
if not f.get("is_global"):
    api("POST", f"/api/v1/functions/id/{FID}/toggle/global")
f = api("GET", f"/api/v1/functions/id/{FID}")
print(f"{FID}: «{f['name']}» tipo {f.get('type')} attivo {f.get('is_active')} globale {f.get('is_global')}")
