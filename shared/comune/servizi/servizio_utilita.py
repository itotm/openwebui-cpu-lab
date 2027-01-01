#!/usr/bin/env python3
"""Servizio che separa voce e strumenti con Demucs (htdemucs, htdemucs_6s, htdemucs_ft), avviato da llama-swap (voce audio-tracce).

Endpoint (JSON; un lavoro alla volta, gli altri aspettano in coda):
  GET  /health                 200 quando il modello è caricato (checkEndpoint di llama-swap)
  GET  /info                   modelli disponibili
  POST /jobs                   {"audio": b64, "nome": "brano.mp3", "model": "htdemucs"|"htdemucs_6s"|"htdemucs_ft",
                                "two_stems": "vocals"|"" , "format": "mp3"|"wav", "bitrate": 192} -> {"id": "..."}
  GET  /jobs/<id>              {"status": queued|running|completed|failed|cancelled, "progress": 0-100,
                                "result": {"tracks": [{"name", "b64", "format"}], "seconds", "duration"}, "error": {"message": ...}}
  POST /jobs/<id>/cancel       segna annullato (il calcolo in corso finisce, il risultato si butta)

Uso: servizio_utilita.py --modo tracce --port N [--threads 10]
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
A.add_argument("--modo", choices=("tracce",), default="tracce")
A.add_argument("--port", type=int, required=True)
A.add_argument("--host", default="127.0.0.1")
A.add_argument("--threads", type=int, default=10)
A.add_argument("--max-mb", type=int, default=200, help="⟦messaggi.dimensione_massima_della_richiesta⟧")
ARGS = A.parse_args()
os.environ.setdefault("OMP_NUM_THREADS", str(ARGS.threads))

LAVORI, CODA, BLOCCO = {}, queue.Queue(), threading.Lock()
PRONTO = threading.Event()
MODELLI = {}


def log(s):
    print(f"{time.strftime('%F %T')} {s}", flush=True)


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
        raise ValueError(f"⟦utilita.audio_non_leggibile|r=r.stderr.decode(errors='replace')[-300:]⟧")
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
        raise ValueError(f"⟦utilita.modello_sconosciuto_ci_sono|nome=nome|sorted=sorted(MODELLI)⟧")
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
            raise ValueError(f"⟦utilita.traccia_sconosciuta_ci_sono|due=due|modello=modello.sources⟧")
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
    while True:
        lid, richiesta = CODA.get()
        lav = LAVORI[lid]
        if lav["status"] == "cancelled":
            continue
        lav["status"], lav["started"] = "running", time.time()
        try:
            risultato = lavoro_tracce(lav, richiesta)
            if lav["status"] != "cancelled":
                lav.update(status="completed", progress=100, result=risultato)
            log(f"⟦messaggi.lavoro_in_s|lid=lid|lav=lav['status']|time=time.time() - lav['started']:.1f⟧")
        except Exception as e:
            lav.update(status="failed", error={"message": f"{type(e).__name__}: {e}"})
            log(f"⟦messaggi.lavoro_errore|lid=lid|e=e⟧")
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
                return self.rispondi(404, {"error": {"message": "⟦messaggi.lavoro_sconosciuto⟧"}})
            return self.rispondi(200, {k: v for k, v in lav.items() if k != "created"})
        self.rispondi(404, {"error": {"message": "⟦messaggi.percorso_sconosciuto⟧"}})

    def do_POST(self):
        lunghezza = int(self.headers.get("Content-Length") or 0)
        if lunghezza > ARGS.max_mb * 1024 * 1024:
            return self.rispondi(413, {"error": {"message": f"⟦messaggi.richiesta_oltre_mb|args=ARGS.max_mb⟧"}})
        if "chunked" in (self.headers.get("Transfer-Encoding") or "").lower():   # la coda unica può mandare il corpo a pezzi
            pezzi, letti = [], 0
            while (m := int(self.rfile.readline(100).split(b";")[0].strip() or b"0", 16)):
                letti += m
                if letti > ARGS.max_mb * 1024 * 1024:
                    self.close_connection = True
                    return self.rispondi(413, {"error": {"message": f"⟦messaggi.richiesta_oltre_mb|args=ARGS.max_mb⟧"}})
                pezzi.append(self.rfile.read(m)); self.rfile.readline(3)
            self.rfile.readline(3)
            corpo = b"".join(pezzi)
        else:
            corpo = self.rfile.read(lunghezza) if lunghezza else b""
        if self.path == "/jobs":
            if not PRONTO.is_set():
                return self.rispondi(503, {"error": {"message": "⟦messaggi.modello_in_caricamento⟧"}})
            try:
                richiesta = json.loads(corpo or b"{}")
                assert richiesta.get("audio"), "⟦messaggi.manca_il_file⟧"
            except Exception as e:
                return self.rispondi(400, {"error": {"message": f"⟦messaggi.richiesta_non_valida|e=e⟧"}})
            lid = uuid.uuid4().hex[:12]
            LAVORI[lid] = {"id": lid, "status": "queued", "progress": 0, "created": time.time()}
            CODA.put((lid, richiesta))
            return self.rispondi(200, {"id": lid})
        if self.path.startswith("/jobs/") and self.path.endswith("/cancel"):
            lav = LAVORI.get(self.path.split("/")[2])
            if lav and lav["status"] in ("queued", "running"):
                lav["status"] = "cancelled"
            return self.rispondi(200, {"status": (lav or {}).get("status", "unknown")})
        self.rispondi(404, {"error": {"message": "⟦messaggi.percorso_sconosciuto⟧"}})


def main():
    server = ThreadingHTTPServer((ARGS.host, ARGS.port), Gestore)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    log(f"⟦messaggi.in_ascolto_su_modo_carico|args=ARGS.host|args2=ARGS.port|args3=ARGS.modo⟧")
    carica_tracce()
    PRONTO.set()
    log(f"⟦messaggi.pronto|sorted=sorted(MODELLI)⟧")
    esecutore()


if __name__ == "__main__":
    main()
