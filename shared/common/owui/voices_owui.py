#!/usr/bin/env python3
"""Open WebUI: sintesi vocale sul servizio voci, voce predefinita Kokoro Sara."""
import json, sys
sys.path.insert(0, "@@OWUI_FOLDER@@")
from owui import api

URL, VOICE = "http://@@LLAMA_IP@@:8086/v1", ⟦#voices⟧["default"]
c = api("GET", "/api/v1/audio/config")
print("⟦messages.before⟧", {k: c["tts"].get(k) for k in ("ENGINE", "OPENAI_API_BASE_URL", "MODEL", "VOICE", "SPLIT_ON")})
c["tts"].update({"ENGINE": "openai", "OPENAI_API_BASE_URL": URL, "MODEL": "voices", "VOICE": VOICE})
c["tts"]["OPENAI_API_KEY"] = c["tts"].get("OPENAI_API_KEY") or "nessuna"
r = api("POST", "/api/v1/audio/config/update", {"tts": c["tts"], "stt": c["stt"]})
print("⟦messages.after⟧", {k: r["tts"].get(k) for k in ("ENGINE", "OPENAI_API_BASE_URL", "MODEL", "VOICE")})
print("⟦messages.voices_seen_open_webui⟧", len(api("GET", "/api/v1/audio/voices").get("voices", [])))
# impostazione dell'utente (voce vecchia 'if_sara' di Kokoro-FastAPI)
s = api("GET", "/api/v1/users/user/settings") or {}
tts = s.setdefault("ui", {}).setdefault("audio", {}).setdefault("tts", {})
tts.update({"voice": VOICE, "defaultVoice": VOICE})
api("POST", "/api/v1/users/user/settings/update", s)
print("⟦messages.user⟧", api("GET", "/api/v1/users/user/settings")["ui"]["audio"]["tts"])
