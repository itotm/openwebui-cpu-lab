#!/usr/bin/env python3
"""Prove della versione unica: python3 prove/prova.py [PARTE…] [--macchina M]      Senza parti: lingue script lettering installa.

  lingue     stessi testi nelle due lingue, niente italiano nella versione inglese, uscita uguale a quella salvata       (Python solo)
  script     compilazione, caricamento degli strumenti, riconoscimento dei messaggi                                      (pydantic, aiohttp, fastapi, pillow)
  lettering  Lettering dall'inizio alla fine con modelli finti e immagini finte                                          (come script, più numpy)
  installa   gli script di installazione contro un Open WebUI finto, due volte; aggiorna.py e il ritorno indietro        (pyyaml)
  server     sul server, in sola lettura: configurazione di llama-swap, file dei modelli, servizi, versioni in uso       (pyyaml)
  modelli    sul server: una domanda breve a ogni modello di chat, agli aiutanti, a embedding, voci e dettatura          (qualche minuto)

Gli ultimi due vogliono --macchina. Le opzioni dei singoli moduli sono nelle loro prime righe."""
import importlib
import sys
import time

from base import MACCHINE, conto, testo

PARTI = {"lingue": "lingue_simmetriche", "script": "script", "lettering": "lettering", "installa": "installa", "server": "server", "modelli": "modelli"}
SENZA_SERVER = ("lingue", "script", "lettering", "installa")

if __name__ == "__main__":
    a = sys.argv[1:]
    if "-h" in a or "--help" in a:
        raise SystemExit(__doc__)
    una = a[a.index("--macchina") + 1] if "--macchina" in a else None
    if una and una not in MACCHINE:
        raise SystemExit(testo("macchina_sconosciuta", macchina=una, elenco=", ".join(MACCHINE)))
    parti = [x for x in a if x in PARTI] or SENZA_SERVER
    if set(parti) - set(SENZA_SERVER) and not una:
        raise SystemExit(testo("serve_la_macchina"))
    for p in parti:
        t0 = time.monotonic()
        print(f"== {p}")
        try:
            modulo = importlib.import_module(PARTI[p])
        except ModuleNotFoundError as e:
            conto["male"] += 1
            print("NO  " + testo("manca_un_modulo", nome=e.name))
            continue
        modulo.prova([una] if una else list(MACCHINE))
        print(f"   {time.monotonic() - t0:.1f} s")
    print(testo("tutto_bene" if not conto["male"] else "non_riuscite", **conto))
    sys.exit(bool(conto["male"]))
