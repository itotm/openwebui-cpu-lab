"""Lo stato di un server, in sola lettura. Si lancia dove stanno le cose: con più macchine (host e container) una volta per ognuna; quello che
lì non c'è si salta e lo si dice. Con --machine M.

La configurazione di llama-swap è coerente e i file ci sono; i file installati sono quelli costruiti; i servizi rispondono; in Open WebUI
strumenti, funzioni, schede e gruppi sono quelli della versione unica."""
import json
import os
import re
import urllib.error
import urllib.request

from base import MACHINES, load, outcome, of_file, skip, text, output

CONFIG = ("/etc/llama-swap/config.yaml",)
NEEDED = ("gemma-4-e4b", "gemma-4-e2b", "qwen3-vl-4b", "embeddinggemma-2")   # aiutanti citati negli script


def ask(url, key="", body=None, wait=20):
    r = urllib.request.Request(url, data=json.dumps(body).encode() if body is not None else None,
                               headers={"Content-Type": "application/json", **({"Authorization": f"Bearer {key}"} if key else {})})
    with urllib.request.urlopen(r, timeout=wait) as x:
        return json.loads(x.read())


def llama_key(values):
    for p in ("/etc/llama/api-key", values["ENV_FILE"]):
        try:
            t = open(os.path.expanduser(p)).read()
        except OSError:
            continue
        m = re.search(r"(?m)^LLAMA_API_KEY=(.*)$", t)
        if m or "=" not in t:
            return (m.group(1) if m else t).strip().strip("\"'")
    return ""


def configuration(m, config):
    import yaml
    d = yaml.safe_load(open(config, encoding="utf-8"))
    macro, models, faults = d.get("macros") or {}, d["models"], []

    def expand(t):
        for _ in range(6):
            t = re.sub(r"\$\{([\w-]+)\}", lambda x: str(macro.get(x.group(1), x.group(0))), t)
        return t
    names = {}
    for k, v in models.items():
        cmd = expand(str(v.get("cmd") or ""))
        faults += [f"{k}: ${{{x}}}" for x in re.findall(r"\$\{([\w-]+)\}", cmd) if x not in ("PORT", "MODEL_ID")]
        for p in re.findall(r"(?<![\w}:/.])/[\w./+-]+", cmd):
            if re.match(r"/(?:srv|home|usr|opt|etc|mnt)/", p) and not os.path.exists(p):
                faults.append(f"{k}: {p}")
        for a in [k, *(v.get("aliases") or [])]:
            if a in names:
                faults.append(f"{a}: {names[a]} / {k}")
            names[a] = k
    outcome(not faults, "server_config", faults, machine=m, n=len(models))

    # le voci che gli script nominano ci sono, e gli alias del menu Image portano a un modello
    language = MACHINES[m]["values"]["LANGUAGE"]
    faults = [x for x in NEEDED if x not in names]
    entries = load(of_file(m, language, "chat_voices.py"), "voice_server")
    chat = [k for k in entries.CHAT if k in models]
    faults += [] if chat else ["CHAT"]
    faults += [f"{k}: TAG" for k in chat if k not in entries.TAG]
    pool = ((((d.get("routing") or {}).get("router") or {}).get("settings") or {}).get("capacity") or {}).get("pools") or {}
    faults += [f"{k}: {p} {n} > {pool.get(p)}" for k, v in models.items() for p, n in (v.get("capacities") or {}).items() if pool and n > pool.get(p, 0)]
    outcome(not faults, "server_voices", faults, machine=m, n=len(chat))
    return models


def installed(m):
    """i file della versione unica che su questa macchina ci sono: uguali a quelli costruiti?"""
    values = MACHINES[m]["values"]
    base = [os.path.expanduser(values["OWUI_FOLDER"]), os.path.expanduser("~")]
    n, different = 0, []
    for f, t in output(m, values["LANGUAGE"]).items():
        before, rest = f.split("/", 1)
        for p in [os.path.join(base[0], rest)] if before == "owui" else [os.path.join(os.path.dirname(base[0]), f), os.path.join(base[1], rest)]:
            if os.path.isfile(p):
                n += 1
                if open(p, encoding="utf-8").read() != t:
                    different.append(p)
                break
    return outcome(not different, "server_file", different, machine=m, n=n) if n else skip(text("what_files"))


def services(m, config):
    v, k = MACHINES[m]["values"], llama_key(MACHINES[m]["values"])
    tests = {"llama-swap": (f"http://{v['LLAMA_HOST']}:8080/v1/models", k), "queue": (f"http://{v['LLAMA_HOST']}:8080/queue", k),
             "voices": (f"http://{v['LLAMA_IP']}:8086/v1/audio/voices", ""), "transcription": (f"http://{v['LLAMA_IP']}:8088/v1/models", "")}
    if not config:
        return skip(text("what_services"))
    faults, replies = [], {}
    for name, (url, key) in tests.items():
        try:
            replies[name] = ask(url, key)
        except (OSError, ValueError) as e:
            faults.append(f"{name}: {url}: {e}")
    entries = {x["id"] if isinstance(x, dict) else x for x in (replies.get("voices") or {}).get("voices", [])}
    import languages
    expected = json.load(open(os.path.join(languages.HERE, f"voices.{v['LANGUAGE']}.json"), encoding="utf-8"))
    if entries and not set(expected["voices"]) <= entries:
        faults.append(f"voci: {sorted(set(expected['voices']) - entries)}")
    outcome(not faults, "server_services", faults, machine=m, n=len(tests))


def open_webui(m):
    v = MACHINES[m]["values"]
    try:
        key = open(os.path.expanduser(v["OWUI_KEY"])).read().strip()
    except OSError:
        return skip("Open WebUI")
    language, api = v["LANGUAGE"], lambda p: ask(v["OWUI_BASE"] + p, key, wait=60)
    faults = []
    version = lambda t: re.search(r"(?m)^version: (.*)$", t).group(1)
    u = {os.path.basename(f): t for f, t in output(m, language).items()}
    expected_ids = {"music_ace_step": "music_acestep.py", "remix_ace_step": "remix_acestep.py", "sounds_stable_audio": "sounds_stable_audio.py", "video_sd_cpp": "video_sdcpp.py",
              "faces_photomaker": "faces_photomaker.py", "documents": "documents.py", "web": "web.py", "books": "books.py",
              **dict.fromkeys(("images_sd_cpp", "retouch_sd_cpp", "lettering_sd_cpp"), "openwebui-tool-images_sdcpp.py")}
    present_ = {t["id"]: ((t.get("meta") or {}).get("manifest") or {}).get("version") for t in api("/api/v1/tools/")}
    for i, f in expected_ids.items():
        if f in u and present_.get(i) != version(u[f]):
            faults.append(f"{i}: {present_.get(i)} / {version(u[f])}")
        if f not in u and i in present_:
            faults.append(f"{i}: +")
    outcome(not faults, "server_tools", faults, machine=m, n=len(expected_ids))

    f = {x["id"]: x for x in api("/api/v1/functions/")}
    expected = {"auto_tools", "current_time", "translation_hy_mt", "export_file", "response_times", "enable_images", "enable_retouch", "enable_lettering", "enable_documents", "enable_web"}
    faults = [i for i in expected if not (f.get(i, {}).get("is_active") and f[i].get("is_global"))]
    view = ((f.get("auto_tools", {}).get("meta") or {}).get("manifest") or {}).get("version")
    faults += [] if view == version(u["auto_tools.py.template"]) else [f"auto_strumenti: {view}"]
    outcome(not faults, "server_functions", faults, machine=m, n=len(expected))

    entries = load(u["chat_voices.py"], "voci_owui_server")
    list_ = {x["id"] for x in api("/api/models")["data"]}
    cards = {x["id"] for x in api("/api/v1/models/base") or []}
    cfg = api("/api/v1/configs/models")
    faults = [f"scheda senza modello: {x}" for x in sorted(cards - list_)] + [f"senza scheda: {x}" for x in entries.CHAT if x in list_ and x not in cards]
    faults += [] if cfg["DEFAULT_MODELS"] in list_ else [cfg["DEFAULT_MODELS"]]
    faults += [x for x in cfg["MODEL_ORDER_LIST"] if x not in list_]
    outcome(not faults, "server_cards", faults, machine=m, n=len(cards))

    img = api("/api/v1/images/config")
    conn = {c["id"]: c["config"]["model_ids"] for c in img["IMAGE_CONNECTIONS"]}
    c, _, name = str(img["IMAGE_GENERATION_DEFAULT_MODEL"]).partition(":")
    audio = api("/api/v1/audio/config")
    faults = [] if name in conn.get(c, []) else [img["IMAGE_GENERATION_DEFAULT_MODEL"]]
    faults += [k for k, x in conn.items() if not x]
    faults += [f"{k}: {audio[k].get('OPENAI_API_BASE_URL')}" for k in ("tts", "stt") if v["LLAMA_IP"] not in str(audio[k].get("OPENAI_API_BASE_URL"))]
    outcome(not faults, "server_images", faults, machine=m, n=len(conn))


def test(machines):
    for m in machines:
        config = next((p for p in (*CONFIG, MACHINES[m]["values"]["LLAMA_CONFIG"]) if os.path.exists(p)), None)
        if config and config in CONFIG or config and os.path.isdir(os.path.expanduser("~/.local/share/ai")):
            configuration(m, config)
        else:
            config = None
            skip("llama-swap")
        installed(m)
        services(m, config)
        open_webui(m)
