#!/usr/bin/env python3
"""Controlla lettering.json (tag dei caratteri e degli stili di Lettering), misura i caratteri nuovi e lo pubblica nella cartella dei
caratteri di Open WebUI. Lo strumento lo rilegge da solo: niente riavvii.
Aggiungere un carattere: copiare il .ttf nella cartella dei caratteri, aggiungere la riga in lettering.json, lanciare questo.
Uso: python3 -B ~/owui/catalogo/lettering_controlla.py [--solo-controllo]   (le misure usano Pillow del container open-webui)"""
import json, os, re, subprocess, sys
Q = os.path.dirname(os.path.abspath(__file__)); F = os.path.join(Q, "lettering.json")
CARATTERI = os.environ.get("CARATTERI", "/srv/open-webui/data/caratteri")
testo = open(F, encoding="utf-8").read(); d = json.loads(testo); err = []
tag = {x for v in d["tag"].values() for x in v}
if len(tag) != sum(len(v) for v in d["tag"].values()): err.append("un tag sta in due gruppi")
for f, x in d["caratteri"].items():
    if not os.path.isfile(f"{CARATTERI}/{f}.ttf"): err.append(f"manca il file {f}.ttf")
    if not 4 <= len(x["tag"]) <= 5: err.append(f"{f}: {len(x['tag'])} tag, ne servono 4 o 5")
    if not x["uso"] or set(x["uso"]) - {"titolo", "etichette", "testo"}: err.append(f"{f}: uso {x['uso']}")
for k, v in [*((f, x["tag"]) for f, x in d["caratteri"].items()), *d["stili"].items()]:
    if set(v) - tag: err.append(f"{k}: tag sconosciuti {sorted(set(v) - tag)}")
    if not 3 <= len(set(v)) <= 5: err.append(f"{k}: {len(set(v))} tag diversi")
for k, x in d.get("titoli", {}).items():
    if set(x["tag"]) - tag: err.append(f"titolo {k}: tag sconosciuti {sorted(set(x['tag']) - tag)}")
    if not 3 <= len(set(x["tag"])) <= 5: err.append(f"titolo {k}: {len(set(x['tag']))} tag, ne servono da 3 a 5")
    if not x.get("lettere") or len(x.get("ornamenti") or []) < 2: err.append(f"titolo {k}: servono lettere e almeno 2 ornamenti")
for k, x in d.get("forme", {}).items():
    if set(x) - tag: err.append(f"forma «{k}»: tag sconosciuti {sorted(set(x) - tag)}")
for f in sorted(os.listdir(CARATTERI)):
    if f.endswith(".ttf") and f[:-4] not in d["caratteri"]: print("avviso: carattere senza tag, non verrà usato:", f)
try:   # tutti gli stili del menu Image
    sys.path.insert(0, Q); import catalogo_immagini as c
    nomi = {x[2] for x in c._stili_presenti(set(open(os.path.join(Q, "lora.txt")).read().split()))}
    if nomi - set(d["stili"]): print("avviso: stili del menu senza tag:", sorted(nomi - set(d["stili"])))
    if set(d["stili"]) - nomi: print("avviso: tag di stili che non ci sono più:", sorted(set(d["stili"]) - nomi))
except ImportError: pass
if err: sys.exit("ERRORI, non pubblicato:\n- " + "\n- ".join(err))
nuovi = [f for f, x in d["caratteri"].items() if "scala" not in x]
if nuovi:   # a pari punti i caratteri sono più o meno grandi: scala = quanto ingrandire perché la x sia alta come negli altri
    prog = ("import sys,json\nfrom PIL import ImageFont\nC=sys.argv[1]; r={}\nfor f in sys.argv[2:]:\n o=ImageFont.truetype(f'{C}/{f}.ttf',200)\n"
            " x=o.getbbox('xzenoa',anchor='ls'); w=o.getlength('Leva del buon senso')/200; a=-x[1]/200\n r[f]=(a,w)\nprint(json.dumps(r))")
    podman = CARATTERI.startswith("/srv/open-webui")
    com = (["podman", "exec", "open-webui"] if podman else []) + ["python3" if podman else sys.executable, "-c", prog, "/app/backend/data/caratteri" if podman else CARATTERI, *nuovi]
    for f, (a, w) in json.loads(subprocess.run(com, capture_output=True, text=True, check=True).stdout.splitlines()[-1]).items():
        s = round(min(1.35, max(0.5, ((0.5 / a) * (8.6 / w)) ** 0.5)), 2)   # metà altezza della x, metà larghezza; 1 = ArchitectsDaughter
        testo, n = re.subn(r'(  "' + re.escape(f) + r'": \{.*)\}(,?)$', lambda m: f'{m[1]}, "scala": {s}}}{m[2]}', testo, count=1, flags=re.M); assert n == 1, f
        print(f"{f}: altezza della x {a:.2f}, larghezza {w:.1f}, scala {s}")
    json.loads(testo)
if "--solo-controllo" not in sys.argv:
    open(F, "w", encoding="utf-8").write(testo); tmp = f"{CARATTERI}/.lettering.json.tmp"
    open(tmp, "w", encoding="utf-8").write(testo); os.replace(tmp, f"{CARATTERI}/lettering.json")
    print("pubblicato:", len(d["caratteri"]), "caratteri,", len(d["stili"]), "stili,", len(tag), "tag")
