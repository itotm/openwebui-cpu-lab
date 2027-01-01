#!/usr/bin/env python3
"""Open WebUI: dettatura (STT) sul servizio trascrizione o di nuovo su Whisper interno.
Uso: python3 trascrizione_owui.py [fluid-clean | fluid | cohere-nano | cohere-nano-clean | whisper]   (predefinito fluid-clean)
Prima di cambiare salva la configurazione audio in owui/backup-<data>-stt/ (contiene chiavi: cartella 700)."""
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from owui import api

URL = "http://@@LLAMA_IP@@:8088/v1"
MODELLI = ("fluid-clean", "fluid", "cohere-nano", "cohere-nano-clean")
scelta = sys.argv[1] if len(sys.argv) > 1 else "fluid-clean"
if scelta not in MODELLI + ("whisper",):
    sys.exit(f"⟦messaggi.modello_sconosciuto|scelta=scelta⟧")
c = api("GET", "/api/v1/audio/config")
d = os.path.join(os.path.dirname(os.path.abspath(__file__)), time.strftime("backup-%Y%m%d-%H%M%S-stt"))
os.makedirs(d, mode=0o700)
with open(os.path.join(d, "audio-config.json"), "w") as f:
    json.dump(c, f, indent=1)
os.chmod(os.path.join(d, "audio-config.json"), 0o600)
campi = ("ENGINE", "OPENAI_API_BASE_URL", "MODEL", "WHISPER_MODEL")
print("⟦messaggi.prima⟧", {k: c["stt"].get(k) for k in campi}, "⟦messaggi.copia_in⟧", d)
if scelta == "whisper":  # Whisper interno (faster-whisper), modello small
    c["stt"].update({"ENGINE": "", "MODEL": "", "WHISPER_MODEL": c["stt"].get("WHISPER_MODEL") or "small"})
else:
    c["stt"].update({"ENGINE": "openai", "OPENAI_API_BASE_URL": URL, "MODEL": scelta,
                     "OPENAI_API_REQUEST_FORMAT": "multipart"})
    c["stt"]["OPENAI_API_KEY"] = c["stt"].get("OPENAI_API_KEY") or "nessuna"
r = api("POST", "/api/v1/audio/config/update", {"tts": c["tts"], "stt": c["stt"]})
print("⟦messaggi.dopo⟧", {k: r["stt"].get(k) for k in campi})
