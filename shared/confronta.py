#!/usr/bin/env python3
"""Confronta l'uscita di costruisci.py con i file in uso, senza toccarli. Solo lettura.

Uso: python3 confronta.py MACCHINA CARTELLA_IN_USO [--mostra]
CARTELLA_IN_USO contiene gli stessi percorsi dell'uscita (owui/…, monitor/…). I file che là non ci sono si elencano.
Per i .py il confronto è sul codice (AST, docstring comprese, commenti esclusi); per gli altri è sul testo.
Esiti: identico = stesso testo; stesso codice = cambiano solo i commenti; solo testi = cambiano
descrizioni che nessun modello legge (docstring interne, spiegazione delle valvole); DIVERSO = cambia qualcosa (--mostra per vedere)."""
import ast
import difflib
import os
import re
import sys

import costruisci
from lingue import avviso


def codice(t, senza_testi=False):
    """Il codice senza commenti. senza_testi: anche senza i testi che nessun modello legge, cioè docstring di moduli che non sono
    strumenti, di classi e di metodi privati, e «description» delle valvole."""
    try:
        a = ast.parse(re.sub(r"@([A-Z_]+)@", r"_\1_", re.sub(r"^@[A-Z_]+@$", "", t, flags=re.M)))
    except SyntaxError:
        return None
    for n in ast.walk(a) if senza_testi else ():
        if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            d = ast.get_docstring(n)
            privato = n.name.startswith("_") if hasattr(n, "name") and not isinstance(n, ast.ClassDef) else True
            livello0 = isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n in a.body
            if d and (privato or livello0) and not (isinstance(n, ast.Module) and "\nversion:" in d):
                n.body = n.body[1:] or [ast.Pass()]
        elif isinstance(n, ast.Call) and getattr(n.func, "id", "") == "Field":
            n.keywords = [k for k in n.keywords if k.arg != "description"]
    return ast.unparse(a)


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) < 2:
        raise SystemExit(__doc__)
    conta = {}
    for dest, nuovo in costruisci.genera(a[0]).items():
        p = os.path.join(a[1], dest)
        x = y = None
        if not os.path.exists(p):
            esito = avviso("cfr_manca")
        else:
            vecchio = open(p, encoding="utf-8").read()
            if vecchio == nuovo:
                esito = avviso("cfr_identico")
            else:
                x, y = (codice(vecchio), codice(nuovo)) if ".py" in dest else (None, None)
                esito = avviso("cfr_codice") if x is not None and x == y else avviso("cfr_diverso")
                if esito == avviso("cfr_diverso") and x is not None and y is not None:
                    x, y = codice(vecchio, True), codice(nuovo, True)
                    esito = avviso("cfr_testi") if x == y else avviso("cfr_diverso")
                if x is None or y is None:
                    x, y = vecchio, nuovo
        conta[esito] = conta.get(esito, 0) + 1
        righe = [r for r in difflib.unified_diff(x.split("\n"), y.split("\n"), n=0, lineterm="") if r[:3] not in ("---", "+++")] if esito == avviso("cfr_diverso") else []
        print(f"{esito:14} {dest}" + (f"  ({sum(r[0] in '+-' for r in righe)} " + avviso("cfr_righe") + ")" if righe else ""))
        if "--mostra" in a:
            print("\n".join("    " + r[:240] for r in righe))
    print(conta)
