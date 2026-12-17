#!/usr/bin/env python3
"""Writes owui/loader.js from owui/loader_modello.js, filling the DESCR (English description of each entry and
style of the image menu), DOPPI (groups of the entries that are in more than one group, for the ⧉) and ESEMPI
(example sentence and thumbnail address) tables from voci_en.py, the llama-swap configuration (only the entries
present, as immagini_conn.py) and the thumbnails folder esempi/ (esempi.json and mini/*.webp, served as /static/esempi
through compose.yaml).
Then: docker cp owui/loader.js open-webui:/app/backend/open_webui/static/loader.js and reload the page (the file
mounted in /app/build/static counts from the next start of the container)."""
import json
import os
import re
import sys

D = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, D)
import voci_en as v  # noqa: E402

conf = open(os.path.join(D, "..", "config", "llama-swap", "config.yaml")).read()
try:
    lora = set(os.listdir(os.path.join(D, "..", "modelli", "immagini", "lora")))
except FileNotFoundError:
    lora = set()
gruppi = v.gruppi_immagini(lambda k: re.search(rf"^  {re.escape(k)}:$", conf, re.M), lora)


def chiave(nome_menu):
    t = nome_menu.rsplit(" · ", 1)[0].split(" - ")[0].replace("✅", "")
    return re.sub(r"\s+", " ", t).strip()


nomi_voce = {}          # chiave -> voce o stile
for k in v.IMMAGINI:
    nomi_voce[chiave(v.menu_alias(k))] = ("voce", k)
for s in v.STILI:
    nomi_voce[chiave(v.menu_alias(s[2]))] = ("stile", s)

descr, dove = {}, {}
for _, titolo, alias in gruppi:
    for a in alias:
        k = chiave(a)
        dove.setdefault(k, [])
        if titolo not in dove[k]:
            dove[k].append(titolo)
        tipo, x = nomi_voce.get(k, (None, None))
        if tipo == "voce":
            nome, testo, _ = v.IMMAGINI[x]
            descr[k] = f"{nome}. {testo}."
        elif tipo == "stile":
            base, _, corto, _, _, _, _, testo = x
            fam = v.FAMIGLIE_STILI.get(base, "")
            nome_base = v.IMMAGINI[base][0]
            descr[k] = (f"Style «{corto}»: {testo}. Runs on {nome_base}" +
                        (f"; if the model chosen in the menu is one of {fam}, the style is applied to that model." if fam else ".") +
                        " You can also ask for it by name in the message.")
doppi = {k: g for k, g in dove.items() if len(g) > 1}

import base64  # noqa: E402
CARTELLA_ESEMPI = os.path.join(D, "..", "esempi")
try:
    MINI = json.load(open(os.path.join(CARTELLA_ESEMPI, "esempi.json"), encoding="utf-8"))
except (OSError, ValueError):
    MINI = {}
esempi = {}
for k in dove:
    tipo, x = nomi_voce.get(k, (None, None))
    voce = x if tipo == "voce" else (x[2] if tipo == "stile" else None)
    if voce not in v.ESEMPI:
        continue
    dato = {"e": v.ESEMPI[voce][0], "m": ""}
    file = (MINI.get(voce) or {}).get("mini")
    if file and os.path.exists(os.path.join(CARTELLA_ESEMPI, file)):
        dato["m"] = f"/static/esempi/{os.path.basename(file)}?v={int(os.path.getmtime(os.path.join(CARTELLA_ESEMPI, file)))}"
    esempi[k] = dato
js = open(os.path.join(D, "loader_modello.js"), encoding="utf-8").read()
js = js.replace("/*DESCR*/{}", json.dumps(descr, ensure_ascii=False, indent=0)).replace("/*DOPPI*/{}", json.dumps(doppi, ensure_ascii=False))
js = js.replace("/*ESEMPI*/{}", json.dumps(esempi, ensure_ascii=False, indent=0))
open(os.path.join(D, "loader.js"), "w", encoding="utf-8").write(js)
print(f"loader.js: {len(descr)} descrizioni, {len(esempi)} esempi ({sum(1 for e in esempi.values() if e['m'])} con la miniatura), "
      f"{len(doppi)} voci in più gruppi: {', '.join(doppi)}")
mancano = [k for k in dove if k not in descr]
if mancano:
    print("senza descrizione:", mancano)
