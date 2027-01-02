"""Testi nelle lingue: common/languages/<lingua>.json = {sezione: {chiave: testo}}. La lingua la sceglie il valore LINGUA della macchina.

Nei sorgenti un testo è una costante che contiene soltanto il suo segno:
  "⟦sezione.chiave⟧"                       testo fisso, graffe comprese
  f"⟦sezione.chiave|nome=espressione|…⟧"   testo con {name}: le espressioni restano nel codice, i testi no
  ⟦#nome⟧                                 i dati di common/languages/nome.<lingua>.json, come costante di Python
  ⟦!sezione.chiave⟧                       in mezzo a una pagina HTML o a uno script della pagina: il testo così com'è, senza virgolette
Il costruttore mette il testo al posto del segno: gli script installati non leggono file di lingua."""
import json
import os
import pprint
import re

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "common", "languages")
START = re.compile(r'(f?)"⟦([a-z0-9_]+)\.([a-z0-9_]+)')
RAW = re.compile(r"⟦!([a-z0-9_]+)\.([a-z0-9_]+)⟧")
DATA = re.compile(r"⟦#([a-z0-9_]+)⟧")
FIELD = re.compile(r"\{\{|\}\}|\{([a-z_][a-z0-9_]*)\}")


def notice(key, **fields):
    """un messaggio del costruttore o delle prove (sezione «prove»), nella lingua di TESTS_LANGUAGE o della prima macchina"""
    folder = os.path.join(os.path.dirname(os.path.dirname(HERE)), "machines")
    language = os.environ.get("TESTS_LANGUAGE") or json.load(open(os.path.join(folder, sorted(f for f in os.listdir(folder) if f.endswith(".json"))[0]), encoding="utf-8"))["values"]["LANGUAGE"]
    return json.load(open(os.path.join(HERE, f"{language}.json"), encoding="utf-8"))["tests"][key].format(**fields)


def read(language):
    p = os.path.join(HERE, f"{language}.json")
    if not os.path.exists(p):
        raise SystemExit(notice("unknown_language", language=language))
    return json.load(open(p, encoding="utf-8"))


def data(t, language):
    """i dati al posto dei segni ⟦#nome⟧"""
    read_data = lambda m: json.load(open(os.path.join(HERE, f"{m.group(1)}.{language}.json"), encoding="utf-8"))
    return DATA.sub(lambda m: pprint.pformat(read_data(m), width=150, sort_dicts=False), t)


def fields(text):
    return {m.group(1) for m in FIELD.finditer(text) if m.group(1)}


def _pieces(t, i):
    """da i (dopo la chiave) fino alla ⟧ che chiude: le espressioni, che possono contenere altri segni, e la posizione dopo la virgoletta"""
    level, from_, pieces = 1, i, []
    while level:
        if i >= len(t):
            raise ValueError(notice("open_marker"))
        if t[i] == "⟦":
            level += 1
        elif t[i] == "⟧":
            level -= 1
        elif level == 1 and re.match(r"\|[a-z_][a-z0-9_]*=", t[i:i + 40]) and i > from_:
            pieces.append(t[from_:i])
            from_ = i
        i += 1
    if i - 1 > from_:
        pieces.append(t[from_:i - 1])
    if t[i:i + 1] != '"':
        raise ValueError(notice("whole_marker"))
    return dict(p[1:].split("=", 1) for p in pieces), i + 1


def _constant(text, values):
    """il testo come costante di Python. Le virgolette non si ripetono dentro le espressioni, che vale anche prima di Python 3.12"""
    if not values:
        return '"' + text.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'
    inside = "".join(values.values())
    v = next((q for q in ('"', "'", '"""', "'''") if q not in inside and not (len(q) == 3 and inside.endswith(q[0]))), None)
    if v is None or "\\" in inside:
        raise ValueError(notice("expression", expression=inside[:80]))
    fixed = lambda s: s.replace("\\", "\\\\").replace(v[0], "\\" + v[0]).replace("\n", "\\n")
    outside, p = [], 0
    for m in FIELD.finditer(text):
        outside += [fixed(text[p:m.start()]), m.group(0) if not m.group(1) else "{" + (" " if values[m.group(1)][0] == "{" else "") + values[m.group(1)] + "}"]
        p = m.end()
    return "f" + v + "".join(outside) + fixed(text[p:]) + v


def translate(t, texts, name="", used=None):
    """il sorgente con i testi al posto dei segni"""
    outside, p = [], 0
    while m := START.search(t, p):
        outside.append(t[p:m.start()])
        section, key = m.group(2), m.group(3)
        try:
            expressions, p = _pieces(t, m.end())
            text = texts[section][key]
            if expressions and fields(text) != set(expressions):
                raise ValueError(notice("different_fields", text=sorted(fields(text)), code_=sorted(expressions)))
            outside.append(_constant(text, {k: translate(x, texts, name, used) for k, x in expressions.items()}))
        except KeyError:
            raise SystemExit(notice("text_missing", name=name, text=f"{section}.{key}")) from None
        except ValueError as e:
            raise SystemExit(f"{name}: {section}.{key}: {e}") from None
        if used is not None:
            used.add((section, key))
    outside.append(t[p:])

    def raw(m):
        text = texts.get(m.group(1), {}).get(m.group(2))
        if text is None or not name.endswith(".txt") and re.search("[\"`]", text):
            raise SystemExit(notice("text_missing" if text is None else "no_quotes", name=name, text=f"{m.group(1)}.{m.group(2)}"))
        if used is not None:
            used.add((m.group(1), m.group(2)))
        return text
    return RAW.sub(raw, "".join(outside))
