#!/usr/bin/env python3
"""Togli sfondo per lo strumento Images (remove_background): BiRefNet lite in ONNX su CPU, voce img-sfondo di llama-swap.

Uso (lo avvia llama-swap):  python sfondo_server.py --port PORTA --model /srv/modelli/immagini/sfondo/BiRefNet_lite.onnx
API (solo 127.0.0.1, la vede llama-swap come /upstream/img-sfondo/...):
  GET  /health, /v1/models   -> 200 quando il modello è caricato (checkEndpoint di llama-swap)
  POST /rimuovi              -> corpo: i pixel RGB di un'immagine 1024×1024 (3 byte per pixel, riga per riga, niente
                                intestazione); risposta: la maschera 1024×1024 a 1 byte per pixel (255 = soggetto).
Ridimensionare, ritagliare e comporre il PNG trasparente lo fa lo strumento con Pillow (in questo venv Pillow non c'è):
qui solo numpy e onnxruntime. Preparazione come BiRefNet: valori /255, media e deviazione di ImageNet, NCHW;
uscita = logit della maschera, passati per la sigmoide. Un lavoro alla volta (server a un thread).
Scritto (configurazione-pc § 14).
"""
import argparse
import json
import os
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

import numpy as np
import onnxruntime as ort

LATO = 1024
MEDIA = np.array([0.485, 0.456, 0.406], dtype=np.float32).reshape(1, 3, 1, 1)
DEVIAZIONE = np.array([0.229, 0.224, 0.225], dtype=np.float32).reshape(1, 3, 1, 1)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--port", type=int, required=True)
    p.add_argument("--model", required=True)
    p.add_argument("--threads", type=int, default=int(os.environ.get("SFONDO_THREADS", "12")))
    a = p.parse_args()

    opzioni = ort.SessionOptions()
    opzioni.intra_op_num_threads = a.threads
    opzioni.inter_op_num_threads = 1
    opzioni.log_severity_level = 3
    # senza questi due onnxruntime tiene un'arena di memoria enorme (12 GiB di RSS misurati a 1024×1024)
    opzioni.enable_cpu_mem_arena = False
    opzioni.enable_mem_pattern = False
    # il modello si carica prima di aprire la porta: llama-swap vede /health solo a modello pronto
    sessione = ort.InferenceSession(a.model, sess_options=opzioni, providers=["CPUExecutionProvider"])
    ingresso = sessione.get_inputs()[0].name
    uscita = sessione.get_outputs()[-1].name   # BiRefNet: l'ultima uscita è la maschera alla risoluzione piena

    class Gestore(BaseHTTPRequestHandler):
        # HTTP/1.0 = una connessione a richiesta: il server è a un thread e llama-swap (dal v286) tiene aperta per 90 s quella
        # del controllo di avvio, che faceva aspettare 90 s la prima immagine
        protocol_version = "HTTP/1.0"

        def _rispondi(self, codice, corpo: bytes, tipo="application/json", extra=None):
            self.send_response(codice)
            self.send_header("Content-Type", tipo)
            self.send_header("Content-Length", str(len(corpo)))
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(corpo)

        def do_GET(self):
            if self.path.split("?")[0] in ("/health", "/v1/models"):
                self._rispondi(200, json.dumps({"status": "ok", "object": "list", "data": [{"id": "img-sfondo"}]}).encode())
            else:
                self._rispondi(404, b'{"error":"not found"}')

        def do_POST(self):
            if self.path.split("?")[0] != "/rimuovi":
                return self._rispondi(404, b'{"error":"not found"}')
            if "chunked" in (self.headers.get("Transfer-Encoding") or "").lower():   # la coda unica può mandare il corpo a pezzi
                pezzi, letti = [], 0
                while letti <= LATO * LATO * 3 and (m := int(self.rfile.readline(100).split(b";")[0].strip() or b"0", 16)):
                    pezzi.append(self.rfile.read(m)); letti += m; self.rfile.readline(3)
                dati = b"".join(pezzi)
            else:
                n = int(self.headers.get("Content-Length") or 0)
                dati = self.rfile.read(n) if n > 0 else b""
            if len(dati) != LATO * LATO * 3:
                return self._rispondi(400, json.dumps({"error": f"servono {LATO}x{LATO} pixel RGB ({LATO * LATO * 3} byte), arrivati {len(dati)}"}).encode())
            inizio = time.monotonic()
            x = np.frombuffer(dati, dtype=np.uint8).reshape(1, LATO, LATO, 3).transpose(0, 3, 1, 2).astype(np.float32) / 255.0
            x = (x - MEDIA) / DEVIAZIONE
            logit = sessione.run([uscita], {ingresso: x})[0].reshape(LATO, LATO)
            maschera = (1.0 / (1.0 + np.exp(-logit)) * 255.0 + 0.5).clip(0, 255).astype(np.uint8)
            self._rispondi(200, maschera.tobytes(), "application/octet-stream",
                           {"X-Secondi": f"{time.monotonic() - inizio:.2f}"})

        def log_message(self, formato, *argomenti):
            pass  # niente righe per ogni richiesta nel log di llama-swap

    HTTPServer(("127.0.0.1", a.port), Gestore).serve_forever()


if __name__ == "__main__":
    main()
