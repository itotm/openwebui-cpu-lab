#!/usr/bin/env python3
"""Open WebUI image connections from the catalogue: one connection per group of catalogo_immagini.GRUPPI, all pointing to
the same llama-swap, so the "Image" menu of Open WebUI shows a heading per group (⭐ Consigliati, 📷 Foto, 🌸 Anime e
manga, …); model list of each group, default model. Styles appear only when their LoRA files are present (lora.txt),
entries only when they are in the llama-swap configuration (config.yaml in this folder). A group can be switched off from
Admin → Settings → Images (enable).
Usage on the host, after strumenti_immagini.py:  python3 ~/owui/catalogo/connessioni.py"""
import copy
import os
import re
import sys

sys.path.insert(0, "/home/user/owui")
sys.path.insert(0, "/home/user/owui/catalogo")
from owui import api
import catalogo_immagini as v

conf = open("/home/user/owui/catalogo/config.yaml").read()   # copia della config di llama-swap in uso
try:
    lora = set(open("/home/user/owui/catalogo/lora.txt").read().split())   # ls di /srv/modelli/immagini/lora nel container ai
except FileNotFoundError:
    lora = set()
gruppi = v.gruppi_immagini(lambda k: re.search(rf"^  {re.escape(k)}:$", conf, re.M), lora)
ids_gruppi = {gid for gid, _, _ in v.GRUPPI}

c = api("GET", "/api/v1/images/config")
connessioni = c["IMAGE_CONNECTIONS"]
nostre = [x for x in connessioni if str(x.get("url", "")).startswith("http://ai-host:8080")]
assert nostre, "nessuna connessione immagini verso llama-swap"
# la connessione di prima (id generato da Open WebUI) diventa il primo gruppo; se non c'è più, quella del primo gruppo
prima = next((x for x in nostre if x["id"] not in ids_gruppi), None) or next(x for x in nostre if x["id"] == v.GRUPPI[0][0])
esistenti = {x["id"]: x for x in nostre}
nuove = []
for n, (gid, nome, alias) in enumerate(gruppi):
    cid = prima["id"] if n == 0 else gid
    x = copy.deepcopy(esistenti.get(cid) or prima)
    x["id"], x["name"] = cid, nome
    x["key"] = prima.get("key")
    x["config"] = {**copy.deepcopy(prima["config"]), "enable": (esistenti.get(cid) or {}).get("config", {}).get("enable", True),
                   "model_ids": alias}
    nuove.append(x)
altre = [x for x in connessioni if x not in nostre]          # connessioni non di llama-swap: restano com'erano
c["IMAGE_CONNECTIONS"] = nuove + altre
# predefinito: il consigliato ✅ di v.PREDEFINITA, che sta nel primo gruppo (⭐ Recommended)
c["IMAGE_GENERATION_DEFAULT_MODEL"] = f"{prima['id']}:{v.menu_alias(v.PREDEFINITA, True)}"
assert v.menu_alias(v.PREDEFINITA, True) in gruppi[0][2], "il predefinito deve stare nel primo gruppo con ✅"
r = api("POST", "/api/v1/images/config/update", c)
print("predefinito:", r["IMAGE_GENERATION_DEFAULT_MODEL"].split(":", 1)[1])
for x in r["IMAGE_CONNECTIONS"]:
    print(f"{x['name']}: {len(x['config']['model_ids'])} modelli · acceso {x['config'].get('enable', True)} · chiave {bool(x.get('key'))}")
