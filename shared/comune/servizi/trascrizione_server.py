#!/usr/bin/env python3
"""Trascrizione (STT) per Open WebUI: un indirizzo compatibile OpenAI davanti ad audiocpp_server.
  GET  /v1/models, /v1/audio/models -> modelli disponibili
  POST /v1/audio/transcriptions     -> {"text": ...}; multipart file, model?, language?, prompt?, response_format?
Open WebUI manda la registrazione del browser (webm/ogg/mp4...): qui ffmpeg la porta a WAV 16 kHz mono, che
audiocpp_server (figlio su 127.0.0.1:8089, audiocpp.json) accetta. Modello sconosciuto o assente -> PREDEFINITO.
Gira accanto a llama-swap con il Python di sistema (servizio trascrizione.service).
"""
import argparse, ctypes, email.parser, email.policy, json, os, signal, subprocess, tempfile, threading, time, urllib.request, uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

QUI = os.path.dirname(os.path.abspath(__file__))
AUDIOCPP = "@@AUDIOCPP@@"  # audio.cpp main e6f39a4e, come il servizio voci
AUDIOCPP_URL = "http://127.0.0.1:8089"
PREDEFINITO = "fluid-clean"
MODELLI = {  # id -> descrizione
    "fluid": "Fluid Speech Pro (Parakeet v3), verbatim",
    "fluid-clean": "Fluid Speech Pro (Parakeet v3), clean: no fillers or repeats",
    "cohere-nano": "Cohere Transcribe 2.0 Nano, verbatim",
    "cohere-nano-clean": "Cohere Transcribe 2.0 Nano, clean: no fillers or repeats",
}
blocco = threading.Lock()  # una trascrizione alla volta: il figlio usa già 10 thread


def multipart(corpo, tipo):
    msg = email.parser.BytesParser(policy=email.policy.HTTP).parsebytes(
        b"Content-Type: " + tipo.encode() + b"\r\n\r\n" + corpo)
    campi = {}
    for parte in msg.iter_parts():
        nome = parte.get_param("name", header="content-disposition")
        if nome:
            campi[nome] = (parte.get_filename(), parte.get_payload(decode=True) or b"")
    return campi


def a_wav(dati, nome):
    est = os.path.splitext(nome or "")[1][:8] or ".bin"
    with tempfile.TemporaryDirectory(prefix="stt-") as d:
        ing, usc = os.path.join(d, "in" + est), os.path.join(d, "out.wav")
        with open(ing, "wb") as f:
            f.write(dati)
        r = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-i", ing, "-vn", "-ac", "1", "-ar", "16000",
                            "-c:a", "pcm_s16le", usc], capture_output=True, timeout=120)
        if r.returncode:
            raise ValueError("ffmpeg: " + r.stderr.decode(errors="replace").strip()[-300:])
        with open(usc, "rb") as f:
            return f.read()


def trascrivi(wav, modello, lingua, prompt):
    sep = uuid.uuid4().hex
    campi = [("model", modello)] + ([("language", lingua)] if lingua else []) + ([("prompt", prompt)] if prompt else [])
    corpo = b"".join(f"--{sep}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode() for k, v in campi)
    corpo += (f"--{sep}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"audio.wav\"\r\n"
              f"Content-Type: audio/wav\r\n\r\n").encode() + wav + f"\r\n--{sep}--\r\n".encode()
    req = urllib.request.Request(AUDIOCPP_URL + "/v1/audio/transcriptions", data=corpo,
                                 headers={"Content-Type": f"multipart/form-data; boundary={sep}"})
    with urllib.request.urlopen(req, timeout=600) as r:
        return json.load(r)


class Gestore(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def risposta(self, codice, dati, tipo="application/json"):
        b = dati if isinstance(dati, bytes) else json.dumps(dati, ensure_ascii=False).encode()
        self.send_response(codice)
        self.send_header("Content-Type", tipo + ("; charset=utf-8" if not tipo.startswith("audio") else ""))
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def leggi_corpo(self):
        if "chunked" in (self.headers.get("Transfer-Encoding") or "").lower():
            pezzi = []
            while True:
                n = int(self.rfile.readline().split(b";")[0].strip() or b"0", 16)
                if n == 0:
                    while self.rfile.readline() not in (b"\r\n", b"\n", b""):
                        pass
                    return b"".join(pezzi)
                pezzi.append(self.rfile.read(n))
                self.rfile.readline()
        return self.rfile.read(int(self.headers.get("Content-Length", 0)))

    def do_GET(self):
        p = self.path.split("?")[0].rstrip("/")
        if p in ("/v1/models", "/v1/audio/models", "/models"):
            self.risposta(200, {"object": "list", "data": [
                {"id": k, "object": "model", "owned_by": "audio.cpp", "description": v} for k, v in MODELLI.items()]})
        elif p == "/health":
            self.risposta(200, {"status": "ok"})
        else:
            self.risposta(404, {"error": {"message": "not found"}})

    def do_POST(self):
        if self.path.split("?")[0].rstrip("/") not in ("/v1/audio/transcriptions", "/audio/transcriptions"):
            return self.risposta(404, {"error": {"message": "not found"}})
        try:
            corpo = self.leggi_corpo()
            campi = multipart(corpo, self.headers.get("Content-Type", ""))
            nome_file, audio = campi.get("file", (None, b""))
            if not audio:
                print(f"⟦messaggi.file_mancante_b_content_type|corpo=len(corpo)|headers=self.headers.get('Content-Type')!r|list=list(campi)|headers2=self.headers.get('Transfer-Encoding')!r⟧", flush=True)
                return self.risposta(400, {"error": {"message": "file missing"}})
            chiesto = (campi.get("model", (None, b""))[1] or b"").decode().strip()
            modello = chiesto if chiesto in MODELLI else PREDEFINITO
            lingua = (campi.get("language", (None, b""))[1] or b"").decode().strip()
            prompt = (campi.get("prompt", (None, b""))[1] or b"").decode().strip()
            formato = (campi.get("response_format", (None, b""))[1] or b"json").decode().strip()
            t0 = time.time()
            wav = a_wav(audio, nome_file)
            with blocco:
                r = trascrivi(wav, modello, lingua, prompt)
            testo = (r.get("text") or "").strip()
            print(f"⟦messaggi.b_audio_s_s_caratteri|modello=modello|chiesto=chiesto or '-'|audio=len(audio)|r=r.get('timing', {}).get('audio_duration_ms', 0) / 1000:.1f|time=time.time() - t0:.2f|testo=len(testo)⟧", flush=True)
            if formato == "text":
                return self.risposta(200, testo.encode(), "text/plain")
            self.risposta(200, {"text": testo})
        except Exception as e:  # noqa: BLE001
            print(f"⟦messaggi.errore|e=e!r⟧", flush=True)
            self.risposta(500, {"error": {"message": str(e)}})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="@@LLAMA_IP@@")
    ap.add_argument("--port", type=int, default=8088)
    a = ap.parse_args()
    # il figlio muore con noi (PR_SET_PDEATHSIG), anche se veniamo uccisi
    figlio = subprocess.Popen([AUDIOCPP, "--config", os.path.join(QUI, "audiocpp.json")], stdin=subprocess.DEVNULL,
                              preexec_fn=lambda: ctypes.CDLL("libc.so.6").prctl(1, signal.SIGTERM))
    srv = ThreadingHTTPServer((a.host, a.port), Gestore)
    print(f"⟦messaggi.trascrizione_su_audiocpp_server_pid|a=a.host|a2=a.port|figlio=figlio.pid|predefinito=PREDEFINITO⟧", flush=True)
    try:
        srv.serve_forever()
    finally:
        figlio.terminate()


if __name__ == "__main__":
    main()
