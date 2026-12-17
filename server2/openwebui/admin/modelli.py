#!/usr/bin/env python3
"""Chat models in the Open WebUI menu: English name and description (voci_en.py), capabilities (vision where a
projector exists), tags, context length, default model (PREDEFINITO), menu order and defaults for future entries.
- No tools and no built-in tools on any model, so a plain chat carries no tool descriptions in its prompt. The Image
  button is on by default in every new chat (defaultFeatureIds), so the Images tool is there unless switched off;
  not on the Hy-MT3 translator, whose request a tool would spoil. Short system prompt (about 28 tokens) with the date;
  the time is added by a filter.
- Reasoning selector in the chat (Open WebUI params.model_controls) on the entries of voci_en.RAGIONAMENTO, with the
  levels of voci_en.LIVELLI: Off (enable_thinking false), Low / Medium / High (thinking_budget_tokens 1024 / 2048 / 4096).
- The "usage" capability on every chat card, so the engines send the token counts the ⏱ Timings filter reads.
- Optional cards from voci_en.VARIANTI: Open WebUI models based on an existing llama-swap entry (base_model_id) with
  fixed request parameters, so no extra process is started. None is defined.
- The task model gets a hidden card (meta.hidden): Open WebUI uses a task model only if it is in its model list,
  otherwise the chat model writes the titles and the first answer waits 10-20 s."""
import re, sys
sys.path.insert(0, "/home/user/.local/share/ai/owui")
from owui import api
import voci_en as v

STRUMENTI = []   # niente strumenti fissi: si accendono per chat (pulsante Image, sottomenu Tools)
PREDEFINITO = "gemma-4-26b-a4b"
# Prompt di sistema corto: data e utente. La data cambia una volta al giorno, quindi la cache del prompt
# di llama-server resta valida; l'ora la aggiunge il filtro ora_corrente in fondo all'ultimo messaggio.
SISTEMA = ("Today is {{CURRENT_WEEKDAY}} {{CURRENT_DATE}}. User: {{USER_NAME}}, <COUNTRY> (<TIMEZONE>). "
           "Always answer in Italian unless asked otherwise.")
# Il pulsante Image è acceso di serie in ogni chat nuova (defaultFeatureIds del modello,
# letto da Chat.svelte); il filtro attiva_immagini aggiunge allora lo strumento Images. Non per i traduttori Hy-MT
# (il filtro traduzione_hy_mt riscrive la richiesta, uno strumento la guasterebbe).
FUNZIONI_DI_SERIE = ["image_generation"]


TAG = {
    "gemma-4-26b-a4b": ["default", "general", "fast"],
    "qwen4-35b-a3b": ["general", "code", "fast"],
    "qwen3.6-35b-a3b-janas": ["general", "code", "fast", "thorough"],
    "inkling-2-mini": ["code", "slow"],
    "hy-mt3-30b-a3b": ["translation", "slow"],
    "medgemma-2-26b-a4b": ["medical"],
    "qwen3.6-35b-a3b-abliterated": ["uncensored", "fast"],
    "qwen3.6-35b-a3b-documenti": ["documents", "128k", "slow"],
}


def funzioni_di_serie(mid):
    return [] if mid.startswith("hy-mt") else FUNZIONI_DI_SERIE
conf = open("/home/user/.local/share/ai/config/llama-swap/config.yaml").read()


def contesto(mid):
    m = re.search(rf"^  {re.escape(mid)}:\n(?:(?:    .*|\s*)\n)*?(?=^  \S|^\S|\Z)", conf, re.M)
    c = re.search(r"\$\{c(16|32|128)\}", m.group(0))
    j = re.search(r"--ctx (\d+)", m.group(0))          # Janas
    return int(c.group(1)) * 1024 if c else int(j.group(1)) if j else None


cfg = api("GET", "/api/v1/configs/models")
base = dict(cfg.get("DEFAULT_MODEL_METADATA") or {})
cap_base = dict(base.get("capabilities") or {})
cap_base["builtin_tools"] = False
base.update({"capabilities": cap_base, "toolIds": STRUMENTI, "defaultFeatureIds": FUNZIONI_DI_SERIE})

elenco = {m["id"]: m for m in api("GET", "/api/models")["data"]}
CHAT = {k: x for k, x in v.CHAT.items() if re.search(rf"^  {re.escape(k)}:$", conf, re.M)}
for mid, (nome, descr, vede, _) in CHAT.items():
    assert mid in elenco, f"{mid} non è fra i modelli di Open WebUI"
    info = elenco[mid].get("info") or {}
    meta = dict(info.get("meta") or {})
    cap = dict(meta.get("capabilities") or cap_base)
    cap.update({"vision": vede, "builtin_tools": False, "usage": True})
    tag = (["test"] if nome.startswith("🧪") else []) + TAG.get(mid, []) + (["vision"] if vede else [])
    meta.update({"description": descr, "capabilities": cap, "toolIds": STRUMENTI,
                 "tags": [{"name": t} for t in tag], "defaultFeatureIds": funzioni_di_serie(mid)})
    meta.setdefault("builtinTools", base.get("builtinTools", {}))
    if contesto(mid):
        meta["n_ctx"] = contesto(mid)
    params = dict(info.get("params") or {})
    params["system"] = "" if mid.startswith("hy-mt") else SISTEMA   # Hy-MT3: richiesta dal filtro traduzione_hy_mt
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
    print(f"{mid}: {azione} · {nome} · visione {vede} · ctx {meta.get('n_ctx')} · tag {tag}"
          + (f" · ragionamento {v.RAGIONAMENTO[mid]}" if mid in v.RAGIONAMENTO else ""))

# schede di voci_en.VARIANTI: basate su una voce esistente, stesso processo, parametri fissi nella richiesta
VARIANTI = {k: x for k, x in v.VARIANTI.items() if x[2] in CHAT}
for vid, (nome, descr, base_id, vede, extra) in VARIANTI.items():
    info = (elenco.get(vid) or {}).get("info") or {}
    meta = dict(info.get("meta") or {})
    cap = dict(meta.get("capabilities") or cap_base)
    cap.update({"vision": vede, "builtin_tools": False, "usage": True})
    tag = ["fast"] + (["vision"] if vede else [])
    meta.update({"description": descr, "capabilities": cap, "toolIds": STRUMENTI, "tags": [{"name": x} for x in tag],
                 "defaultFeatureIds": funzioni_di_serie(base_id)})
    meta.setdefault("builtinTools", base.get("builtinTools", {}))
    if contesto(base_id):
        meta["n_ctx"] = contesto(base_id)
    form = {"id": vid, "base_model_id": base_id, "name": nome, "meta": meta,
            "params": {"system": SISTEMA, "custom_params": extra}, "is_active": True,
            "access_grants": info.get("access_grants") or []}
    try:
        api("POST", "/api/v1/models/model/update", form)
        azione = "aggiornata"
    except SystemExit:
        api("POST", "/api/v1/models/create", form)
        azione = "creata"
    print(f"{vid}: {azione} · {nome} · base {base_id} · visione {vede} · custom_params {extra}")

# schede di voci tolte da llama-swap
for vecchia in ("qwen3.6-35b-a3b-veloce", "ornith-1.5-35b-a3b", "ornith-1.5-35b-a3b-32k", "nemotron-3.5-bolt",
                "gemma-4-26b-a4b-32k", "janas-qwen3.6-35b-a3b-32k",
                "janas-qwen4-35b-a3b", "janas-qwen3.6-35b-a3b", "janas-qwen3.6-35b-a3b-fast", "lfm2.5-8b-a1b", "hy-mt2-1.8b", "hy-mt2-7b",
                "gemma-4-26b-a4b-fast", "hy-mt3-7b",
                "qwen4-35b-a3b-gsq",
                "lfm2.5-8b-a1b-compiti",
                "qwen3.6-35b-a3b"):
    try:
        api("POST", "/api/v1/models/model/delete", {"id": vecchia})
        print(f"{vecchia}: scheda cancellata")
    except SystemExit:
        print(f"{vecchia}: nessuna scheda da cancellare")

# modello dei compiti (compiti.py): dev'essere fra i modelli di Open WebUI, altrimenti i titoli li scrive il modello della
# chat e la prima risposta aspetta 10-20 s; la scheda lo nasconde dai menu (meta.hidden)
COMPITI = "gemma-4-e2b-compiti"
if COMPITI in elenco:
    meta = dict((elenco[COMPITI].get("info") or {}).get("meta") or {})
    meta.update({"hidden": True, "description": "Writes chat titles and search queries (hidden, not a chat model)", "toolIds": [],
                 "defaultFeatureIds": [], "capabilities": {**cap_base, "vision": False, "builtin_tools": False}})
    form = {"id": COMPITI, "base_model_id": None, "name": "💧 Gemma 4 E2B · tasks", "meta": meta, "params": {"system": ""},
            "is_active": True, "access_grants": []}
    try:
        api("POST", "/api/v1/models/model/update", form)
    except SystemExit:
        api("POST", "/api/v1/models/create", form)
    print(f"{COMPITI}: scheda nascosta")
else:
    print(f"ATTENZIONE: {COMPITI} non è fra i modelli di Open WebUI: i titoli li scriverà il modello della chat")

ordine = []
for mid in CHAT:
    ordine.append(mid)
    ordine += [vid for vid, x in VARIANTI.items() if x[2] == mid]
r = api("POST", "/api/v1/configs/models", {"DEFAULT_MODELS": PREDEFINITO, "DEFAULT_PINNED_MODELS": cfg.get("DEFAULT_PINNED_MODELS"),
                                           "MODEL_ORDER_LIST": ordine, "DEFAULT_MODEL_METADATA": base,
                                           "DEFAULT_MODEL_PARAMS": {**(cfg.get("DEFAULT_MODEL_PARAMS") or {}), "system": SISTEMA}})
print("predefinito:", r["DEFAULT_MODELS"], "· ordine:", len(r["MODEL_ORDER_LIST"]), "voci · builtin predefinito:",
      r["DEFAULT_MODEL_METADATA"]["capabilities"]["builtin_tools"], "· strumenti predefiniti:", r["DEFAULT_MODEL_METADATA"]["toolIds"])
