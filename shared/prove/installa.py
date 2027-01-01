"""L'installazione intera contro un Open WebUI finto, in una cartella temporanea: gli script veri, lanciati come sul server.

Ogni macchina in ogni lingua: si installa su un Open WebUI che ha già cose dell'utente, si controlla il risultato, si rilancia tutto e non deve
cambiare niente. Non tocca nessun server: indirizzi, chiavi e cartelle sono quelli finti."""
import concurrent.futures
import copy
import http.server
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import urllib.parse

from base import LINGUE, MACCHINE, RADICE, carica, esito, lingue, uscita

SCRIPT = ("alias_config.py", "strumenti_immagini.py", "lettering_controlla.py", "genera_loader.py", "connessioni.py", "strumenti.py", "funzioni.py", "modelli.py", "compiti.py",
          "voci_owui.py", "trascrizione_owui.py", "installa_tempi.py")
LLAMA = "http://llama.prova:8080"


class Finto(http.server.ThreadingHTTPServer):
    """quel tanto dell'API di Open WebUI che gli script usano, in memoria; una richiesta che non conosce è un errore"""
    daemon_threads = True

    def __init__(self, modelli):
        super().__init__(("127.0.0.1", 0), Richiesta)
        conn = {"id": "prima", "name": "x", "type": "openai", "url": LLAMA + "/v1", "key": "k", "config": {"enable": True, "size": "768x768", "model_ids": []}}
        self.ignote, self.scritture = [], 0
        self.s = {
            "tools": {"grafici": self.voce("grafici", "Charts"), "mio": self.voce("mio", "Mio")},
            "functions": {"attiva_vecchio": self.voce("attiva_vecchio", "Vecchio"), "mia": self.voce("mia", "Mia")},
            "valvole": {"web": {"max_results": 3}}, "models": {"sparito": {"id": "sparito"}},
            "configs/models": {"DEFAULT_PINNED_MODELS": "mio", "DEFAULT_MODEL_METADATA": {}, "DEFAULT_MODEL_PARAMS": {"temperature": 0.5}},
            "configs/machines": {"MACHINE_CONNECTIONS": []}, "configs/code_execution": {"ENABLE_CODE_INTERPRETER": True, "ENABLE_CODE_EXECUTION": True},
            "images/config": {"IMAGE_CONNECTIONS": [conn, {**copy.deepcopy(conn), "id": "altra", "name": "Altra", "url": "https://altrove.prova/v1"}]},
            "system_model/config": {"ENABLE_TITLE_GENERATION": True}, "retrieval/embedding": {}, "audio/config": {"tts": {}, "stt": {}}, "users/user/settings": {"ui": {"theme": "dark"}},
        }
        self.elenco = modelli
        threading.Thread(target=self.serve_forever, daemon=True).start()

    @staticmethod
    def voce(i, nome):
        return {"id": i, "name": nome, "content": "", "meta": {"manifest": {}}, "type": "filter", "is_active": False, "is_global": False, "specs": []}

    def stato(self):
        return json.dumps(self.s, sort_keys=True, ensure_ascii=False)


class Richiesta(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        self.fai("GET")

    def do_DELETE(self):
        self.fai("DELETE")

    def do_POST(self):
        self.fai("POST")

    def fai(self, metodo):
        corpo = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        via = urllib.parse.urlsplit(self.path).path.removeprefix("/api/v1/").strip("/")
        codice, r = (401, {}) if self.headers.get("Authorization") != "Bearer chiave-di-prova" else self.risposta(metodo, via, json.loads(corpo) if corpo else None)
        if codice != 200 and not (codice == 404 and via == "models/model/update"):
            self.server.ignote.append(f"{metodo} {self.path}: {codice}")
        dati = json.dumps(r).encode()
        self.send_response(codice)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(dati)))
        self.end_headers()
        self.wfile.write(dati)

    def risposta(self, metodo, via, corpo):
        s = self.server.s
        if via == "api/models":
            return 200, {"data": [{"id": m, **({"info": s["models"][m]} if m in s["models"] else {})} for m in self.server.elenco]}
        if via in ("tools", "functions", "functions/list"):
            return 200, [{k: v for k, v in x.items() if k != "content"} for x in s[via.split("/")[0]].values()]
        if via == "models/base":
            return 200, list(s["models"].values())
        if via == "audio/voices":
            return 200, {"voices": []}
        m = re.fullmatch(r"(tools|functions)/(?:create|id/(\w+)(?:/(.+))?)", via)
        if m:
            tipo, i, azione = m.group(1), m.group(2) or (corpo or {}).get("id"), m.group(3) or ("create" if via.endswith("create") else "")
            if azione == "create" and i in s[tipo] or azione != "create" and i not in s[tipo]:
                return 400, {}
            if azione in ("create", "update"):
                compile(corpo["content"], i, "exec")
                testa = dict(re.findall(r"^(\w+): (.*)$", corpo["content"].split('"""')[1], re.M))
                specs = [{"name": n} for n in re.findall(r"^    async def ([a-z]\w*)\(", corpo["content"].partition("\nclass Tools:")[2], re.M)]
                s[tipo][i] = {**s[tipo].get(i, self.server.voce(i, "")), **corpo, "meta": {**corpo["meta"], "manifest": testa}, "specs": specs}
            elif azione == "delete":
                s[tipo].pop(i)
                return 200, True
            elif azione == "toggle":
                s[tipo][i]["is_active"] ^= True
            elif azione == "toggle/global":
                s[tipo][i]["is_global"] ^= True
            elif azione == "valves":
                return 200, s["valvole"].get(i)
            elif azione == "valves/update":
                s["valvole"][i] = corpo
            return 200, s[tipo][i]
        if via.startswith("models/"):
            i = corpo["id"]
            if via == "models/model/delete":
                return 200, bool(s["models"].pop(i))
            if (via == "models/create") == (i in s["models"]):
                return 404 if via == "models/model/update" else 400, {}
            s["models"][i] = corpo
            return 200, corpo
        nome = re.sub(r"/update$", "", via)
        if nome in s and (metodo == "POST" or nome == via):
            if metodo == "POST":
                s[nome] = {**s[nome], **corpo}
            return 200, s[nome]
        return 404, {}


def _prepara(m, lingua, cartella):
    """scrive i file della macchina nella cartella, con i valori finti; (cartella di Open WebUI, server finto)"""
    c = lambda *x: os.path.join(cartella, *x)
    owui = c("owui")
    valori = {**MACCHINE[m]["valori"], "CARTELLA_OWUI": owui, "OWUI_CHIAVE": c("chiave"), "OWUI_DB": c("webui.db"), "ENV_FILE": c("env"), "CARATTERI": c("caratteri"),
              "CONTENITORI": c("contenitori"), "CONFIG_LLAMA": c("config.yaml"), "CONFIG_CATALOGO": c("config.yaml"), "LORA_CATALOGO": c("lora.txt"), "ESEMPI": c("esempi"),
              "ESEMPI_JSON": c("esempi.json"), "TEMPI": c("tempi.json"), "TEMPI_CHAT": c("tempi.json"), "LLAMA_OWUI": LLAMA, "PYTHON_PILLOW": [sys.executable], "CARATTERI_PILLOW": c("caratteri")}
    json.dump({"valori": valori}, open(c("macchina.json"), "w"))
    file = uscita(m, lingua, {**valori, "OWUI_BASE": "http://127.0.0.1:1"})
    for f, t in file.items():
        os.makedirs(os.path.dirname(c(f)), exist_ok=True)
        open(c(f), "w", encoding="utf-8").write(t)
    for d in ("caratteri", "esempi"):
        os.makedirs(c(d))
    open(c("chiave"), "w").write("chiave-di-prova\n")
    open(c("env"), "w").write("TERMINAL_API_KEY=t\nLLAMA_API_KEY=l\n")
    open(c("tempi.json"), "w").write("{}")
    open(c("esempi.json"), "w").write("{}")
    open(c("contenitori"), "w").write("#!/usr/bin/env python3\nimport json, sys\nprint(json.dumps({x: 'data:,' + x for x in sys.argv[6:]}))\n")
    os.chmod(c("contenitori"), 0o700)
    nome = {os.path.basename(f): c(f) for f in file}
    lettering = json.load(open(nome["lettering.json"], encoding="utf-8"))
    for f in lettering["caratteri"]:
        open(c("caratteri", f + ".ttf"), "w").close()
    catalogo = open(nome["catalogo_immagini.py"], encoding="utf-8").read()
    lora = sorted(set(re.findall(r"[\w.+-]+\.safetensors", "".join(t for f, t in file.items() if f.endswith((".json", "catalogo_immagini.py"))))))
    open(c("lora.txt"), "w").write("\n".join(lora))
    voci = sorted({*re.findall(r'^    "([\w.-]+)": \(', file[next(f for f in file if f.endswith("voci_chat.py"))], re.M), *re.findall(r'^    "(img-[\w.-]+)": _img', catalogo, re.M), "gemma-4-e2b"})
    open(c("config.yaml"), "w").write("models:\n" + "".join(f"  {v}:\n    cmd: >\n      x ${{c32}}\n" for v in voci))
    return owui, nome, Finto(voci)


def _lancia(nome, script, base, *altro):
    r = subprocess.run([sys.executable, "-B", nome[script], *(["--apply", "--solo-catalogo"] if script == "alias_config.py" else altro)], capture_output=True, text=True, timeout=120, env={**os.environ, "OWUI_BASE": base}, cwd=os.path.dirname(nome[script]))
    return [] if r.returncode == 0 and not re.search("⟦|⟧|@@", r.stdout) else [f"{script}: {(r.stderr or r.stdout).strip()[-600:]}"]


def _una(m, lingua):
    """i guasti dell'installazione di una macchina in una lingua: {chiave della prova: elenco}"""
    cartella = tempfile.mkdtemp(prefix="prove-")
    try:
        owui, nome, finto = _prepara(m, lingua, cartella)
        base, s = f"http://127.0.0.1:{finto.server_address[1]}", finto.s
        g = {"installa_gira": [], "installa_strumenti": [], "installa_funzioni": [], "installa_modelli": [], "installa_immagini": [], "installa_altro": [], "installa_due_volte": [], "installa_aggiorna": []}
        g["installa_gira"] = [x for f in SCRIPT for x in _lancia(nome, f, base)] + finto.ignote
        if g["installa_gira"]:
            return g

        def serve(prova, bene, che):
            if not bene:
                g[prova].append(str(che)[:300])
        testi, valori = lingue.leggi(lingua), MACCHINE[m]["valori"]
        sito = carica(open(nome["sito.py"], encoding="utf-8").read().replace("__file__", repr(nome["sito.py"])), f"sito_{m}_{lingua}")
        attesi = {x[0] for x in sito.STRUMENTI}
        serve("installa_strumenti", set(s["tools"]) == attesi | {"mio"}, sorted(set(s["tools"]) ^ (attesi | {"mio"})))
        serve("installa_strumenti", s["valvole"]["web"].get("max_results") == 3 and s["valvole"]["web"].get("searxng_url") == valori["SEARXNG_URL"], s["valvole"]["web"])
        serve("installa_strumenti", {x["name"] for x in s["tools"]["scritte_sd_cpp"]["specs"]} == {"image_with_text"}, s["tools"]["scritte_sd_cpp"]["specs"])
        serve("installa_strumenti", all(x["meta"]["manifest"].get("version") for i, x in s["tools"].items() if i != "mio"), "version")
        serve("installa_strumenti", len(s["valvole"]["immagini_sd_cpp"]["stili"].split("; ")) > 500, len(s["valvole"]["immagini_sd_cpp"]["stili"].split("; ")))
        funzioni = {*sito.INTERRUTTORI, "ora_corrente", "traduzione_hy_mt", "auto_strumenti", "esporta_file", "tempi_risposta"}
        serve("installa_funzioni", set(s["functions"]) == funzioni | {"mia"}, sorted(set(s["functions"]) ^ (funzioni | {"mia"})))
        serve("installa_funzioni", all(x["is_active"] and x["is_global"] for i, x in s["functions"].items() if i != "mia") and not s["functions"]["mia"]["is_active"], "is_active / is_global")
        serve("installa_funzioni", not any(re.search(r"^@[A-Z_]+@|[( ]@[A-Z_]+@", x["content"], re.M) for x in s["functions"].values()), "@…@")
        voci = carica(open(nome["voci_chat.py"], encoding="utf-8").read(), f"voci_{m}_{lingua}")
        serve("installa_modelli", set(voci.CHAT) | {"gemma-4-e2b"} <= set(s["models"]), sorted(set(voci.CHAT) - set(s["models"])))
        risponde = "Always answer in " + testi["comuni"]["lingua_in_inglese"]
        serve("installa_modelli", all(risponde in s["models"][v]["params"]["system"] for v in voci.CHAT if not v.startswith("hy-mt")), risponde)
        serve("installa_modelli", s["configs/models"]["DEFAULT_PINNED_MODELS"] == "mio" and s["configs/models"]["DEFAULT_MODEL_PARAMS"]["temperature"] == 0.5, s["configs/models"])
        serve("installa_modelli", "sparito" in s["models"], "sparito")
        conn = s["images/config"]["IMAGE_CONNECTIONS"]
        serve("installa_immagini", conn[0]["id"] == "prima" and conn[-1]["id"] == "altra" and conn[-1]["config"]["model_ids"] == [] and len(conn) > 5, [x["id"] for x in conn])
        serve("installa_immagini", all(x["key"] == "k" and x["config"]["model_ids"] for x in conn[:-1]), "model_ids")
        serve("installa_immagini", s["images/config"]["IMAGE_GENERATION_DEFAULT_MODEL"].split(":", 1)[1] in conn[0]["config"]["model_ids"], s["images/config"]["IMAGE_GENERATION_DEFAULT_MODEL"])
        import yaml
        config = yaml.safe_load(open(os.path.join(cartella, "config.yaml"), encoding="utf-8"))["models"]
        noti = {a for v in config.values() for a in v.get("aliases") or []}
        mancano = [x for c in conn[:-1] for x in c["config"]["model_ids"] if x not in noti]
        serve("installa_immagini", not mancano, mancano[:5])
        elenco = json.load(open(os.path.join(lingue.QUI, f"voci.{lingua}.json"), encoding="utf-8"))
        serve("installa_altro", s["audio/config"]["tts"]["VOICE"] == elenco["predefinita"] in elenco["voci"] and s["audio/config"]["stt"]["MODEL"] == "fluid-clean", s["audio/config"])
        serve("installa_altro", s["users/user/settings"]["ui"]["theme"] == "dark", s["users/user/settings"])
        serve("installa_altro", s["system_model/config"]["TITLE_GENERATION_PROMPT_TEMPLATE"].strip() == testi["compiti"]["titolo"].strip(), "compiti.titolo")
        js = os.path.join(os.path.dirname(nome["genera_loader.py"]), "loader.js")
        if shutil.which("node"):
            r = subprocess.run(["node", "--check", js], capture_output=True, text=True)
            serve("installa_altro", r.returncode == 0, r.stderr[-400:])
        serve("installa_altro", not re.search(r"/\*(?:DESCR|DOPPI|ESEMPI|SEGNI|PROGETTI)\*/\{\}|⟦", open(js, encoding="utf-8").read()), "loader.js")

        conn[1]["config"]["enable"] = False   # un gruppo spento a mano resta spento
        prima, loader = finto.stato(), open(js, encoding="utf-8").read()
        g["installa_due_volte"] = [x for f in SCRIPT for x in _lancia(nome, f, base)] + finto.ignote
        dopo = finto.stato()
        if prima != dopo:
            a, b = json.loads(prima), json.loads(dopo)
            g["installa_due_volte"] += [f"{k}: {[x for x in (b[k] if isinstance(b[k], dict) else []) if a[k].get(x) != b[k].get(x)]}" for k in b if a[k] != b[k]]
        serve("installa_due_volte", open(js, encoding="utf-8").read() == loader, "loader.js")
        g["installa_due_volte"] += _lancia(nome, "modelli.py", base, "--pulisci")
        serve("installa_due_volte", "sparito" not in s["models"] and len(s["models"]) == len(json.loads(dopo)["models"]) - 1, "--pulisci")

        # aggiorna.py: una versione nuova di Music e un file in meno; installa solo quello che cambia, poi torna indietro
        nuova, via = os.path.join(cartella, "nuova"), next(f for f in uscita(m, lingua) if f.endswith("musica_acestep.py"))
        for p in nome.values():
            d = os.path.join(nuova, os.path.relpath(p, cartella))
            os.makedirs(os.path.dirname(d), exist_ok=True)
            shutil.copy(p, d)
        testo_ = open(os.path.join(nuova, via), encoding="utf-8").read()
        open(os.path.join(nuova, via), "w", encoding="utf-8").write(re.sub(r"(?m)^version: .*$", "version: 99.0.0", testo_, count=1))
        os.remove(nome["web.py"])

        def aggiorna(*opzioni):
            r = subprocess.run([sys.executable, "-B", os.path.join(RADICE, "aggiorna.py"), os.path.join(cartella, "macchina.json"), "--da", nuova, *opzioni], capture_output=True, text=True,
                               timeout=120, env={**os.environ, "OWUI_BASE": base, "HOME": cartella})
            serve("installa_aggiorna", r.returncode == 0, (r.stderr or r.stdout)[-300:])
            return r.stdout
        versione = lambda: s["tools"]["musica_ace_step"]["meta"]["manifest"]["version"]
        prima, di_prima = finto.stato(), versione()
        aggiorna()
        serve("installa_aggiorna", finto.stato() == prima and not os.path.exists(nome["web.py"]), "senza --apply")
        aggiorna("--apply")
        copie = os.listdir(os.path.join(cartella, "copie-versione-unica"))
        serve("installa_aggiorna", versione() == "99.0.0" and os.path.exists(nome["web.py"]) and len(copie) == 1, f"--apply: {versione()} {copie}")
        elenco = json.load(open(os.path.join(cartella, "copie-versione-unica", copie[0], "elenco.json")))
        serve("installa_aggiorna", elenco == {via: True, via.replace("musica_acestep", "web"): False}, elenco)
        open(nome["web.py"], "a").close()
        r = aggiorna("--ripristina", os.path.join(cartella, "copie-versione-unica", copie[0]))
        serve("installa_aggiorna", open(nome["musica_acestep.py"], encoding="utf-8").read() == testo_, "--ripristina")
        return g
    finally:
        shutil.rmtree(cartella, ignore_errors=True)


def prova(macchine):
    casi = [(m, n) for m in macchine for n in LINGUE]
    for m, n in casi:
        uscita(m, n)
    with concurrent.futures.ThreadPoolExecutor(4) as ex:
        for (m, n), g in zip(casi, ex.map(lambda x: _una(*x), casi)):
            for chiave, guasti in g.items():
                esito(not guasti, chiave, guasti, macchina=m, lingua=n)
