"""Le due lingue: stessi testi, tutti usati, nessun italiano nell'uscita inglese, uscita uguale a quella salvata. Senza rete."""
import collections
import io
import json
import os
import re
import tokenize

from base import LINGUE, MACCHINE, QUI, RADICE, codice, costanti, costruisci, esito, legge, lingue, testo, uscita

PAROLA = re.compile(r"[a-zàèéìòù]{3,}")
SIGLA = re.compile(r"(?=.*[_./:=\-\d])[\w.:/=|*+@%~-]*|@?_[A-Z_]+_@?\n?")   # nomi di file, voci, percorsi, segni
COMMENTO = re.compile(r"(?m)(?:^|\s)#\s.*$|(?:^|\s)//\s.*$|<!--.*?-->|/\*.*?\*/|^\s*\"\"\"[^\"]*\"\"\"")


def _foglie(x, via=""):
    if isinstance(x, dict):
        for k, v in x.items():
            yield from _foglie(v, f"{via}.{k}")
    elif isinstance(x, list):
        for i, v in enumerate(x):
            yield from _foglie(v, f"{via}[{i}]")
    else:
        yield via, x


def _forma(x):
    return {k: _forma(v) for k, v in x.items()} if isinstance(x, dict) else type(x).__name__


def _parole(t):
    return set(PAROLA.findall(re.sub(r"\{[a-z_0-9]*\}", " ", t).lower()))


def _commenti(t):
    try:
        return " ".join(x.string for x in tokenize.generate_tokens(io.StringIO(codice(t)).readline) if x.type == tokenize.COMMENT)
    except (tokenize.TokenError, SyntaxError, IndentationError):
        return ""


def prova(macchine):
    testi = {n: lingue.leggi(n) for n in LINGUE}
    stili = {n: json.load(open(os.path.join(lingue.QUI, f"stili.{n}.json"), encoding="utf-8")) for n in LINGUE}
    a, b = (testi[n] for n in LINGUE)

    guasti = [f"{s}.{k}" for s in a.keys() | b.keys() for k in a.get(s, {}).keys() ^ b.get(s, {}).keys()]
    guasti += [f"{s}.{k}: {sorted(lingue.campi(a[s][k]))} / {sorted(lingue.campi(b[s][k]))}" for s in a for k in a[s]
               if k in b.get(s, {}) and lingue.campi(a[s][k]) != lingue.campi(b[s][k])]
    guasti += [f"{n}: {s}.{k}" for n in LINGUE for s in testi[n] for k, v in testi[n][s].items() if not isinstance(v, str)]
    esito(not guasti, "stesse_chiavi", guasti, n=sum(map(len, a.values())))
    # nome_di_prima: il nome che uno stile aveva nelle chat salvate, un fatto della lingua in cui si è scritto
    senza = {n: {k: {c: x for c, x in v.items() if c != "nome_di_prima"} for k, v in stili[n].items()} for n in LINGUE}
    esito(_forma(senza["it"]) == _forma(senza["en"]), "stessi_stili", n=sum(1 for _ in _foglie(stili["it"])))

    usate = set()
    comune = os.path.join(RADICE, "comune")   # tutti i sorgenti: qui può esserci una macchina sola, a cui manca qualche strumento
    for p in (os.path.join(d, f) for d, _, ff in os.walk(comune) for f in ff if "__pycache__" not in d and os.path.join(comune, "lingue") not in d):
        with open(p, "rb") as f:
            dati = f.read()
        if b"\0" not in dati:
            lingue.traduci(dati.decode("utf-8"), a, os.path.relpath(p, comune), usate)
    prove = "".join(open(p, encoding="utf-8").read() for d in (QUI, RADICE) for p in (os.path.join(d, f) for f in os.listdir(d)) if p.endswith(".py"))
    usate |= {("prove", k) for k in a["prove"] if f'"{k}"' in prove}
    fermi = sorted(f"{s}.{k}" for s in a for k in a[s] if (s, k) not in usate)
    esito(not fermi, "chiavi_usate", fermi)

    guasti = []
    for n in LINGUE:
        for s in testi[n]:
            for k, v in testi[n][s].items():
                if re.search(r"\\[bswd]|\(\?[:i]", v):
                    try:
                        re.compile(v if v.count("(") - v.count("\\(") >= v.count(")") - v.count("\\)") else "(?:" + v)   # un pezzo che chiude un gruppo
                    except re.error as e:
                        guasti.append(f"{n}: {s}.{k}: {e}")
    esito(not guasti, "regole_scritte_bene", guasti)

    # italiano nell'uscita inglese: parole che stanno nei testi italiani o nei commenti dei sorgenti e in nessun testo inglese
    italiane = _parole(" ".join(str(v) for _, v in [*_foglie(a), *_foglie(stili["it"])]))
    for m in macchine:
        for f, t in uscita(m, "it").items():
            if ".py" in f:
                italiane |= _parole(_commenti(t))
    ecc = legge("eccezioni.json")
    solo = [v for via, v in _foglie(b) if via[1:] not in ecc["altre_lingue"]]
    elenchi = {v for via, v in _foglie(b) if via[1:] in ecc["altre_lingue"]}
    inglesi = _parole(" ".join([*solo, *(str(v) for _, v in _foglie(stili["en"]))])) | set(ecc["parole_inglesi"])
    italiane -= inglesi
    guasti, visti = [], set()
    for m in macchine:
        for f, t in uscita(m, "en").items():
            nome = os.path.basename(f)
            if ".py" not in nome or nome == "remix_acestep.py":
                continue
            for riga, s, chiave in costanti(t):
                if chiave or SIGLA.fullmatch(s) or s in elenchi:
                    continue
                trovate = _parole(COMMENTO.sub(" ", s)) & italiane
                if not trovate or (nome, s) in visti:
                    continue
                visti.add((nome, s))
                # un testo corto si dichiara intero; di una pagina o di un modello di codice si dichiarano le parole (classi, nomi)
                bene = s in ecc["restano_uguali"].get(nome, []) if len(s) <= 120 else trovate <= set(ecc["parole_nelle_pagine"].get(nome, []))
                if not bene:
                    guasti.append(f"{nome}:{riga}: {sorted(trovate)[:4]} {s[:100]!r}")
    esito(not guasti, "niente_italiano", guasti, n=len(visti))

    # italiano scritto per errore dentro en.json: parole uguali a quelle del testo gemello e usate in nessun altro testo inglese
    quante = collections.Counter(x for via, v in _foglie(b) for x in _parole(v))
    guasti = [f"{s}.{k}: {sorted(x)}" for s in b if s not in ecc["sezioni_miste"] for k in b[s]
              if (x := {y for y in _parole(a[s][k]) & _parole(b[s][k]) if quante[y] == 1} - set(ecc["nei_due_testi"]))]
    esito(not guasti, "gemelli_diversi", guasti)

    for m in macchine:
        cartella = os.path.join(RADICE, "uscita", m)
        if not os.path.isdir(cartella):
            print("--  " + testo("uscita_manca", macchina=m))
            continue
        ora, diversi = uscita(m, MACCHINE[m]["valori"]["LINGUA"]), []
        for f, t in ora.items():
            p = os.path.join(cartella, f)
            if not os.path.exists(p) or open(p, encoding="utf-8").read() != t:
                diversi.append(f)
        in_piu = [os.path.relpath(os.path.join(d, f), cartella) for d, _, ff in os.walk(cartella) for f in ff if "__pycache__" not in d]
        diversi += [f"{f} (+)" for f in in_piu if f not in ora]
        esito(not diversi, "uscita_uguale", diversi, macchina=m, n=len(ora))
