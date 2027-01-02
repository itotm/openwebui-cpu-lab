#!/usr/bin/env python3
"""Voci di chat nel menu di Open WebUI: nome, descrizione in inglese e tag (chat_voices.py), capacità (visione dove c'è mmproj), contesto,
modello predefinito, ordine del menu e valori per le voci future senza scheda. È lo stesso su ogni macchina: si vedono solo le
voci che la macchina ha nella configurazione di llama-swap.
- Nessuno strumento né pulsante Image acceso di serie: li accende 🧰 Auto tools (defaultFilterIds), non sui traduttori.
- Strumenti integrati di Open WebUI spenti; la ricerca la fa 🌐 Web.
- Prompt di sistema: data ({{CURRENT_DATE}}, cambia solo a mezzanotte e la cache del prompt regge), utente, italiano, e che cosa richiede
  una funzione, così il modello non inventa il risultato quando è spenta. L'ora la aggiunge il filtro ora_corrente.
- Selettore del ragionamento (params.model_controls) sulle voci di voci_chat.RAGIONAMENTO."""
import re, sys, time
sys.path.insert(0, "@@OWUI_FOLDER@@")
from owui import api
import chat_voices as v

TOOLS = []   # si accendono dagli interruttori del menu + o da Auto tools
# categorie degli strumenti integrati (utils/tools.py 0.13.5): quelle non indicate valgono ACCESO, quindi tutte esplicite
INTEGRATED = {c: False for c in ("automations", "calendar", "channels", "chats", "code_interpreter", "files", "image_generation",
                                "knowledge", "memory", "notes", "notifications", "skills", "subagents", "tasks", "time", "tools",
                                "user_input", "users", "video_generation", "visualizations")}
DEFAULT = "gemma-4-26b-a4b"   # il migliore nella classifica alla cieca
MISSING = @@MISSING_TOOLS@@   # strumenti che questa macchina non ha
SYSTEM = ("Today is {{CURRENT_WEEKDAY}}, {{CURRENT_DATE}}. The user is {{USER_NAME}}, in @@COUNTRY@@ (@@TIME_ZONE@@). Always answer in ⟦!common.language_in_english⟧, unless asked for another language.\n"
           "Anything made of words you write yourself, directly in the chat: poems, haiku, lyrics, stories, jokes, letters, translations, code, advice. No function is needed for that.\n"
           "Only images, upscaling, extending a picture beyond its borders, background removal, face repair, SVG conversion, audio (songs to listen to, music, sounds), "
           + ("" if "video_sd_cpp" in MISSING else "videos, ")
           + ("" if "faces_photomaker" in MISSING else "face pictures, ") +
           "document files, charts and web search work through a function. If the user asks for one of these and its function is not in this request, do not make up a result: answer only, in one sentence, that they can switch it on from + (Image for pictures; Retouch for upscaling, extending, backgrounds, face repair and SVG; Tools → Music, Remix, Sounds, "
           + ("" if "video_sd_cpp" in MISSING else "Video, ")
           + ("" if "faces_photomaker" in MISSING else "Faces, ") +
           "Documents, Web, Books) and resend the request.")  # i testi li scrive il modello
FILTERS = ["auto_tools"]   # 🧰 Auto tools acceso di serie, non sui traduttori
TRANSLATORS = tuple(@@TRANSLATORS@@)
conf = open("@@LLAMA_CONFIG@@").read()   # config di llama-swap in uso


def context(mid):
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
base.update({"capabilities": cap_base, "toolIds": TOOLS, "builtinTools": dict(INTEGRATED), "defaultFeatureIds": [],
             "defaultFilterIds": FILTERS})

CHAT = {k: x for k, x in v.CHAT.items() if re.search(rf"^  {re.escape(k)}:$", conf, re.M)}
for _ in range(10):   # una voce appena aggiunta: llama-swap rilegge la config ogni 2 s, e Open WebUI tiene l'elenco in memoria
    list_ = {m["id"]: m for m in api("GET", "/api/models?refresh=true")["data"]}
    if not set(CHAT) - set(list_):
        break
    time.sleep(2)
for mid, (name, descr, sees, _) in CHAT.items():
    assert mid in list_, f"⟦messages.not_among_open_webui_models|mid=mid⟧"
    info = list_[mid].get("info") or {}
    meta = dict(info.get("meta") or {})
    cap = dict(meta.get("capabilities") or cap_base)
    translator = mid.startswith(TRANSLATORS)
    cap.update({"vision": sees, "builtin_tools": False, "file_context": True, "web_search": False, "image_generation": not translator,
                "usage": True})   # Janas manda i token solo se richiesti (include_usage), servono a ⏱ Timings
    # tag da voci_chat.TAG
    tag = (["default"] if mid == DEFAULT else []) + v.TAG[mid] + ["vision" if sees else "text only"]
    meta.update({"description": descr, "capabilities": cap, "toolIds": TOOLS,
                 "tags": [{"name": t} for t in tag]})
    meta.update({"defaultFeatureIds": [], "defaultFilterIds": [] if translator else FILTERS, "builtinTools": dict(INTEGRATED)})
    if context(mid):
        meta["n_ctx"] = context(mid)
    params = dict(info.get("params") or {})
    # Hy-MT ignora il prompt di sistema e lo tradurrebbe: niente sistema (il filtro traduzione_hy_mt di functions.py prepara la richiesta)
    params["system"] = "" if mid.startswith("hy-mt") else SYSTEM
    if mid in v.REASONING:
        params["model_controls"] = {"reasoning": {
            "label": "Reasoning", "default": v.REASONING[mid],
            "description": "How long the model thinks before answering: Off answers at once, Low ~1000 tokens, Medium ~2000, High ~4000.",
            "options": {k: {"label": name_l, "params": prm} for k, (name_l, prm) in v.LEVELS.items()}}}
    else:
        params.pop("model_controls", None)
    form = {"id": mid, "base_model_id": None, "name": name, "meta": meta, "params": params, "is_active": True}
    form["access_grants"] = info.get("access_grants") or []
    try:
        api("POST", "/api/v1/models/model/update", form)
        action = "⟦messages.aggiornata⟧"
    except SystemExit:  # nessuna scheda nel DB (l'elenco dà comunque un info di base): si crea
        api("POST", "/api/v1/models/create", form)
        action = "⟦messages.creata⟧"
    print(f"{mid}: {action} · {name} · ⟦!messages.visione⟧ {sees} · ctx {meta.get('n_ctx')} · tag {tag}"
          + (f" · ⟦!messages.reasoning⟧ {v.REASONING[mid]}" if mid in v.REASONING else ""))

# schede ⚡ fast: basate su una voce esistente, stesso processo, ragionamento spento nella richiesta
VARIANTS = {k: x for k, x in v.VARIANTS.items() if x[2] in CHAT}
for vid, (name, descr, base_id, sees, extra) in VARIANTS.items():
    info = (list_.get(vid) or {}).get("info") or {}
    meta = dict(info.get("meta") or {})
    cap = dict(meta.get("capabilities") or cap_base)
    cap.update({"vision": sees, "builtin_tools": False, "file_context": True, "web_search": False, "image_generation": True,
                "usage": True})
    tag = ["fast"] + (["vision"] if sees else [])
    meta.update({"description": descr, "capabilities": cap, "toolIds": TOOLS, "tags": [{"name": x} for x in tag],
                 "defaultFeatureIds": [], "defaultFilterIds": FILTERS, "builtinTools": dict(INTEGRATED)})
    if context(base_id):
        meta["n_ctx"] = context(base_id)
    params = {"system": SYSTEM, "custom_params": extra}
    form = {"id": vid, "base_model_id": base_id, "name": name, "meta": meta, "params": params, "is_active": True,
            "access_grants": info.get("access_grants") or []}
    try:
        api("POST", "/api/v1/models/model/update", form)
        action = "⟦messages.aggiornata⟧"
    except SystemExit:
        api("POST", "/api/v1/models/create", form)
        action = "⟦messages.creata⟧"
    print(f"{vid}: {action} · {name} · base {base_id} · ⟦!messages.visione⟧ {sees} · custom_params {extra}")

# schede rimaste senza la loro voce in llama-swap: con --clean si cancellano, altrimenti si elencano
for orphan in [m["id"] for m in api("GET", "/api/v1/models/base") or [] if not re.search(rf"^  {re.escape(m['id'])}:", conf, re.M)]:
    if "--clean" in sys.argv:
        api("POST", "/api/v1/models/model/delete", {"id": orphan})
    print(f"⟦messages.card_without_entry|orphan=orphan⟧" + (", ⟦!messages.cancellata⟧" if "--clean" in sys.argv else "⟦messages.clean_deletes_it⟧"))

# modello dei compiti (tasks.py): dev'essere fra i modelli di Open WebUI, altrimenti i titoli li scrive il modello della
# chat e la prima risposta aspetta 10-20 s; la scheda lo nasconde dai menu (meta.hidden)
TASKS = "gemma-4-e2b"
if TASKS in list_:
    meta = dict((list_[TASKS].get("info") or {}).get("meta") or {})
    meta.update({"hidden": True, "description": "Writes chat titles, tags, follow-ups and search queries (hidden, not a chat model)", "toolIds": [], "tags": [],
                 "defaultFeatureIds": [], "defaultFilterIds": [], "capabilities": {**cap_base, "vision": False, "image_generation": False}})
    form = {"id": TASKS, "base_model_id": None, "name": "💧 Gemma 4 E2B · tasks", "meta": meta, "params": {"system": ""},
            "is_active": True, "access_grants": []}
    try:
        api("POST", "/api/v1/models/model/update", form)
    except SystemExit:
        api("POST", "/api/v1/models/create", form)
    print(f"⟦messages.card_hidden|compiti=TASKS⟧")
else:
    print(f"⟦messages.warning_not_among_open_webui_models|compiti=TASKS⟧")

order = []
for mid in CHAT:
    order.append(mid)
    order += [vid for vid, x in VARIANTS.items() if x[2] == mid]
r = api("POST", "/api/v1/configs/models", {"DEFAULT_MODELS": DEFAULT, "DEFAULT_PINNED_MODELS": cfg.get("DEFAULT_PINNED_MODELS"),
                                           "MODEL_ORDER_LIST": order, "DEFAULT_MODEL_METADATA": base,
                                           "DEFAULT_MODEL_PARAMS": {**(cfg.get("DEFAULT_MODEL_PARAMS") or {}), "system": SYSTEM}})
print("⟦messages.default⟧", r["DEFAULT_MODELS"], "⟦messages.order⟧", len(r["MODEL_ORDER_LIST"]), "⟦messages.entries_default_builtin⟧",
      r["DEFAULT_MODEL_METADATA"]["capabilities"]["builtin_tools"], "⟦messages.default_tools⟧", r["DEFAULT_MODEL_METADATA"]["toolIds"])
