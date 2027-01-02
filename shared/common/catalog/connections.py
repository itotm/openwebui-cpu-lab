#!/usr/bin/env python3
"""Connessioni immagini di Open WebUI dal catalogo: una per gruppo del menu «Image», tutte verso lo stesso llama-swap, così il menu
mostra un titolo per gruppo. Il primo gruppo tiene l'id della connessione di prima, quindi il predefinito resta valido. Stili solo se
ci sono i file LoRA; voci solo se sono nella configurazione di llama-swap. Un gruppo si può spegnere da Admin → Settings → Images.
Uso, dopo image_tools.py:  python3 connections.py"""
import copy
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.expanduser("@@OWUI_FOLDER@@"), HERE]
from owui import api
import image_catalog as v

conf = open(os.path.join(HERE, "@@CATALOG_CONFIG@@")).read()   # configurazione di llama-swap in uso
lora = v.lora_here()
groups = v.image_groups(lambda k: re.search(rf"^  {re.escape(k)}:$", conf, re.M), lora)
group_ids = {gid for gid, _, _ in v.GROUPS}

c = api("GET", "/api/v1/images/config")
connections = c["IMAGE_CONNECTIONS"]
our = [x for x in connections if str(x.get("url", "")).startswith("@@LLAMA_OWUI@@")]
assert our, "⟦messages.no_image_connection_llama_swap⟧"
# la connessione di prima (id generato da Open WebUI) diventa il primo gruppo; se non c'è più, quella del primo gruppo
before = next((x for x in our if x["id"] not in group_ids), None) or next(x for x in our if x["id"] == v.GROUPS[0][0])
existing = {x["id"]: x for x in our}
new = []
for n, (gid, name, alias) in enumerate(groups):
    cid = before["id"] if n == 0 else gid
    x = copy.deepcopy(existing.get(cid) or before)
    x["id"], x["name"] = cid, name
    x["key"] = before.get("key")
    x["config"] = {**copy.deepcopy(before["config"]), "enable": (existing.get(cid) or {}).get("config", {}).get("enable", True),
                   "model_ids": alias}
    new.append(x)
others = [x for x in connections if x not in our]          # connessioni non di llama-swap: restano com'erano
c["IMAGE_CONNECTIONS"] = new + others
# predefinito: il consigliato ✅ di v.PREDEFINITA, che sta nel primo gruppo (⭐ Recommended)
c["IMAGE_GENERATION_DEFAULT_MODEL"] = f"{before['id']}:{v.menu_alias(v.DEFAULT, True)}"
assert v.menu_alias(v.DEFAULT, True) in groups[0][2], "⟦messages.default_must_first_group⟧"
r = api("POST", "/api/v1/images/config/update", c)
print("⟦messages.default⟧", r["IMAGE_GENERATION_DEFAULT_MODEL"].split(":", 1)[1])
for x in r["IMAGE_CONNECTIONS"]:
    print(f"⟦messages.models_key|x=x['name']|x2=len(x['config']['model_ids'])|x3=x['config'].get('enable', True)|bool=bool(x.get('key'))⟧")
