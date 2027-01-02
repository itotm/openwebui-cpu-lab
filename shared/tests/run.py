#!/usr/bin/env python3
"""Prove della versione unica: python3 tests/run.py [PARTE…] [--machine M]      Senza parti: lingue script lettering installa queue.

  lingue     stessi testi nelle due lingue, niente italiano nella versione inglese, uscita uguale a quella salvata       (Python solo)
  script     compilazione, caricamento degli strumenti, riconoscimento dei messaggi                                      (pydantic, aiohttp, fastapi, pillow)
  lettering  Lettering dall'inizio alla fine con modelli finti e immagini finte                                          (come script, più numpy)
  installa   gli script di installazione contro un Open WebUI finto, due volte; update.py e il ritorno indietro        (pyyaml)
  queue      la coda con il llama-swap vero e modelli finti, 17 casi insieme                                             (aiohttp, pyyaml, llama-swap)
  server     sul server, in sola lettura: configurazione di llama-swap, file dei modelli, servizi, versioni in uso       (pyyaml)
  modelli    sul server: una domanda breve a ogni modello di chat, agli aiutanti, a embedding, voci e dettatura          (qualche minuto)

Gli ultimi due vogliono --machine. Le opzioni dei singoli moduli sono nelle loro prime righe."""
import importlib
import sys
import time

from base import MACHINES, tally, text

PARTS = {"languages": "language_symmetry", "script": "script", "lettering": "lettering", "install": "install", "queue": "queue_cases", "server": "server", "models": "models"}
WITHOUT_SERVER = ("languages", "script", "lettering", "install", "queue")

if __name__ == "__main__":
    a = sys.argv[1:]
    if "-h" in a or "--help" in a:
        raise SystemExit(__doc__)
    una = a[a.index("--machine") + 1] if "--machine" in a else None
    if una and una not in MACHINES:
        raise SystemExit(text("unknown_machine", machine=una, list_=", ".join(MACHINES)))
    parts = [x for x in a if x in PARTS] or WITHOUT_SERVER
    if set(parts) - set(WITHOUT_SERVER) and not una:
        raise SystemExit(text("machine_needed"))
    for p in parts:
        t0 = time.monotonic()
        print(f"== {p}")
        try:
            module = importlib.import_module(PARTS[p])
        except ModuleNotFoundError as e:
            tally["bad"] += 1
            print("NO  " + text("module_missing", name=e.name))
            continue
        module.test([una] if una else list(MACHINES))
        print(f"   {time.monotonic() - t0:.1f} s")
    print(text("all_passed" if not tally["bad"] else "not_passed", **tally))
    sys.exit(bool(tally["bad"]))
