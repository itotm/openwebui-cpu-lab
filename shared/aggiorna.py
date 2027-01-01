#!/usr/bin/env python3
"""Installa su questa macchina i file costruiti da costruisci.py e li manda a Open WebUI. Senza opzioni mostra soltanto.

Uso: python3 aggiorna.py MACCHINA [--apply | --ripristina COPIA] [--da CARTELLA]
Prima copia i file che cambiano in una cartella nuova di ~/copie-versione-unica, poi li sostituisce e rilancia solo gli script che li usano.
Con host e container separati si lancia su tutti e due: ognuno aggiorna i file che ha. Non riavvia servizi: dice quali vanno riavviati."""
import json
import os
import shutil
import subprocess
import sys
import time

from lingue import avviso

QUI = os.path.dirname(os.path.abspath(__file__))
COPIE = os.path.expanduser("~/copie-versione-unica")
# script -> file che, se cambiano, chiedono di rilanciarlo; nell'ordine in cui vanno lanciati
SCRIPT = (("strumenti_immagini.py", ("strumenti_immagini.py", "openwebui-tool-immagini_sdcpp.py", "catalogo_immagini.py", "stili.json", "stili_testi.json", "icone.py")),
          ("lettering_controlla.py", ("lettering.json", "lettering_controlla.py")),
          ("genera_loader.py", ("genera_loader.py", "loader_modello.js", "catalogo_immagini.py", "stili.json", "stili_testi.json", "custom.css")),
          ("connessioni.py", ("connessioni.py", "catalogo_immagini.py", "stili.json", "stili_testi.json")),
          ("strumenti.py", ("strumenti.py", "sito.py", "documenti.py", "web.py", "libri.py", "musica_acestep.py", "remix_acestep.py", "suoni_stable_audio.py", "video_sdcpp.py",
                            "visi_photomaker.py", "strumenti_immagini.py", "openwebui-tool-immagini_sdcpp.py", "stili.json", "stili_testi.json", "catalogo_immagini.py")),
          ("funzioni.py", ("funzioni.py", "sito.py", "auto_strumenti.py.modello", "esporta.py.modello", "filtro_traduzione.py", "icone.py", "openwebui-tool-immagini_sdcpp.py")),
          ("modelli.py", ("modelli.py", "voci_chat.py")),
          ("compiti.py", ("compiti.py", "titolo.txt", "tag.txt", "domande.txt")),
          ("installa_tempi.py", ("tempi_risposta.py", "installa_tempi.py")))
SERVIZI = {"voci_server.py", "trascrizione_server.py", "coda.py", "stato_ai.py"}


def posto(valori, f):
    """dove sta un file su questa macchina, o None"""
    owui = os.path.expanduser(valori["CARTELLA_OWUI"])
    prima, resto = f.split("/", 1)
    for p in [os.path.join(owui, resto)] if prima == "owui" else [os.path.join(os.path.dirname(owui), f), os.path.expanduser("~/" + resto)]:
        if os.path.isfile(p) or prima == "owui" and os.path.isdir(os.path.dirname(p)):
            return p
    return None


def leggi(p):
    try:
        return open(p, encoding="utf-8").read()
    except FileNotFoundError:
        return None


def rilancia(valori, cambiati, file):
    nomi = {os.path.basename(f): f for f in file}
    fatti = {os.path.basename(f) for f in cambiati}
    lancia = [(nomi[s], s) for s, usa in SCRIPT if s in nomi and fatti & set(usa)]
    for f, s in lancia:
        p = posto(valori, f)
        altro = [valori["LORA_CATALOGO"]] if s == "strumenti_immagini.py" and os.path.exists(os.path.join(os.path.dirname(p), valori["LORA_CATALOGO"])) else []
        r = subprocess.run([sys.executable, "-B", p, *altro], cwd=os.path.dirname(p), capture_output=True, text=True)
        print(("ok  " if r.returncode == 0 else "NO  ") + s + (": " + (r.stdout.strip().splitlines() or [""])[-1][:160] if r.returncode == 0 else "\n" + (r.stderr or r.stdout)[-1500:]))
        if r.returncode:
            raise SystemExit(avviso("inst_fermo", script=s))
        pubblica = os.path.join(os.path.dirname(p), "pubblica.sh")
        if s == "genera_loader.py" and os.path.exists(pubblica):
            subprocess.run(["bash", pubblica], check=True)


def main(a):
    if not a or a[0].startswith("-"):
        raise SystemExit(__doc__)
    m = a[0]
    valori = json.load(open(m if m.endswith(".json") else os.path.join(QUI, "macchine", f"{m}.json"), encoding="utf-8"))["valori"]
    valori = {k: v[valori["LINGUA"]] if isinstance(v, dict) and set(v) == {"it", "en"} else v for k, v in valori.items()}
    da = a[a.index("--da") + 1] if "--da" in a else os.path.join(QUI, "uscita", m)
    file = sorted(os.path.relpath(os.path.join(d, f), da) for d, _, ff in os.walk(da) for f in ff)
    if "--ripristina" in a:
        copia = a[a.index("--ripristina") + 1]
        elenco = json.load(open(os.path.join(copia, "elenco.json"), encoding="utf-8"))
        for f, c_era in elenco.items():
            p = posto(valori, f)
            if c_era:
                shutil.copy2(os.path.join(copia, f), p)
            elif os.path.exists(p):
                os.remove(p)
        print(avviso("inst_ripristinati", n=len(elenco)))
        return rilancia(valori, [f for f, c in elenco.items() if c], [f for f, c in elenco.items() if c] + [f for f in file if f not in elenco])
    qui = {f: p for f in file if (p := posto(valori, f))}
    cambiati = [f for f, p in qui.items() if leggi(p) != leggi(os.path.join(da, f))]
    print(avviso("inst_stato", macchina=m, n=len(qui), cambiati=len(cambiati)))
    for f in cambiati:
        print("   " + ("~ " if os.path.exists(qui[f]) else "+ ") + qui[f])
    if "--apply" not in a or not cambiati:
        return print(avviso("inst_prova") if cambiati else avviso("inst_niente"))
    copia = os.path.join(COPIE, time.strftime("%Y%m%d-%H%M%S"))
    for f in cambiati:
        if os.path.exists(qui[f]):
            os.makedirs(os.path.dirname(os.path.join(copia, f)), exist_ok=True)
            shutil.copy2(qui[f], os.path.join(copia, f))
    os.makedirs(copia, exist_ok=True)
    json.dump({f: os.path.exists(qui[f]) for f in cambiati}, open(os.path.join(copia, "elenco.json"), "w"), indent=1)
    print(avviso("inst_copia", copia=copia))
    for f in cambiati:
        shutil.copyfile(os.path.join(da, f), qui[f])
    rilancia(valori, cambiati, file)
    riavvia = sorted(f for f in cambiati if os.path.basename(f) in SERVIZI)
    if riavvia:
        print(avviso("inst_riavvia", elenco=", ".join(riavvia)))
    print(avviso("inst_fatto", macchina=m, copia=copia))


if __name__ == "__main__":
    main(sys.argv[1:])
