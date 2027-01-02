#!/usr/bin/env python3
"""Controlla lettering.json (tag dei caratteri e degli stili di Lettering), misura i caratteri nuovi e lo pubblica nella cartella dei
caratteri di Open WebUI. Lo strumento lo rilegge da solo: niente riavvii.
Aggiungere un carattere: copiare il .ttf nella cartella dei caratteri, aggiungere la riga in lettering.json, lanciare questo.
Uso: python3 -B ~/owui/catalog/check_lettering.py [--check-only]   (le misure usano Pillow del container open-webui)"""
import json, os, re, subprocess, sys
Q = os.path.dirname(os.path.abspath(__file__)); F = os.path.join(Q, "lettering.json")
FONTS = "@@FONTS@@"
sys.path.insert(0, Q); import image_catalog as c  # noqa: E402
text = open(F, encoding="utf-8").read(); d = json.loads(text); err = []
styles = {x[2]: c.STYLE_FONTS[x[2]] for x in c._present_styles(c.lora_here()) if c.STYLE_FONTS[x[2]]}   # i tag degli stili del menu
tag = {x for v in d["tag"].values() for x in v}
if len(tag) != sum(len(v) for v in d["tag"].values()): err.append("⟦messages.tag_two_groups⟧")
for f, x in d["fonts"].items():
    if not os.path.isfile(f"{FONTS}/{f}.ttf"): err.append(f"⟦messages.file_ttf_missing|f=f⟧")
    if not 4 <= len(x["tag"]) <= 5: err.append(f"⟦messages.tags_4_5_needed|f=f|n=len(x['tag'])⟧")
    if not x["use"] or set(x["use"]) - {"title", "labels", "text"}: err.append(f"⟦messages.use|f=f|x=x['use']⟧")
for k, v in [*((f, x["tag"]) for f, x in d["fonts"].items()), *styles.items()]:
    if set(v) - tag: err.append(f"⟦messages.unknown_tags|k=k|x=sorted(set(v) - tag)⟧")
    if not 3 <= len(set(v)) <= 5: err.append(f"⟦messages.different_tags_3_5_needed|k=k|n=len(set(v))⟧")
for k, x in d.get("titles", {}).items():
    if set(x["tag"]) - tag: err.append(f"⟦messages.unknown_tags|k=k|x=sorted(set(x['tag']) - tag)⟧")
    if not 3 <= len(set(x["tag"])) <= 5: err.append(f"⟦messages.different_tags_3_5_needed|k=k|n=len(set(x['tag']))⟧")
    if not x.get("letters") or len(x.get("ornaments") or []) < 2: err.append(f"⟦messages.title_letters_least_2_ornaments_needed|k=k⟧")
for k, x in d.get("shapes", {}).items():
    if set(x) - tag: err.append(f"⟦messages.unknown_tags|k=k|x=sorted(set(x) - tag)⟧")
for f in sorted(os.listdir(FONTS)):
    if f.endswith(".ttf") and f[:-4] not in d["fonts"]: print("⟦messages.warning_font_without_tags_will_not⟧", f)
if (without := sorted({x[2] for x in c._present_styles(c.lora_here())} - set(styles))): print("⟦messages.warning_menu_styles_without_tags⟧", without)
if err: sys.exit("⟦messages.errors_not_published⟧" + "\n- " + "\n- ".join(err))
new = [f for f, x in d["fonts"].items() if "scale" not in x]
if new:   # a pari punti i caratteri sono più o meno grandi: scala = quanto ingrandire perché la x sia alta come negli altri
    prog = ("import sys,json\nfrom PIL import ImageFont\nC=sys.argv[1]; r={}\nfor f in sys.argv[2:]:\n o=ImageFont.truetype(f'{C}/{f}.ttf',200)\n"
            " x=o.getbbox('xzenoa',anchor='ls'); w=o.getlength('Leva del buon senso')/200; a=-x[1]/200\n r[f]=(a,w)\nprint(json.dumps(r))")
    com = [*@@PYTHON_PILLOW@@, "-c", prog, "@@PILLOW_FONTS@@", *new]   # un Python con Pillow e la cartella dei caratteri come la vede lui
    for f, (a, w) in json.loads(subprocess.run(com, capture_output=True, text=True, check=True).stdout.splitlines()[-1]).items():
        s = round(min(1.35, max(0.5, ((0.5 / a) * (8.6 / w)) ** 0.5)), 2)   # metà altezza della x, metà larghezza; 1 = ArchitectsDaughter
        text, n = re.subn(r'(  "' + re.escape(f) + r'": \{.*)\}(,?)$', lambda m: f'{m[1]}, "scale": {s}}}{m[2]}', text, count=1, flags=re.M); assert n == 1, f
        print(f"⟦messages.x_height_width_scale|f=f|a=format(a, '.2f')|w=format(w, '.1f')|s=s⟧")
    json.loads(text)
if "--check-only" not in sys.argv:
    open(F, "w", encoding="utf-8").write(text); tmp = f"{FONTS}/.lettering.json.tmp"
    json.dump({**json.loads(text), "styles": styles}, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=1); os.replace(tmp, f"{FONTS}/lettering.json")
    print("⟦messages.published⟧", len(d["fonts"]), "⟦messages.fonts⟧", len(styles), "⟦messages.styles⟧", len(tag), "tag")
