#!/usr/bin/env python3
"""Voci di chat nel menu di Open WebUI: nome, descrizione in inglese e tag (voci_chat.py), capacità (visione dove c'è mmproj), contesto,
modello predefinito, ordine del menu e valori per le voci future senza scheda. È lo stesso su ogni macchina: si vedono solo le
voci che la macchina ha nella configurazione di llama-swap.
- Nessuno strumento né pulsante Image acceso di serie: li accende 🧰 Auto tools (defaultFilterIds), non sui traduttori.
- Strumenti integrati di Open WebUI spenti; la ricerca la fa 🌐 Web.
- Prompt di sistema: data ({{CURRENT_DATE}}, cambia solo a mezzanotte e la cache del prompt regge), utente, italiano, e che cosa richiede
  una funzione, così il modello non inventa il risultato quando è spenta. L'ora la aggiunge il filtro ora_corrente.
- Selettore del ragionamento (params.model_controls) sulle voci di voci_chat.RAGIONAMENTO."""
import re, sys, time
sys.path.insert(0, "@@CARTELLA_OWUI@@")
from owui import api
import voci_chat as v

STRUMENTI = []   # si accendono dagli interruttori del menu + o da Auto tools
# categorie degli strumenti integrati (utils/tools.py 0.13.5): quelle non indicate valgono ACCESO, quindi tutte esplicite
INTEGRATI = {c: False for c in ("automations", "calendar", "channels", "chats", "code_interpreter", "files", "image_generation",
                                "knowledge", "memory", "notes", "notifications", "skills", "subagents", "tasks", "time", "tools",
                                "user_input", "users", "video_generation", "visualizations")}
PREDEFINITO = "gemma-4-26b-a4b"   # il migliore nella classifica alla cieca
ASSENTI = @@STRUMENTI_ASSENTI@@   # strumenti che questa macchina non ha
SISTEMA = ("Today is {{CURRENT_WEEKDAY}}, {{CURRENT_DATE}}. The user is {{USER_NAME}}, in @@PAESE@@ (@@FUSO_ORARIO@@). Always answer in ⟦!comuni.lingua_in_inglese⟧, unless asked for another language.\n"
           "Anything made of words you write yourself, directly in the chat: poems, haiku, lyrics, stories, jokes, letters, translations, code, advice. No function is needed for that.\n"
           "Only images, upscaling, extending a picture beyond its borders, background removal, face repair, SVG conversion, audio (songs to listen to, music, sounds), "
           + ("" if "video_sd_cpp" in ASSENTI else "videos, ")
           + ("" if "visi_photomaker" in ASSENTI else "face pictures, ") +
           "document files, charts and web search work through a function. If the user asks for one of these and its function is not in this request, do not make up a result: answer only, in one sentence, that they can switch it on from + (Image for pictures; Retouch for upscaling, extending, backgrounds, face repair and SVG; Tools → Music, Remix, Sounds, "
           + ("" if "video_sd_cpp" in ASSENTI else "Video, ")
           + ("" if "visi_photomaker" in ASSENTI else "Faces, ") +
           "Documents, Web, Books) and resend the request.")  # i testi li scrive il modello
FILTRI = ["auto_strumenti"]   # 🧰 Auto tools acceso di serie, non sui traduttori
TRADUTTORI = ("hy-mt", "traduzioni")
conf = open("@@CONFIG_LLAMA@@").read()   # config di llama-swap in uso


def contesto(mid):
    m = re.search(rf"^  {re.escape(mid)}:\n(?:(?:    .*|\s*)\n)*?(?=^  \S|^\S|\Z)", conf, re.M)
    c = re.search(r"\$\{c(16|32|128)\}", m.group(0))
    j = re.search(r"--ctx (\d+)", m.group(0))          # Janas
    return int(c.group(1)) * 1024 if c else int(j.group(1)) if j else None


cfg = api("GET", "/api/v1/configs/models")
base = dict(cfg.get("DEFAULT_MODEL_METADATA") or {})
cap_base = dict(base.get("capabilities") or {})
# image_generation acceso = pulsante Image con il menu dei modelli, che sceglie il modello dello strumento Images; senza scelta il
# modello lo decide lo strumento. Spento e nascosto sui modelli di sola traduzione.
cap_base.update({"builtin_tools": False, "file_context": True, "web_search": False, "image_generation": True})
base.update({"capabilities": cap_base, "toolIds": STRUMENTI, "builtinTools": dict(INTEGRATI), "defaultFeatureIds": [],
             "defaultFilterIds": FILTRI})

CHAT = {k: x for k, x in v.CHAT.items() if re.search(rf"^  {re.escape(k)}:$", conf, re.M)}
for _ in range(10):   # una voce appena aggiunta: llama-swap rilegge la config ogni 2 s, e Open WebUI tiene l'elenco in memoria
    elenco = {m["id"]: m for m in api("GET", "/api/models?refresh=true")["data"]}
    if not set(CHAT) - set(elenco):
        break
    time.sleep(2)
for mid, (nome, descr, vede, _) in CHAT.items():
    assert mid in elenco, f"⟦messaggi.non_e_fra_i_modelli|mid=mid⟧"
    info = elenco[mid].get("info") or {}
    meta = dict(info.get("meta") or {})
    cap = dict(meta.get("capabilities") or cap_base)
    traduttore = mid.startswith(TRADUTTORI)
    cap.update({"vision": vede, "builtin_tools": False, "file_context": True, "web_search": False, "image_generation": not traduttore,
                "usage": True})   # Janas manda i token solo se richiesti (include_usage), servono a ⏱ Timings
    # tag da voci_chat.TAG
    tag = (["default"] if mid == PREDEFINITO else []) + v.TAG[mid] + ["vision" if vede else "text only"]
    meta.update({"description": descr, "capabilities": cap, "toolIds": STRUMENTI,
                 "tags": [{"name": t} for t in tag]})
    meta.update({"defaultFeatureIds": [], "defaultFilterIds": [] if traduttore else FILTRI, "builtinTools": dict(INTEGRATI)})
    if contesto(mid):
        meta["n_ctx"] = contesto(mid)
    params = dict(info.get("params") or {})
    # Hy-MT ignora il prompt di sistema e lo tradurrebbe: niente sistema (il filtro traduzione_hy_mt di funzioni.py prepara la richiesta)
    params["system"] = "" if mid.startswith("hy-mt") else SISTEMA
    if mid in v.RAGIONAMENTO:
        params["model_controls"] = {"reasoning": {
            "label": "Reasoning", "default": v.RAGIONAMENTO[mid],
            "description": "How long the model thinks before answering: Off answers at once, Low ~1000 tokens, Medium ~2000, High ~4000.",
            "options": {k: {"label": nome_l, "params": prm} for k, (nome_l, prm) in v.LIVELLI.items()}}}
    else:
        params.pop("model_controls", None)
    form = {"id": mid, "base_model_id": None, "name": nome, "meta": meta, "params": params, "is_active": True}
    form["access_grants"] = info.get("access_grants") or []
    try:
        api("POST", "/api/v1/models/model/update", form)
        azione = "⟦messaggi.aggiornata⟧"
    except SystemExit:  # nessuna scheda nel DB (l'elenco dà comunque un info di base): si crea
        api("POST", "/api/v1/models/create", form)
        azione = "⟦messaggi.creata⟧"
    print(f"{mid}: {azione} · {nome} · ⟦!messaggi.visione⟧ {vede} · ctx {meta.get('n_ctx')} · tag {tag}"
          + (f" · ⟦!messaggi.ragionamento⟧ {v.RAGIONAMENTO[mid]}" if mid in v.RAGIONAMENTO else ""))

# schede ⚡ fast: basate su una voce esistente, stesso processo, ragionamento spento nella richiesta
VARIANTI = {k: x for k, x in v.VARIANTI.items() if x[2] in CHAT}
for vid, (nome, descr, base_id, vede, extra) in VARIANTI.items():
    info = (elenco.get(vid) or {}).get("info") or {}
    meta = dict(info.get("meta") or {})
    cap = dict(meta.get("capabilities") or cap_base)
    cap.update({"vision": vede, "builtin_tools": False, "file_context": True, "web_search": False, "image_generation": True,
                "usage": True})
    tag = ["fast"] + (["vision"] if vede else [])
    meta.update({"description": descr, "capabilities": cap, "toolIds": STRUMENTI, "tags": [{"name": x} for x in tag],
                 "defaultFeatureIds": [], "defaultFilterIds": FILTRI, "builtinTools": dict(INTEGRATI)})
    if contesto(base_id):
        meta["n_ctx"] = contesto(base_id)
    params = {"system": SISTEMA, "custom_params": extra}
    form = {"id": vid, "base_model_id": base_id, "name": nome, "meta": meta, "params": params, "is_active": True,
            "access_grants": info.get("access_grants") or []}
    try:
        api("POST", "/api/v1/models/model/update", form)
        azione = "⟦messaggi.aggiornata⟧"
    except SystemExit:
        api("POST", "/api/v1/models/create", form)
        azione = "⟦messaggi.creata⟧"
    print(f"{vid}: {azione} · {nome} · base {base_id} · ⟦!messaggi.visione⟧ {vede} · custom_params {extra}")

# schede rimaste senza la loro voce in llama-swap: con --pulisci si cancellano, altrimenti si elencano
for orfana in [m["id"] for m in api("GET", "/api/v1/models/base") or [] if not re.search(rf"^  {re.escape(m['id'])}:", conf, re.M)]:
    if "--pulisci" in sys.argv:
        api("POST", "/api/v1/models/model/delete", {"id": orfana})
    print(f"⟦messaggi.scheda_senza_voce|orfana=orfana⟧" + (", ⟦!messaggi.cancellata⟧" if "--pulisci" in sys.argv else "⟦messaggi.pulisci_la_cancella⟧"))

# modello dei compiti (compiti.py): dev'essere fra i modelli di Open WebUI, altrimenti i titoli li scrive il modello della
# chat e la prima risposta aspetta 10-20 s; la scheda lo nasconde dai menu (meta.hidden)
COMPITI = "gemma-4-e2b"
if COMPITI in elenco:
    meta = dict((elenco[COMPITI].get("info") or {}).get("meta") or {})
    meta.update({"hidden": True, "description": "Writes chat titles, tags, follow-ups and search queries (hidden, not a chat model)", "toolIds": [], "tags": [],
                 "defaultFeatureIds": [], "defaultFilterIds": [], "capabilities": {**cap_base, "vision": False, "image_generation": False}})
    form = {"id": COMPITI, "base_model_id": None, "name": "💧 Gemma 4 E2B · tasks", "meta": meta, "params": {"system": ""},
            "is_active": True, "access_grants": []}
    try:
        api("POST", "/api/v1/models/model/update", form)
    except SystemExit:
        api("POST", "/api/v1/models/create", form)
    print(f"⟦messaggi.scheda_nascosta|compiti=COMPITI⟧")
else:
    print(f"⟦messaggi.attenzione_non_e_fra_i|compiti=COMPITI⟧")

ordine = []
for mid in CHAT:
    ordine.append(mid)
    ordine += [vid for vid, x in VARIANTI.items() if x[2] == mid]
r = api("POST", "/api/v1/configs/models", {"DEFAULT_MODELS": PREDEFINITO, "DEFAULT_PINNED_MODELS": cfg.get("DEFAULT_PINNED_MODELS"),
                                           "MODEL_ORDER_LIST": ordine, "DEFAULT_MODEL_METADATA": base,
                                           "DEFAULT_MODEL_PARAMS": {**(cfg.get("DEFAULT_MODEL_PARAMS") or {}), "system": SISTEMA}})
print("⟦messaggi.predefinito⟧", r["DEFAULT_MODELS"], "⟦messaggi.ordine⟧", len(r["MODEL_ORDER_LIST"]), "⟦messaggi.voci_builtin_predefinito⟧",
      r["DEFAULT_MODEL_METADATA"]["capabilities"]["builtin_tools"], "⟦messaggi.strumenti_predefiniti⟧", r["DEFAULT_MODEL_METADATA"]["toolIds"])
