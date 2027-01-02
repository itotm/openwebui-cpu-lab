#!/usr/bin/env python3
"""Installa o aggiorna il filtro globale ⏱ Timings (tempi_risposta) in Open WebUI.
Uso, nella cartella degli script: python3 filters/install_response_times.py   (prima: python3 owui.py backup)"""
import re, sys
sys.path.insert(0, "@@OWUI_FOLDER@@")
from owui import api

FID = "response_times"
text = open(f"@@OWUI_FOLDER@@/filters/{FID}.py").read()
form = {"id": FID, "name": re.search(r"^title: (.*)$", text, re.M).group(1), "content": text,
        "meta": {"description": re.search(r"^description: (.*)$", text, re.M).group(1), "manifest": {}}}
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
print(f"⟦messages.type_active_global_2|fid=FID|name=f['name']|kind=f.get('type')|attivo=f.get('is_active')|global_=f.get('is_global')⟧")
