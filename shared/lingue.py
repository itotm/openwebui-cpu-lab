"""Testi nelle lingue: comune/lingue/<lingua>.json = {sezione: {chiave: testo}}. La lingua la sceglie il valore LINGUA della macchina.

Nei sorgenti un testo è una costante che contiene soltanto il suo segno:
  "⟦sezione.chiave⟧"                       testo fisso, graffe comprese
  f"⟦sezione.chiave|nome=espressione|…⟧"   testo con {nome}: le espressioni restano nel codice, i testi no
  ⟦#nome⟧                                 i dati di comune/lingue/nome.<lingua>.json, come costante di Python
  ⟦!sezione.chiave⟧                       in mezzo a una pagina HTML o a uno script della pagina: il testo così com'è, senza virgolette
Il costruttore mette il testo al posto del segno: gli script installati non leggono file di lingua."""
import json
import os
import pprint
import re

QUI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "comune", "lingue")
INIZIO = re.compile(r'(f?)"⟦([a-z0-9_]+)\.([a-z0-9_]+)')
CRUDO = re.compile(r"⟦!([a-z0-9_]+)\.([a-z0-9_]+)⟧")
DATI = re.compile(r"⟦#([a-z0-9_]+)⟧")
CAMPO = re.compile(r"\{\{|\}\}|\{([a-z_][a-z0-9_]*)\}")


def avviso(chiave, **campi):
    """un messaggio del costruttore o delle prove (sezione «prove»), nella lingua di PROVE_LINGUA o della prima macchina"""
    cartella = os.path.join(os.path.dirname(os.path.dirname(QUI)), "macchine")
    lingua = os.environ.get("PROVE_LINGUA") or json.load(open(os.path.join(cartella, sorted(f for f in os.listdir(cartella) if f.endswith(".json"))[0]), encoding="utf-8"))["valori"]["LINGUA"]
    return json.load(open(os.path.join(QUI, f"{lingua}.json"), encoding="utf-8"))["prove"][chiave].format(**campi)


def leggi(lingua):
    p = os.path.join(QUI, f"{lingua}.json")
    if not os.path.exists(p):
        raise SystemExit(avviso("lingua_sconosciuta", lingua=lingua))
    return json.load(open(p, encoding="utf-8"))


def dati(t, lingua):
    """i dati al posto dei segni ⟦#nome⟧"""
    leggi_dati = lambda m: json.load(open(os.path.join(QUI, f"{m.group(1)}.{lingua}.json"), encoding="utf-8"))
    return DATI.sub(lambda m: pprint.pformat(leggi_dati(m), width=150, sort_dicts=False), t)


def campi(testo):
    return {m.group(1) for m in CAMPO.finditer(testo) if m.group(1)}


def _pezzi(t, i):
    """da i (dopo la chiave) fino alla ⟧ che chiude: le espressioni, che possono contenere altri segni, e la posizione dopo la virgoletta"""
    livello, da, pezzi = 1, i, []
    while livello:
        if i >= len(t):
            raise ValueError(avviso("segno_aperto"))
        if t[i] == "⟦":
            livello += 1
        elif t[i] == "⟧":
            livello -= 1
        elif livello == 1 and re.match(r"\|[a-z_][a-z0-9_]*=", t[i:i + 40]) and i > da:
            pezzi.append(t[da:i])
            da = i
        i += 1
    if i - 1 > da:
        pezzi.append(t[da:i - 1])
    if t[i:i + 1] != '"':
        raise ValueError(avviso("segno_intero"))
    return dict(p[1:].split("=", 1) for p in pezzi), i + 1


def _costante(testo, valori):
    """il testo come costante di Python. Le virgolette non si ripetono dentro le espressioni, che vale anche prima di Python 3.12"""
    if not valori:
        return '"' + testo.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'
    dentro = "".join(valori.values())
    v = next((q for q in ('"', "'", '"""', "'''") if q not in dentro and not (len(q) == 3 and dentro.endswith(q[0]))), None)
    if v is None or "\\" in dentro:
        raise ValueError(avviso("espressione", espressione=dentro[:80]))
    fisso = lambda s: s.replace("\\", "\\\\").replace(v[0], "\\" + v[0]).replace("\n", "\\n")
    fuori, p = [], 0
    for m in CAMPO.finditer(testo):
        fuori += [fisso(testo[p:m.start()]), m.group(0) if not m.group(1) else "{" + (" " if valori[m.group(1)][0] == "{" else "") + valori[m.group(1)] + "}"]
        p = m.end()
    return "f" + v + "".join(fuori) + fisso(testo[p:]) + v


def traduci(t, testi, nome="", usate=None):
    """il sorgente con i testi al posto dei segni"""
    fuori, p = [], 0
    while m := INIZIO.search(t, p):
        fuori.append(t[p:m.start()])
        sezione, chiave = m.group(2), m.group(3)
        try:
            espressioni, p = _pezzi(t, m.end())
            testo = testi[sezione][chiave]
            if espressioni and campi(testo) != set(espressioni):
                raise ValueError(avviso("campi_diversi", testo=sorted(campi(testo)), codice=sorted(espressioni)))
            fuori.append(_costante(testo, {k: traduci(x, testi, nome, usate) for k, x in espressioni.items()}))
        except KeyError:
            raise SystemExit(avviso("manca_il_testo", nome=nome, testo=f"{sezione}.{chiave}")) from None
        except ValueError as e:
            raise SystemExit(f"{nome}: {sezione}.{chiave}: {e}") from None
        if usate is not None:
            usate.add((sezione, chiave))
    fuori.append(t[p:])

    def crudo(m):
        testo = testi.get(m.group(1), {}).get(m.group(2))
        if testo is None or not nome.endswith(".txt") and re.search("[\"`]", testo):
            raise SystemExit(avviso("manca_il_testo" if testo is None else "niente_virgolette", nome=nome, testo=f"{m.group(1)}.{m.group(2)}"))
        if usate is not None:
            usate.add((m.group(1), m.group(2)))
        return testo
    return CRUDO.sub(crudo, "".join(fuori))
