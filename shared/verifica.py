#!/usr/bin/env python3
"""Prove della versione unica senza modelli e senza rete, in memoria: non scrive e non tocca niente (circa 20 s).

Uso: python3 verifica.py MACCHINA      Serve un Python con pydantic, aiohttp, fastapi, pillow (per esempio in un venv).
1. ogni .py si compila e nessun segno resta nel testo; con i valori di un'altra macchina i file sono identici, byte per byte, ai suoi:
   il codice è uno solo; 2. gli strumenti si caricano come in Open WebUI e mostrano al modello solo le funzioni attese; 3. regole di
Auto tools per una foto allegata; 4. scelta dei modelli da chiudere nella coda unica; 5. gli strumenti assenti non compaiono da nessuna parte."""
import ast
import json
import os
import re
import sys
import types

import costruisci

QUI = os.path.dirname(os.path.abspath(__file__))
M = sys.argv[1] if len(sys.argv) > 1 else sys.exit(__doc__)
male = 0


def esito(bene, testo):
    global male
    male += not bene
    print(("ok  " if bene else "NO  ") + testo)


def codice(t):
    return re.sub(r"@([A-Z_]+)@", r"_\1_", re.sub(r"^@[A-Z_]+@$", "", t, flags=re.M))


# 1. un solo codice
u, guasti = costruisci.genera(M), []
for f, t in u.items():
    if re.search(r"^\s*#\[\[|@@[A-Z0-9_]+@@", t, re.M):
        guasti.append(f"{f}: segno rimasto")
    if ".py" in f:
        try:
            ast.parse(codice(t))
        except SyntaxError as e:
            guasti.append(f"{f}: {e}")
    elif f.endswith(".json"):
        json.loads(t)
esito(not guasti, f"{len(u)} file compilati" + "".join("\n      " + g for g in guasti))
tutte = costruisci.macchine()
mio = {str(s): f for f, s in tutte[M]["file"].items()}
for n, altra in tutte.items():
    if n == M:
        continue
    suoi, coi_suoi = costruisci.genera(n), costruisci.genera(M, altra["valori"])
    comuni = [(mio[str(s)], f) for f, s in altra["file"].items() if str(s) in mio]
    diversi = [a for a, b in comuni if coi_suoi[a] != suoi[b]]
    esito(not diversi, f"con i valori di {n}: {len(comuni)} file identici" + (f", DIVERSI: {diversi}" if diversi else ""))
    manca = sorted(set(map(str, tutte[M]["file"].values())) ^ set(map(str, altra["file"].values())))
    esito(all(x in ("strumenti/video_sdcpp.py", "strumenti/visi_photomaker.py") for x in manca), f"file di una sola fra {M} e {n}: {manca or 'nessuno'}")


# 2. strumenti
def pubbliche(testo, nome):
    m = types.ModuleType(nome)
    m.__file__ = nome
    sys.modules[nome] = m
    exec(compile(testo, nome, "exec"), m.__dict__)
    t = m.Tools()
    t.valves.model_dump()
    if hasattr(t, "UserValves"):
        t.UserValves().model_dump()
        t.UserValves.model_json_schema()
    return sorted(n for n in dir(t) if not n.startswith("_") and callable(getattr(t, n)) and not isinstance(getattr(t, n), type))


ATTESE = {"video_sdcpp.py": None, "visi_photomaker.py": None, "documenti.py": None, "web.py": None, "libri.py": None, "suoni_stable_audio.py": ["genera_suono"], "musica_acestep.py": ["genera_canzone"],
          "remix_acestep.py": ["rifai_canzone", "separa_tracce"], "openwebui-tool-immagini_sdcpp.py": [
              "edit_image", "expand_image", "fix_faces", "generate_image", "image_to_svg", "image_with_text", "remove_background", "upscale_image"]}
for nome, val in ((n, m["valori"]) for n, m in tutte.items()):
    for f, t in costruisci.genera(M, val).items():
        b = os.path.basename(f)
        if b not in ATTESE:
            continue
        try:
            p = pubbliche(t, "prova_" + re.sub(r"\W", "_", b))
            a = ATTESE[b]
            esito(p == a if a else bool(p), f"{nome}: {b}: {', '.join(p)}")
        except Exception as e:
            esito(False, f"{nome}: {b}: {type(e).__name__}: {str(e)[:200]}")

# 3. Auto tools: la foto allegata, l'aiutante ha detto «retouch»
CASI = [("Metti un cappello rosso all'uomo di questa foto.", "image"), ("togli gli occhiali", "image"), ("aggiungi un gatto accanto", "image"),
        ("cambia il vestito in uno blu", "image"), ("mettigli una spada in mano", "image"), ("put a red hat on the man", "image"),
        ("rendi la foto più gialla", "image"), ("Togli lo sfondo da questa foto.", "retouch"), ("Allarga questa foto a destra e a sinistra.", "retouch"),
        ("Ingrandisci questa foto.", "retouch"), ("metti a fuoco il viso", "retouch"), ("sistema la mano", "retouch"), ("trasformala in svg", "retouch"),
        ("migliora la qualità", "retouch"), ("estendi l'immagine in 16:9 con più cielo", "retouch"), ("ritaglia la persona", "retouch")]
t = costruisci.genera(M)["owui/auto_strumenti.py.modello"]
corpo = re.sub(r"@[A-Z_]+@", '""', t[t.index("import "):t.index("class Filter:")])
corpo = re.sub(r"^(?:from|import) (?!re\b|json|os|time).*$", "", corpo, flags=re.M)
g = {}
exec("import re, json, os, time\n" + corpo, g)
giusti = sum(g["_correggi"](["retouch"], m, "[attached: image]") == [a] for m, a in CASI)
esito(giusti == len(CASI), f"Auto tools, foto allegata: {giusti} giusti su {len(CASI)}")

# 4. coda unica: pool 44, caricati chat 25, immagine 14 e aiutante 5 (fermi); arriva un'immagine da 18 (serve 18+25)
t = next(t for f, t in costruisci.genera(M).items() if f.endswith("coda/coda.py") or f.endswith("coda-ai/coda.py"))
a = ast.parse(t)
c = next(n for n in a.body if isinstance(n, ast.ClassDef) and n.name == "Modelli")
g = {"os": os}
exec(compile(ast.Module([c], []), "coda", "exec"), g)
m = g["Modelli"]("")
m.posti = {"chat": {"ram": 25}, "img": {"ram": 14}, "aiutante": {"ram": 5}, "nuovo": {"ram": 18}, "enorme": {"ram": 60}}
m.pool, m.costo, m.leggeri = {"ram": 44}, {"chat": 10, "img": 5, "aiutante": 1}, {"aiutante"}
v = m.da_chiudere("nuovo", ["chat", "img", "aiutante"], [])
resta = 18 + sum(m.posti[x]["ram"] for x in ("chat", "img", "aiutante") if x not in v)
esito((resta <= 44 or not v) and m.da_chiudere("enorme", ["chat"], []) == [] and m.da_chiudere("nuovo", ["chat", "img", "aiutante"], ["chat", "img", "aiutante"]) == [],
      f"coda: chiude {v or 'niente'}, poi {resta} GiB su 44")

# 5. strumenti assenti: Auto tools non li propone
t = re.sub(r"@[A-Z_]+@", '""', u["owui/auto_strumenti.py.modello"])
corpo = re.sub(r"^(?:from|import) (?!re\b|json|os|time).*$", "", t[t.index("import "):t.index("class Filter:")], flags=re.M)
g = {}
exec("import re, json, os, time\n" + corpo, g)
ass = tutte[M]["valori"]["STRUMENTI_ASSENTI"]
righe = {r[2:].split(":")[0] for r in g["ISTRUZIONI"].split("\n") if r.startswith("- ")}
esito(not any(set(x) & set(ass) for x in g["SCELTE"].values()) and all((r in righe) == (r in g["SCELTE"]) for r in ("faces", "video")),
      f"Auto tools: {len(g['SCELTE'])} scelte, assenti {ass or 'nessuno'}")
print("tutto bene" if not male else f"{male} prove non riuscite")
sys.exit(bool(male))
