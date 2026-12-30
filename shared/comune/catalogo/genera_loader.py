"""Genera owui/loader.js da owui/loader_modello.js con le tabelle DESCR (descrizione in inglese di ogni voce e stile
del menu immagini, per la ⓘ) e DOPPI (gruppi delle voci che stanno in più gruppi, per il ⧉), da voci_en.py e dalla
config di llama-swap (solo le voci presenti, come immagini_conn.py).
Dopo: docker cp owui/loader.js open-webui:/app/backend/open_webui/static/loader.js e ricaricare la pagina
(il file montato in /app/build/static vale dal prossimo avvio del container).
Le descrizioni hanno solo le peculiarità dello stile, le aree massime sono in Mpx (massimi.json), i simboli hanno un tooltip (SEGNI)."""
import json
import os
import re
import sys

D = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, D)
import catalogo_immagini as v  # noqa: E402

conf = open(os.path.join(D, "@@CONFIG_CATALOGO@@")).read()
lora = v.lora_qui()
gruppi = v.gruppi_immagini(lambda k: re.search(rf"^  {re.escape(k)}:$", conf, re.M), lora)


def chiave(nome_menu):
    t = nome_menu.split(" · ")[0].split(" - ")[0].replace("✅", "")   # come chiave() di loader_modello.js (stili «Nome · simboli · tempo»)
    return re.sub(r"\s+", " ", t).strip()


def pulisci(testo):
    """La descrizione dello stile senza la coda «; su <modello>[, solo prompt]» né «(gemello di …)»."""
    t = re.sub(r";\s*su [^;]*$", "", testo)
    t = re.sub(r"\s+su (?:FLUX|Z-Image|One|Anima|WAI|SDXL|Stable|Real|MOSS|klein|Nova|Dream)[^;]*$", "", t)
    return t.strip().rstrip(";,").strip()


def _mpx(pixel):
    return f"~{pixel / 1e6:.1f}".replace(".0", "") + " Mpx"


def voce_senza_misure(testo):
    """il tempo è già nel nome (e qui è misurato a 512x512 di area, non a 768 px), le dimensioni fisse
    diventano aree in megapixel (le proporzioni seguono la richiesta, 4:3 di serie)."""
    t = re.sub(r"[:;,]?\s*~?\s*(?:\d+m(?:\d{2})?|\d+s)\s*at \d+ px", "", testo)   # «: ~1m30 at 768 px»
    t = re.sub(r"\s*\(\d+/\d+:[^)]*\)", "", t)                                       # note datate «(…)»
    t = re.sub(r"[:;,]\s*~\d+m(?:\d{2})?s?$|[:;,]\s*~\d+s$", "", t)              # «; ~2m45» in fondo
    t = re.sub(r"(?:always )?at (\d{3,4})x(\d{3,4})", lambda m: "always " + _mpx(int(m[1]) * int(m[2])) if "always" in m[0] else "at " + _mpx(int(m[1]) * int(m[2])), t)
    t = re.sub(r"(\d{3,4})x(\d{3,4})", lambda m: _mpx(int(m[1]) * int(m[2])), t)
    t = re.sub(r"at (\d{3,4}) px", lambda m: "at " + _mpx(int(m[1]) ** 2), t)
    return t.strip().rstrip(";,:").strip()


STILI_PER_NOME = {s[2]: s for s in v.STILI}
# area massima di ogni modello base, in megapixel (ricerca sulle schede dei modelli), voce -> «4», «1.5»…
try:
    MASSIMI = json.load(open(os.path.join(D, "massimi.json"), encoding="utf-8"))
except (OSError, ValueError):
    MASSIMI = {}


def peculiarita(stile):
    """Solo ciò che distingue lo stile; i gemelli «X FLUX.3» prendono la descrizione di X; "" se resta solo il nome."""
    corto = stile[2]
    t = pulisci(stile[7])
    if t.lower() in (corto.lower(), corto.lower().replace(" flux.3", "")):
        gemello = STILI_PER_NOME.get(corto.replace(" FLUX.3", ""))
        t = pulisci(gemello[7]) if gemello and gemello is not stile else ""
        if t.lower() == corto.lower().replace(" flux.3", ""):
            t = ""
    return t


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
            descr[k] = f"{nome}. {voce_senza_misure(testo)}." + (f"\nfino a {MASSIMI[x]} Mpx" if MASSIMI.get(x) else "")
        elif tipo == "stile":
            # solo ciò che distingue lo stile: modello e LoRA/istruzioni li dicono i simboli del nome, col loro tooltip (SIMBOLI qui
            # sotto); in fondo, su una riga, il massimo in Mpx
            base, file = x[0], x[5]
            riga = f"{chiave(v.menu_alias(base))} · {'🧬 LoRA' if file else '💬 istruzioni'}" + \
                (f" · fino a {MASSIMI[base]} Mpx" if MASSIMI.get(base) else "")
            testo = peculiarita(x)
            descr[k] = (testo + "\n" if testo else "") + riga
doppi = {k: g for k, g in dove.items() if len(g) > 1}

# esempi (frase e miniatura) per il riquadro; miniature da prove/esempi-immagini (miniature.py), se ci sono
import base64  # noqa: E402
CARTELLA_ESEMPI = os.path.join(D, "@@ESEMPI@@")   # le miniature servite da Open WebUI su /static/esempi
try:
    MINI = json.load(open(os.path.join(D, "@@ESEMPI_JSON@@"), encoding="utf-8"))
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
    file = os.path.basename(file) if file else file
    if file and os.path.exists(os.path.join(CARTELLA_ESEMPI, file)):
        # la miniatura è un file servito da Open WebUI (/static/esempi, montato da compose.yaml e copiato con
        # docker cp da esempi-immagini/esegui.sh), non più dentro loader.js: con centinaia di stili sarebbero molti MB
        dato["m"] = f"/static/esempi/{os.path.basename(file)}?v={int(os.path.getmtime(os.path.join(CARTELLA_ESEMPI, file)))}"
    esempi[k] = dato
js = open(os.path.join(D, "loader_modello.js"), encoding="utf-8").read()
js = js.replace("/*DESCR*/{}", json.dumps(descr, ensure_ascii=False, indent=0)).replace("/*DOPPI*/{}", json.dumps(doppi, ensure_ascii=False))
js = js.replace("/*ESEMPI*/{}", json.dumps(esempi, ensure_ascii=False, indent=0))
# tooltip dei simboli negli stili, come nel mock
segni = {simbolo: f"stile su {chiave(v.menu_alias(k))}" for k, simbolo in v.SIMBOLI.items() if k in v.IMMAGINI}
segni[v.SEGNO_LORA] = "LoRA: stile addestrato su immagini"
segni[v.SEGNO_PROMPT] = "solo istruzioni nel prompt, nessuna LoRA"
js = js.replace("/*SEGNI*/{}", json.dumps(segni, ensure_ascii=False))
# la finestra «✍️ Project style» del Lettering ha i nomi degli stili dei progetti (_PROGETTI dello strumento), che non sono voci del menu: tabella a
# parte con la scena in inglese e, se c'è, la miniatura prove/esempi-immagini/mini/progetto-<chiave>.webp (prove/progetti-miniature-1221.sh)
import ast  # noqa: E402
sorgente = open(os.path.join(D, "originali", "openwebui-tool-immagini_sdcpp.py"), encoding="utf-8").read()
valori = {}
for nodo in ast.parse(sorgente).body:
    if isinstance(nodo, ast.Assign) and len(nodo.targets) == 1 and getattr(nodo.targets[0], "id", "") in ("_PROGETTI", "_USI_PROGETTO"):
        valori[nodo.targets[0].id] = ast.literal_eval(nodo.value)
progetti = {}
for k, p in valori.get("_PROGETTI", {}).items():
    mini = os.path.join(CARTELLA_ESEMPI, f"progetto-{k}.webp")
    progetti[p["nome"]] = {"d": p.get("scena", ""), "e": valori.get("_USI_PROGETTO", {}).get(k, ""),
                           "m": f"/static/esempi/progetto-{k}.webp?v={int(os.path.getmtime(mini))}" if os.path.exists(mini) else ""}
js = js.replace("/*PROGETTI*/{}", json.dumps(progetti, ensure_ascii=False, indent=0))
open(os.path.join(D, "loader.js"), "w", encoding="utf-8").write(js)
print(f"stili dei progetti: {len(progetti)} ({sum(1 for x in progetti.values() if x['m'])} con la miniatura)")
print(f"loader.js: {len(descr)} descrizioni, {len(esempi)} esempi ({sum(1 for e in esempi.values() if e['m'])} con la miniatura), "
      f"{len(doppi)} voci in più gruppi: {', '.join(doppi)}")
mancano = [k for k in dove if k not in descr]
if mancano:
    print("senza descrizione:", mancano)
