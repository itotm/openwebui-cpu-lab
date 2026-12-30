#!/usr/bin/env python3
"""Funzioni di Open WebUI (filtri e azione).

- Un filtro **a interruttore** per ogni gruppo di strumenti, globale e attivo, spento di predefinito in ogni chat:
  si accende dal menu Integrazioni sotto la casella del messaggio e resta come icona accanto alla casella.
  Quando è acceso aggiunge i suoi strumenti alla richiesta (body["tool_ids"], o "machine_id" per il terminale) e una
  riga al prompt di sistema. Spento non costa niente: i modelli non hanno strumenti di serie (owui/modelli.py).
- Il filtro **🕒 ora** (globale, sempre attivo, invisibile): aggiunge l'ora corrente in fondo all'ultimo messaggio
  dell'utente. La data sta nel prompt di sistema ({{CURRENT_DATE}}, cambia una volta al giorno); l'ora no, perché
  cambierebbe l'inizio del prompt a ogni messaggio e llama-server dovrebbe rileggere tutta la conversazione.
- Il filtro **Translator** (filtro_traduzione.py, globale, solo per le voci hy-mt*): prepara la richiesta
  di traduzione con il prompt ufficiale di Hy-MT3 e manda solo l'ultimo messaggio. L'ora non si aggiunge ai traduttori.
- Il filtro **🧰 Auto tools** (auto_strumenti.py.modello, interruttore del menu +, acceso di serie con defaultFilterIds di
  modelli.py): Gemma 4 E4B accende gli strumenti che servono al messaggio; restano accesi per la chat.
- L'azione **📥 Export files** (pulsante sotto ogni risposta): genera owui/esporta.py da esporta.py.modello con la
  parte comune di documenti.py, poi la installa.

Uso: python3 funzioni.py          (crea o aggiorna tutto; rilanciarlo è innocuo)
"""
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sito
from owui import api

QUI = sito.OWUI
MACCHINA = sito.MACCHINA   # id della connessione Machine (si crea dalle impostazioni di amministrazione)
INTERRUTTORI = sito.INTERRUTTORI


def icone(emoji):
    """Icone PNG da icone_funzioni.json; quelle che mancano le genera /opt/documenti/icone.py nel container strumenti."""
    f = f"{QUI}/icone_funzioni.json"
    d = json.load(open(f)) if os.path.exists(f) else {}
    mancano = [e for e in emoji if e not in d]
    if mancano:
        r = subprocess.run([*sito.ESEGUI_IN_STRUMENTI, "python3", "/opt/documenti/icone.py", *mancano],
                           capture_output=True, text=True, check=True)
        d.update(json.loads(r.stdout))
        json.dump(d, open(f, "w"), ensure_ascii=False)
        print("icone nuove:", " ".join(mancano))
    return d


ICONE = icone([v[0] for v in INTERRUTTORI.values()] + ["🧰"])

# quante etichette nei progetti: il numero detto dall'utente, di più se ne chiede tante, se no a caso a ogni messaggio
ETICHETTE = r'''
SEGNO_ETICHETTE = "[Automatic note for Lettering"


def _nota_etichette(body, metadata):
    import math
    import random
    import re

    metadata = metadata if isinstance(metadata, dict) else {}
    if metadata.get("task"):
        return
    ultimo = next((m for m in reversed(body.get("messages") or []) if m.get("role") == "user"), None)
    if ultimo is None:
        return
    c = ultimo.get("content")
    testo = c if isinstance(c, str) else " ".join(str(p.get("text") or "") for p in c or [] if isinstance(p, dict))
    if SEGNO_ETICHETTE in testo:
        return
    caso = random.Random(str(metadata.get("message_id") or "") or None)
    cose = r"(?:etichett|descrizion|spiegazion|didascali|label|description|explanation|caption)"
    detto = re.search(r"(?i)\b(\d{1,2})\s+(?:[^\W\d_]+\s+)?" + cose, testo)
    tante = re.search(r"(?i)\b(?:tant[aeio]|tantissim[aeio]|molt[aeio]|moltissim[aeio]|un sacco di|pien[oa] di|many|lots of|plenty of)\s+(?:[^\W\d_]+\s+)?" + cose, testo)
    n = min(20, max(2, int(detto.group(1)) if detto else round(caso.lognormvariate(math.log(6.8), 0.42))))
    if not detto and tante:
        n = caso.randint(10, 14)
    elif not detto and re.search(r"(?i)\b(?:dettagliat|detailed)", testo):
        n = max(n, 8)
    spiegate = min(n, 10) if detto or tante else min(n, caso.randint(max(2, (n + 1) // 2), 10))
    brevi = n - spiegate
    nota = (f"\n\n{SEGNO_ETICHETTE}, not written by the user: only if you call image_with_text for a labelled project or drawing, "
            f"write {n} labels this time, "
            + (f"{spiegate} as 'english part | name | explanation' and {brevi} short, without explanation, like 'handle | Manico |': "
               "the name in the user's language is always there."
               if brevi else "each one 'english part | name | explanation'.")
            + " One label per line."
            + " Choose parts to match that number.]")
    if isinstance(c, str):
        ultimo["content"] = c + nota
    elif isinstance(c, list):
        testi = [p for p in c if isinstance(p, dict) and p.get("type") == "text"]
        if testi:
            testi[-1]["text"] = (testi[-1].get("text") or "") + nota
        else:
            c.append({"type": "text", "text": nota.strip()})
'''

FILTRO = '''"""
title: {nome}
description: {descr}
version: 0.2.0
icon_url: {icona}
"""

# Interruttore generato da owui/funzioni.py: non modificare qui.
# Acceso nella chat, aggiunge {cosa} alla richiesta e una riga al prompt di sistema.
# Con NATIVO l'interruttore non ha un suo pulsante: segue quello di Open WebUI con quel nome, che arriva nella richiesta
# in body["features"]. Con NATIVO = "sempre" (Images) non c'è interruttore: il filtro vale in ogni chat,
# tranne le richieste di servizio (titoli, tag) e i modelli di sola traduzione.

from pydantic import BaseModel, Field

STRUMENTI = {strumenti!r}
MACCHINA = {macchina!r}
RIGA = {riga!r}
NATIVO = {nativo!r}
@ETICHETTE@
SEMPRE = NATIVO == "sempre"
ESCLUSI = ("hy-mt", "traduzioni")


class Filter:
    class Valves(BaseModel):
        priority: int = Field(default=0)

    def __init__(self):
        self.valves = self.Valves()
        if not NATIVO:
            self.toggle = True

    async def inlet(self, body: dict, __metadata__=None) -> dict:
        if SEMPRE:
            if (__metadata__ or {{}}).get("task") or str(body.get("model") or "").startswith(ESCLUSI):
                return body
        elif NATIVO and not (body.get("features") or {{}}).get(NATIVO):
            return body
        if STRUMENTI:
            ids = list(body.get("tool_ids") or [])
            body["tool_ids"] = ids + [t for t in STRUMENTI if t not in ids]
        if MACCHINA and not body.get("machine_id"):
            body["machine_id"] = MACCHINA
        if RIGA:
            messaggi = body.setdefault("messages", [])
            if messaggi and messaggi[0].get("role") == "system" and isinstance(messaggi[0].get("content"), str):
                if RIGA not in messaggi[0]["content"]:
                    messaggi[0]["content"] = messaggi[0]["content"].rstrip() + "\\n" + RIGA
            else:
                messaggi.insert(0, {{"role": "system", "content": RIGA}})
        if "_nota_etichette" in globals() and "scritte_sd_cpp" in STRUMENTI:   # quante etichette (ETICHETTE di funzioni.py)
            _nota_etichette(body, __metadata__)
        return body
'''

ORA = '''"""
title: Current time
description: Adds the current time at the end of the user's last message (the date is in the system prompt).
version: 0.3.0
"""

# Generato da owui/funzioni.py (non tocca i traduttori Hy-MT3). Globale e sempre attivo. L'ora va in fondo all'ultimo
# messaggio e non nel prompt di sistema, così l'inizio del prompt resta uguale e la cache di llama-server vale.

from datetime import datetime

from pydantic import BaseModel, Field

SENZA_ORA = ("hy-mt",)


class Filter:
    class Valves(BaseModel):
        priority: int = Field(default=100)

    def __init__(self):
        self.valves = self.Valves()

    async def inlet(self, body: dict) -> dict:
        if str(body.get("model") or "").startswith(SENZA_ORA):   # traduttori: il testo va tradotto così com'è
            return body
        messaggi = body.get("messages") or []
        ultimo = next((m for m in reversed(messaggi) if m.get("role") == "user"), None)
        if ultimo is None:
            return body
        # Testo esplicito: con un semplice "[time 11:45]" i modelli lo prendevano per parte della richiesta
        # (un'immagine "alle 11:45 del mattino", "l'utente ha scritto [time 10:55]").
        nota = f"\\n\\n[Automatic note, not written by the user: the current time is {datetime.now().strftime('%H:%M')}]"
        c = ultimo.get("content")
        if isinstance(c, str):
            ultimo["content"] = c + nota
        elif isinstance(c, list):
            testi = [p for p in c if isinstance(p, dict) and p.get("type") == "text"]
            if testi:
                testi[-1]["text"] = (testi[-1].get("text") or "") + nota
            else:
                c.append({"type": "text", "text": nota.strip()})
        return body
'''


def installa(fid, nome, contenuto, descr, globale=True, valvole=None):
    esistenti = {f["id"]: f for f in api("GET", "/api/v1/functions/list")}
    form = {"id": fid, "name": nome, "content": contenuto, "meta": {"description": descr, "manifest": {}}}
    if fid in esistenti:
        api("POST", f"/api/v1/functions/id/{fid}/update", form)
    else:
        api("POST", "/api/v1/functions/create", form)
    f = api("GET", f"/api/v1/functions/id/{fid}")
    if not f.get("is_active"):
        api("POST", f"/api/v1/functions/id/{fid}/toggle")
    if bool(f.get("is_global")) != globale:
        api("POST", f"/api/v1/functions/id/{fid}/toggle/global")
    if valvole is not None:
        api("POST", f"/api/v1/functions/id/{fid}/valves/update", valvole)
    f = api("GET", f"/api/v1/functions/id/{fid}")
    print(f"{fid}: {f['name']} · tipo {f['type']} · attiva {f['is_active']} · globale {f['is_global']}")


# Nomi senza emoji: nel menu Integrazioni Open WebUI mette già l'icona accanto al nome.
for fid, (emoji, nome, descr, strumenti, macchina, riga, *resto) in INTERRUTTORI.items():
    nativo = resto[0] if resto else None
    cosa = ", ".join(strumenti) if strumenti else f"la Machine {macchina}"
    codice = FILTRO.format(nome=nome, descr=descr, icona=ICONE[emoji], cosa=cosa,
                           strumenti=strumenti, macchina=macchina, riga=riga, nativo=nativo)
    codice = codice.replace("@ETICHETTE@\n", ETICHETTE if "scritte_sd_cpp" in strumenti else "")
    compile(codice, fid, "exec")
    installa(fid, nome, codice, descr)

# interruttori tolti da sito.INTERRUTTORI (e il filtro di Hy-MT2, sostituito da traduzione_hy_mt): si cancellano anche da Open WebUI
for f in api("GET", "/api/v1/functions/list"):
    if (f["id"].startswith("attiva_") and f["id"] not in INTERRUTTORI) or f["id"] in sito.FUNZIONI_TOLTE:
        api("DELETE", f"/api/v1/functions/id/{f['id']}/delete")
        print(f"{f['id']}: cancellata")

installa("ora_corrente", "Current time", ORA, "Adds the current time to the user's last message")
installa("traduzione_hy_mt", "Translator", open(f"{QUI}/filtro_traduzione.py").read(),
         "Prepares the request for the Hy-MT translator (target language from the first words, else Italian or English)")

# 🧰 Auto tools, filtro con interruttore acceso di serie
# (defaultFilterIds di modelli.py): Gemma 4 E4B sceglie gli strumenti che servono al messaggio. L'id non comincia con
# «attiva_», altrimenti il ciclo qui sopra lo cancellerebbe.
auto = open(f"{QUI}/auto_strumenti.py.modello").read()
auto = auto.replace("@ICONA@", ICONE["🧰"]).replace("@RIGA@", repr(INTERRUTTORI["attiva_scritte"][5]))
auto = auto.replace("@RIGA_DOC@", repr(INTERRUTTORI["attiva_documenti"][5]))   # riga di Documents
auto = auto.replace("@RIGA_LIBRI@", repr(INTERRUTTORI.get("attiva_libri", [""] * 6)[5]))   # riga di Books
auto = auto.replace("@ETICHETTE@\n", ETICHETTE)   # quante etichette nei progetti di Lettering
compile(auto, "auto_strumenti", "exec")
installa("auto_strumenti", "Auto tools", auto, "Switches on the tools a message needs; they stay on for the whole chat")

documenti = open(f"{QUI}/documenti.py").read()
comune = documenti[documenti.index("ICONE = {"):documenti.index("class Tools:")]
azione = open(f"{QUI}/esporta.py.modello").read().replace("@COMUNE@\n", comune).replace("@ICONA@", sito.ICONA_ESPORTA)
open(f"{QUI}/esporta.py", "w").write(azione)
installa("esporta_file", "Export files", azione,
         "Saves this message's code blocks, diagrams and charts as files, plus Markdown and PDF",
         valvole={"terminal_url": sito.TERMINALE_URL, "terminal_key": sito.TERMINALE_CHIAVE,
                  "cartella": sito.CARTELLA_LAVORI, "pdf": True, "dove": sito.DOVE, "home_host": sito.HOME_HOST})

# Code Interpreter di Open WebUI spento (prova): con gli strumenti integrati spenti sui modelli non
# riceve lo strumento execute_code e il modello scrive una finta chiamata nel testo. Al suo posto c'è 💻 Terminal.
# Resta acceso il pulsante «Run» dei blocchi di codice (ENABLE_CODE_EXECUTION, Python nel browser).
c = api("GET", "/api/v1/configs/code_execution")
if c.get("ENABLE_CODE_INTERPRETER"):
    c["ENABLE_CODE_INTERPRETER"] = False
    api("POST", "/api/v1/configs/code_execution", c)
print("code interpreter: spento")
