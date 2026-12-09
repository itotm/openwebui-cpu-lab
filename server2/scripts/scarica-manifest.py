#!/usr/bin/env python3
"""Downloads the models listed in a TSV manifest into ~/.local/share/ai/modelli (= /srv/modelli in the container).

Usage: scarica-manifest.py [--anche-incerti] MANIFEST.tsv [group ...]      (no groups: all)
Columns: gruppo, cartella_locale, nome_locale, repo, percorso_nel_repo, byte, sha256, stato, licenza, nota.
Downloads only the rows with state OK or RINOMINATO (INCERTO too with --anche-incerti: the bf16 sources converted
locally by converti-q8.sh). Resumes interrupted files, checks the sha256 (or, if missing, the size) and only then gives
the file its final name; every verified file is added to .sha256-verificati in its folder. Re-running skips what is
already in place.
civitai.com needs an API key: CIVITAI_TOKEN in the environment or in the .env file; it is passed to curl in a
temporary header file (never on the command line nor in the log)."""
import csv
import hashlib
import os
import subprocess
import sys
import tempfile
import time

RADICE = os.path.expanduser("~/.local/share/ai/modelli")
SCARICABILI = {"OK", "RINOMINATO"}
if "--anche-incerti" in sys.argv:      # sorgenti bf16 da convertire in locale (Mage-Flow, Qwen-Image)
    sys.argv.remove("--anche-incerti")
    SCARICABILI.add("INCERTO")


def ora():
    return time.strftime("%F %T")


def sha256(percorso):
    h = hashlib.sha256()
    with open(percorso, "rb") as f:
        for pezzo in iter(lambda: f.read(8 << 20), b""):
            h.update(pezzo)
    return h.hexdigest()


def chiave_civitai():
    chiave = os.environ.get("CIVITAI_TOKEN", "")
    try:
        for riga in open(os.path.expanduser("~/.local/share/ai/.env"), encoding="utf-8"):
            if not chiave and riga.startswith("CIVITAI_TOKEN="):
                chiave = riga.split("=", 1)[1].strip().strip('"').strip("'")
    except FileNotFoundError:
        pass
    return chiave


def verificato(cartella, nome):
    try:
        return any(r.rstrip("\n").endswith("  " + nome) for r in open(os.path.join(cartella, ".sha256-verificati")))
    except FileNotFoundError:
        return False


def main():
    manifesto, gruppi = sys.argv[1], set(sys.argv[2:])
    righe = list(csv.DictReader(open(manifesto, encoding="utf-8"), delimiter="\t", quoting=csv.QUOTE_NONE))
    fatti = saltati = errori = 0
    for r in righe:
        if gruppi and r["gruppo"] not in gruppi:
            continue
        nome, cartella = r["nome_locale"], os.path.join(RADICE, r["cartella_locale"])
        if r["stato"] not in SCARICABILI:
            print(f"{ora()} NON SCARICO ({r['stato']}) {r['cartella_locale']}/{nome}", flush=True)
            saltati += 1
            continue
        os.makedirs(cartella, exist_ok=True)
        finale, parziale = os.path.join(cartella, nome), os.path.join(cartella, nome + ".parziale")
        if os.path.exists(finale) and verificato(cartella, nome):
            continue
        url = r["repo"] if r["repo"].startswith("http") else \
            f"https://huggingface.co/{r['repo']}/resolve/main/{r['percorso_nel_repo']}"
        print(f"{ora()} scarico {url} -> {r['cartella_locale']}/{nome}", flush=True)
        comando = ["curl", "-fsSL", "--retry", "5", "--retry-delay", "10", "-C", "-", "-o", parziale]
        intestazione = None
        if "civitai.com/" in url:
            chiave = chiave_civitai()
            if not chiave:
                print(f"{ora()} SALTO {nome}: manca CIVITAI_TOKEN (nel .env dello stack)", flush=True)
                saltati += 1
                continue
            fd, intestazione = tempfile.mkstemp(prefix="civitai-")   # 0600
            with os.fdopen(fd, "w") as f:
                f.write(f"Authorization: Bearer {chiave}\n")
            comando += ["-H", "@" + intestazione]
        try:
            esito = subprocess.run(comando + [url])
        finally:
            if intestazione:
                os.unlink(intestazione)
        if esito.returncode != 0:
            print(f"{ora()} ERRORE curl {esito.returncode}: {nome}", flush=True)
            errori += 1
            continue
        atteso, byte = r["sha256"].strip(), r["byte"].strip()
        reale = sha256(parziale)
        if atteso and reale != atteso:
            print(f"{ora()} DIVERSO {nome}: atteso {atteso}, reale {reale} (lasciato come .parziale)", flush=True)
            errori += 1
            continue
        if not atteso and byte and os.path.getsize(parziale) != int(byte):
            print(f"{ora()} DIMENSIONE DIVERSA {nome}: attesi {byte} byte, reali {os.path.getsize(parziale)}", flush=True)
            errori += 1
            continue
        os.replace(parziale, finale)
        with open(os.path.join(cartella, ".sha256-verificati"), "a") as f:
            f.write(f"{reale}  {nome}\n")
        print(f"{ora()} OK {nome} {reale}" + ("" if atteso else " (sha256 non dichiarato: controllata solo la dimensione)"), flush=True)
        fatti += 1
    print(f"{ora()} FINE: {fatti} scaricati, {saltati} non scaricabili, {errori} errori", flush=True)
    sys.exit(1 if errori else 0)


if __name__ == "__main__":
    main()
