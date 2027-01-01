#!/usr/bin/env python3
"""Versione unica: dai sorgenti di comune/ scrive i file di una macchina in uscita/<macchina>/. Non tocca niente altrove.

Uso: python3 costruisci.py MACCHINA [--in CARTELLA] [--lingua it|en]      (MACCHINA = un file di macchine/, senza .json)

Il codice è lo stesso per tutte le macchine: cambiano solo i valori di macchine/<macchina>.json.
  @@NOME@@        valore della macchina: un testo così com'è, il resto (numeri, elenchi, tabelle) come costante di Python
                  un valore {"it": …, "en": …} dà quello della lingua scelta
  #[[se remix]] / #[[altrimenti]] / #[[fine]]   (righe intere) l'unico blocco ammesso: Music e Remix sono due strumenti di Open WebUI
                  scritti dallo stesso sorgente, uguali su ogni macchina
Un blocco legato a una macchina, un valore che manca o che non si usa ferma tutto prima di scrivere: due comportamenti diversi in un
solo file sarebbero due script, non uno.
  ⟦sezione.chiave⟧   un testo di comune/lingue/<LINGUA>.json (lingue.py): LINGUA è un valore della macchina, "it" o "en";
                     vale anche nei percorsi dei sorgenti (lingue/stili.@@LINGUA@@.json)
"""
import json
import os
import re
import sys

import lingue

QUI = os.path.dirname(os.path.abspath(__file__))
SEGNO = re.compile(r"^\s*#\[\[(.+?)\]\]\s*$")
VALORE = re.compile(r"@@([A-Z0-9_]+)@@")


def riempi(testo, valori, parte=None, nome="", usati=None):
    righe, pila = [], []          # pila: [tieni?, già passato altrimenti?]
    for n, r in enumerate(testo.splitlines(keepends=True), 1):
        m = SEGNO.match(r)
        if not m:
            if all(p[0] for p in pila):
                righe.append(r)
        elif m.group(1) == "se remix":
            pila.append([parte == "remix", False])
        elif m.group(1) == "altrimenti" and pila and not pila[-1][1]:
            pila[-1] = [not pila[-1][0], True]
        elif m.group(1) == "fine" and pila:
            pila.pop()
        else:
            raise SystemExit(lingue.avviso("blocco_non_ammesso", dove=f"{nome}:{n}", blocco=r.strip()))
    if pila:
        raise SystemExit(lingue.avviso("blocco_aperto", nome=nome))

    def v(m):
        if m.group(1) not in valori:
            raise SystemExit(lingue.avviso("manca_il_valore", nome=nome, valore=f"@@{m.group(1)}@@"))
        if usati is not None:
            usati.add(m.group(1))
        x = valori[m.group(1)]
        return x if isinstance(x, str) else repr(x)
    return VALORE.sub(v, "".join(righe))


def macchine():
    return {f[:-5]: json.load(open(os.path.join(QUI, "macchine", f), encoding="utf-8"))
            for f in sorted(os.listdir(os.path.join(QUI, "macchine"))) if f.endswith(".json")}


def genera(macchina, valori=None, lingua=None):
    """{percorso di uscita: testo}. "file" della macchina: percorso di uscita -> sorgente in comune/, oppure [sorgente, "remix"].
    valori: quelli di un'altra macchina, per le prove. lingua: al posto di quella della macchina."""
    tutte = macchine()
    if macchina not in tutte:
        raise SystemExit(lingue.avviso("macchina_sconosciuta", macchina=macchina, elenco=", ".join(tutte)))
    chiavi = {n: set(m["valori"]) for n, m in tutte.items()}
    for n, c in chiavi.items():
        if c != chiavi[macchina]:
            raise SystemExit(lingue.avviso("valori_diversi", a=macchina, b=n, elenco=", ".join(sorted(c ^ chiavi[macchina]))))
    valori = valori or tutte[macchina]["valori"]
    lingua = lingua or valori["LINGUA"]
    valori = {k: v[lingua] if isinstance(v, dict) and v.keys() == {"it", "en"} else v for k, v in valori.items()}   # un testo che è anche della macchina
    testi = lingue.leggi(lingua)
    uscita, usati = {}, {"LINGUA"}
    for dest, src in tutte[macchina]["file"].items():
        src, parte = (src, None) if isinstance(src, str) else src
        src = src.replace("@@LINGUA@@", lingua)
        testo = open(os.path.join(QUI, "comune", src), encoding="utf-8").read()
        uscita[dest] = riempi(lingue.traduci(lingue.dati(testo, lingua), testi, src), valori, parte, src, usati)
    inutili = chiavi[macchina] - usati
    if inutili:
        raise SystemExit(lingue.avviso("valori_inutili", macchina=macchina, elenco=", ".join(sorted(inutili))))
    return uscita


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a or a[0].startswith("-"):
        raise SystemExit(__doc__)
    fuori = a[a.index("--in") + 1] if "--in" in a else os.path.join(QUI, "uscita", a[0])
    tutto = genera(a[0], lingua=a[a.index("--lingua") + 1] if "--lingua" in a else None)
    for dest, testo in tutto.items():
        p = os.path.join(fuori, dest)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(testo)
    print(lingue.avviso("costruiti", macchina=a[0], n=len(tutto), cartella=fuori))
