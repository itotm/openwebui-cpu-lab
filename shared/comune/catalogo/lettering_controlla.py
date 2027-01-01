#!/usr/bin/env python3
"""Controlla lettering.json (tag dei caratteri e degli stili di Lettering), misura i caratteri nuovi e lo pubblica nella cartella dei
caratteri di Open WebUI. Lo strumento lo rilegge da solo: niente riavvii.
Aggiungere un carattere: copiare il .ttf nella cartella dei caratteri, aggiungere la riga in lettering.json, lanciare questo.
Uso: python3 -B ~/owui/catalogo/lettering_controlla.py [--solo-controllo]   (le misure usano Pillow del container open-webui)"""
import json, os, re, subprocess, sys
Q = os.path.dirname(os.path.abspath(__file__)); F = os.path.join(Q, "lettering.json")
CARATTERI = "@@CARATTERI@@"
sys.path.insert(0, Q); import catalogo_immagini as c  # noqa: E402
testo = open(F, encoding="utf-8").read(); d = json.loads(testo); err = []
stili = {x[2]: c.CARATTERI_STILI[x[2]] for x in c._stili_presenti(c.lora_qui()) if c.CARATTERI_STILI[x[2]]}   # i tag degli stili del menu
tag = {x for v in d["tag"].values() for x in v}
if len(tag) != sum(len(v) for v in d["tag"].values()): err.append("⟦messaggi.lettering_tag_doppio⟧")
for f, x in d["caratteri"].items():
    if not os.path.isfile(f"{CARATTERI}/{f}.ttf"): err.append(f"⟦messaggi.lettering_manca_il_file|f=f⟧")
    if not 4 <= len(x["tag"]) <= 5: err.append(f"⟦messaggi.lettering_tag_4_5|f=f|n=len(x['tag'])⟧")
    if not x["uso"] or set(x["uso"]) - {"titolo", "etichette", "testo"}: err.append(f"⟦messaggi.uso|f=f|x=x['uso']⟧")
for k, v in [*((f, x["tag"]) for f, x in d["caratteri"].items()), *stili.items()]:
    if set(v) - tag: err.append(f"⟦messaggi.lettering_tag_sconosciuti|k=k|x=sorted(set(v) - tag)⟧")
    if not 3 <= len(set(v)) <= 5: err.append(f"⟦messaggi.lettering_tag_3_5|k=k|n=len(set(v))⟧")
for k, x in d.get("titoli", {}).items():
    if set(x["tag"]) - tag: err.append(f"⟦messaggi.lettering_tag_sconosciuti|k=k|x=sorted(set(x['tag']) - tag)⟧")
    if not 3 <= len(set(x["tag"])) <= 5: err.append(f"⟦messaggi.lettering_tag_3_5|k=k|n=len(set(x['tag']))⟧")
    if not x.get("lettere") or len(x.get("ornamenti") or []) < 2: err.append(f"⟦messaggi.lettering_lettere_e_ornamenti|k=k⟧")
for k, x in d.get("forme", {}).items():
    if set(x) - tag: err.append(f"⟦messaggi.lettering_tag_sconosciuti|k=k|x=sorted(set(x) - tag)⟧")
for f in sorted(os.listdir(CARATTERI)):
    if f.endswith(".ttf") and f[:-4] not in d["caratteri"]: print("⟦messaggi.lettering_carattere_senza_tag⟧", f)
if (senza := sorted({x[2] for x in c._stili_presenti(c.lora_qui())} - set(stili))): print("⟦messaggi.lettering_stili_senza_tag⟧", senza)
if err: sys.exit("⟦messaggi.lettering_errori⟧" + "\n- " + "\n- ".join(err))
nuovi = [f for f, x in d["caratteri"].items() if "scala" not in x]
if nuovi:   # a pari punti i caratteri sono più o meno grandi: scala = quanto ingrandire perché la x sia alta come negli altri
    prog = ("import sys,json\nfrom PIL import ImageFont\nC=sys.argv[1]; r={}\nfor f in sys.argv[2:]:\n o=ImageFont.truetype(f'{C}/{f}.ttf',200)\n"
            " x=o.getbbox('xzenoa',anchor='ls'); w=o.getlength('Leva del buon senso')/200; a=-x[1]/200\n r[f]=(a,w)\nprint(json.dumps(r))")
    com = [*@@PYTHON_PILLOW@@, "-c", prog, "@@CARATTERI_PILLOW@@", *nuovi]   # un Python con Pillow e la cartella dei caratteri come la vede lui
    for f, (a, w) in json.loads(subprocess.run(com, capture_output=True, text=True, check=True).stdout.splitlines()[-1]).items():
        s = round(min(1.35, max(0.5, ((0.5 / a) * (8.6 / w)) ** 0.5)), 2)   # metà altezza della x, metà larghezza; 1 = ArchitectsDaughter
        testo, n = re.subn(r'(  "' + re.escape(f) + r'": \{.*)\}(,?)$', lambda m: f'{m[1]}, "scala": {s}}}{m[2]}', testo, count=1, flags=re.M); assert n == 1, f
        print(f"⟦messaggi.lettering_misure|f=f|a=format(a, '.2f')|w=format(w, '.1f')|s=s⟧")
    json.loads(testo)
if "--solo-controllo" not in sys.argv:
    open(F, "w", encoding="utf-8").write(testo); tmp = f"{CARATTERI}/.lettering.json.tmp"
    json.dump({**json.loads(testo), "stili": stili}, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=1); os.replace(tmp, f"{CARATTERI}/lettering.json")
    print("⟦messaggi.lettering_pubblicato⟧", len(d["caratteri"]), "⟦messaggi.lettering_caratteri⟧", len(stili), "⟦messaggi.lettering_stili⟧", len(tag), "tag")
