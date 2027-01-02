#!/usr/bin/env python3
"""Funzioni di Open WebUI (filtri e azione).

- Un filtro **a interruttore** per ogni gruppo di strumenti, globale e attivo, spento di predefinito in ogni chat:
  si accende dal menu Integrazioni sotto la casella del messaggio e resta come icona accanto alla casella.
  Quando è acceso aggiunge i suoi strumenti alla richiesta (body["tool_ids"], o "machine_id" per il terminale) e una
  riga al prompt di sistema. Spento non costa niente: i modelli non hanno strumenti di serie (owui/models.py).
- Il filtro **🕒 ora** (globale, sempre attivo, invisibile): aggiunge l'ora corrente in fondo all'ultimo messaggio
  dell'utente. La data sta nel prompt di sistema ({{CURRENT_DATE}}, cambia una volta al giorno); l'ora no, perché
  cambierebbe l'inizio del prompt a ogni messaggio e llama-server dovrebbe rileggere tutta la conversazione.
- Il filtro **Translator** (translation_filter.py, globale, solo per le voci hy-mt*): prepara la richiesta
  di traduzione con il prompt ufficiale di Hy-MT3 e manda solo l'ultimo messaggio. L'ora non si aggiunge ai traduttori.
- Il filtro **🧰 Auto tools** (auto_tools.py.template, interruttore del menu +, acceso di serie con defaultFilterIds di
  models.py): Gemma 4 E4B accende gli strumenti che servono al messaggio; restano accesi per la chat.
- L'azione **📥 Export files** (pulsante sotto ogni risposta): genera owui/export.py da export.py.template con la
  parte comune di documents.py, poi la installa.

Uso: python3 functions.py          (crea o aggiorna tutto; rilanciarlo è innocuo)
"""
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import site_settings
from owui import api

HERE = site_settings.OWUI
MACHINE = site_settings.MACHINE   # id della connessione Machine (si crea dalle impostazioni di amministrazione)
SWITCHES = site_settings.SWITCHES


def icons(emoji):
    """Icone PNG da function_icons.json; quelle che mancano le genera /opt/documents/icons.py nel container strumenti."""
    f = f"{HERE}/function_icons.json"
    d = json.load(open(f)) if os.path.exists(f) else {}
    missing = [e for e in emoji if e not in d]
    if missing:
        r = subprocess.run([*site_settings.TOOL_IN_RUN, "python3", "/opt/documents/icons.py", *missing],
                           capture_output=True, text=True, check=True)
        d.update(json.loads(r.stdout))
        json.dump(d, open(f, "w"), ensure_ascii=False)
        print("⟦messages.new_icons⟧", " ".join(missing))
    return d


ICONS = icons([v[0] for v in SWITCHES.values()] + ["🧰"])

# quante etichette nei progetti: il numero detto dall'utente, di più se ne chiede tante, se no a caso a ogni messaggio
LABELS = r'''
LABELS_MARK = "[Automatic note for Lettering"


def _labels_note(body, metadata):
    import math
    import random
    import re

    metadata = metadata if isinstance(metadata, dict) else {}
    if metadata.get("task"):
        return
    last = next((m for m in reversed(body.get("messages") or []) if m.get("role") == "user"), None)
    if last is None:
        return
    c = last.get("content")
    text = c if isinstance(c, str) else " ".join(str(p.get("text") or "") for p in c or [] if isinstance(p, dict))
    if LABELS_MARK in text:
        return
    case = random.Random(str(metadata.get("message_id") or "") or None)
    things = "⟦auto_words.labelled_things⟧"
    said = re.search(r"(?i)\b(\d{1,2})\s+(?:[^\W\d_]+\s+)?" + things, text)
    many = re.search("⟦auto_words.many⟧" + things, text)
    n = min(20, max(2, int(said.group(1)) if said else round(case.lognormvariate(math.log(6.8), 0.42))))
    if not said and many:
        n = case.randint(10, 14)
    elif not said and re.search("⟦auto_words.detailed⟧", text):
        n = max(n, 8)
    explained = min(n, 10) if said or many else min(n, case.randint(max(2, (n + 1) // 2), 10))
    brevi = n - explained
    note = (f"\n\n{LABELS_MARK}, not written by the user: only if you call image_with_text for a labelled project or drawing, "
            f"write {n} labels this time, "
            + (f"{explained} as 'english part | name | explanation' and {brevi} short, without explanation, like 'handle | Manico |': "
               "the name in the user's language is always there."
               if brevi else "each one 'english part | name | explanation'.")
            + " One label per line."
            + " Choose parts to match that number.]")
    if isinstance(c, str):
        last["content"] = c + note
    elif isinstance(c, list):
        texts = [p for p in c if isinstance(p, dict) and p.get("type") == "text"]
        if texts:
            texts[-1]["text"] = (texts[-1].get("text") or "") + note
        else:
            c.append({"type": "text", "text": note.strip()})
'''

FILTER = '''"""
title: {name}
description: {descr}
version: 0.2.0
icon_url: {icon}
"""

# Interruttore generato da owui/functions.py: non modificare qui.
# Acceso nella chat, aggiunge {what} alla richiesta e una riga al prompt di sistema.
# Con NATIVO l'interruttore non ha un suo pulsante: segue quello di Open WebUI con quel nome, che arriva nella richiesta
# in body["features"]. Con NATIVO = "sempre" (Images) non c'è interruttore: il filtro vale in ogni chat,
# tranne le richieste di servizio (titoli, tag) e i modelli di sola traduzione.

from pydantic import BaseModel, Field

TOOLS = {tools!r}
MACHINE = {machine!r}
LINE = {line!r}
NATIVE = {native!r}
@LABELS@
SEMPRE = NATIVE == "sempre"
EXCLUDED = tuple(@@TRANSLATORS@@)


class Filter:
    class Valves(BaseModel):
        priority: int = Field(default=0)

    def __init__(self):
        self.valves = self.Valves()
        if not NATIVE:
            self.toggle = True

    async def inlet(self, body: dict, __metadata__=None) -> dict:
        if SEMPRE:
            if (__metadata__ or {{}}).get("task") or str(body.get("model") or "").startswith(EXCLUDED):
                return body
        elif NATIVE and not (body.get("features") or {{}}).get(NATIVE):
            return body
        if TOOLS:
            ids = list(body.get("tool_ids") or [])
            body["tool_ids"] = ids + [t for t in TOOLS if t not in ids]
        if MACHINE and not body.get("machine_id"):
            body["machine_id"] = MACHINE
        if LINE:
            messages = body.setdefault("messages", [])
            if messages and messages[0].get("role") == "system" and isinstance(messages[0].get("content"), str):
                if LINE not in messages[0]["content"]:
                    messages[0]["content"] = messages[0]["content"].rstrip() + "\\n" + LINE
            else:
                messages.insert(0, {{"role": "system", "content": LINE}})
        if "_labels_note" in globals() and "lettering_sd_cpp" in TOOLS:   # quante etichette (ETICHETTE di functions.py)
            _labels_note(body, __metadata__)
        return body
'''

NOW = '''"""
title: Current time
description: Adds the current time at the end of the user's last message (the date is in the system prompt).
version: 0.3.0
"""

# Generato da owui/functions.py (non tocca i traduttori Hy-MT3). Globale e sempre attivo. L'ora va in fondo all'ultimo
# messaggio e non nel prompt di sistema, così l'inizio del prompt resta uguale e la cache di llama-server vale.

from datetime import datetime

from pydantic import BaseModel, Field

WITHOUT_TIME = ("hy-mt",)


class Filter:
    class Valves(BaseModel):
        priority: int = Field(default=100)

    def __init__(self):
        self.valves = self.Valves()

    async def inlet(self, body: dict) -> dict:
        if str(body.get("model") or "").startswith(WITHOUT_TIME):   # traduttori: il testo va tradotto così com'è
            return body
        messages = body.get("messages") or []
        last = next((m for m in reversed(messages) if m.get("role") == "user"), None)
        if last is None:
            return body
        # Testo esplicito: con un semplice "[time 11:45]" i modelli lo prendevano per parte della richiesta
        # (un'immagine "alle 11:45 del mattino", "l'utente ha scritto [time 10:55]").
        note = f"\\n\\n[Automatic note, not written by the user: the current time is {datetime.now().strftime('%H:%M')}]"
        c = last.get("content")
        if isinstance(c, str):
            last["content"] = c + note
        elif isinstance(c, list):
            texts = [p for p in c if isinstance(p, dict) and p.get("type") == "text"]
            if texts:
                texts[-1]["text"] = (texts[-1].get("text") or "") + note
            else:
                c.append({"type": "text", "text": note.strip()})
        return body
'''


def install(fid, name, content, descr, global_=True, valves=None):
    existing = {f["id"]: f for f in api("GET", "/api/v1/functions/list")}
    form = {"id": fid, "name": name, "content": content, "meta": {"description": descr, "manifest": {}}}
    if fid in existing:
        api("POST", f"/api/v1/functions/id/{fid}/update", form)
    else:
        api("POST", "/api/v1/functions/create", form)
    f = api("GET", f"/api/v1/functions/id/{fid}")
    if not f.get("is_active"):
        api("POST", f"/api/v1/functions/id/{fid}/toggle")
    if bool(f.get("is_global")) != global_:
        api("POST", f"/api/v1/functions/id/{fid}/toggle/global")
    if valves is not None:
        api("POST", f"/api/v1/functions/id/{fid}/valves/update", valves)
    f = api("GET", f"/api/v1/functions/id/{fid}")
    print(f"⟦messages.type_active_global|fid=fid|f=f['name']|f2=f['type']|f3=f['is_active']|f4=f['is_global']⟧")


# Nomi senza emoji: nel menu Integrazioni Open WebUI mette già l'icona accanto al nome.
for fid, (emoji, name, descr, tools, machine, line, *rest) in SWITCHES.items():
    native = rest[0] if rest else None
    what = ", ".join(tools) if tools else f"⟦messages.machine|machine=machine⟧"
    code_ = FILTER.format(name=name, descr=descr, icon=ICONS[emoji], what=what,
                           tools=tools, machine=machine, line=line, native=native)
    code_ = code_.replace("@LABELS@\n", LABELS if "lettering_sd_cpp" in tools else "")
    compile(code_, fid, "exec")
    install(fid, name, code_, descr)

# interruttori tolti da sito.INTERRUTTORI (e il filtro di Hy-MT2, sostituito da traduzione_hy_mt): si cancellano anche da Open WebUI
for f in api("GET", "/api/v1/functions/list"):
    if (f["id"].startswith("enable_") and f["id"] not in SWITCHES) or f["id"] in site_settings.REMOVED_FUNCTIONS:
        api("DELETE", f"/api/v1/functions/id/{f['id']}/delete")
        print(f"{f['id']}: ⟦!messages.cancellata⟧")

install("current_time", "Current time", NOW, "Adds the current time to the user's last message")
install("translation_hy_mt", "Translator", open(f"{HERE}/translation_filter.py").read(),
         "Prepares the request for the Hy-MT translator (target language from the first words, else ⟦!translator.otherwise⟧)")

# 🧰 Auto tools, filtro con interruttore acceso di serie
# (defaultFilterIds di models.py): Gemma 4 E4B sceglie gli strumenti che servono al messaggio. L'id non comincia con
# «enable_», altrimenti il ciclo qui sopra lo cancellerebbe.
auto = open(f"{HERE}/auto_tools.py.template").read()
auto = auto.replace("@ICON@", ICONS["🧰"]).replace("@LINE@", repr(SWITCHES["enable_lettering"][5]))
auto = auto.replace("@DOC_LINE@", repr(SWITCHES["enable_documents"][5]))   # riga di Documents
auto = auto.replace("@BOOKS_LINE@", repr(SWITCHES.get("enable_books", [""] * 6)[5]))   # riga di Books
auto = auto.replace("@LABELS@\n", LABELS)   # quante etichette nei progetti di Lettering
compile(auto, "auto_tools", "exec")
install("auto_tools", "Auto tools", auto, "Switches on the tools a message needs; they stay on for the whole chat")

documents = open(f"{HERE}/documents.py").read()
common = documents[documents.index("ICONS = {"):documents.index("class Tools:")]
action = open(f"{HERE}/export.py.template").read().replace("@COMMON@\n", common).replace("@ICON@", site_settings.EXPORT_ICON)
open(f"{HERE}/export.py", "w").write(action)
install("export_file", "Export files", action,
         "Saves this message's code blocks, diagrams and charts as files, plus Markdown and PDF",
         valves={"terminal_url": site_settings.TERMINAL_URL, "terminal_key": site_settings.TERMINAL_KEY,
                  "folder": site_settings.JOB_FOLDER, "pdf": True, "where": site_settings.WHERE, "home_host": site_settings.HOME_HOST})

# Code Interpreter di Open WebUI spento (prova): con gli strumenti integrati spenti sui modelli non
# riceve lo strumento execute_code e il modello scrive una finta chiamata nel testo. Al suo posto c'è 💻 Terminal.
# Resta acceso il pulsante «Run» dei blocchi di codice (ENABLE_CODE_EXECUTION, Python nel browser).
c = api("GET", "/api/v1/configs/code_execution")
if c.get("ENABLE_CODE_INTERPRETER"):
    c["ENABLE_CODE_INTERPRETER"] = False
    api("POST", "/api/v1/configs/code_execution", c)
print("⟦messages.code_interpreter_off⟧")
