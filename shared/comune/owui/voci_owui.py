#!/usr/bin/env python3
"""Open WebUI: sintesi vocale sul servizio voci, voce predefinita Kokoro Sara."""
import json, sys
sys.path.insert(0, "@@CARTELLA_OWUI@@")
from owui import api

URL, VOCE = "http://@@LLAMA_IP@@:8086/v1", ⟦#voci⟧["predefinita"]
c = api("GET", "/api/v1/audio/config")
print("⟦messaggi.prima⟧", {k: c["tts"].get(k) for k in ("ENGINE", "OPENAI_API_BASE_URL", "MODEL", "VOICE", "SPLIT_ON")})
c["tts"].update({"ENGINE": "openai", "OPENAI_API_BASE_URL": URL, "MODEL": "voci", "VOICE": VOCE})
c["tts"]["OPENAI_API_KEY"] = c["tts"].get("OPENAI_API_KEY") or "nessuna"
r = api("POST", "/api/v1/audio/config/update", {"tts": c["tts"], "stt": c["stt"]})
print("⟦messaggi.dopo⟧", {k: r["tts"].get(k) for k in ("ENGINE", "OPENAI_API_BASE_URL", "MODEL", "VOICE")})
print("⟦messaggi.voci_viste_da_open_webui⟧", len(api("GET", "/api/v1/audio/voices").get("voices", [])))
# impostazione dell'utente (voce vecchia 'if_sara' di Kokoro-FastAPI)
s = api("GET", "/api/v1/users/user/settings") or {}
tts = s.setdefault("ui", {}).setdefault("audio", {}).setdefault("tts", {})
tts.update({"voice": VOCE, "defaultVoice": VOCE})
api("POST", "/api/v1/users/user/settings/update", s)
print("⟦messaggi.utente⟧", api("GET", "/api/v1/users/user/settings")["ui"]["audio"]["tts"])
