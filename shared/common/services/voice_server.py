#!/usr/bin/env python3
"""Voci (TTS) per Open WebUI: un solo indirizzo compatibile OpenAI per tutti i motori
(Kokoro, Kitten, Canora, Piper; Chatterbox escluso perché lento;
Reverb e Libra, più veloci del parlato, senza cloni).
  GET  /v1/audio/models   -> {"models": [{"id": "voci"}]}
  GET  /v1/audio/voices   -> {"voices": [{"id", "name"}]}  (Open WebUI li chiede senza chiave)
  POST /v1/audio/speech   -> audio/wav; {"input", "voice", "speed"?}; "model" ignorato
Kokoro, Kitten, Reverb e Libra passano a un audiocpp_server figlio (127.0.0.1:8087, audiocpp.json); Canora (torch) e Piper (onnx) girano
qui dentro, caricati alla prima richiesta e scaricati dopo 15 minuti senza lavoro. Gira accanto a llama-swap con
~/venv-tts (servizio voices.service). Una sintesi alla volta.
"""
import argparse, ctypes, gc, signal, importlib, importlib.util, io, json, os, subprocess, sys, threading, time, types, urllib.request, wave
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
AUDIOCPP = "@@AUDIOCPP@@"  # audio.cpp main e6f39a4e
AUDIOCPP_URL = "http://127.0.0.1:8087"
SINGING = "/srv/models/voice/canora-italian"
PIPER = "/srv/models/voice/piper/it/it_IT"
IDLE_S = 900
_VOICES = ⟦#voices⟧
DEFAULT, LANGUAGE = _VOICES["default"], _VOICES["language"]
VOICES = _VOICES["voices"]     # id -> [nome nel menu, motore, voce del motore]
ALIAS = _VOICES["alias"]   # nomi vecchi, accettati per le impostazioni già salvate

block = threading.Lock()
loaded = {}       # "canora" -> (modello, g2p, voce); "piper:<file>" -> PiperVoice
last_use = [time.time()]


def from_wav(samples, sr):
    import numpy as np
    pcm = (np.clip(np.asarray(samples, dtype="float32"), -1, 1) * 32767).astype("<i2").tobytes()
    b = io.BytesIO()
    with wave.open(b, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(pcm)
    return b.getvalue()


def singing(text, speed):
    if "canora" not in loaded:
        import torch
        torch.set_num_threads(@@VOICE_THREADS@@)
        try:  # kokoro.model scrive ogni frase in DEBUG con loguru
            from loguru import logger
            logger.remove(); logger.add(sys.stderr, level="WARNING")
        except ImportError:
            pass
        sys.path.insert(0, SINGING)
        # kokoro/__init__ importa la pipeline (misaki -> spacy, che non c'è su Python 3.13): pacchetto vuoto, solo il modello
        if "kokoro.model" not in sys.modules:
            k = types.ModuleType("kokoro"); k.__path__ = [importlib.util.find_spec("kokoro").submodule_search_locations[0]]
            sys.modules["kokoro"] = k
        from kokoro.model import KModel
        m = KModel(config=f"{SINGING}/config.json", model=f"{SINGING}/canora-italian.pth").eval()
        loaded["canora"] = (m, importlib.import_module("g2p_it").ItalianG2P(),
                              torch.load(f"{SINGING}/voices/giulia.pt", weights_only=True))
    import torch
    m, g2p, entry = loaded["canora"]
    pieces = []
    for sentence in text.replace("! ", "!|").replace(". ", ".|").replace("? ", "?|").split("|"):
        if not sentence.strip():
            continue
        ps, _ = g2p(sentence)
        ps = ps[:510]
        with torch.no_grad():
            pieces.append(m(ps, entry[len(ps) - 1], speed).cpu())
    return from_wav(torch.cat(pieces).numpy(), 24000)


def piper(file, text, speed):
    from piper import PiperVoice, SynthesisConfig
    key = "piper:" + file
    if key not in loaded:
        loaded[key] = PiperVoice.load(f"{PIPER}/{file}")
    b = io.BytesIO()
    with wave.open(b, "wb") as w:
        loaded[key].synthesize_wav(text, w, syn_config=SynthesisConfig(length_scale=1.0 / speed))
    return b.getvalue()


def audiocpp(model, entry, text, speed):
    body = {"model": model, "input": text, "voice": entry, "language": LANGUAGE}
    if speed != 1.0:
        body["speed"] = speed
    r = urllib.request.Request(AUDIOCPP_URL + "/v1/audio/speech", data=json.dumps(body).encode(),
                               headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(r, timeout=600) as reply:
        return reply.read()


def synthesis(voice_id, text, speed):
    voice_id = ALIAS.get(voice_id, voice_id) or DEFAULT
    if voice_id not in VOICES:
        raise KeyError(f"unknown voice '{voice_id}'")
    _, engine, entry = VOICES[voice_id]
    with block:
        last_use[0] = time.time()
        try:
            if engine in ("kokoro", "kitten", "reverb", "libra"):
                return audiocpp(engine, entry, text, speed)
            if engine == "canora":
                return singing(text, speed)
            return piper(entry, text, speed)
        finally:
            last_use[0] = time.time()


def cleanup():
    while True:
        time.sleep(60)
        with block:
            if loaded and time.time() - last_use[0] > IDLE_S:
                loaded.clear(); gc.collect()
                print("⟦messages.python_models_unloaded_idle⟧", flush=True)


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def _answer(self, code_, body, kind="application/json"):
        if isinstance(body, (dict, list)):
            body = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code_)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        p = self.path.split("?")[0].rstrip("/")
        if p in ("/v1/audio/voices", "/audio/voices"):
            self._answer(200, {"voices": [{"id": k, "name": v[0]} for k, v in VOICES.items()]})
        elif p in ("/v1/audio/models", "/audio/models"):
            self._answer(200, {"models": [{"id": "voices"}]})
        elif p in ("/v1/models", "/models"):
            self._answer(200, {"object": "list", "data": [{"id": "voices", "object": "model"}]})
        elif p == "/health":
            self._answer(200, {"status": "ok", "loaded": sorted(loaded)})
        else:
            self._answer(404, {"error": "not found"})

    def do_POST(self):
        p = self.path.split("?")[0].rstrip("/")
        if p not in ("/v1/audio/speech", "/audio/speech"):
            return self._answer(404, {"error": "not found"})
        try:
            d = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
            text = str(d.get("input") or "").strip()
            if not text:
                return self._answer(400, {"error": "empty input"})
            speed = float(d.get("speed") or 1.0)
            speed = min(max(speed, 0.5), 2.0)
            t0 = time.time()
            audio = synthesis(str(d.get("voice") or ""), text, speed)
            print(f"⟦messages.characters_s|d=d.get('voice') or DEFAULT|text=len(text)|time=time.time() - t0:.1f⟧", flush=True)
            self._answer(200, audio, "audio/wav")
        except KeyError as e:
            self._answer(400, {"error": str(e)})
        except Exception as e:
            print("⟦messages.error_2⟧", repr(e), flush=True)
            self._answer(500, {"error": repr(e)})

    def log_message(self, *a):
        pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="@@LLAMA_IP@@")
    ap.add_argument("--port", type=int, default=8086)
    a = ap.parse_args()
    # il figlio muore con noi (PR_SET_PDEATHSIG), anche se veniamo uccisi
    child = subprocess.Popen([AUDIOCPP, "--config", os.path.join(HERE, "audiocpp.json")], stdin=subprocess.DEVNULL,
                              preexec_fn=lambda: ctypes.CDLL("libc.so.6").prctl(1, signal.SIGTERM))
    threading.Thread(target=cleanup, daemon=True).start()
    srv = ThreadingHTTPServer((a.host, a.port), Handler)
    print(f"⟦messages.voices_audiocpp_server_pid|a=a.host|a2=a.port|child=child.pid⟧", flush=True)
    try:
        srv.serve_forever()
    finally:
        child.terminate()


if __name__ == "__main__":
    main()
