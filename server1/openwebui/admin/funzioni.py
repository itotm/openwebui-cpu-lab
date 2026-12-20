#!/usr/bin/env python3
"""Open WebUI functions (filters and action).

- **🧰 Auto tools** (auto_strumenti.py.modello): toggle in the + menu, on by default (defaultFilterIds in modelli.py).
  Before the answer Gemma 4 E4B reads the message and switches on the tools it needs, Images included; they stay on for
  the whole chat.
- The toggles of sito.INTERRUTTORI in the + menu, off by default: 🪄 Retouch, 🔤 Lettering, 📄 Documents, 🌐 Web; **Images** has
  no toggle of its own and follows the Image button of the chat. The other tools are switched on from + → Tools. Filters
  that are no longer in sito.INTERRUTTORI are deleted.
- The **current time** filter (global, always on, invisible): appends the current time at the end of the last user
  message. The date is in the system prompt ({{CURRENT_DATE}}, changes once a day); the time is not, because it would
  change the beginning of the prompt at every message and llama-server would re-read the whole conversation.
- The **Translator** filter (filtro_traduzione.py, global, only for the hy-mt* entries): sends only the last message, inside
  the official Hy-MT3 prompt. The other filters skip those entries.
- The **Export files** action (button under every answer): generates esporta.py from esporta.py.modello with the
  shared part of documenti.py, then installs it.
The ⏱ Timings filter is installed separately by installa_tempi.py.

Usage: python3 funzioni.py   (creates or updates everything; safe to re-run)"""
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sito
from owui import api

QUI = sito.OWUI
MACCHINA = sito.MACCHINA   # id della connessione Machine (owui/strumenti.py la crea)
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

FILTRO = '''"""
title: {nome}
description: {descr}
version: 0.2.0
icon_url: {icona}
"""

# Acceso nella chat, aggiunge {cosa} alla richiesta e una riga al prompt di sistema.
# Con NATIVO l'interruttore non ha un suo pulsante: segue quello di Open WebUI con quel nome, che arriva nella richiesta

from pydantic import BaseModel, Field

STRUMENTI = {strumenti!r}
MACCHINA = {macchina!r}
RIGA = {riga!r}
NATIVO = {nativo!r}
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
        return body
'''

ORA = '''"""
title: Current time
description: Adds the current time at the end of the user's last message (the date is in the system prompt).
version: 0.2.0
"""


from datetime import datetime

from pydantic import BaseModel, Field


class Filter:
    class Valves(BaseModel):
        priority: int = Field(default=100)

    def __init__(self):
        self.valves = self.Valves()

    async def inlet(self, body: dict) -> dict:
        if str(body.get("model") or "").startswith(("hy-mt", "traduzioni")):
            return body
        messaggi = body.get("messages") or []
        ultimo = next((m for m in reversed(messaggi) if m.get("role") == "user"), None)
        if ultimo is None:
            return body
        # Testo esplicito: con un semplice "[time 11:45]" i modelli lo prendevano per parte della richiesta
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
    installa(fid, nome, codice, descr)

for f in api("GET", "/api/v1/functions/list"):
    if (f["id"].startswith("attiva_") and f["id"] not in INTERRUTTORI) or f["id"] in sito.FUNZIONI_TOLTE:
        api("DELETE", f"/api/v1/functions/id/{f['id']}/delete")
        print(f"{f['id']}: cancellata")

installa("ora_corrente", "Current time", ORA, "Adds the current time to the user's last message")
installa("traduzione_hy_mt", "Translator", open(f"{QUI}/filtro_traduzione.py").read(),
         "Prepares the request for the Hy-MT translator (target language from the first words, else Italian or English)")

auto = open(f"{QUI}/auto_strumenti.py.modello").read()
auto = auto.replace("@ICONA@", ICONE["🧰"]).replace("@RIGA@", repr(INTERRUTTORI["attiva_scritte"][5]))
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

# Resta acceso il pulsante «Run» dei blocchi di codice (ENABLE_CODE_EXECUTION, Python nel browser).
c = api("GET", "/api/v1/configs/code_execution")
if c.get("ENABLE_CODE_INTERPRETER"):
    c["ENABLE_CODE_INTERPRETER"] = False
    api("POST", "/api/v1/configs/code_execution", c)
print("code interpreter: spento")
