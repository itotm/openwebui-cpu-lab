"""Genera owui/loader.js da owui/loader_template.js con le tabelle DESCR (descrizione in inglese di ogni voce e stile
del menu immagini, per la ⓘ) e DOPPI (gruppi delle voci che stanno in più gruppi, per il ⧉), da voices_en.py e dalla
config di llama-swap (solo le voci presenti, come connections.py).
Dopo: docker cp owui/loader.js open-webui:/app/backend/open_webui/static/loader.js e ricaricare la pagina
(il file montato in /app/build/static vale dal prossimo avvio del container).
Le descrizioni hanno solo le peculiarità dello stile, le aree massime sono in Mpx (limits.json), i simboli hanno un tooltip (SEGNI)."""
import json
import os
import re
import sys

D = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, D)
import image_catalog as v  # noqa: E402

conf = open(os.path.join(D, "@@CATALOG_CONFIG@@")).read()
lora = v.lora_here()
groups = v.image_groups(lambda k: re.search(rf"^  {re.escape(k)}:$", conf, re.M), lora)


def key(menu_name):
    t = menu_name.split(" · ")[0].split(" - ")[0].replace("✅", "")   # come chiave() di loader_template.js (stili «Nome · simboli · tempo»)
    return re.sub(r"\s+", " ", t).strip()


def _mpx(pixel):
    return f"~{pixel / 1e6:.1f}".replace(".0", "") + " Mpx"


def entry_without_measures(text):
    """il tempo è già nel nome (e qui è misurato a 512x512 di area, non a 768 px), le dimensioni fisse
    diventano aree in megapixel (le proporzioni seguono la richiesta, 4:3 di serie)."""
    t = re.sub(r"[:;,]?\s*~?\s*(?:\d+m(?:\d{2})?|\d+s)\s*at \d+ px", "", text)   # «: ~1m30 at 768 px»
    t = re.sub(r"\s*\(\d+/\d+:[^)]*\)", "", t)                                       # note datate «(…)»
    t = re.sub(r"[:;,]\s*~\d+m(?:\d{2})?s?$|[:;,]\s*~\d+s$", "", t)              # «; ~2m45» in fondo
    t = re.sub(r"(?:always )?at (\d{3,4})x(\d{3,4})", lambda m: "always " + _mpx(int(m[1]) * int(m[2])) if "always" in m[0] else "at " + _mpx(int(m[1]) * int(m[2])), t)
    t = re.sub(r"(\d{3,4})x(\d{3,4})", lambda m: _mpx(int(m[1]) * int(m[2])), t)
    t = re.sub(r"at (\d{3,4}) px", lambda m: "at " + _mpx(int(m[1]) ** 2), t)
    return t.strip().rstrip(";,:").strip()


# area massima di ogni modello base, in megapixel (ricerca sulle schede dei modelli), voce -> «4», «1.5»…
try:
    MAX = json.load(open(os.path.join(D, "limits.json"), encoding="utf-8"))
except (OSError, ValueError):
    MAX = {}


entry_names = {}          # chiave -> voce o stile
for k in v.IMAGES:
    entry_names[key(v.menu_alias(k))] = ("entry", k)
for s in v.STYLES:
    entry_names[key(v.menu_alias(s[2]))] = ("style", s)

descr, where = {}, {}
for _, title, alias in groups:
    for a in alias:
        k = key(a)
        where.setdefault(k, [])
        if title not in where[k]:
            where[k].append(title)
        kind, x = entry_names.get(k, (None, None))
        if kind == "entry":
            name, text, _ = v.IMAGES[x]
            descr[k] = f"{name}. {entry_without_measures(text)}." + ("\n" + f"⟦loader.fino_to|n=MAX[x]⟧" if MAX.get(x) else "")
        elif kind == "style":
            # solo ciò che distingue lo stile: modello e LoRA/istruzioni li dicono i simboli del nome, col loro tooltip (SIMBOLI qui
            # sotto); in fondo, su una riga, il massimo in Mpx
            base, file = x[0], x[5]
            line = f"{key(v.menu_alias(base))} · " + (f"{v.LORA_MARK} LoRA" if file else v.PROMPT_MARK + " " + "⟦loader.instructions⟧") + \
                (" · " + f"⟦loader.fino_to|n=MAX[base]⟧" if MAX.get(base) else "")
            text = "" if x[7].lower() == x[2].lower() else x[7]
            descr[k] = (text + "\n" if text else "") + line
double = {k: g for k, g in where.items() if len(g) > 1}

# esempi (frase e miniatura) per il riquadro; miniature da tests/esempi-immagini (miniature.py), se ci sono
import base64  # noqa: E402
EXAMPLE_FOLDER = os.path.join(D, "@@EXAMPLES@@")   # le miniature servite da Open WebUI su /static/examples
try:
    MINI = json.load(open(os.path.join(D, "@@EXAMPLES_JSON@@"), encoding="utf-8"))
except (OSError, ValueError):
    MINI = {}
examples = {}
for k in where:
    kind, x = entry_names.get(k, (None, None))
    entry = x if kind == "entry" else (x[2] if kind == "style" else None)
    if entry not in v.EXAMPLES:
        continue
    datum = {"e": v.EXAMPLES[entry][0], "m": ""}
    file = (MINI.get(entry) or {}).get("mini")
    file = os.path.basename(file) if file else file
    if file and os.path.exists(os.path.join(EXAMPLE_FOLDER, file)):
        # la miniatura è un file servito da Open WebUI (/static/examples, montato da compose.yaml e copiato con
        # docker cp da esempi-immagini/esegui.sh), non più dentro loader.js: con centinaia di stili sarebbero molti MB
        datum["m"] = f"/static/examples/{os.path.basename(file)}?v={int(os.path.getmtime(os.path.join(EXAMPLE_FOLDER, file)))}"
    examples[k] = datum
js = open(os.path.join(D, "loader_template.js"), encoding="utf-8").read()
js = js.replace("/*DESCR*/{}", json.dumps(descr, ensure_ascii=False, indent=0)).replace("/*DUPLICATES*/{}", json.dumps(double, ensure_ascii=False))
js = js.replace("/*EXAMPLES*/{}", json.dumps(examples, ensure_ascii=False, indent=0))
# tooltip dei simboli negli stili, come nel mock
marks = {symbol: f"⟦loader.style_on|name=key(v.menu_alias(k))⟧" for k, symbol in v.SYMBOLS.items() if k in v.IMAGES}
marks[v.LORA_MARK] = "⟦loader.mark_lora⟧"
marks[v.PROMPT_MARK] = "⟦loader.mark_prompt⟧"
js = js.replace("/*MARKS*/{}", json.dumps(marks, ensure_ascii=False))
# la finestra «✍️ Project style» del Lettering ha i nomi degli stili dei progetti (_PROJECTS dello strumento), che non sono voci del menu: tabella a
# parte con la scena in inglese e, se c'è, la miniatura tests/esempi-immagini/mini/project-<key>.webp (tests/progetti-miniature-1221.sh)
import ast  # noqa: E402
source = open(os.path.join(D, "originals", "openwebui-tool-images_sdcpp.py"), encoding="utf-8").read()
values = {}
for node in ast.parse(source).body:
    if isinstance(node, ast.Assign) and len(node.targets) == 1 and getattr(node.targets[0], "id", "") in ("_PROJECTS", "_PROJECT_USES"):
        values[node.targets[0].id] = ast.literal_eval(node.value)
projects = {}
for k, p in values.get("_PROJECTS", {}).items():
    mini = os.path.join(EXAMPLE_FOLDER, f"project-{k}.webp")
    projects[p["name"]] = {"d": p.get("scene", ""), "e": values.get("_PROJECT_USES", {}).get(k, ""),
                           "m": f"/static/examples/project-{k}.webp?v={int(os.path.getmtime(mini))}" if os.path.exists(mini) else ""}
js = js.replace("/*PROJECTS*/{}", json.dumps(projects, ensure_ascii=False, indent=0))
open(os.path.join(D, "loader.js"), "w", encoding="utf-8").write(js)
print(f"⟦messages.project_styles_thumbnail|projects=len(projects)|sum=sum(1 for x in projects.values() if x['m'])⟧")
print(f"⟦messages.loader_js_descriptions_examples_thumbnail|descr=len(descr)|examples=len(examples)|sum=sum(1 for e in examples.values() if e['m'])|double=len(double)|join=', '.join(double)⟧")
missing = [k for k in where if k not in descr]
if missing:
    print("⟦messages.without_description⟧", missing)
