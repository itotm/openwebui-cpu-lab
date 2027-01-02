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

from base import LANGUAGES, MACHINES, ROOT, load, outcome, languages, output

SCRIPT = ("alias_config.py", "image_tools.py", "check_lettering.py", "generate_loader.py", "connections.py", "tools.py", "functions.py", "models.py", "tasks.py",
          "voices_owui.py", "transcription_owui.py", "install_response_times.py")
LLAMA = "http://llama.prova:8080"


class Fake(http.server.ThreadingHTTPServer):
    """quel tanto dell'API di Open WebUI che gli script usano, in memoria; una richiesta che non conosce è un errore"""
    daemon_threads = True

    def __init__(self, models):
        super().__init__(("127.0.0.1", 0), Request)
        conn = {"id": "prima", "name": "x", "type": "openai", "url": LLAMA + "/v1", "key": "k", "config": {"enable": True, "size": "768x768", "model_ids": []}}
        self.unknown, self.writes = [], 0
        self.s = {
            "tools": {"grafici": self.entry("grafici", "Charts"), "mio": self.entry("mio", "Mio")},
            "functions": {"enable_old": self.entry("enable_old", "Vecchio"), "mia": self.entry("mia", "Mia")},
            "valves": {"web": {"max_results": 3}}, "models": {"sparito": {"id": "sparito"}},
            "configs/models": {"DEFAULT_PINNED_MODELS": "mio", "DEFAULT_MODEL_METADATA": {}, "DEFAULT_MODEL_PARAMS": {"temperature": 0.5}},
            "configs/machines": {"MACHINE_CONNECTIONS": []}, "configs/code_execution": {"ENABLE_CODE_INTERPRETER": True, "ENABLE_CODE_EXECUTION": True},
            "images/config": {"IMAGE_CONNECTIONS": [conn, {**copy.deepcopy(conn), "id": "altra", "name": "Altra", "url": "https://altrove.prova/v1"}]},
            "system_model/config": {"ENABLE_TITLE_GENERATION": True}, "retrieval/embedding": {}, "audio/config": {"tts": {}, "stt": {}}, "users/user/settings": {"ui": {"theme": "dark"}},
        }
        self.list_ = models
        threading.Thread(target=self.serve_forever, daemon=True).start()

    @staticmethod
    def entry(i, name):
        return {"id": i, "name": name, "content": "", "meta": {"manifest": {}}, "type": "filter", "is_active": False, "is_global": False, "specs": []}

    def status(self):
        return json.dumps(self.s, sort_keys=True, ensure_ascii=False)


class Request(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        self.do("GET")

    def do_DELETE(self):
        self.do("DELETE")

    def do_POST(self):
        self.do("POST")

    def do(self, method):
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        away = urllib.parse.urlsplit(self.path).path.removeprefix("/api/v1/").strip("/")
        code_, r = (401, {}) if self.headers.get("Authorization") != "Bearer chiave-di-prova" else self.reply(method, away, json.loads(body) if body else None)
        if code_ != 200 and not (code_ == 404 and away == "models/model/update"):
            self.server.unknown.append(f"{method} {self.path}: {code_}")
        data = json.dumps(r).encode()
        self.send_response(code_)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def reply(self, method, away, body):
        s = self.server.s
        if away == "api/models":
            return 200, {"data": [{"id": m, **({"info": s["models"][m]} if m in s["models"] else {})} for m in self.server.list_]}
        if away in ("tools", "functions", "functions/list"):
            return 200, [{k: v for k, v in x.items() if k != "content"} for x in s[away.split("/")[0]].values()]
        if away == "models/base":
            return 200, list(s["models"].values())
        if away == "audio/voices":
            return 200, {"voices": []}
        m = re.fullmatch(r"(tools|functions)/(?:create|id/(\w+)(?:/(.+))?)", away)
        if m:
            kind, i, action = m.group(1), m.group(2) or (body or {}).get("id"), m.group(3) or ("create" if away.endswith("create") else "")
            if action == "create" and i in s[kind] or action != "create" and i not in s[kind]:
                return 400, {}
            if action in ("create", "update"):
                compile(body["content"], i, "exec")
                head = dict(re.findall(r"^(\w+): (.*)$", body["content"].split('"""')[1], re.M))
                specs = [{"name": n} for n in re.findall(r"^    async def ([a-z]\w*)\(", body["content"].partition("\nclass Tools:")[2], re.M)]
                s[kind][i] = {**s[kind].get(i, self.server.entry(i, "")), **body, "meta": {**body["meta"], "manifest": head}, "specs": specs}
            elif action == "delete":
                s[kind].pop(i)
                return 200, True
            elif action == "toggle":
                s[kind][i]["is_active"] ^= True
            elif action == "toggle/global":
                s[kind][i]["is_global"] ^= True
            elif action == "valves":
                return 200, s["valves"].get(i)
            elif action == "valves/update":
                s["valves"][i] = body
            return 200, s[kind][i]
        if away.startswith("models/"):
            i = body["id"]
            if away == "models/model/delete":
                return 200, bool(s["models"].pop(i))
            if (away == "models/create") == (i in s["models"]):
                return 404 if away == "models/model/update" else 400, {}
            s["models"][i] = body
            return 200, body
        name = re.sub(r"/update$", "", away)
        if name in s and (method == "POST" or name == away):
            if method == "POST":
                s[name] = {**s[name], **body}
            return 200, s[name]
        return 404, {}


def _prepare(m, language, folder):
    """scrive i file della macchina nella cartella, con i valori finti; (cartella di Open WebUI, server finto)"""
    c = lambda *x: os.path.join(folder, *x)
    owui = c("owui")
    values = {**MACHINES[m]["values"], "OWUI_FOLDER": owui, "OWUI_KEY": c("key"), "OWUI_DB": c("webui.db"), "ENV_FILE": c("env"), "FONTS": c("fonts"),
              "CONTAINERS": c("contenitori"), "LLAMA_CONFIG": c("config.yaml"), "CATALOG_CONFIG": c("config.yaml"), "CATALOG_LORA": c("lora.txt"), "EXAMPLES": c("examples"),
              "EXAMPLES_JSON": c("examples.json"), "TIMES": c("times.json"), "CHAT_TIMES": c("times.json"), "LLAMA_OWUI": LLAMA, "PYTHON_PILLOW": [sys.executable], "PILLOW_FONTS": c("fonts")}
    json.dump({"values": values}, open(c("machine.json"), "w"))
    file = output(m, language, {**values, "OWUI_BASE": "http://127.0.0.1:1"})
    for f, t in file.items():
        os.makedirs(os.path.dirname(c(f)), exist_ok=True)
        open(c(f), "w", encoding="utf-8").write(t)
    for d in ("fonts", "examples"):
        os.makedirs(c(d))
    open(c("key"), "w").write("chiave-di-prova\n")
    open(c("env"), "w").write("TERMINAL_API_KEY=t\nLLAMA_API_KEY=l\n")
    open(c("times.json"), "w").write("{}")
    open(c("examples.json"), "w").write("{}")
    open(c("contenitori"), "w").write("#!/usr/bin/env python3\nimport json, sys\nprint(json.dumps({x: 'data:,' + x for x in sys.argv[6:]}))\n")
    os.chmod(c("contenitori"), 0o700)
    name = {os.path.basename(f): c(f) for f in file}
    lettering = json.load(open(name["lettering.json"], encoding="utf-8"))
    for f in lettering["fonts"]:
        open(c("fonts", f + ".ttf"), "w").close()
    catalog = open(name["image_catalog.py"], encoding="utf-8").read()
    lora = sorted(set(re.findall(r"[\w.+-]+\.safetensors", "".join(t for f, t in file.items() if f.endswith((".json", "image_catalog.py"))))))
    open(c("lora.txt"), "w").write("\n".join(lora))
    entries = sorted({*re.findall(r'^    "([\w.-]+)": \(', file[next(f for f in file if f.endswith("chat_voices.py"))], re.M), *re.findall(r'^    "(img-[\w.-]+)": _img', catalog, re.M), "gemma-4-e2b"})
    open(c("config.yaml"), "w").write("models:\n" + "".join(f"  {v}:\n    cmd: >\n      x ${{c32}}\n" for v in entries))
    return owui, name, Fake(entries)


def _launch(name, script, base, *other):
    r = subprocess.run([sys.executable, "-B", name[script], *(["--apply", "--catalog-only"] if script == "alias_config.py" else other)], capture_output=True, text=True, timeout=120, env={**os.environ, "OWUI_BASE": base}, cwd=os.path.dirname(name[script]))
    return [] if r.returncode == 0 and not re.search("⟦|⟧|@@", r.stdout) else [f"{script}: {(r.stderr or r.stdout).strip()[-600:]}"]


def _una(m, language):
    """i guasti dell'installazione di una macchina in una lingua: {chiave della prova: elenco}"""
    folder = tempfile.mkdtemp(prefix="prove-")
    try:
        owui, name, fake = _prepare(m, language, folder)
        base, s = f"http://127.0.0.1:{fake.server_address[1]}", fake.s
        g = {"install_runs": [], "install_tools": [], "install_functions": [], "install_models": [], "install_images": [], "install_other": [], "install_twice": [], "install_update": []}
        g["install_runs"] = [x for f in SCRIPT for x in _launch(name, f, base)] + fake.unknown
        if g["install_runs"]:
            return g

        def needs(test, well, that):
            if not well:
                g[test].append(str(that)[:300])
        texts, values = languages.read(language), MACHINES[m]["values"]
        site_settings = load(open(name["site_settings.py"], encoding="utf-8").read().replace("__file__", repr(name["site_settings.py"])), f"sito_{m}_{language}")
        expected = {x[0] for x in site_settings.TOOLS}
        needs("install_tools", set(s["tools"]) == expected | {"mio"}, sorted(set(s["tools"]) ^ (expected | {"mio"})))
        needs("install_tools", s["valves"]["web"].get("max_results") == 3 and s["valves"]["web"].get("searxng_url") == values["SEARXNG_URL"], s["valves"]["web"])
        needs("install_tools", {x["name"] for x in s["tools"]["lettering_sd_cpp"]["specs"]} == {"image_with_text"}, s["tools"]["lettering_sd_cpp"]["specs"])
        needs("install_tools", all(x["meta"]["manifest"].get("version") for i, x in s["tools"].items() if i != "mio"), "version")
        needs("install_tools", len(s["valves"]["images_sd_cpp"]["styles"].split("; ")) > 500, len(s["valves"]["images_sd_cpp"]["styles"].split("; ")))
        functions = {*site_settings.SWITCHES, "current_time", "translation_hy_mt", "auto_tools", "export_file", "response_times"}
        needs("install_functions", set(s["functions"]) == functions | {"mia"}, sorted(set(s["functions"]) ^ (functions | {"mia"})))
        needs("install_functions", all(x["is_active"] and x["is_global"] for i, x in s["functions"].items() if i != "mia") and not s["functions"]["mia"]["is_active"], "is_active / is_global")
        needs("install_functions", not any(re.search(r"^@[A-Z_]+@|[( ]@[A-Z_]+@", x["content"], re.M) for x in s["functions"].values()), "@…@")
        entries = load(open(name["chat_voices.py"], encoding="utf-8").read(), f"voci_{m}_{language}")
        needs("install_models", set(entries.CHAT) | {"gemma-4-e2b"} <= set(s["models"]), sorted(set(entries.CHAT) - set(s["models"])))
        answers = "Always answer in " + texts["common"]["language_in_english"]
        needs("install_models", all(answers in s["models"][v]["params"]["system"] for v in entries.CHAT if not v.startswith("hy-mt")), answers)
        needs("install_models", s["configs/models"]["DEFAULT_PINNED_MODELS"] == "mio" and s["configs/models"]["DEFAULT_MODEL_PARAMS"]["temperature"] == 0.5, s["configs/models"])
        needs("install_models", "sparito" in s["models"], "sparito")
        conn = s["images/config"]["IMAGE_CONNECTIONS"]
        needs("install_images", conn[0]["id"] == "prima" and conn[-1]["id"] == "altra" and conn[-1]["config"]["model_ids"] == [] and len(conn) > 5, [x["id"] for x in conn])
        needs("install_images", all(x["key"] == "k" and x["config"]["model_ids"] for x in conn[:-1]), "model_ids")
        needs("install_images", s["images/config"]["IMAGE_GENERATION_DEFAULT_MODEL"].split(":", 1)[1] in conn[0]["config"]["model_ids"], s["images/config"]["IMAGE_GENERATION_DEFAULT_MODEL"])
        import yaml
        config = yaml.safe_load(open(os.path.join(folder, "config.yaml"), encoding="utf-8"))["models"]
        known = {a for v in config.values() for a in v.get("aliases") or []}
        missing = [x for c in conn[:-1] for x in c["config"]["model_ids"] if x not in known]
        needs("install_images", not missing, missing[:5])
        list_ = json.load(open(os.path.join(languages.HERE, f"voices.{language}.json"), encoding="utf-8"))
        needs("install_other", s["audio/config"]["tts"]["VOICE"] == list_["default"] in list_["voices"] and s["audio/config"]["stt"]["MODEL"] == "fluid-clean", s["audio/config"])
        needs("install_other", s["users/user/settings"]["ui"]["theme"] == "dark", s["users/user/settings"])
        needs("install_other", s["system_model/config"]["TITLE_GENERATION_PROMPT_TEMPLATE"].strip() == texts["tasks"]["title"].strip(), "tasks.title")
        js = os.path.join(os.path.dirname(name["generate_loader.py"]), "loader.js")
        if shutil.which("node"):
            r = subprocess.run(["node", "--check", js], capture_output=True, text=True)
            needs("install_other", r.returncode == 0, r.stderr[-400:])
        needs("install_other", not re.search(r"/\*(?:DESCR|DOPPI|ESEMPI|SEGNI|PROGETTI)\*/\{\}|⟦", open(js, encoding="utf-8").read()), "loader.js")

        conn[1]["config"]["enable"] = False   # un gruppo spento a mano resta spento
        before, loader = fake.status(), open(js, encoding="utf-8").read()
        g["install_twice"] = [x for f in SCRIPT for x in _launch(name, f, base)] + fake.unknown
        after = fake.status()
        if before != after:
            a, b = json.loads(before), json.loads(after)
            g["install_twice"] += [f"{k}: {[x for x in (b[k] if isinstance(b[k], dict) else []) if a[k].get(x) != b[k].get(x)]}" for k in b if a[k] != b[k]]
        needs("install_twice", open(js, encoding="utf-8").read() == loader, "loader.js")
        g["install_twice"] += _launch(name, "models.py", base, "--clean")
        needs("install_twice", "sparito" not in s["models"] and len(s["models"]) == len(json.loads(after)["models"]) - 1, "--clean")

        # update.py: una versione nuova di Music e un file in meno; installa solo quello che cambia, poi torna indietro
        new, away = os.path.join(folder, "nuova"), next(f for f in output(m, language) if f.endswith("music_acestep.py"))
        for p in name.values():
            d = os.path.join(new, os.path.relpath(p, folder))
            os.makedirs(os.path.dirname(d), exist_ok=True)
            shutil.copy(p, d)
        text = open(os.path.join(new, away), encoding="utf-8").read()
        open(os.path.join(new, away), "w", encoding="utf-8").write(re.sub(r"(?m)^version: .*$", "version: 99.0.0", text, count=1))
        os.remove(name["web.py"])

        def update(*options):
            r = subprocess.run([sys.executable, "-B", os.path.join(ROOT, "update.py"), os.path.join(folder, "machine.json"), "--from", new, *options], capture_output=True, text=True,
                               timeout=120, env={**os.environ, "OWUI_BASE": base, "HOME": folder})
            needs("install_update", r.returncode == 0, (r.stderr or r.stdout)[-300:])
            return r.stdout
        version = lambda: s["tools"]["music_ace_step"]["meta"]["manifest"]["version"]
        before, before_of = fake.status(), version()
        update()
        needs("install_update", fake.status() == before and not os.path.exists(name["web.py"]), "senza --apply")
        update("--apply")
        backups = os.listdir(os.path.join(folder, "shared-backups"))
        needs("install_update", version() == "99.0.0" and os.path.exists(name["web.py"]) and len(backups) == 1, f"--apply: {version()} {backups}")
        list_ = json.load(open(os.path.join(folder, "shared-backups", backups[0], "list.json")))
        needs("install_update", list_ == {away: True, away.replace("music_acestep", "web"): False}, list_)
        open(name["web.py"], "a").close()
        r = update("--restore", os.path.join(folder, "shared-backups", backups[0]))
        needs("install_update", open(name["music_acestep.py"], encoding="utf-8").read() == text, "--restore")
        return g
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def test(machines):
    cases = [(m, n) for m in machines for n in LANGUAGES]
    for m, n in cases:
        output(m, n)
    with concurrent.futures.ThreadPoolExecutor(4) as ex:
        for (m, n), g in zip(cases, ex.map(lambda x: _una(*x), cases)):
            for key, faults in g.items():
                outcome(not faults, key, faults, machine=m, language=n)
