"""Parti comuni delle prove: esiti, testi nella lingua scelta, caricamento degli script costruiti."""
import ast
import json
import os
import re
import sys
import types

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import build  # noqa: E402
import languages  # noqa: E402

LANGUAGES = ("it", "en")
MACHINES = build.machines()
_OUTPUTS, tally = {}, {"well": 0, "bad": 0}


text = languages.notice


def outcome(well, key, details=(), **fields):
    """una riga per prova; i dettagli (elenco) solo se è andata male"""
    tally["well" if well else "bad"] += 1
    print(("ok  " if well else "NO  ") + text(key, **fields) + ("" if well else "".join(f"\n      {d}" for d in list(details)[:25])), flush=True)
    return bool(well)


def skip(that):
    print("--  " + text("skipped", that=that))


def output(machine, language, values=None):
    """{percorso: testo} di una macchina in una lingua, costruita una volta sola"""
    if values is not None:
        return build.generate(machine, values, language)
    if (machine, language) not in _OUTPUTS:
        _OUTPUTS[machine, language] = build.generate(machine, language=language)
    return _OUTPUTS[machine, language]


def of_file(machine, language, name):
    return next(t for f, t in output(machine, language).items() if os.path.basename(f) == name)


def code_(t):
    """un modello (.py.modello) con i suoi segni @NOME@ resi nomi, perché si possa leggere come Python"""
    return re.sub(r"@([A-Z_]+)@", r"_\1_", re.sub(r"^@[A-Z_]+@$", "", t, flags=re.M))


def load(t, name):
    """lo script come modulo, come lo carica Open WebUI"""
    m = types.ModuleType(name)
    m.__file__ = name
    sys.modules[name] = m
    exec(compile(t, name, "exec"), m.__dict__)
    return m


def auto_functions(t):
    """le funzioni di Auto tools senza la classe, che vuole Open WebUI"""
    body = re.sub(r"@[A-Z_]+@", '""', t[t.index("import "):t.index("class Filter:")])
    m = types.ModuleType("auto")
    exec("import re, json, os, time\n" + re.sub(r"^(?:from|import) (?!re\b|json|os|time).*$", "", body, flags=re.M), m.__dict__)
    return m


def constants(t):
    """(riga, testo, è un codice?) delle stringhe di uno script che non sono docstring, indici o chiavi"""
    tree = ast.parse(code_(t))
    skip, parent = set(), {}
    for n in ast.walk(tree):
        if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and n.body and isinstance(n.body[0], ast.Expr):
            skip.add(id(n.body[0].value))
        for c in ast.iter_child_nodes(n):
            parent[id(c)] = n
    for n in ast.walk(tree):
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in skip:
            p = parent[id(n)]
            key = isinstance(p, (ast.Subscript, ast.Compare)) or isinstance(p, ast.Dict) and any(n is k for k in p.keys) or (
                isinstance(p, ast.Call) and isinstance(p.func, ast.Attribute) and p.func.attr in ("get", "pop", "setdefault") and p.args and n is p.args[0])
            yield n.lineno, n.value, key


def reads(name):
    return json.load(open(os.path.join(HERE, name), encoding="utf-8"))
