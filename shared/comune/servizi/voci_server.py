#!/usr/bin/env python3
"""Voci (TTS) per Open WebUI: un solo indirizzo compatibile OpenAI per tutti i motori
(Kokoro, Kitten, Canora, Piper; Chatterbox escluso perché lento;
Reverb e Libra, più veloci del parlato, senza cloni).
  GET  /v1/audio/models   -> {"models": [{"id": "voci"}]}
  GET  /v1/audio/voices   -> {"voices": [{"id", "name"}]}  (Open WebUI li chiede senza chiave)
  POST /v1/audio/speech   -> audio/wav; {"input", "voice", "speed"?}; "model" ignorato
Kokoro, Kitten, Reverb e Libra passano a un audiocpp_server figlio (127.0.0.1:8087, audiocpp.json); Canora (torch) e Piper (onnx) girano
qui dentro, caricati alla prima richiesta e scaricati dopo 15 minuti senza lavoro. Gira accanto a llama-swap con
~/venv-tts (servizio voci.service). Una sintesi alla volta.
"""
import argparse, ctypes, gc, signal, importlib, importlib.util, io, json, os, subprocess, sys, threading, time, types, urllib.request, wave
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

QUI = os.path.dirname(os.path.abspath(__file__))
AUDIOCPP = "@@AUDIOCPP@@"  # audio.cpp main e6f39a4e
AUDIOCPP_URL = "http://127.0.0.1:8087"
CANORA = "/srv/modelli/voce/canora-italian"
PIPER = "/srv/modelli/voce/piper/it/it_IT"
INATTIVO_S = 900
PREDEFINITA = "kokoro-if_sara"

# id -> (nome nel menu, motore, voce del motore)
VOCI = {
    "kokoro-if_sara": ("Kokoro · Sara (Italian)", "kokoro", "if_sara"),
    "kokoro-im_nicola": ("Kokoro · Nicola (Italian)", "kokoro", "im_nicola"),
    "kokoro-af_heart-it": ("Kokoro · Heart (US timbre, Italian accent)", "kokoro", "af_heart-it"),
    "kokoro-bf_emma-it": ("Kokoro · Emma (UK timbre, Italian accent)", "kokoro", "bf_emma-it"),
    "kokoro-ff_siwis-it": ("Kokoro · Siwis (French timbre, Italian accent)", "kokoro", "ff_siwis-it"),
    "kokoro-am_michael-it": ("Kokoro · Michael (US timbre, Italian accent)", "kokoro", "am_michael-it"),
    "kokoro-sara+heart": ("Kokoro · Sara + Heart blend", "kokoro", "sara+heart"),
    "kokoro-sara+emma": ("Kokoro · Sara + Emma blend", "kokoro", "sara+emma"),
    "kitten-giulia": ("Kitten · Giulia", "kitten", "Giulia"),
    "kitten-chiara": ("Kitten · Chiara", "kitten", "Chiara"),
    "kitten-marco": ("Kitten · Marco", "kitten", "Marco"),
    "kitten-luca": ("Kitten · Luca", "kitten", "Luca"),
    "canora-giulia": ("Canora · Giulia", "canora", "giulia"),
    "piper-paola": ("Piper · Paola", "piper", "paola/medium/it_IT-paola-medium.onnx"),
    "piper-serena": ("Piper · Serena", "piper", "serena/medium/it_IT-serena-medium.onnx"),
    "piper-riccardo": ("Piper · Riccardo (low quality)", "piper", "riccardo/x_low/it_IT-riccardo-x_low.onnx"),
    "reverb-it_male_standard": ("Reverb · Italian male (standard)", "reverb", "it_male_standard"),
    "reverb-it_male_expressive": ("Reverb · Italian male (expressive)", "reverb", "it_male_expressive"),
    "reverb-fr_female-it": ("Reverb · French female (Italian accent)", "reverb", "fr_female_standard"),
    "libra-nina": ("Libra · Nina", "libra", "nina"),
    "libra-sofia": ("Libra · Sofia", "libra", "sofia"),
    "libra-aliya": ("Libra · Aliya", "libra", "aliya"),
    "libra-maya": ("Libra · Maya", "libra", "maya"),
    "libra-omar": ("Libra · Omar", "libra", "omar"),
    "libra-jon": ("Libra · Jon", "libra", "jon"),
    "libra-bob": ("Libra · Bob", "libra", "bob"),
    "libra-sam": ("Libra · Sam", "libra", "sam"),
}
# nomi vecchi (Kokoro-FastAPI) accettati per le impostazioni già salvate
ALIAS = {"if_sara": "kokoro-if_sara", "im_nicola": "kokoro-im_nicola"}

blocco = threading.Lock()
caricati = {}       # "canora" -> (modello, g2p, voce); "piper:<file>" -> PiperVoice
ultimo_uso = [time.time()]


def wav_da(campioni, sr):
    import numpy as np
    pcm = (np.clip(np.asarray(campioni, dtype="float32"), -1, 1) * 32767).astype("<i2").tobytes()
    b = io.BytesIO()
    with wave.open(b, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(pcm)
    return b.getvalue()


def canora(testo, velocita):
    if "canora" not in caricati:
        import torch
        torch.set_num_threads(@@THREAD_VOCI@@)
        try:  # kokoro.model scrive ogni frase in DEBUG con loguru
            from loguru import logger
            logger.remove(); logger.add(sys.stderr, level="WARNING")
        except ImportError:
            pass
        sys.path.insert(0, CANORA)
        # kokoro/__init__ importa la pipeline (misaki -> spacy, che non c'è su Python 3.13): pacchetto vuoto, solo il modello
        if "kokoro.model" not in sys.modules:
            k = types.ModuleType("kokoro"); k.__path__ = [importlib.util.find_spec("kokoro").submodule_search_locations[0]]
            sys.modules["kokoro"] = k
        from kokoro.model import KModel
        m = KModel(config=f"{CANORA}/config.json", model=f"{CANORA}/canora-italian.pth").eval()
        caricati["canora"] = (m, importlib.import_module("g2p_it").ItalianG2P(),
                              torch.load(f"{CANORA}/voices/giulia.pt", weights_only=True))
    import torch
    m, g2p, voce = caricati["canora"]
    pezzi = []
    for frase in testo.replace("! ", "!|").replace(". ", ".|").replace("? ", "?|").split("|"):
        if not frase.strip():
            continue
        ps, _ = g2p(frase)
        ps = ps[:510]
        with torch.no_grad():
            pezzi.append(m(ps, voce[len(ps) - 1], velocita).cpu())
    return wav_da(torch.cat(pezzi).numpy(), 24000)


def piper(file, testo, velocita):
    from piper import PiperVoice, SynthesisConfig
    chiave = "piper:" + file
    if chiave not in caricati:
        caricati[chiave] = PiperVoice.load(f"{PIPER}/{file}")
    b = io.BytesIO()
    with wave.open(b, "wb") as w:
        caricati[chiave].synthesize_wav(testo, w, syn_config=SynthesisConfig(length_scale=1.0 / velocita))
    return b.getvalue()


def audiocpp(modello, voce, testo, velocita):
    corpo = {"model": modello, "input": testo, "voice": voce}
    if velocita != 1.0:
        corpo["speed"] = velocita
    r = urllib.request.Request(AUDIOCPP_URL + "/v1/audio/speech", data=json.dumps(corpo).encode(),
                               headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(r, timeout=600) as risp:
        return risp.read()


def sintesi(voce_id, testo, velocita):
    voce_id = ALIAS.get(voce_id, voce_id) or PREDEFINITA
    if voce_id not in VOCI:
        raise KeyError(f"unknown voice '{voce_id}'")
    _, motore, voce = VOCI[voce_id]
    with blocco:
        ultimo_uso[0] = time.time()
        try:
            if motore in ("kokoro", "kitten", "reverb", "libra"):
                return audiocpp(motore, voce, testo, velocita)
            if motore == "canora":
                return canora(testo, velocita)
            return piper(voce, testo, velocita)
        finally:
            ultimo_uso[0] = time.time()


def pulizia():
    while True:
        time.sleep(60)
        with blocco:
            if caricati and time.time() - ultimo_uso[0] > INATTIVO_S:
                caricati.clear(); gc.collect()
                print("modelli Python scaricati (inattivi)", flush=True)


class Gestore(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def _rispondi(self, codice, corpo, tipo="application/json"):
        if isinstance(corpo, (dict, list)):
            corpo = json.dumps(corpo, ensure_ascii=False).encode()
        self.send_response(codice)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)

    def do_GET(self):
        p = self.path.split("?")[0].rstrip("/")
        if p in ("/v1/audio/voices", "/audio/voices"):
            self._rispondi(200, {"voices": [{"id": k, "name": v[0]} for k, v in VOCI.items()]})
        elif p in ("/v1/audio/models", "/audio/models"):
            self._rispondi(200, {"models": [{"id": "voci"}]})
        elif p in ("/v1/models", "/models"):
            self._rispondi(200, {"object": "list", "data": [{"id": "voci", "object": "model"}]})
        elif p == "/health":
            self._rispondi(200, {"status": "ok", "caricati": sorted(caricati)})
        else:
            self._rispondi(404, {"error": "not found"})

    def do_POST(self):
        p = self.path.split("?")[0].rstrip("/")
        if p not in ("/v1/audio/speech", "/audio/speech"):
            return self._rispondi(404, {"error": "not found"})
        try:
            d = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
            testo = str(d.get("input") or "").strip()
            if not testo:
                return self._rispondi(400, {"error": "empty input"})
            velocita = float(d.get("speed") or 1.0)
            velocita = min(max(velocita, 0.5), 2.0)
            t0 = time.time()
            audio = sintesi(str(d.get("voice") or ""), testo, velocita)
            print(f"{d.get('voice') or PREDEFINITA}: {len(testo)} caratteri in {time.time() - t0:.1f} s", flush=True)
            self._rispondi(200, audio, "audio/wav")
        except KeyError as e:
            self._rispondi(400, {"error": str(e)})
        except Exception as e:
            print("ERRORE:", repr(e), flush=True)
            self._rispondi(500, {"error": repr(e)})

    def log_message(self, *a):
        pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="@@LLAMA_IP@@")
    ap.add_argument("--port", type=int, default=8086)
    a = ap.parse_args()
    # il figlio muore con noi (PR_SET_PDEATHSIG), anche se veniamo uccisi
    figlio = subprocess.Popen([AUDIOCPP, "--config", os.path.join(QUI, "audiocpp.json")], stdin=subprocess.DEVNULL,
                              preexec_fn=lambda: ctypes.CDLL("libc.so.6").prctl(1, signal.SIGTERM))
    threading.Thread(target=pulizia, daemon=True).start()
    srv = ThreadingHTTPServer((a.host, a.port), Gestore)
    print(f"voci su {a.host}:{a.port}, audiocpp_server pid {figlio.pid}", flush=True)
    try:
        srv.serve_forever()
    finally:
        figlio.terminate()


if __name__ == "__main__":
    main()
