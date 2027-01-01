"""Gli script costruiti, nelle due lingue: si compilano, sono uguali fra le macchine, si caricano, riconoscono i messaggi. Senza modelli."""
import ast
import asyncio
import json
import os
import re
import subprocess
import sys
import tempfile
import types
import unittest.mock

from base import LINGUE, MACCHINE, carica, codice, costruisci, esito, file_di, funzioni_auto, legge, lingue, uscita

ATTESE = {"video_sdcpp.py": ["generate_video"], "visi_photomaker.py": ["generate_image_with_face"], "documenti.py": None, "web.py": None, "libri.py": None,
          "suoni_stable_audio.py": ["genera_suono"], "musica_acestep.py": ["genera_canzone"], "remix_acestep.py": ["rifai_canzone", "separa_tracce"],
          "openwebui-tool-immagini_sdcpp.py": ["edit_image", "expand_image", "fix_faces", "generate_image", "image_to_svg", "image_with_text",
                                               "remove_background", "upscale_image"]}
SOLO_DOVE_CI_SONO = ("guide/guida.py", "guide/guida_strumenti.py", "strumenti/video_sdcpp.py", "strumenti/visi_photomaker.py", "servizi/volti.py", "servizi/convertitore.py")   # strumenti che una macchina può non avere
DA_PROVARE = {"immagini": "openwebui-tool-immagini_sdcpp.py", "musica": "musica_acestep.py", "suoni": "suoni_stable_audio.py", "traduzione": "filtro_traduzione.py"}


def _pubbliche(m):
    t = m.Tools()
    t.valves.model_dump()
    if hasattr(t, "UserValves"):
        t.UserValves().model_dump()
        t.UserValves.model_json_schema()
    return sorted(n for n in dir(t) if not n.startswith("_") and callable(getattr(t, n)) and not isinstance(getattr(t, n), type))


def _compila(m, lingua):
    u, guasti = uscita(m, lingua), []
    for f, t in u.items():
        if re.search(r"^\s*#\[\[|@@[A-Z0-9_]+@@|⟦|⟧", t, re.M):
            guasti.append(f"{f}: @@ / ⟦⟧")
        try:
            if ".py" in f:
                ast.parse(codice(t))
            elif f.endswith(".json"):
                json.loads(t)
        except (SyntaxError, ValueError) as e:
            guasti.append(f"{f}: {e}")
    esito(not guasti, "compilati", guasti, macchina=m, lingua=lingua, n=len(u))


def _un_solo_codice(m):
    mio = {str(s): f for f, s in MACCHINE[m]["file"].items()}
    for n, altra in MACCHINE.items():
        if n == m:
            continue
        suoi, coi_suoi = uscita(n, "it"), uscita(m, "it", altra["valori"])
        comuni = [(mio[str(s)], f) for f, s in altra["file"].items() if str(s) in mio]
        diversi = [a for a, b in comuni if coi_suoi[a] != suoi[b]]
        manca = set(map(str, MACCHINE[m]["file"].values())) ^ set(map(str, altra["file"].values()))
        esito(not diversi and manca <= set(SOLO_DOVE_CI_SONO), "un_solo_codice", diversi + sorted(manca), macchina=m, altra=n, n=len(comuni))


def _strumenti(m, lingua):
    guasti, moduli = [], {}
    for f, t in uscita(m, lingua).items():
        b = os.path.basename(f)
        if b in ATTESE:
            try:
                moduli[b] = carica(t, f"prova_{lingua}_" + re.sub(r"\W", "_", b))
                p = _pubbliche(moduli[b])
                if p != (ATTESE[b] or p) or not p:
                    guasti.append(f"{b}: {p}")
            except Exception as e:  # noqa: BLE001
                guasti.append(f"{b}: {type(e).__name__}: {str(e)[:300]}")
    esito(not guasti, "strumenti_caricati", guasti, macchina=m, lingua=lingua, n=len(moduli))
    return moduli


def _uguale(c, r):
    if "indice" in c:
        r = r[c["indice"]]
    if "verso" in c:
        return bool(r) and ((r[0] > r[1]) if c["verso"] == "largo" else (r[0] < r[1]))
    if "contiene" in c:
        return c["contiene"] in str(r)
    return (list(r) if isinstance(r, tuple) else r) == c["atteso"]


def _casi(m, lingua, moduli):
    for gruppo, funzioni in legge("casi.json").items():
        modulo = funzioni_auto(file_di(m, lingua, "auto_strumenti.py.modello")) if gruppo == "auto_strumenti" else \
            moduli.get(DA_PROVARE[gruppo]) or carica(file_di(m, lingua, DA_PROVARE[gruppo]), f"prova_{lingua}_{gruppo}")
        guasti, n = [], 0
        for nome, casi in funzioni.items():
            for c in casi:
                for frase in c[lingua]:
                    con = [frase if x == "@" else [frase] if x == ["@"] else x for x in c["con"]]
                    n += 1
                    for caso in (0.0, 0.999):   # qualche scelta è a sorte: la risposta deve essere giusta comunque vada
                        with unittest.mock.patch("random.random", lambda caso=caso: caso):
                            r = getattr(modulo, nome)(*con)
                        if not _uguale(c, r):
                            guasti.append(f"{nome}({frase!r}) = {r!r}")
                            break
        esito(not guasti, "riconoscimento", guasti, gruppo=gruppo, lingua=lingua, n=n)


def _formato(m, lingua, modulo):
    """generate_image fino alla richiesta di disegno: formato e grandezza insieme, e le preferenze dell'utente che vincono"""
    class Finto(modulo.Tools):
        async def _scegli(self, *a):
            return "FLUX.3 klein", None, ""

        async def _crea(self, modifica, prompt, size, *a, **k):
            bozza = modulo._BOZZA.get()   # in bozza la grandezza la decide il modello di immagini
            visto.append((modulo._dimensioni(size) or modulo._proporzione(size), None if bozza else modulo._livello_dimensione(size), bozza))
            return "{}"

    alto = next(x for x in modulo._OPZIONI_FORMATO if "9:16" in x)
    bozza = next(x for x in modulo._OPZIONI_DIMENSIONE if modulo._livello_dimensione(x) == "bozza")
    casi = (("9:16", "draft", {}, ((9, 16), None, True)), ("16:9", "large", {}, ((16, 9), "grande", False)), ("", "1536x1024", {}, ((1536, 1024), None, False)),
            ("", "", {}, (None, None, False)), ("16:9", "large", {"formato": alto}, ((9, 16), "grande", False)), ("16:9", "large", {"dimensione": bozza}, ((16, 9), None, True)))
    guasti = []
    for forma, misura, preferenze, atteso in casi:
        visto = []
        messaggi = [{"role": "user", "content": {"it": "un gatto sul tetto", "en": "a cat on the roof"}[lingua]}]
        r = asyncio.run(Finto().generate_image("A red cat sitting on the roof of an old house", aspect_ratio=forma, size=misura, __user__={"id": "u", "valves": preferenze}, __messages__=messaggi))
        if visto != [atteso]:
            guasti.append(f"{forma!r} {misura!r} {preferenze}: {visto} {r}")
    esito(not guasti, "formato_e_grandezza", guasti, lingua=lingua, n=len(casi))


def _coda(m):
    """memoria 44: caricati chat 25, immagine 14 e aiutante 5, fermi; arriva un modello da 18"""
    t = file_di(m, "it", "coda.py")
    classe = next(n for n in ast.parse(t).body if isinstance(n, ast.ClassDef) and n.name == "Modelli")
    g = {"os": os}
    exec(compile(ast.Module([classe], []), "coda", "exec"), g)
    q = g["Modelli"]("")
    q.posti = {"chat": {"ram": 25}, "img": {"ram": 14}, "aiutante": {"ram": 5}, "nuovo": {"ram": 18}, "enorme": {"ram": 60}}
    q.pool, q.costo, q.leggeri = {"ram": 44}, {"chat": 10, "img": 5, "aiutante": 1}, {"aiutante"}
    tutti = ["chat", "img", "aiutante"]
    v = q.da_chiudere("nuovo", tutti, [])
    resta = 18 + sum(q.posti[x]["ram"] for x in tutti if x not in v)
    esito((resta <= 44 or not v) and q.da_chiudere("enorme", ["chat"], []) == [] and q.da_chiudere("nuovo", tutti, tutti) == [], "coda", [v, resta], macchina=m)


def _assenti(m, lingua):
    g = funzioni_auto(file_di(m, lingua, "auto_strumenti.py.modello"))
    via = set(MACCHINE[m]["valori"]["STRUMENTI_ASSENTI"])
    righe = {r[2:].split(":")[0] for r in g.ISTRUZIONI.split("\n") if r.startswith("- ")}
    esito(not any(set(x) & via for x in g.SCELTE.values()) and all((r in righe) == (r in g.SCELTE) for r in ("faces", "video")),
          "assenti", [righe, list(g.SCELTE)], macchina=m, lingua=lingua, n=len(via))


def _servizi(m, lingua):
    """il convertitore di Documents, lanciato come nel container, e il servizio volti: nomi predefiniti e errori sono nella lingua"""
    nomi, testi, guasti, n = {os.path.basename(f) for f in uscita(m, lingua)}, lingue.leggi(lingua), [], 0
    if "converti.py" in nomi:
        c = testi["convertitore"]
        serie = {"kind": "chart", "chart": {"x": [1, 2], "series": [{"values": [1]}]}}
        casi = (({"kind": "spreadsheet", "format": "csv", "sheets": [{"rows": [["a"], [1]]}, {"rows": [["b"]]}]},
                 [f"{c['titolo_foglio']}-{c['nome_foglio']}-{i}.csv" for i in (1, 2)]),
                ({"kind": "document", "format": "md", "markdown": "x"}, [c["titolo_documento"] + ".md"]),
                ({"kind": "document"}, c["testo_vuoto"]), ({"kind": "boh"}, c["kind"].format(kind="boh")),
                ({"kind": "chart", "chart": {"x": [1]}}, c["grafico_series"]), (serie, c["serie_lunga"].format(i=1, valori=1, x=2)),
                ({"kind": "export", "markdown": ""}, c["messaggio_vuoto"]))
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "converti.py")
            open(p, "w", encoding="utf-8").write(file_di(m, lingua, "converti.py"))
            for lavoro, atteso in casi:
                json.dump(lavoro, open(os.path.join(d, "lavoro.json"), "w"))
                r = subprocess.run([sys.executable, "-B", p, d], capture_output=True, text=True).stdout
                r = json.loads(r.split("RISULTATO ")[1]) if "RISULTATO " in r else {"error": r}
                avuto = r.get("error") or [f["name"] for f in r["files"]]
                n += 1
                if avuto != atteso:
                    guasti.append(f"{lavoro}: {avuto} / {atteso}")
    if "servizio_volti.py" in nomi:
        v = carica(file_di(m, lingua, "servizio_volti.py"), "servizio_volti")
        for richiesta, chiave in (({}, "manca_prompt"), ({"prompt": "a woman"}, "parola_img"), ({"prompt": "a woman img"}, "manca_foto")):
            async def corpo(r=richiesta):
                return r
            avuto = json.loads(asyncio.run(v.crea_lavoro(types.SimpleNamespace(json=corpo))).text)["error"]
            n += 1
            if avuto != testi["volti"][chiave]:
                guasti.append(f"{richiesta}: {avuto}")
    if n:
        esito(not guasti, "servizi_lingua", guasti, macchina=m, lingua=lingua, n=n)


def prova(macchine):
    for m in macchine:
        _un_solo_codice(m)
        _coda(m)
        for lingua in LINGUE:
            _compila(m, lingua)
            moduli = _strumenti(m, lingua)
            _assenti(m, lingua)
            _servizi(m, lingua)
            if m == macchine[0]:   # il codice è uno solo: i casi si provano una volta per lingua
                _casi(m, lingua, moduli)
                _formato(m, lingua, moduli["openwebui-tool-immagini_sdcpp.py"])
