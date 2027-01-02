#!/usr/bin/env python3
"""Confronta l'uscita di build.py con i file in uso, senza toccarli. Solo lettura.

Uso: python3 compare.py MACCHINA CARTELLA_IN_USO [--show]
CARTELLA_IN_USO contiene gli stessi percorsi dell'uscita (owui/…, monitor/…). I file che là non ci sono si elencano.
Per i .py il confronto è sul codice (AST, docstring comprese, commenti esclusi); per gli altri è sul testo.
Esiti: identico = stesso testo; stesso codice = cambiano solo i commenti; solo testi = cambiano
descrizioni che nessun modello legge (docstring interne, spiegazione delle valvole); DIVERSO = cambia qualcosa (--show per vedere)."""
import ast
import difflib
import os
import re
import sys

import build
from languages import notice


def code_(t, without_texts=False):
    """Il codice senza commenti. senza_testi: anche senza i testi che nessun modello legge, cioè docstring di moduli che non sono
    strumenti, di classi e di metodi privati, e «description» delle valvole."""
    try:
        a = ast.parse(re.sub(r"@([A-Z_]+)@", r"_\1_", re.sub(r"^@[A-Z_]+@$", "", t, flags=re.M)))
    except SyntaxError:
        return None
    for n in ast.walk(a) if without_texts else ():
        if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            d = ast.get_docstring(n)
            private = n.name.startswith("_") if hasattr(n, "name") and not isinstance(n, ast.ClassDef) else True
            level0 = isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n in a.body
            if d and (private or level0) and not (isinstance(n, ast.Module) and "\nversion:" in d):
                n.body = n.body[1:] or [ast.Pass()]
        elif isinstance(n, ast.Call) and getattr(n.func, "id", "") == "Field":
            n.keywords = [k for k in n.keywords if k.arg != "description"]
    return ast.unparse(a)


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) < 2:
        raise SystemExit(__doc__)
    count = {}
    for dest, new in build.generate(a[0]).items():
        p = os.path.join(a[1], dest)
        x = y = None
        if not os.path.exists(p):
            outcome = notice("cfr_missing")
        else:
            old = open(p, encoding="utf-8").read()
            if old == new:
                outcome = notice("cfr_identical")
            else:
                x, y = (code_(old), code_(new)) if ".py" in dest else (None, None)
                outcome = notice("cfr_code") if x is not None and x == y else notice("cfr_different")
                if outcome == notice("cfr_different") and x is not None and y is not None:
                    x, y = code_(old, True), code_(new, True)
                    outcome = notice("cfr_texts") if x == y else notice("cfr_different")
                if x is None or y is None:
                    x, y = old, new
        count[outcome] = count.get(outcome, 0) + 1
        lines = [r for r in difflib.unified_diff(x.split("\n"), y.split("\n"), n=0, lineterm="") if r[:3] not in ("---", "+++")] if outcome == notice("cfr_different") else []
        print(f"{outcome:14} {dest}" + (f"  ({sum(r[0] in '+-' for r in lines)} " + notice("cfr_lines") + ")" if lines else ""))
        if "--show" in a:
            print("\n".join("    " + r[:240] for r in lines))
    print(count)
