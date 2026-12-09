#!/usr/bin/env python3
"""Open WebUI text-to-speech settings: OpenAI-compatible engine pointing to the voice service of the ai container
(10.0.0.30:8086, model "voci"), default voice Kokoro Sara for the server and for the admin user."""
import json, sys
sys.path.insert(0, "/home/user/.local/share/ai/owui")
from owui import api

URL, VOCE = "http://10.0.0.30:8086/v1", "kokoro-if_sara"
c = api("GET", "/api/v1/audio/config")
print("prima:", {k: c["tts"].get(k) for k in ("ENGINE", "OPENAI_API_BASE_URL", "MODEL", "VOICE", "SPLIT_ON")})
c["tts"].update({"ENGINE": "openai", "OPENAI_API_BASE_URL": URL, "MODEL": "voci", "VOICE": VOCE})
c["tts"]["OPENAI_API_KEY"] = c["tts"].get("OPENAI_API_KEY") or "nessuna"
r = api("POST", "/api/v1/audio/config/update", {"tts": c["tts"], "stt": c["stt"]})
print("dopo:", {k: r["tts"].get(k) for k in ("ENGINE", "OPENAI_API_BASE_URL", "MODEL", "VOICE")})
print("voci viste da Open WebUI:", len(api("GET", "/api/v1/audio/voices").get("voices", [])))
s = api("GET", "/api/v1/users/user/settings") or {}
tts = s.setdefault("ui", {}).setdefault("audio", {}).setdefault("tts", {})
tts.update({"voice": VOCE, "defaultVoice": VOCE})
api("POST", "/api/v1/users/user/settings/update", s)
print("utente:", api("GET", "/api/v1/users/user/settings")["ui"]["audio"]["tts"])
