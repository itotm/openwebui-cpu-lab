#!/usr/bin/env python3
"""Writes the three image tools of Open WebUI from one source, originali/openwebui-tool-immagini_sdcpp.py:
- ~/owui/immagini_sdcpp.py  🎨 Images: generate_image, edit_image;
- ~/owui/ritocchi_sdcpp.py  🪄 Retouch: upscale_image, remove_background, image_to_svg, fix_faces;
- ~/owui/scritte_sdcpp.py   🔤 Lettering: image_with_text;
the methods of the other tools become private, because Open WebUI shows the model only the methods that do not start
with "_": each request carries only the descriptions of the tools it needs. It also adds icons and labels to the valves
(icone_valvole.py) and the "🖌 Stile" menu with the styles whose LoRA files are present, and writes
valvole-immagini.json: the valves that come from the catalogue (styles, LoRA, prompts, kinds, genres, fixed sizes),
which sito.py gives to strumenti.py for the three tools. The other valves keep their defaults.
Usage on the host, in ~/owui/catalogo:  python3 strumenti_immagini.py lora.txt ; then cd .. && python3 strumenti.py
lora.txt: the file names of /srv/modelli/immagini/lora, one per line (ls)."""
import json
import os
import re
import sys

QUI = os.path.dirname(os.path.abspath(__file__))
OWUI = os.path.dirname(QUI)
sys.path.insert(0, QUI)
import catalogo_immagini as c  # noqa: E402
import icone_valvole as ic  # noqa: E402

presenti = set(open(sys.argv[1], encoding="utf-8").read().split())
testo = open(os.path.join(QUI, "originali", "openwebui-tool-immagini_sdcpp.py"), encoding="utf-8").read()
assert re.search(r"^version: 1\.9\.1$", testo, re.M), "attesa la 1.9.1"
icona, titolo = ic.STRUMENTI["immagini_sdcpp.py"]
assert re.search(r"^title: " + re.escape(titolo) + "$", testo, re.M)
testo = re.sub(r"^title: .*$", f"title: {icona} {titolo}", testo, count=1, flags=re.M)
vecchio = "_OPZIONI_STILE = [_NESSUNO_STILE]"
assert testo.count(vecchio) == 1
testo = testo.replace(vecchio, f"_OPZIONI_STILE = [_NESSUNO_STILE] + {c.opzioni_stile(presenti)!r}")
if "@NOMI_STILI@" in testo:
    testo = testo.replace("@NOMI_STILI@", ", ".join(x[2] for x in c._stili_presenti(presenti)))
senza = []


def con_titolo(m):
    nome = m.group(2)
    if nome not in ic.PARAMETRI:
        senza.append(nome)
        return m.group(0)
    i, etichetta = ic.PARAMETRI[nome]
    return f'{m.group(1)}{nome}{m.group(3)}title="{i} {etichetta}", '


testo, n = ic.CAMPO.subn(con_titolo, testo)

# la preferenza «Stile dei progetti» resta solo in Lettering
def senza_progetti(t):
    t, n = re.subn(r"        progetto: str = Field\([\s\S]*?\n        \)\n", "", t)
    assert n == 1
    return t


# Retouch: stesso codice, generate_image ed edit_image privati
file_r, titolo_r, descr_r = ic.RITOCCHI
rit = ic.nascondi(testo, ("generate_image", "edit_image", "image_with_text"))
rit = re.sub(r"^title: .*$", f"title: {titolo_r}", rit, count=1, flags=re.M)
rit = re.sub(r"^description: .*$", f"description: {descr_r}", rit, count=1, flags=re.M)
rit = senza_progetti(rit)
compile(rit, file_r, "exec")
img = ic.nascondi(testo, ("expand_image", "upscale_image", "remove_background", "image_to_svg", "fix_faces", "image_with_text"))
img = senza_progetti(img)
compile(img, "immagini_sdcpp.py", "exec")
open(os.path.join(OWUI, "immagini_sdcpp.py"), "w", encoding="utf-8").write(img)
open(os.path.join(OWUI, file_r), "w", encoding="utf-8").write(rit)
# 🔤 Lettering, solo image_with_text
file_s, titolo_s, descr_s = ic.SCRITTE
scr = ic.nascondi(testo, ("generate_image", "edit_image", "expand_image", "upscale_image", "remove_background", "image_to_svg", "fix_faces"))
scr = re.sub(r"^title: .*$", f"title: {titolo_s}", scr, count=1, flags=re.M)
scr = re.sub(r"^description: .*$", f"description: {descr_s}", scr, count=1, flags=re.M)
compile(scr, file_s, "exec")
open(os.path.join(OWUI, file_s), "w", encoding="utf-8").write(scr)

valvole = c.valvole_immagini(presenti)
valvole["ritocco_vae_foto"] = ""
valvole["megapixel_modifica"] = 0.59   # modifiche a ~768x768 di area come le immagini nuove
valvole["modello_verifica"] = "qwen3-vl-4b"   # rilegge i titoli meglio di Gemma E4B (42 su 48 contro 32)
# models with a LoRA made for few steps keep their own steps: name and symbol (the symbol covers their styles too)
valvole["passi_fissi"] = ", ".join(x for k in c.LORA_VOCI if k in c.IMMAGINI for x in (c.IMMAGINI[k][2].split(" · ")[0].split(" ", 1)[1], "· " + c.SIMBOLI[k]))
json.dump(valvole, open(os.path.join(QUI, "valvole-immagini.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
stili = [x for x in valvole["stili"].split("; ") if x]
print(f"immagini_sdcpp.py, {file_r} e {file_s} 1.9.1: {n - len(senza)} valvole con icona" + (f", SENZA icona: {senza}" if senza else "")
      + f"; stili {len(stili)} (catalogo {len(c.STILI)}), menu «🖌 Stile» {len(c.opzioni_stile(presenti))} voci")
saltati = [x[2] for x in c.STILI if x not in c._stili_presenti(presenti)]
if saltati:
    print("stili saltati (manca una LoRA):", saltati)
print("valvole:", {k: len(v) if isinstance(v, str) else v for k, v in valvole.items()})
