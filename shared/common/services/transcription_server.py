#!/usr/bin/env python3
"""Trascrizione (STT) per Open WebUI: un indirizzo compatibile OpenAI davanti ad audiocpp_server.
  GET  /v1/models, /v1/audio/models -> modelli disponibili
  POST /v1/audio/transcriptions     -> {"text": ...}; multipart file, model?, language?, prompt?, response_format?
Open WebUI manda la registrazione del browser (webm/ogg/mp4...): qui ffmpeg la porta a WAV 16 kHz mono, che
audiocpp_server (figlio su 127.0.0.1:8089, audiocpp.json) accetta. Modello sconosciuto o assente -> PREDEFINITO.
Gira accanto a llama-swap con il Python di sistema (servizio transcription.service).
"""
import argparse, ctypes, email.parser, email.policy, json, os, signal, subprocess, tempfile, threading, time, urllib.request, uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
AUDIOCPP = "@@AUDIOCPP@@"  # audio.cpp main e6f39a4e, come il servizio voci
AUDIOCPP_URL = "http://127.0.0.1:8089"
DEFAULT = "fluid-clean"
MODELS = {  # id -> descrizione
    "fluid": "Fluid Speech Pro (Parakeet v3), verbatim",
    "fluid-clean": "Fluid Speech Pro (Parakeet v3), clean: no fillers or repeats",
    "cohere-nano": "Cohere Transcribe 2.0 Nano, verbatim",
    "cohere-nano-clean": "Cohere Transcribe 2.0 Nano, clean: no fillers or repeats",
}
block = threading.Lock()  # una trascrizione alla volta: il figlio usa già 10 thread


def multipart(body, kind):
    msg = email.parser.BytesParser(policy=email.policy.HTTP).parsebytes(
        b"Content-Type: " + kind.encode() + b"\r\n\r\n" + body)
    fields = {}
    for part in msg.iter_parts():
        name = part.get_param("name", header="content-disposition")
        if name:
            fields[name] = (part.get_filename(), part.get_payload(decode=True) or b"")
    return fields


def a_wav(data, name):
    est = os.path.splitext(name or "")[1][:8] or ".bin"
    with tempfile.TemporaryDirectory(prefix="stt-") as d:
        ing, out = os.path.join(d, "in" + est), os.path.join(d, "out.wav")
        with open(ing, "wb") as f:
            f.write(data)
        r = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-i", ing, "-vn", "-ac", "1", "-ar", "16000",
                            "-c:a", "pcm_s16le", out], capture_output=True, timeout=120)
        if r.returncode:
            raise ValueError("ffmpeg: " + r.stderr.decode(errors="replace").strip()[-300:])
        with open(out, "rb") as f:
            return f.read()


def transcribe(wav, model, language, prompt):
    sep = uuid.uuid4().hex
    fields = [("model", model)] + ([("language", language)] if language else []) + ([("prompt", prompt)] if prompt else [])
    body = b"".join(f"--{sep}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode() for k, v in fields)
    body += (f"--{sep}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"audio.wav\"\r\n"
              f"Content-Type: audio/wav\r\n\r\n").encode() + wav + f"\r\n--{sep}--\r\n".encode()
    req = urllib.request.Request(AUDIOCPP_URL + "/v1/audio/transcriptions", data=body,
                                 headers={"Content-Type": f"multipart/form-data; boundary={sep}"})
    with urllib.request.urlopen(req, timeout=600) as r:
        return json.load(r)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def reply(self, code_, data, kind="application/json"):
        b = data if isinstance(data, bytes) else json.dumps(data, ensure_ascii=False).encode()
        self.send_response(code_)
        self.send_header("Content-Type", kind + ("; charset=utf-8" if not kind.startswith("audio") else ""))
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def read_body(self):
        if "chunked" in (self.headers.get("Transfer-Encoding") or "").lower():
            pieces = []
            while True:
                n = int(self.rfile.readline().split(b";")[0].strip() or b"0", 16)
                if n == 0:
                    while self.rfile.readline() not in (b"\r\n", b"\n", b""):
                        pass
                    return b"".join(pieces)
                pieces.append(self.rfile.read(n))
                self.rfile.readline()
        return self.rfile.read(int(self.headers.get("Content-Length", 0)))

    def do_GET(self):
        p = self.path.split("?")[0].rstrip("/")
        if p in ("/v1/models", "/v1/audio/models", "/models"):
            self.reply(200, {"object": "list", "data": [
                {"id": k, "object": "model", "owned_by": "audio.cpp", "description": v} for k, v in MODELS.items()]})
        elif p == "/health":
            self.reply(200, {"status": "ok"})
        else:
            self.reply(404, {"error": {"message": "not found"}})

    def do_POST(self):
        if self.path.split("?")[0].rstrip("/") not in ("/v1/audio/transcriptions", "/audio/transcriptions"):
            return self.reply(404, {"error": {"message": "not found"}})
        try:
            body = self.read_body()
            fields = multipart(body, self.headers.get("Content-Type", ""))
            file_name, audio = fields.get("file", (None, b""))
            if not audio:
                print(f"⟦messages.file_missing_b_content_type_fields|body=len(body)|headers=self.headers.get('Content-Type')!r|list=list(fields)|headers2=self.headers.get('Transfer-Encoding')!r⟧", flush=True)
                return self.reply(400, {"error": {"message": "file missing"}})
            asked = (fields.get("model", (None, b""))[1] or b"").decode().strip()
            model = asked if asked in MODELS else DEFAULT
            language = (fields.get("language", (None, b""))[1] or b"").decode().strip()
            prompt = (fields.get("prompt", (None, b""))[1] or b"").decode().strip()
            format = (fields.get("response_format", (None, b""))[1] or b"json").decode().strip()
            t0 = time.time()
            wav = a_wav(audio, file_name)
            with block:
                r = transcribe(wav, model, language, prompt)
            text = (r.get("text") or "").strip()
            print(f"⟦messages.b_audio_s_s_characters|model=model|asked=asked or '-'|audio=len(audio)|r=r.get('timing', {}).get('audio_duration_ms', 0) / 1000:.1f|time=time.time() - t0:.2f|text=len(text)⟧", flush=True)
            if format == "text":
                return self.reply(200, text.encode(), "text/plain")
            self.reply(200, {"text": text})
        except Exception as e:  # noqa: BLE001
            print(f"⟦messages.error|e=e!r⟧", flush=True)
            self.reply(500, {"error": {"message": str(e)}})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="@@LLAMA_IP@@")
    ap.add_argument("--port", type=int, default=8088)
    a = ap.parse_args()
    # il figlio muore con noi (PR_SET_PDEATHSIG), anche se veniamo uccisi
    child = subprocess.Popen([AUDIOCPP, "--config", os.path.join(HERE, "audiocpp.json")], stdin=subprocess.DEVNULL,
                              preexec_fn=lambda: ctypes.CDLL("libc.so.6").prctl(1, signal.SIGTERM))
    srv = ThreadingHTTPServer((a.host, a.port), Handler)
    print(f"⟦messages.transcription_audiocpp_server_pid_default|a=a.host|a2=a.port|child=child.pid|default=DEFAULT⟧", flush=True)
    try:
        srv.serve_forever()
    finally:
        child.terminate()


if __name__ == "__main__":
    main()
