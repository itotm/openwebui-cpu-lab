#!/usr/bin/env python3
"""_ETICHETTE of the Images tool: llama-swap entry or "s:Style" -> (menu name without use and time, "use · time").
They serve the multiple choice (labels equal to the tooltip keys of loader.js) and recognise the entry chosen in the menu.
Usage: etichette.py config.yaml immagini_sd_cpp.py  → writes the block between "# <ETICHETTE>" and "# </ETICHETTE>" of the file."""
import os, re, sys, yaml
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nomi_it import STILI as NOMI_IT
cfg = yaml.safe_load(open(sys.argv[1]))["models"]
src = open(sys.argv[2]).read()
stili = re.findall(r"^    \('([^']+)', '(img-[^']+)'", src[src.index("_STILI = ["):src.index("_STILI_PREDEFINITI")], re.M)
TEMPO = re.compile(r" \((\d+m\d*|\d+s)\)$")
uscita = {}
for voce, m in cfg.items():
    al = [str(a) for a in (m.get("aliases") or [])]
    if not voce.startswith("img-") or not al or " - " not in al[0] or "TAE" in al[0]:
        continue
    nome, uso = al[0].split(" - ", 1)
    t = TEMPO.search(uso)
    uscita[voce] = (nome.replace(" ✅", "").strip(), f"{TEMPO.sub('', uso).strip()} · {t.group(1)}" if t else uso)
tutti = [str(a) for m in cfg.values() for a in (m.get("aliases") or [])]
for nome, voce in stili:
    it = NOMI_IT[nome]
    t = [a for a in tutti if a.startswith(f"🖌 {it} (") or a.startswith(f"🖌 {it} ✅ (")]
    assert t, nome
    tempo = TEMPO.search(t[0]).group(1)
    su = re.sub(r"^\S+\s+", "", uscita[voce][0])
    uscita[f"s:{nome}"] = (f"🖌 {it}", f"stile su {su} · {tempo}")
righe = ["_ETICHETTE = {"] + [f"    {k!r}: {v!r}," for k, v in uscita.items()] + ["}"]
blocco = "# <ETICHETTE> (generata da etichette.py dalla config di llama-swap: non modificare a mano)\n" + "\n".join(righe) + "\n# </ETICHETTE>"
nuovo, n = re.subn(r"# <ETICHETTE>.*?# </ETICHETTE>", lambda _: blocco, src, flags=re.S)
assert n == 1
open(sys.argv[2], "w").write(nuovo)
print(len(uscita), "etichette")
