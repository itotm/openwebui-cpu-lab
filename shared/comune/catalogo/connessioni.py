#!/usr/bin/env python3
"""Connessioni immagini di Open WebUI dal catalogo: una per gruppo del menu «Image», tutte verso lo stesso llama-swap, così il menu
mostra un titolo per gruppo. Il primo gruppo tiene l'id della connessione di prima, quindi il predefinito resta valido. Stili solo se
ci sono i file LoRA; voci solo se sono nella configurazione di llama-swap. Un gruppo si può spegnere da Admin → Settings → Images.
Uso, dopo strumenti_immagini.py:  python3 connessioni.py"""
import copy
import os
import re
import sys

QUI = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.expanduser("@@CARTELLA_OWUI@@"), QUI]
from owui import api
import catalogo_immagini as v

conf = open(os.path.join(QUI, "@@CONFIG_CATALOGO@@")).read()   # configurazione di llama-swap in uso
lora = v.lora_qui()
gruppi = v.gruppi_immagini(lambda k: re.search(rf"^  {re.escape(k)}:$", conf, re.M), lora)
ids_gruppi = {gid for gid, _, _ in v.GRUPPI}

c = api("GET", "/api/v1/images/config")
connessioni = c["IMAGE_CONNECTIONS"]
nostre = [x for x in connessioni if str(x.get("url", "")).startswith("@@LLAMA_OWUI@@")]
assert nostre, "⟦messaggi.nessuna_connessione_immagini_verso_llama⟧"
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
assert v.menu_alias(v.PREDEFINITA, True) in gruppi[0][2], "⟦messaggi.il_predefinito_deve_stare_nel⟧"
r = api("POST", "/api/v1/images/config/update", c)
print("⟦messaggi.predefinito⟧", r["IMAGE_GENERATION_DEFAULT_MODEL"].split(":", 1)[1])
for x in r["IMAGE_CONNECTIONS"]:
    print(f"⟦messaggi.modelli_acceso_chiave|x=x['name']|x2=len(x['config']['model_ids'])|x3=x['config'].get('enable', True)|bool=bool(x.get('key'))⟧")
