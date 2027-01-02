"""Le due lingue: stessi testi, tutti usati, nessun italiano nell'uscita inglese, uscita uguale a quella salvata. Senza rete."""
import collections
import io
import json
import os
import re
import tokenize

from base import LANGUAGES, MACHINES, HERE, ROOT, code_, constants, build, outcome, reads, languages, text, output

WORD = re.compile(r"[a-zàèéìòù]{3,}")
SIGIL = re.compile(r"(?=.*[_./:=\-\d])[\w.:/=|*+@%~-]*|@?_[A-Z_]+_@?\n?")   # nomi di file, voci, percorsi, segni
ITALIAN = re.compile(r"(?i)\b(?:il|lo|la|gli|le|di|del|della|dei|che|non|per|un|una|con|nel|nella|si|se|da|dal|al|alla|è|sono|come)\b")
COMMENT = re.compile(r"(?m)(?:^|\s)#\s.*$|(?:^|\s)//\s.*$|<!--.*?-->|/\*.*?\*/|^\s*\"\"\"[^\"]*\"\"\"")


def _leaves(x, away=""):
    if isinstance(x, dict):
        for k, v in x.items():
            yield from _leaves(v, f"{away}.{k}")
    elif isinstance(x, list):
        for i, v in enumerate(x):
            yield from _leaves(v, f"{away}[{i}]")
    else:
        yield away, x


def _shape(x):
    return {k: _shape(v) for k, v in x.items()} if isinstance(x, dict) else type(x).__name__


def _words(t):
    return set(WORD.findall(re.sub(r"\{[a-z_0-9]*\}", " ", t).lower()))


def _comments(t):
    try:
        return " ".join(x.string for x in tokenize.generate_tokens(io.StringIO(code_(t)).readline) if x.type == tokenize.COMMENT and ITALIAN.search(x.string))   # i sorgenti più nuovi sono commentati in inglese
    except (tokenize.TokenError, SyntaxError, IndentationError):
        return ""


def test(machines):
    texts = {n: languages.read(n) for n in LANGUAGES}
    styles = {n: json.load(open(os.path.join(languages.HERE, f"styles.{n}.json"), encoding="utf-8")) for n in LANGUAGES}
    a, b = (texts[n] for n in LANGUAGES)

    faults = [f"{s}.{k}" for s in a.keys() | b.keys() for k in a.get(s, {}).keys() ^ b.get(s, {}).keys()]
    faults += [f"{s}.{k}: {sorted(languages.fields(a[s][k]))} / {sorted(languages.fields(b[s][k]))}" for s in a for k in a[s]
               if k in b.get(s, {}) and languages.fields(a[s][k]) != languages.fields(b[s][k])]
    faults += [f"{n}: {s}.{k}" for n in LANGUAGES for s in texts[n] for k, v in texts[n][s].items() if not isinstance(v, str)]
    outcome(not faults, "same_keys", faults, n=sum(map(len, a.values())))
    # nome_di_prima: il nome che uno stile aveva nelle chat salvate, un fatto della lingua in cui si è scritto
    without = {n: {k: {c: x for c, x in v.items() if c != "earlier_name"} for k, v in styles[n].items()} for n in LANGUAGES}
    outcome(_shape(without["it"]) == _shape(without["en"]), "same_styles", n=sum(1 for _ in _leaves(styles["it"])))

    used = set()
    common = os.path.join(ROOT, "common")   # tutti i sorgenti: qui può esserci una macchina sola, a cui manca qualche strumento
    for p in (os.path.join(d, f) for d, _, ff in os.walk(common) for f in ff if "__pycache__" not in d and os.path.join(common, "languages") not in d):
        with open(p, "rb") as f:
            data = f.read()
        if b"\0" not in data:
            languages.translate(data.decode("utf-8"), a, os.path.relpath(p, common), used)
    tests = "".join(open(p, encoding="utf-8").read() for d in (HERE, ROOT) for p in (os.path.join(d, f) for f in os.listdir(d)) if p.endswith(".py"))
    used |= {("tests", k) for k in a["tests"] if f'"{k}"' in tests}
    stopped = sorted(f"{s}.{k}" for s in a for k in a[s] if (s, k) not in used)
    outcome(not stopped, "used_keys", stopped)

    faults = []
    for n in LANGUAGES:
        for s in texts[n]:
            for k, v in texts[n][s].items():
                if re.search(r"\\[bswd]|\(\?[:i]", v):
                    try:
                        re.compile(v if v.count("(") - v.count("\\(") >= v.count(")") - v.count("\\)") else "(?:" + v)   # un pezzo che chiude un gruppo
                    except re.error as e:
                        faults.append(f"{n}: {s}.{k}: {e}")
    outcome(not faults, "well_formed_rules", faults)

    # italiano nell'uscita inglese: parole che stanno nei testi italiani o nei commenti dei sorgenti e in nessun testo inglese
    italian = _words(" ".join(str(v) for _, v in [*_leaves(a), *_leaves(styles["it"])]))
    for m in machines:
        for f, t in output(m, "it").items():
            if ".py" in f:
                italian |= _words(_comments(t))
    ecc = reads("exceptions.json")
    only = [v for away, v in _leaves(b) if away[1:] not in ecc["other_languages"]]
    lists = {v for away, v in _leaves(b) if away[1:] in ecc["other_languages"]}
    english = _words(" ".join([*only, *(str(v) for _, v in _leaves(styles["en"]))])) | set(ecc["english_words"])
    italian -= english
    faults, seen = [], set()
    for m in machines:
        for f, t in output(m, "en").items():
            name = os.path.basename(f)
            if ".py" not in name or name == "remix_acestep.py":
                continue
            for line, s, key in constants(t):
                if key or SIGIL.fullmatch(s) or s in lists:
                    continue
                found = _words(COMMENT.sub(" ", s)) & italian
                if not found or (name, s) in seen:
                    continue
                seen.add((name, s))
                # un testo corto si dichiara intero; di una pagina o di un modello di codice si dichiarano le parole (classi, nomi)
                well = s in ecc["stay_the_same"].get(name, []) if len(s) <= 120 else found <= set(ecc["words_on_pages"].get(name, []))
                if not well:
                    faults.append(f"{name}:{line}: {sorted(found)[:4]} {s[:100]!r}")
    outcome(not faults, "no_italian", faults, n=len(seen))

    # italiano scritto per errore dentro en.json: parole uguali a quelle del testo gemello e usate in nessun altro testo inglese
    count = collections.Counter(x for away, v in _leaves(b) for x in _words(v))
    faults = [f"{s}.{k}: {sorted(x)}" for s in b if s not in ecc["mixed_sections"] for k in b[s]
              if (x := {y for y in _words(a[s][k]) & _words(b[s][k]) if count[y] == 1} - set(ecc["in_both_texts"]))]
    outcome(not faults, "different_twins", faults)

    for m in machines:
        folder = os.path.join(ROOT, "output", m)
        if not os.path.isdir(folder):
            print("--  " + text("missing_output", machine=m))
            continue
        now, different = output(m, MACHINES[m]["values"]["LANGUAGE"]), []
        for f, t in now.items():
            p = os.path.join(folder, f)
            if not os.path.exists(p) or open(p, encoding="utf-8").read() != t:
                different.append(f)
        in_more = [os.path.relpath(os.path.join(d, f), folder) for d, _, ff in os.walk(folder) for f in ff if "__pycache__" not in d]
        different += [f"{f} (+)" for f in in_more if f not in now]
        outcome(not different, "same_output", different, machine=m, n=len(now))
