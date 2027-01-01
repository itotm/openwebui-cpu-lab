#!/usr/bin/env python3
"""Installa o aggiorna il filtro globale ⏱ Timings (tempi_risposta) in Open WebUI.
Uso, nella cartella degli script: python3 filtri/installa_tempi.py   (prima: python3 owui.py backup)"""
import re, sys
sys.path.insert(0, "@@CARTELLA_OWUI@@")
from owui import api

FID = "tempi_risposta"
testo = open(f"@@CARTELLA_OWUI@@/filtri/{FID}.py").read()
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
print(f"⟦messaggi.funzione_installata|fid=FID|nome=f['name']|tipo=f.get('type')|attivo=f.get('is_active')|globale=f.get('is_global')⟧")
