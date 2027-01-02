#!/usr/bin/env python3
"""⟦alias.docstring⟧"""
import os
import re
import sys

import yaml

import image_catalog as v


def alias_of(entry):
    """i nomi con cui il menu Image e gli strumenti chiamano una voce: il suo, quelli dei suoi stili e quelli aggiunti a mano"""
    names = [] if entry in v.NOT_IN_MENU else [v.menu_alias(entry), v.menu_alias(entry, True)]
    names += [v.menu_alias(x[2], c) for x in v.STYLES if x[0] == entry for c in (False, True)] + list(v.EXTRA_ALIASES.get(entry, []))
    return list(dict.fromkeys(names))


def rewrite(text, catalog_only=False):
    """(configurazione con gli alias del catalogo, voci cambiate); gli altri nomi che c'erano restano, per le chat salvate, se non solo_catalogo"""
    lines, changed, of = text.split("\n"), [], {a: k for k in v.IMAGES for a in alias_of(k)}
    for entry in v.IMAGES:
        try:
            i = lines.index(f"  {entry}:")
        except ValueError:
            continue
        end_ = next((n for n in range(i + 1, len(lines)) if re.match(r" {0,2}\S", lines[n])), len(lines))
        new = [f'      - "{a}"' for a in alias_of(entry)]
        a = next((n for n in range(i + 1, end_) if re.match(r"    aliases:", lines[n])), None)
        if a is None:
            a = b = i + 1
        else:
            b = next((n for n in range(a + 1, end_) if not re.match(r"      *(?:- |#)", lines[n])), end_)
        before = lines[a:b]
        if not catalog_only:
            present_ = [m.group(1) for r in before if (m := re.match(r'      - "(.*)"$', r))]
            new = [f'      - "{x}"' for x in [*present_, *(y for y in alias_of(entry) if y not in present_)] if of.get(x, entry) == entry]
        lines[a:b] = ["    aliases:", *new] if new else []
        if before != lines[a:a + len(new) + bool(new)]:
            changed.append(entry)
    new_text = "\n".join(lines)
    seen = {}
    for k, x in yaml.safe_load(new_text)["models"].items():
        for a in x.get("aliases") or []:
            if seen.setdefault(a, k) != k:
                raise SystemExit(f"⟦alias.double|alias=a|before=seen[a]|after=k⟧")
    return new_text, changed


if __name__ == "__main__":
    file = [a for a in sys.argv[1:] if not a.startswith("-")]
    p = file[0] if file else os.path.expanduser("@@LLAMA_CONFIG@@")
    new, changed = rewrite(open(p, encoding="utf-8").read(), "--catalog-only" in sys.argv)
    print(f"⟦alias.outcome|file=p|n=len(changed)⟧")
    if "--apply" in sys.argv and changed:
        open(p, "w", encoding="utf-8").write(new)
