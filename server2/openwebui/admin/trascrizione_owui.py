#!/usr/bin/env python3
"""Open WebUI: dictation (STT) on the transcription service (10.0.0.30:8088) or back on the built-in Whisper.
Usage: python3 trascrizione_owui.py [fluid-clean | fluid | cohere-nano | cohere-nano-clean | whisper]   (default fluid-clean)
Saves the audio configuration to owui/backup-<timestamp>-stt/ before changing it (it holds keys: folder 700)."""
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from owui import api

URL = "http://10.0.0.30:8088/v1"
MODELLI = ("fluid-clean", "fluid", "cohere-nano", "cohere-nano-clean")
scelta = sys.argv[1] if len(sys.argv) > 1 else "fluid-clean"
if scelta not in MODELLI + ("whisper",):
    sys.exit(f"modello sconosciuto: {scelta}")
c = api("GET", "/api/v1/audio/config")
d = os.path.join(os.path.dirname(os.path.abspath(__file__)), time.strftime("backup-%Y%m%d-%H%M%S-stt"))
os.makedirs(d, mode=0o700)
with open(os.path.join(d, "audio-config.json"), "w") as f:
    json.dump(c, f, indent=1)
os.chmod(os.path.join(d, "audio-config.json"), 0o600)
campi = ("ENGINE", "OPENAI_API_BASE_URL", "MODEL", "WHISPER_MODEL")
print("prima:", {k: c["stt"].get(k) for k in campi}, "| copia in", d)
if scelta == "whisper":  # Whisper interno (faster-whisper), modello small
    c["stt"].update({"ENGINE": "", "MODEL": "", "WHISPER_MODEL": c["stt"].get("WHISPER_MODEL") or "small"})
else:
    c["stt"].update({"ENGINE": "openai", "OPENAI_API_BASE_URL": URL, "MODEL": scelta,
                     "OPENAI_API_REQUEST_FORMAT": "multipart"})
    c["stt"]["OPENAI_API_KEY"] = c["stt"].get("OPENAI_API_KEY") or "nessuna"
r = api("POST", "/api/v1/audio/config/update", {"tts": c["tts"], "stt": c["stt"]})
print("dopo:", {k: r["stt"].get(k) for k in campi})
