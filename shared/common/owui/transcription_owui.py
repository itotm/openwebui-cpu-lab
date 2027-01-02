#!/usr/bin/env python3
"""Open WebUI: dettatura (STT) sul servizio trascrizione o di nuovo su Whisper interno.
Uso: python3 transcription_owui.py [fluid-clean | fluid | cohere-nano | cohere-nano-clean | whisper]   (predefinito fluid-clean)
Prima di cambiare salva la configurazione audio in owui/backup-<data>-stt/ (contiene chiavi: cartella 700)."""
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from owui import api

URL = "http://@@LLAMA_IP@@:8088/v1"
MODELS = ("fluid-clean", "fluid", "cohere-nano", "cohere-nano-clean")
choice = sys.argv[1] if len(sys.argv) > 1 else "fluid-clean"
if choice not in MODELS + ("whisper",):
    sys.exit(f"⟦messages.unknown_model|choice=choice⟧")
c = api("GET", "/api/v1/audio/config")
d = os.path.join(os.path.dirname(os.path.abspath(__file__)), time.strftime("backup-%Y%m%d-%H%M%S-stt"))
os.makedirs(d, mode=0o700)
with open(os.path.join(d, "audio-config.json"), "w") as f:
    json.dump(c, f, indent=1)
os.chmod(os.path.join(d, "audio-config.json"), 0o600)
fields = ("ENGINE", "OPENAI_API_BASE_URL", "MODEL", "WHISPER_MODEL")
print("⟦messages.before⟧", {k: c["stt"].get(k) for k in fields}, "⟦messages.copy⟧", d)
if choice == "whisper":  # Whisper interno (faster-whisper), modello small
    c["stt"].update({"ENGINE": "", "MODEL": "", "WHISPER_MODEL": c["stt"].get("WHISPER_MODEL") or "small"})
else:
    c["stt"].update({"ENGINE": "openai", "OPENAI_API_BASE_URL": URL, "MODEL": choice,
                     "OPENAI_API_REQUEST_FORMAT": "multipart"})
    c["stt"]["OPENAI_API_KEY"] = c["stt"].get("OPENAI_API_KEY") or "nessuna"
r = api("POST", "/api/v1/audio/config/update", {"tts": c["tts"], "stt": c["stt"]})
print("⟦messages.after⟧", {k: r["stt"].get(k) for k in fields})
