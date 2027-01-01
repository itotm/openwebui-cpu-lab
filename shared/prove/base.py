"""Parti comuni delle prove: esiti, testi nella lingua scelta, caricamento degli script costruiti."""
import ast
import json
import os
import re
import sys
import types

sys.dont_write_bytecode = True
QUI = os.path.dirname(os.path.abspath(__file__))
RADICE = os.path.dirname(QUI)
sys.path.insert(0, RADICE)
import costruisci  # noqa: E402
import lingue  # noqa: E402

LINGUE = ("it", "en")
MACCHINE = costruisci.macchine()
_USCITE, conto = {}, {"bene": 0, "male": 0}


testo = lingue.avviso


def esito(bene, chiave, dettagli=(), **campi):
    """una riga per prova; i dettagli (elenco) solo se è andata male"""
    conto["bene" if bene else "male"] += 1
    print(("ok  " if bene else "NO  ") + testo(chiave, **campi) + ("" if bene else "".join(f"\n      {d}" for d in list(dettagli)[:25])), flush=True)
    return bool(bene)


def uscita(macchina, lingua, valori=None):
    """{percorso: testo} di una macchina in una lingua, costruita una volta sola"""
    if valori is not None:
        return costruisci.genera(macchina, valori, lingua)
    if (macchina, lingua) not in _USCITE:
        _USCITE[macchina, lingua] = costruisci.genera(macchina, lingua=lingua)
    return _USCITE[macchina, lingua]


def file_di(macchina, lingua, nome):
    return next(t for f, t in uscita(macchina, lingua).items() if os.path.basename(f) == nome)


def codice(t):
    """un modello (.py.modello) con i suoi segni @NOME@ resi nomi, perché si possa leggere come Python"""
    return re.sub(r"@([A-Z_]+)@", r"_\1_", re.sub(r"^@[A-Z_]+@$", "", t, flags=re.M))


def carica(t, nome):
    """lo script come modulo, come lo carica Open WebUI"""
    m = types.ModuleType(nome)
    m.__file__ = nome
    sys.modules[nome] = m
    exec(compile(t, nome, "exec"), m.__dict__)
    return m


def funzioni_auto(t):
    """le funzioni di Auto tools senza la classe, che vuole Open WebUI"""
    corpo = re.sub(r"@[A-Z_]+@", '""', t[t.index("import "):t.index("class Filter:")])
    m = types.ModuleType("auto")
    exec("import re, json, os, time\n" + re.sub(r"^(?:from|import) (?!re\b|json|os|time).*$", "", corpo, flags=re.M), m.__dict__)
    return m


def costanti(t):
    """(riga, testo, è un codice?) delle stringhe di uno script che non sono docstring, indici o chiavi"""
    albero = ast.parse(codice(t))
    salta, padre = set(), {}
    for n in ast.walk(albero):
        if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and n.body and isinstance(n.body[0], ast.Expr):
            salta.add(id(n.body[0].value))
        for c in ast.iter_child_nodes(n):
            padre[id(c)] = n
    for n in ast.walk(albero):
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in salta:
            p = padre[id(n)]
            chiave = isinstance(p, (ast.Subscript, ast.Compare)) or isinstance(p, ast.Dict) and any(n is k for k in p.keys) or (
                isinstance(p, ast.Call) and isinstance(p.func, ast.Attribute) and p.func.attr in ("get", "pop", "setdefault") and p.args and n is p.args[0])
            yield n.lineno, n.value, chiave


def legge(nome):
    return json.load(open(os.path.join(QUI, nome), encoding="utf-8"))
