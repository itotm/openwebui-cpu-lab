#!/usr/bin/env python3
"""Versione unica: dai sorgenti di common/ scrive i file di una macchina in output/<macchina>/. Non tocca niente altrove.

Uso: python3 build.py MACCHINA [--in CARTELLA] [--language it|en]      (MACCHINA = un file di machines/, senza .json)

Il codice è lo stesso per tutte le macchine: cambiano solo i valori di machines/<macchina>.json.
  @@NOME@@        valore della macchina: un testo così com'è, il resto (numeri, elenchi, tabelle) come costante di Python
                  un valore {"it": …, "en": …} dà quello della lingua scelta
  #[[if remix]] / #[[else]] / #[[end]]   (righe intere) l'unico blocco ammesso: Music e Remix sono due strumenti di Open WebUI
                  scritti dallo stesso sorgente, uguali su ogni macchina
  #[[include tools/queue_placeholder.py]]   (riga intera) il testo di un altro sorgente di common/, messo qui quando si costruisce:
                  gli strumenti di Open WebUI devono essere file singoli, il codice che hanno uguale si scrive una volta
Un blocco legato a una macchina, un valore che manca o che non si usa ferma tutto prima di scrivere: due comportamenti diversi in un
solo file sarebbero due script, non uno.
  ⟦sezione.chiave⟧   un testo di common/languages/<LINGUA>.json (languages.py): LINGUA è un valore della macchina, "it" o "en";
                     vale anche nei percorsi dei sorgenti (languages/styles.@@LANGUAGE@@.json)
"""
import json
import os
import re
import sys

import languages

HERE = os.path.dirname(os.path.abspath(__file__))
MARK = re.compile(r"^\s*#\[\[(.+?)\]\]\s*$")
VALUE = re.compile(r"@@([A-Z0-9_]+)@@")
INCLUDE = re.compile(r"(?m)^#\[\[include (\S+)\]\]\n")


def include_sources(text):
    """Puts the shared sources in place of their #[[include path]] lines; an included file cannot include others."""
    def read(m):
        return open(os.path.join(HERE, "common", m.group(1)), encoding="utf-8").read()
    return INCLUDE.sub(read, text)


def fill_in(text, values, part=None, name="", used=None):
    lines, stack = [], []          # pila: [tieni?, già passato altrimenti?]
    for n, r in enumerate(text.splitlines(keepends=True), 1):
        m = MARK.match(r)
        if not m:
            if all(p[0] for p in stack):
                lines.append(r)
        elif m.group(1) == "if remix":
            stack.append([part == "remix", False])
        elif m.group(1) == "else" and stack and not stack[-1][1]:
            stack[-1] = [not stack[-1][0], True]
        elif m.group(1) == "end" and stack:
            stack.pop()
        else:
            raise SystemExit(languages.notice("block_not_allowed", where=f"{name}:{n}", block=r.strip()))
    if stack:
        raise SystemExit(languages.notice("open_block", name=name))

    def v(m):
        if m.group(1) not in values:
            raise SystemExit(languages.notice("value_missing", name=name, value=f"@@{m.group(1)}@@"))
        if used is not None:
            used.add(m.group(1))
        x = values[m.group(1)]
        return x if isinstance(x, str) else repr(x)
    return VALUE.sub(v, "".join(lines))


def machines():
    return {f[:-5]: json.load(open(os.path.join(HERE, "machines", f), encoding="utf-8"))
            for f in sorted(os.listdir(os.path.join(HERE, "machines"))) if f.endswith(".json")}


def generate(machine, values=None, language=None):
    """{percorso di uscita: testo}. "file" della macchina: percorso di uscita -> sorgente in common/, oppure [sorgente, "remix"].
    valori: quelli di un'altra macchina, per le prove. lingua: al posto di quella della macchina."""
    all_ = machines()
    if machine not in all_:
        raise SystemExit(languages.notice("unknown_machine", machine=machine, list_=", ".join(all_)))
    keys = {n: set(m["values"]) for n, m in all_.items()}
    for n, c in keys.items():
        if c != keys[machine]:
            raise SystemExit(languages.notice("different_values", a=machine, b=n, list_=", ".join(sorted(c ^ keys[machine]))))
    values = values or all_[machine]["values"]
    language = language or values["LANGUAGE"]
    values = {k: v[language] if isinstance(v, dict) and v.keys() == {"it", "en"} else v for k, v in values.items()}   # un testo che è anche della macchina
    texts = languages.read(language)
    output, used = {}, {"LANGUAGE"}
    for dest, src in all_[machine]["files"].items():
        src, part = (src, None) if isinstance(src, str) else src
        src = src.replace("@@LANGUAGE@@", language)
        text = include_sources(open(os.path.join(HERE, "common", src), encoding="utf-8").read())
        output[dest] = fill_in(languages.translate(languages.data(text, language), texts, src), values, part, src, used)
    unused = keys[machine] - used
    if unused:
        raise SystemExit(languages.notice("unused_values", machine=machine, list_=", ".join(sorted(unused))))
    return output


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a or a[0].startswith("-"):
        raise SystemExit(__doc__)
    outside = a[a.index("--in") + 1] if "--in" in a else os.path.join(HERE, "output", a[0])
    everything = generate(a[0], language=a[a.index("--language") + 1] if "--language" in a else None)
    for dest, text in everything.items():
        p = os.path.join(outside, dest)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(text)
    print(languages.notice("built", machine=a[0], n=len(everything), folder=outside))
