#!/usr/bin/env python3
"""Open WebUI image-model menu split into groups by use (menu_v25.py). Duplicates are allowed (the same entry in
several groups is a distinct menu item, "connection:model"); the recommended entry of each group is marked, the others
follow from fastest to slowest; group titles, entry and style names are in Italian (nomi_it.py): "icon Name - use
(time)", styles "🖌 Style (time)"; no TAE variants.

The chat "Image" menu groups models by connection and shows only the name: this script creates one connection per
group, all pointing to llama-swap."""
import copy
import sys

import yaml

from menu_v25 import GRUPPI, PREDEFINITA, VECCHIE, secondi
from nomi_it import STILI as NOMI_IT

argomenti = [a for a in sys.argv[1:] if not a.startswith("--")]
PROVA = "--prova" in sys.argv
CONFIG = argomenti[0] if argomenti else "/home/user/owui/config-attuale.yaml"   # copia di /etc/llama-swap/config.yaml del container ai
LLAMA_SWAP = "http://ai-host:8080"

modelli = (yaml.safe_load(open(CONFIG, encoding="utf-8")) or {}).get("models") or {}
tutti_alias = {str(a) for m in modelli.values() for a in (m.get("aliases") or [])}


def nome_menu(chiave):
    """Il nome nel menu (alias di llama-swap) per «img-…[!]» o «s:Stile[!]»."""
    consigliato = chiave.endswith("!")
    k = chiave.rstrip("!")
    if k.startswith("s:"):
        stile = NOMI_IT[k[2:]]
        cerca = f"🖌 {stile} ✅ (" if consigliato else f"🖌 {stile} ("
        trovati = [a for a in tutti_alias if a.startswith(cerca)]
    else:
        al = [str(a) for a in (modelli[k].get("aliases") or [])]
        trovati = [a for a in al if "✅" in a and not a.startswith("🖌")][:1] if consigliato else al[:1]
    assert len(trovati) == 1, (chiave, trovati)
    return trovati[0]


per_gruppo = {}
for gid, titolo, voci in GRUPPI:
    cons = [nome_menu(k) for k in voci if k.endswith("!")]
    altri = sorted((nome_menu(k) for k in voci if not k.endswith("!")), key=secondi)   # sorted è stabile
    per_gruppo[gid] = cons + altri
predefinito = nome_menu(PREDEFINITA + "!")
assert predefinito in per_gruppo[GRUPPI[0][0]]
for gid, titolo, _ in GRUPPI:
    print(f"{titolo}: " + " | ".join(per_gruppo[gid]))
print("predefinito:", predefinito)
if PROVA:
    raise SystemExit

from owui import api

c = api("GET", "/api/v1/images/config")
connessioni = c["IMAGE_CONNECTIONS"]
nostre = [x for x in connessioni if str(x.get("url", "")).startswith(LLAMA_SWAP)]
assert nostre, "nessuna connessione immagini verso llama-swap"
ids_gruppi = {gid for gid, _, _ in GRUPPI}
prima = (next((x for x in nostre if x["id"] not in ids_gruppi | VECCHIE), None)
         or next((x for x in nostre if x["id"] == GRUPPI[0][0]), None) or nostre[0])
esistenti = {x["id"]: x for x in nostre}
nuove = []
for gid, nome, _ in GRUPPI:
    cid = prima["id"] if not nuove else gid
    x = copy.deepcopy(esistenti.get(cid) or prima)
    x["id"], x["name"], x["key"] = cid, nome, prima.get("key")
    x["config"] = {**copy.deepcopy(prima["config"]), "enable": (esistenti.get(cid) or {}).get("config", {}).get("enable", True),
                   "model_ids": per_gruppo[gid]}
    nuove.append(x)
c["IMAGE_CONNECTIONS"] = nuove + [x for x in connessioni if x not in nostre]
c["IMAGE_GENERATION_DEFAULT_MODEL"] = f"{nuove[0]['id']}:{predefinito}"
r = api("POST", "/api/v1/images/config/update", c)
print("predefinito in Open WebUI:", r.get("IMAGE_GENERATION_DEFAULT_MODEL", "").split(":", 1)[-1])
for x in r["IMAGE_CONNECTIONS"]:
    print(f"{x['name']}: {len(x['config'].get('model_ids') or [])} modelli")
tolte = [x["id"] for x in nostre if x["id"] not in {n["id"] for n in nuove}]
if tolte:
    print("connessioni dei gruppi di prima tolte:", tolte)
