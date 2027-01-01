#!/usr/bin/env python3
"""Genera Images, Retouch e Lettering per Open WebUI da originali/openwebui-tool-immagini_sdcpp.py: un sorgente, tre strumenti che
mostrano al modello funzioni diverse, con titolo e icone delle valvole e il menu «🖌 Stile» dagli stili del catalogo che hanno i file
LoRA su questa macchina. Scrive anche valvole-immagini.json: le valvole del catalogo (stili, LoRA, prompt, dimensioni fisse),
che sito.py passa a strumenti.py.
Uso, nella cartella del catalogo:  python3 strumenti_immagini.py [ELENCO_LORA] ; poi strumenti.py
ELENCO_LORA: cartella delle LoRA o file con i nomi, uno per riga; senza, quella della configurazione."""
import json
import os
import re
import sys

QUI = os.path.dirname(os.path.abspath(__file__))
OWUI = os.path.expanduser("@@CARTELLA_OWUI@@")
sys.path.insert(0, QUI)
import catalogo_immagini as c  # noqa: E402
import icone as ic  # noqa: E402

presenti = c.lora_qui(*sys.argv[1:2])
testo = open(os.path.join(QUI, "originali", "openwebui-tool-immagini_sdcpp.py"), encoding="utf-8").read()
assert re.search(r"^version: 1\.9\.11$", testo, re.M), "⟦messaggi.attesa_la_1_9_11⟧"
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
valvole["megapixel_modifica"] = 0.59   # modifiche a ~768x768 di area come le immagini nuove
valvole["modello_verifica"] = "qwen3-vl-4b"   # rilegge i titoli meglio di Gemma E4B
valvole["passi_fissi"] = c.passi_fissi()
valvole.update(@@VALVOLE_IMMAGINI@@)   # valori di questa macchina
json.dump(valvole, open(os.path.join(QUI, "valvole-immagini.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
stili = [x for x in valvole["stili"].split("; ") if x]
print(f"⟦messaggi.immagini_sdcpp_py_e_1|file=file_r|file2=file_s|n=n - len(senza)⟧" + (f"⟦messaggi.senza_icona|senza=senza⟧" if senza else "")
      + f"⟦messaggi.stili_catalogo_menu_stile_voci|stili=len(stili)|c=len(c.STILI)|c2=len(c.opzioni_stile(presenti))⟧")
saltati = [x[2] for x in c.STILI if x not in c._stili_presenti(presenti)]
if saltati:
    print("⟦messaggi.stili_saltati_manca_una_lora⟧", saltati)
print("⟦messaggi.valvole⟧", {k: len(v) if isinstance(v, str) else v for k, v in valvole.items()})
