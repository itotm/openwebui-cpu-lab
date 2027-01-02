#!/usr/bin/env python3
"""Servizio che separa voce e strumenti con Demucs (htdemucs, htdemucs_6s, htdemucs_ft), avviato da llama-swap (voce audio-tracks).

Endpoint (JSON; un lavoro alla volta, gli altri aspettano in coda):
  GET  /health                 200 quando il modello è caricato (checkEndpoint di llama-swap)
  GET  /info                   modelli disponibili
  POST /jobs                   {"audio": b64, "name": "brano.mp3", "model": "htdemucs"|"htdemucs_6s"|"htdemucs_ft",
                                "two_stems": "vocals"|"" , "format": "mp3"|"wav", "bitrate": 192} -> {"id": "..."}
  GET  /jobs/<id>              {"status": queued|running|completed|failed|cancelled, "progress": 0-100,
                                "result": {"tracks": [{"name", "b64", "format"}], "seconds", "duration"}, "error": {"message": ...}}
  POST /jobs/<id>/cancel       segna annullato (il calcolo in corso finisce, il risultato si butta)

Uso: utility_service.py --mode tracce --port N [--threads 10]
Variabile: TORCH_HOME (modelli di Demucs)."""
import argparse
import base64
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
A.add_argument("--mode", choices=("tracks",), default="tracks")
A.add_argument("--port", type=int, required=True)
A.add_argument("--host", default="127.0.0.1")
A.add_argument("--threads", type=int, default=10)
A.add_argument("--max-mb", type=int, default=200, help="⟦messages.maximum_size_request⟧")
ARGS = A.parse_args()
os.environ.setdefault("OMP_NUM_THREADS", str(ARGS.threads))

JOBS, QUEUE, BLOCK = {}, queue.Queue(), threading.Lock()
READY = threading.Event()
MODELS = {}


def log(s):
    print(f"{time.strftime('%F %T')} {s}", flush=True)


# ---------------------------------------------------------------- separa le tracce
def load_tracks():
    import torch
    torch.set_num_threads(ARGS.threads)
    from demucs.pretrained import get_model
    MODELS["htdemucs"] = get_model("htdemucs")
    MODELS["htdemucs"].eval()
    for name in ("htdemucs_6s", "htdemucs_ft"):
        MODELS[name] = None  # alla prima richiesta


def read_audio(data: bytes, name: str, sr: int):
    """Decodifica qualunque formato con ffmpeg: float32 stereo a sr Hz -> tensore [2, N]."""
    import numpy as np
    import torch
    with tempfile.NamedTemporaryFile(suffix=os.path.splitext(name or "a.mp3")[1] or ".mp3") as f:
        f.write(data); f.flush()
        r = subprocess.run(["ffmpeg", "-v", "error", "-i", f.name, "-f", "f32le", "-ac", "2", "-ar", str(sr), "-"],
                           capture_output=True)
    if r.returncode or not r.stdout:
        raise ValueError(f"⟦utility.audio_not_readable|r=r.stderr.decode(errors='replace')[-300:]⟧")
    a = np.frombuffer(r.stdout, dtype=np.float32).reshape(-1, 2).T.copy()
    return torch.from_numpy(a)


def encoding(wave_, sr: int, format: str, kbps: int = 192) -> bytes:
    import numpy as np
    pcm = np.clip(wave_.numpy().T, -1, 1).astype(np.float32).tobytes()
    output = ["-c:a", "libmp3lame", "-b:a", f"{kbps}k", "-f", "mp3"] if format == "mp3" else ["-c:a", "pcm_s16le", "-f", "wav"]
    r = subprocess.run(["ffmpeg", "-v", "error", "-f", "f32le", "-ac", "2", "-ar", str(sr), "-i", "-"] + output + ["-"],
                       input=pcm, capture_output=True)
    if r.returncode:
        raise RuntimeError(f"ffmpeg: {r.stderr.decode(errors='replace')[-300:]}")
    return r.stdout


def track_job(lav, request):
    import torch
    from demucs.apply import apply_model
    from demucs.pretrained import get_model
    name = request.get("model") or "htdemucs"
    if name not in MODELS:
        raise ValueError(f"⟦utility.unknown_model_available|name=name|sorted=sorted(MODELS)⟧")
    if MODELS[name] is None:
        MODELS[name] = get_model(name); MODELS[name].eval()
    model = MODELS[name]
    t0 = time.time()
    wave_ = read_audio(base64.b64decode(request["audio"]), request.get("name", ""), model.samplerate)
    duration = wave_.shape[1] / model.samplerate
    lav["progress"] = 5
    rif = wave_.mean(0)
    media, dev = rif.mean(), rif.std() + 1e-8
    with torch.no_grad():
        tracks = apply_model(model, ((wave_ - media) / dev)[None], device="cpu", shifts=1, split=True, overlap=0.25,
                             progress=False, num_workers=0)[0]
    tracks = tracks * dev + media
    lav["progress"] = 90
    format = "wav" if request.get("format") == "wav" else "mp3"
    kbps = max(64, min(320, int(request.get("bitrate") or 192)))
    two = str(request.get("two_stems") or "")
    outputs = []
    if two:
        if two not in model.sources:
            raise ValueError(f"⟦utility.unknown_track_available|two=two|model=model.sources⟧")
        i = model.sources.index(two)
        rest = sum(tracks[j] for j in range(len(model.sources)) if j != i)
        outputs = [(two, tracks[i]), (f"no_{two}", rest)]
    else:
        outputs = list(zip(model.sources, tracks))
    return {"tracks": [{"name": n, "format": format, "b64": base64.b64encode(encoding(t, model.samplerate, format, kbps)).decode("ascii")}
                       for n, t in outputs],
            "model": name, "duration": round(duration, 1), "seconds": round(time.time() - t0, 1)}


# ---------------------------------------------------------------- coda e HTTP
def runner():
    while True:
        lid, request = QUEUE.get()
        lav = JOBS[lid]
        if lav["status"] == "cancelled":
            continue
        lav["status"], lav["started"] = "running", time.time()
        try:
            result = track_job(lav, request)
            if lav["status"] != "cancelled":
                lav.update(status="completed", progress=100, result=result)
            log(f"⟦messages.job_s|lid=lid|lav=lav['status']|time=time.time() - lav['started']:.1f⟧")
        except Exception as e:
            lav.update(status="failed", error={"message": f"{type(e).__name__}: {e}"})
            log(f"⟦messages.job_error|lid=lid|e=e⟧")
        finally:
            request.clear()
            old = [k for k, v in JOBS.items() if v["status"] in ("completed", "failed", "cancelled") and time.time() - v["created"] > 3600]
            for k in old:
                JOBS.pop(k, None)


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def answer(self, code_, data):
        body = json.dumps(data).encode()
        self.send_response(code_)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/health":
            return self.answer(200 if READY.is_set() else 503, {"status": "ok" if READY.is_set() else "loading"})
        if self.path == "/info":
            return self.answer(200, {"mode": ARGS.mode, "models": sorted(MODELS)})
        if self.path.startswith("/jobs/"):
            lav = JOBS.get(self.path.split("/")[2])
            if not lav:
                return self.answer(404, {"error": {"message": "⟦messages.unknown_job⟧"}})
            return self.answer(200, {k: v for k, v in lav.items() if k != "created"})
        self.answer(404, {"error": {"message": "⟦messages.unknown_path⟧"}})

    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        if length > ARGS.max_mb * 1024 * 1024:
            return self.answer(413, {"error": {"message": f"⟦messages.request_over_mb|args=ARGS.max_mb⟧"}})
        if "chunked" in (self.headers.get("Transfer-Encoding") or "").lower():   # la coda unica può mandare il corpo a pezzi
            pieces, read = [], 0
            while (m := int(self.rfile.readline(100).split(b";")[0].strip() or b"0", 16)):
                read += m
                if read > ARGS.max_mb * 1024 * 1024:
                    self.close_connection = True
                    return self.answer(413, {"error": {"message": f"⟦messages.request_over_mb|args=ARGS.max_mb⟧"}})
                pieces.append(self.rfile.read(m)); self.rfile.readline(3)
            self.rfile.readline(3)
            body = b"".join(pieces)
        else:
            body = self.rfile.read(length) if length else b""
        if self.path == "/jobs":
            if not READY.is_set():
                return self.answer(503, {"error": {"message": "⟦messages.model_loading⟧"}})
            try:
                request = json.loads(body or b"{}")
                assert request.get("audio"), "⟦messages.file_missing⟧"
            except Exception as e:
                return self.answer(400, {"error": {"message": f"⟦messages.invalid_request|e=e⟧"}})
            lid = uuid.uuid4().hex[:12]
            JOBS[lid] = {"id": lid, "status": "queued", "progress": 0, "created": time.time()}
            QUEUE.put((lid, request))
            return self.answer(200, {"id": lid})
        if self.path.startswith("/jobs/") and self.path.endswith("/cancel"):
            lav = JOBS.get(self.path.split("/")[2])
            if lav and lav["status"] in ("queued", "running"):
                lav["status"] = "cancelled"
            return self.answer(200, {"status": (lav or {}).get("status", "unknown")})
        self.answer(404, {"error": {"message": "⟦messages.unknown_path⟧"}})


def main():
    server = ThreadingHTTPServer((ARGS.host, ARGS.port), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    log(f"⟦messages.listening_mode_loading_model|args=ARGS.host|args2=ARGS.port|args3=ARGS.mode⟧")
    load_tracks()
    READY.set()
    log(f"⟦messages.ready|sorted=sorted(MODELS)⟧")
    runner()


if __name__ == "__main__":
    main()
