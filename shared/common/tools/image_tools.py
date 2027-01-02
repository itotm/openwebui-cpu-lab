#!/usr/bin/env python3
"""Genera Images, Retouch e Lettering per Open WebUI da originals/openwebui-tool-images_sdcpp.py: un sorgente, tre strumenti che
mostrano al modello funzioni diverse, con titolo e icone delle valvole e il menu «🖌 Stile» dagli stili del catalogo che hanno i file
LoRA su questa macchina. Scrive anche image-valves.json: le valvole del catalogo (stili, LoRA, prompt, dimensioni fisse),
che site_settings.py passa a tools.py.
Uso, nella cartella del catalogo:  python3 image_tools.py [ELENCO_LORA] ; poi tools.py
ELENCO_LORA: cartella delle LoRA o file con i nomi, uno per riga; senza, quella della configurazione."""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OWUI = os.path.expanduser("@@OWUI_FOLDER@@")
sys.path.insert(0, HERE)
import image_catalog as c  # noqa: E402
import icons as ic  # noqa: E402

present = c.lora_here(*sys.argv[1:2])
text = open(os.path.join(HERE, "originals", "openwebui-tool-images_sdcpp.py"), encoding="utf-8").read()
assert re.search(r"^version: 1\.9\.14$", text, re.M), "⟦messages.expected_1_9_14⟧"
icon, title = ic.TOOLS["images_sdcpp.py"]
assert re.search(r"^title: " + re.escape(title) + "$", text, re.M)
text = re.sub(r"^title: .*$", f"title: {icon} {title}", text, count=1, flags=re.M)
old = "_STYLE_OPTIONS = [_NO_STYLE]"
assert text.count(old) == 1
text = text.replace(old, f"_STYLE_OPTIONS = [_NO_STYLE] + {c.style_options(present)!r}")
if "@STYLE_NAMES@" in text:
    text = text.replace("@STYLE_NAMES@", ", ".join(x[2] for x in c._present_styles(present)))
without = []


def with_title(m):
    name = m.group(2)
    if name not in ic.PARAMS:
        without.append(name)
        return m.group(0)
    i, label = ic.PARAMS[name]
    return f'{m.group(1)}{name}{m.group(3)}title="{i} {label}", '


text, n = ic.FIELD.subn(with_title, text)

# la preferenza «Stile dei progetti» resta solo in Lettering
def without_projects(t):
    t, n = re.subn(r"        project: str = Field\([\s\S]*?\n        \)\n", "", t)
    assert n == 1
    return t


# Retouch: stesso codice, generate_image ed edit_image privati
file_r, title_r, descr_r = ic.RETOUCHES
rit = ic.hide(text, ("generate_image", "edit_image", "image_with_text"))
rit = re.sub(r"^title: .*$", f"title: {title_r}", rit, count=1, flags=re.M)
rit = re.sub(r"^description: .*$", f"description: {descr_r}", rit, count=1, flags=re.M)
rit = without_projects(rit)
compile(rit, file_r, "exec")
img = ic.hide(text, ("expand_image", "upscale_image", "remove_background", "image_to_svg", "fix_faces", "image_with_text"))
img = without_projects(img)
compile(img, "images_sdcpp.py", "exec")
open(os.path.join(OWUI, "images_sdcpp.py"), "w", encoding="utf-8").write(img)
open(os.path.join(OWUI, file_r), "w", encoding="utf-8").write(rit)
# 🔤 Lettering, solo image_with_text
file_s, title_s, descr_s = ic.LETTERINGS
scr = ic.hide(text, ("generate_image", "edit_image", "expand_image", "upscale_image", "remove_background", "image_to_svg", "fix_faces"))
scr = re.sub(r"^title: .*$", f"title: {title_s}", scr, count=1, flags=re.M)
scr = re.sub(r"^description: .*$", f"description: {descr_s}", scr, count=1, flags=re.M)
compile(scr, file_s, "exec")
open(os.path.join(OWUI, file_s), "w", encoding="utf-8").write(scr)

valves = c.image_valves(present)
valves["edit_megapixel"] = 0.59   # modifiche a ~768x768 di area come le immagini nuove
valves["check_model"] = "qwen3-vl-4b"   # rilegge i titoli meglio di Gemma E4B
valves["fixed_steps"] = c.fixed_steps()
valves.update(@@IMAGE_VALVES@@)   # valori di questa macchina
json.dump(valves, open(os.path.join(HERE, "image-valves.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
styles = [x for x in valves["styles"].split("; ") if x]
print(f"⟦messages.images_sdcpp_py_1_9_14|file=file_r|file2=file_s|n=n - len(without)⟧" + (f"⟦messages.without_icon|without=without⟧" if without else "")
      + f"⟦messages.styles_catalogue_style_menu_entries|styles=len(styles)|c=len(c.STYLES)|c2=len(c.style_options(present))⟧")
skipped = [x[2] for x in c.STYLES if x not in c._present_styles(present)]
if skipped:
    print("⟦messages.styles_skipped_lora_missing⟧", skipped)
print("⟦messages.valves⟧", {k: len(v) if isinstance(v, str) else v for k, v in valves.items()})
