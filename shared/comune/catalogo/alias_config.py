#!/usr/bin/env python3
"""⟦alias.docstring⟧"""
import os
import re
import sys

import yaml

import catalogo_immagini as v


def alias_di(voce):
    """i nomi con cui il menu Image e gli strumenti chiamano una voce: il suo, quelli dei suoi stili e quelli aggiunti a mano"""
    nomi = [] if voce in v.NEL_MENU_NO else [v.menu_alias(voce), v.menu_alias(voce, True)]
    nomi += [v.menu_alias(x[2], c) for x in v.STILI if x[0] == voce for c in (False, True)] + list(v.ALIAS_IN_PIU.get(voce, []))
    return list(dict.fromkeys(nomi))


def riscrivi(testo, solo_catalogo=False):
    """(configurazione con gli alias del catalogo, voci cambiate); gli altri nomi che c'erano restano, per le chat salvate, se non solo_catalogo"""
    righe, cambiate, di = testo.split("\n"), [], {a: k for k in v.IMMAGINI for a in alias_di(k)}
    for voce in v.IMMAGINI:
        try:
            i = righe.index(f"  {voce}:")
        except ValueError:
            continue
        fine = next((n for n in range(i + 1, len(righe)) if re.match(r" {0,2}\S", righe[n])), len(righe))
        nuovi = [f'      - "{a}"' for a in alias_di(voce)]
        a = next((n for n in range(i + 1, fine) if re.match(r"    aliases:", righe[n])), None)
        if a is None:
            a = b = i + 1
        else:
            b = next((n for n in range(a + 1, fine) if not re.match(r"      *(?:- |#)", righe[n])), fine)
        prima = righe[a:b]
        if not solo_catalogo:
            ci_sono = [m.group(1) for r in prima if (m := re.match(r'      - "(.*)"$', r))]
            nuovi = [f'      - "{x}"' for x in [*ci_sono, *(y for y in alias_di(voce) if y not in ci_sono)] if di.get(x, voce) == voce]
        righe[a:b] = ["    aliases:", *nuovi] if nuovi else []
        if prima != righe[a:a + len(nuovi) + bool(nuovi)]:
            cambiate.append(voce)
    nuovo = "\n".join(righe)
    visti = {}
    for k, x in yaml.safe_load(nuovo)["models"].items():
        for a in x.get("aliases") or []:
            if visti.setdefault(a, k) != k:
                raise SystemExit(f"⟦alias.doppio|alias=a|prima=visti[a]|dopo=k⟧")
    return nuovo, cambiate


if __name__ == "__main__":
    file = [a for a in sys.argv[1:] if not a.startswith("-")]
    p = file[0] if file else os.path.expanduser("@@CONFIG_LLAMA@@")
    nuovo, cambiate = riscrivi(open(p, encoding="utf-8").read(), "--solo-catalogo" in sys.argv)
    print(f"⟦alias.esito|file=p|n=len(cambiate)⟧")
    if "--apply" in sys.argv and cambiate:
        open(p, "w", encoding="utf-8").write(nuovo)
