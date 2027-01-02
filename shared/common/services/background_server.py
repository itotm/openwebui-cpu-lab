#!/usr/bin/env python3
"""Togli sfondo per lo strumento Images (remove_background): BiRefNet lite in ONNX su CPU, voce img-background di llama-swap.

Uso (lo avvia llama-swap):  python background_server.py --port PORTA --model /srv/models/images/background/BiRefNet_lite.onnx
API (solo 127.0.0.1, la vede llama-swap come /upstream/img-background/...):
  GET  /health, /v1/models   -> 200 quando il modello è caricato (checkEndpoint di llama-swap)
  POST /remove              -> corpo: i pixel RGB di un'immagine 1024×1024 (3 byte per pixel, riga per riga, niente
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

SIDE = 1024
MEDIA = np.array([0.485, 0.456, 0.406], dtype=np.float32).reshape(1, 3, 1, 1)
DEVIATION = np.array([0.229, 0.224, 0.225], dtype=np.float32).reshape(1, 3, 1, 1)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--port", type=int, required=True)
    p.add_argument("--model", required=True)
    p.add_argument("--threads", type=int, default=int(os.environ.get("BACKGROUND_THREADS", "12")))
    a = p.parse_args()

    options = ort.SessionOptions()
    options.intra_op_num_threads = a.threads
    options.inter_op_num_threads = 1
    options.log_severity_level = 3
    # senza questi due onnxruntime tiene un'arena di memoria enorme (12 GiB di RSS misurati a 1024×1024)
    options.enable_cpu_mem_arena = False
    options.enable_mem_pattern = False
    # il modello si carica prima di aprire la porta: llama-swap vede /health solo a modello pronto
    session = ort.InferenceSession(a.model, sess_options=options, providers=["CPUExecutionProvider"])
    input_ = session.get_inputs()[0].name
    output = session.get_outputs()[-1].name   # BiRefNet: l'ultima uscita è la maschera alla risoluzione piena

    class Handler(BaseHTTPRequestHandler):
        # HTTP/1.0 = una connessione a richiesta: il server è a un thread e llama-swap (dal v286) tiene aperta per 90 s quella
        # del controllo di avvio, che faceva aspettare 90 s la prima immagine
        protocol_version = "HTTP/1.0"

        def _answer(self, code_, body: bytes, kind="application/json", extra=None):
            self.send_response(code_)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path.split("?")[0] in ("/health", "/v1/models"):
                self._answer(200, json.dumps({"status": "ok", "object": "list", "data": [{"id": "img-background"}]}).encode())
            else:
                self._answer(404, b'{"error":"not found"}')

        def do_POST(self):
            if self.path.split("?")[0] != "/remove":
                return self._answer(404, b'{"error":"not found"}')
            if "chunked" in (self.headers.get("Transfer-Encoding") or "").lower():   # la coda unica può mandare il corpo a pezzi
                pieces, read = [], 0
                while read <= SIDE * SIDE * 3 and (m := int(self.rfile.readline(100).split(b";")[0].strip() or b"0", 16)):
                    pieces.append(self.rfile.read(m)); read += m; self.rfile.readline(3)
                data = b"".join(pieces)
            else:
                n = int(self.headers.get("Content-Length") or 0)
                data = self.rfile.read(n) if n > 0 else b""
            if len(data) != SIDE * SIDE * 3:
                return self._answer(400, json.dumps({"error": f"⟦messages.x_rgb_pixels_bytes_needed_received|side=SIDE|byte=SIDE * SIDE * 3|arrivati=len(data)⟧"}).encode())
            start = time.monotonic()
            x = np.frombuffer(data, dtype=np.uint8).reshape(1, SIDE, SIDE, 3).transpose(0, 3, 1, 2).astype(np.float32) / 255.0
            x = (x - MEDIA) / DEVIATION
            logit = session.run([output], {input_: x})[0].reshape(SIDE, SIDE)
            mask = (1.0 / (1.0 + np.exp(-logit)) * 255.0 + 0.5).clip(0, 255).astype(np.uint8)
            self._answer(200, mask.tobytes(), "application/octet-stream",
                           {"X-Secondi": f"{time.monotonic() - start:.2f}"})

        def log_message(self, format, *args):
            pass  # niente righe per ogni richiesta nel log di llama-swap

    HTTPServer(("127.0.0.1", a.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
