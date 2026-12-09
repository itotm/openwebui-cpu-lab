#!/usr/bin/env python3
"""Utility service, started by llama-swap: two light CPU jobs that sd.cpp and acestep.cpp do not do.

  --modo sfondo   background removal: BiRefNet (rembg, onnxruntime) -> PNG with transparency   (entry img-sfondo)
  --modo tracce   stem separation: Demucs htdemucs / htdemucs_6s / htdemucs_ft                 (entry audio-tracce)

Endpoints (JSON; one job at a time, the others wait in a queue):
  GET  /health                 200 when the model is loaded (llama-swap checkEndpoint)
  GET  /info                   mode, available models
  POST /jobs                   sfondo: {"image": b64, "model": "birefnet-general"|"birefnet-general-lite"}
                               tracce: {"audio": b64, "nome": "song.mp3", "model": "htdemucs"|"htdemucs_6s"|"htdemucs_ft",
                                        "two_stems": "vocals"|"" , "format": "mp3"|"wav", "bitrate": 192}
                               -> {"id": "..."}
  GET  /jobs/<id>              {"status": queued|running|completed|failed|cancelled, "progress": 0-100,
                                "result": {...}, "error": {"message": ...}}
                               sfondo: result = {"png_b64", "width", "height", "seconds"}
                               tracce: result = {"tracks": [{"name", "b64", "format"}], "seconds", "duration"}
  POST /jobs/<id>/cancel       marks the job cancelled (the running computation ends, the result is discarded)

Usage: servizio_utilita.py --modo sfondo|tracce --port N [--threads 10]
Environment: U2NET_HOME (rembg models), TORCH_HOME (Demucs models)."""
import argparse
import base64
import io
import json
import os
import queue
import subprocess
import tempfile
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

A = argparse.ArgumentParser()
A.add_argument("--modo", choices=("sfondo", "tracce"), required=True)
A.add_argument("--port", type=int, required=True)
A.add_argument("--host", default="127.0.0.1")
A.add_argument("--threads", type=int, default=10)
A.add_argument("--max-mb", type=int, default=200, help="dimensione massima della richiesta")
ARGS = A.parse_args()
os.environ.setdefault("OMP_NUM_THREADS", str(ARGS.threads))

LAVORI, CODA, BLOCCO = {}, queue.Queue(), threading.Lock()
PRONTO = threading.Event()
MODELLI = {}


def log(s):
    print(f"{time.strftime('%F %T')} {s}", flush=True)


# ---------------------------------------------------------------- togli sfondo
def carica_sfondo():
    from rembg import new_session
    for nome in ("birefnet-general", "birefnet-general-lite"):
        if os.path.exists(os.path.join(os.environ.get("U2NET_HOME", ""), "models", nome, f"{nome}.onnx")):
            MODELLI[nome] = None  # caricato alla prima richiesta (il generale pesa ~1 GB)
    assert MODELLI, "nessun modello BiRefNet in U2NET_HOME/models"
    primo = "birefnet-general" if "birefnet-general" in MODELLI else next(iter(MODELLI))
    MODELLI[primo] = new_session(primo)


def lavoro_sfondo(lav, richiesta):
    from PIL import Image
    from rembg import new_session, remove
    nome = richiesta.get("model") or "birefnet-general"
    if nome not in MODELLI:
        raise ValueError(f"modello sconosciuto {nome}; ci sono {sorted(MODELLI)}")
    if MODELLI[nome] is None:
        MODELLI[nome] = new_session(nome)
    t0 = time.time()
    with Image.open(io.BytesIO(base64.b64decode(richiesta["image"]))) as im:
        im = im.convert("RGBA") if im.mode in ("RGBA", "LA", "P") else im.convert("RGB")
        lav["progress"] = 10
        uscita = remove(im, session=MODELLI[nome], post_process_mask=True)
    buf = io.BytesIO()
    uscita.save(buf, format="PNG")
    return {"png_b64": base64.b64encode(buf.getvalue()).decode("ascii"), "width": uscita.width, "height": uscita.height,
            "model": nome, "seconds": round(time.time() - t0, 1)}


# ---------------------------------------------------------------- separa le tracce
def carica_tracce():
    import torch
    torch.set_num_threads(ARGS.threads)
    from demucs.pretrained import get_model
    MODELLI["htdemucs"] = get_model("htdemucs")
    MODELLI["htdemucs"].eval()
    for nome in ("htdemucs_6s", "htdemucs_ft"):
        MODELLI[nome] = None  # alla prima richiesta


def leggi_audio(dati: bytes, nome: str, sr: int):
    """Decodifica qualunque formato con ffmpeg: float32 stereo a sr Hz -> tensore [2, N]."""
    import numpy as np
    import torch
    with tempfile.NamedTemporaryFile(suffix=os.path.splitext(nome or "a.mp3")[1] or ".mp3") as f:
        f.write(dati); f.flush()
        r = subprocess.run(["ffmpeg", "-v", "error", "-i", f.name, "-f", "f32le", "-ac", "2", "-ar", str(sr), "-"],
                           capture_output=True)
    if r.returncode or not r.stdout:
        raise ValueError(f"audio non leggibile: {r.stderr.decode(errors='replace')[-300:]}")
    a = np.frombuffer(r.stdout, dtype=np.float32).reshape(-1, 2).T.copy()
    return torch.from_numpy(a)


def codifica(onda, sr: int, formato: str, kbps: int = 192) -> bytes:
    import numpy as np
    pcm = np.clip(onda.numpy().T, -1, 1).astype(np.float32).tobytes()
    uscita = ["-c:a", "libmp3lame", "-b:a", f"{kbps}k", "-f", "mp3"] if formato == "mp3" else ["-c:a", "pcm_s16le", "-f", "wav"]
    r = subprocess.run(["ffmpeg", "-v", "error", "-f", "f32le", "-ac", "2", "-ar", str(sr), "-i", "-"] + uscita + ["-"],
                       input=pcm, capture_output=True)
    if r.returncode:
        raise RuntimeError(f"ffmpeg: {r.stderr.decode(errors='replace')[-300:]}")
    return r.stdout


def lavoro_tracce(lav, richiesta):
    import torch
    from demucs.apply import apply_model
    from demucs.pretrained import get_model
    nome = richiesta.get("model") or "htdemucs"
    if nome not in MODELLI:
        raise ValueError(f"modello sconosciuto {nome}; ci sono {sorted(MODELLI)}")
    if MODELLI[nome] is None:
        MODELLI[nome] = get_model(nome); MODELLI[nome].eval()
    modello = MODELLI[nome]
    t0 = time.time()
    onda = leggi_audio(base64.b64decode(richiesta["audio"]), richiesta.get("nome", ""), modello.samplerate)
    durata = onda.shape[1] / modello.samplerate
    lav["progress"] = 5
    rif = onda.mean(0)
    media, dev = rif.mean(), rif.std() + 1e-8
    with torch.no_grad():
        tracce = apply_model(modello, ((onda - media) / dev)[None], device="cpu", shifts=1, split=True, overlap=0.25,
                             progress=False, num_workers=0)[0]
    tracce = tracce * dev + media
    lav["progress"] = 90
    formato = "wav" if richiesta.get("format") == "wav" else "mp3"
    kbps = max(64, min(320, int(richiesta.get("bitrate") or 192)))
    due = str(richiesta.get("two_stems") or "")
    uscite = []
    if due:
        if due not in modello.sources:
            raise ValueError(f"traccia {due} sconosciuta; ci sono {modello.sources}")
        i = modello.sources.index(due)
        resto = sum(tracce[j] for j in range(len(modello.sources)) if j != i)
        uscite = [(due, tracce[i]), (f"no_{due}", resto)]
    else:
        uscite = list(zip(modello.sources, tracce))
    return {"tracks": [{"name": n, "format": formato, "b64": base64.b64encode(codifica(t, modello.samplerate, formato, kbps)).decode("ascii")}
                       for n, t in uscite],
            "model": nome, "duration": round(durata, 1), "seconds": round(time.time() - t0, 1)}


# ---------------------------------------------------------------- coda e HTTP
def esecutore():
    funzione = lavoro_sfondo if ARGS.modo == "sfondo" else lavoro_tracce
    while True:
        lid, richiesta = CODA.get()
        lav = LAVORI[lid]
        if lav["status"] == "cancelled":
            continue
        lav["status"], lav["started"] = "running", time.time()
        try:
            risultato = funzione(lav, richiesta)
            if lav["status"] != "cancelled":
                lav.update(status="completed", progress=100, result=risultato)
            log(f"lavoro {lid}: {lav['status']} in {time.time() - lav['started']:.1f} s")
        except Exception as e:
            lav.update(status="failed", error={"message": f"{type(e).__name__}: {e}"})
            log(f"lavoro {lid}: errore {e}")
        finally:
            richiesta.clear()
            vecchi = [k for k, v in LAVORI.items() if v["status"] in ("completed", "failed", "cancelled") and time.time() - v["created"] > 3600]
            for k in vecchi:
                LAVORI.pop(k, None)


class Gestore(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def rispondi(self, codice, dati):
        corpo = json.dumps(dati).encode()
        self.send_response(codice)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)

    def do_GET(self):
        if self.path == "/health":
            return self.rispondi(200 if PRONTO.is_set() else 503, {"status": "ok" if PRONTO.is_set() else "loading"})
        if self.path == "/info":
            return self.rispondi(200, {"modo": ARGS.modo, "models": sorted(MODELLI)})
        if self.path.startswith("/jobs/"):
            lav = LAVORI.get(self.path.split("/")[2])
            if not lav:
                return self.rispondi(404, {"error": {"message": "lavoro sconosciuto"}})
            return self.rispondi(200, {k: v for k, v in lav.items() if k != "created"})
        self.rispondi(404, {"error": {"message": "percorso sconosciuto"}})

    def do_POST(self):
        lunghezza = int(self.headers.get("Content-Length") or 0)
        if lunghezza > ARGS.max_mb * 1024 * 1024:
            return self.rispondi(413, {"error": {"message": f"richiesta oltre {ARGS.max_mb} MB"}})
        corpo = self.rfile.read(lunghezza) if lunghezza else b""
        if self.path == "/jobs":
            if not PRONTO.is_set():
                return self.rispondi(503, {"error": {"message": "modello in caricamento"}})
            try:
                richiesta = json.loads(corpo or b"{}")
                assert richiesta.get("image" if ARGS.modo == "sfondo" else "audio"), "manca il file"
            except Exception as e:
                return self.rispondi(400, {"error": {"message": f"richiesta non valida: {e}"}})
            lid = uuid.uuid4().hex[:12]
            LAVORI[lid] = {"id": lid, "status": "queued", "progress": 0, "created": time.time()}
            CODA.put((lid, richiesta))
            return self.rispondi(200, {"id": lid})
        if self.path.startswith("/jobs/") and self.path.endswith("/cancel"):
            lav = LAVORI.get(self.path.split("/")[2])
            if lav and lav["status"] in ("queued", "running"):
                lav["status"] = "cancelled"
            return self.rispondi(200, {"status": (lav or {}).get("status", "unknown")})
        self.rispondi(404, {"error": {"message": "percorso sconosciuto"}})


def main():
    server = ThreadingHTTPServer((ARGS.host, ARGS.port), Gestore)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    log(f"in ascolto su {ARGS.host}:{ARGS.port}, modo {ARGS.modo}; carico il modello")
    (carica_sfondo if ARGS.modo == "sfondo" else carica_tracce)()
    PRONTO.set()
    log(f"pronto: {sorted(MODELLI)}")
    esecutore()


if __name__ == "__main__":
    main()
