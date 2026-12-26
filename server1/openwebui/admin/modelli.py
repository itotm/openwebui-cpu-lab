#!/usr/bin/env python3
"""Chat models in the Open WebUI menu: English name and description (voci_en.py), capabilities (vision where a
projector exists), tags (voci_en.TAG plus "default" and "vision" or "text only"), context length, default model, menu
order and defaults for future entries without a card.
- No tool is bound to a model (toolIds empty) and the Image button is off: the 🧰 Auto tools filter, on by default on the
  chat entries (defaultFilterIds; not on the translator and the task model), switches on what each message needs. Built-in
  tools off; attachment text passed to the model (file_context); system prompt with the date only (the time is added by a
  filter); token usage asked to the servers (usage), which the ⏱ Timings filter needs with Janas.
- Reasoning selector in the chat (Open WebUI params.model_controls) on the entries of voci_en.RAGIONAMENTO, with the
  levels of voci_en.LIVELLI: Off (enable_thinking false), Low / Medium / High (thinking_budget_tokens 1024 / 2048 /
  4096); every entry starts on Medium.
- Hidden card for the task model (Gemma 4 E2B: titles, tags, follow-ups, search queries): Open WebUI uses a task model
  only if it is in its own model list.
- Optional "⚡ fast" cards from voci_en.VARIANTI (empty here: the reasoning selector set to Off does the same): Open WebUI
  models based on an existing llama-swap entry (base_model_id) with thinking switched off in custom_params, so no extra
  process is started; placed after their base entry in the menu.
- Deletes the cards of the entries listed in the code, which are not in the llama-swap configuration."""
import re, sys
sys.path.insert(0, "/home/user/owui")
from owui import api
import voci_en as v

STRUMENTI = []
# categorie degli strumenti integrati (utils/tools.py 0.13.5): quelle non indicate valgono ACCESO, quindi tutte esplicite
INTEGRATI = {c: False for c in ("automations", "calendar", "channels", "chats", "code_interpreter", "files", "image_generation",
                                "knowledge", "memory", "notes", "notifications", "skills", "subagents", "tasks", "time", "tools",
                                "user_input", "users", "video_generation", "visualizations")}
PREDEFINITO = "gemma-4-26b-a4b"
SISTEMA = ("Today is {{CURRENT_WEEKDAY}}, {{CURRENT_DATE}}. The user is {{USER_NAME}}, in <COUNTRY> (<TIMEZONE>). Always answer in Italian, unless asked for another language.\n"
           "Anything made of words you write yourself, directly in the chat: poems, haiku, lyrics, stories, jokes, letters, translations, code, advice. No function is needed for that.\n"
           "Only images, upscaling, background removal, face repair, SVG conversion, audio (songs to listen to, music, sounds), videos, face pictures, document files, charts and web search work through a function. If the user asks for one of these and its function is not in this request, do not make up a result: answer only, in one sentence, that they can switch it on from + (Image for pictures; Retouch for upscaling, backgrounds, face repair and SVG; Tools → Music, Sounds, Video, Faces, Documents, Web) and resend the request.")
conf = open("/home/user/owui/config-attuale.yaml").read()


def contesto(mid):
    m = re.search(rf"^  {re.escape(mid)}:\n(?:(?:    .*|\s*)\n)*?(?=^  \S|^\S|\Z)", conf, re.M)
    c = re.search(r"\$\{c(16|32|128)\}", m.group(0))
    if c:
        return int(c.group(1)) * 1024
    c = re.search(r"--ctx (\d+)", m.group(0))  # Janas
    return int(c.group(1)) if c else None


cfg = api("GET", "/api/v1/configs/models")
base = dict(cfg.get("DEFAULT_MODEL_METADATA") or {})
cap_base = dict(base.get("capabilities") or {})
cap_base.update({"builtin_tools": False, "file_context": True, "web_search": False, "image_generation": True})
TRADUTTORI = ("hy-mt", "traduzioni")
FILTRI = ["auto_strumenti"]
base.update({"capabilities": cap_base, "toolIds": STRUMENTI, "builtinTools": dict(INTEGRATI), "defaultFeatureIds": [],
             "defaultFilterIds": FILTRI})

elenco = {m["id"]: m for m in api("GET", "/api/models")["data"]}
for mid, (nome, descr, vede, _) in v.CHAT.items():
    assert mid in elenco, f"{mid} non è fra i modelli di Open WebUI"
    info = elenco[mid].get("info") or {}
    meta = dict(info.get("meta") or {})
    cap = dict(meta.get("capabilities") or cap_base)
    traduttore = mid.startswith(TRADUTTORI)
    cap.update({"vision": vede, "builtin_tools": False, "file_context": True, "web_search": False, "image_generation": not traduttore,
                "usage": True})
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
        azione = "aggiornata"
    except SystemExit:  # nessuna scheda nel DB (l'elenco dà comunque un info di base): si crea
        api("POST", "/api/v1/models/create", form)
        azione = "creata"
    print(f"{mid}: {azione} · {nome} · visione {vede} · ctx {meta.get('n_ctx')} · tag {tag} · strumenti {len(meta['toolIds'])}")

for vid, (nome, descr, base_id, vede, extra) in v.VARIANTI.items():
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
        azione = "aggiornata"
    except SystemExit:
        api("POST", "/api/v1/models/create", form)
        azione = "creata"
    print(f"{vid}: {azione} · {nome} · base {base_id} · visione {vede} · custom_params {extra}")


# modello dei compiti (compiti.py): se non è fra i modelli di Open WebUI, titoli e ricerche li scrive il modello della chat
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
    print(f"{COMPITI}: scheda nascosta dei compiti")
else:
    print(f"ATTENZIONE: {COMPITI} non è fra i modelli di Open WebUI: i titoli li scriverà il modello della chat")

ordine = []
for mid in v.CHAT:
    ordine.append(mid)
    ordine += [vid for vid, x in v.VARIANTI.items() if x[2] == mid]
r = api("POST", "/api/v1/configs/models", {"DEFAULT_MODELS": PREDEFINITO, "DEFAULT_PINNED_MODELS": cfg.get("DEFAULT_PINNED_MODELS"),
                                           "MODEL_ORDER_LIST": ordine, "DEFAULT_MODEL_METADATA": base,
                                           "DEFAULT_MODEL_PARAMS": {**(cfg.get("DEFAULT_MODEL_PARAMS") or {}), "system": SISTEMA}})
print("predefinito:", r["DEFAULT_MODELS"], "· ordine:", len(r["MODEL_ORDER_LIST"]), "voci · builtin predefinito:",
      r["DEFAULT_MODEL_METADATA"]["capabilities"]["builtin_tools"], "· strumenti predefiniti:", r["DEFAULT_MODEL_METADATA"]["toolIds"])
