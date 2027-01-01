"""Lo stato di un server, in sola lettura. Si lancia dove stanno le cose: con più macchine (host e container) una volta per ognuna; quello che
lì non c'è si salta e lo si dice. Con --macchina M.

La configurazione di llama-swap è coerente e i file ci sono; i file installati sono quelli costruiti; i servizi rispondono; in Open WebUI
strumenti, funzioni, schede e gruppi sono quelli della versione unica."""
import json
import os
import re
import urllib.error
import urllib.request

from base import MACCHINE, carica, esito, file_di, testo, uscita

CONFIG = ("/etc/llama-swap/config.yaml",)
SERVONO = ("gemma-4-e4b", "gemma-4-e2b", "qwen3-vl-4b", "embeddinggemma-2")   # aiutanti citati negli script


def salta(che):
    print("--  " + testo("saltata", che=che))


def chiedi(url, chiave="", corpo=None, attesa=20):
    r = urllib.request.Request(url, data=json.dumps(corpo).encode() if corpo is not None else None,
                               headers={"Content-Type": "application/json", **({"Authorization": f"Bearer {chiave}"} if chiave else {})})
    with urllib.request.urlopen(r, timeout=attesa) as x:
        return json.loads(x.read())


def chiave_llama(valori):
    for p in ("/etc/llama/api-key", valori["ENV_FILE"]):
        try:
            t = open(os.path.expanduser(p)).read()
        except OSError:
            continue
        m = re.search(r"(?m)^LLAMA_API_KEY=(.*)$", t)
        if m or "=" not in t:
            return (m.group(1) if m else t).strip().strip("\"'")
    return ""


def configurazione(m, config):
    import yaml
    d = yaml.safe_load(open(config, encoding="utf-8"))
    macro, modelli, guasti = d.get("macros") or {}, d["models"], []

    def espandi(t):
        for _ in range(6):
            t = re.sub(r"\$\{([\w-]+)\}", lambda x: str(macro.get(x.group(1), x.group(0))), t)
        return t
    nomi = {}
    for k, v in modelli.items():
        cmd = espandi(str(v.get("cmd") or ""))
        guasti += [f"{k}: ${{{x}}}" for x in re.findall(r"\$\{([\w-]+)\}", cmd) if x not in ("PORT", "MODEL_ID")]
        for p in re.findall(r"(?<![\w}:/.])/[\w./+-]+", cmd):
            if re.match(r"/(?:srv|home|usr|opt|etc|mnt)/", p) and not os.path.exists(p):
                guasti.append(f"{k}: {p}")
        for a in [k, *(v.get("aliases") or [])]:
            if a in nomi:
                guasti.append(f"{a}: {nomi[a]} / {k}")
            nomi[a] = k
    esito(not guasti, "server_config", guasti, macchina=m, n=len(modelli))

    # le voci che gli script nominano ci sono, e gli alias del menu Image portano a un modello
    lingua = MACCHINE[m]["valori"]["LINGUA"]
    guasti = [x for x in SERVONO if x not in nomi]
    voci = carica(file_di(m, lingua, "voci_chat.py"), "voci_server")
    chat = [k for k in voci.CHAT if k in modelli]
    guasti += [] if chat else ["CHAT"]
    guasti += [f"{k}: TAG" for k in chat if k not in voci.TAG]
    pool = ((((d.get("routing") or {}).get("router") or {}).get("settings") or {}).get("capacity") or {}).get("pools") or {}
    guasti += [f"{k}: {p} {n} > {pool.get(p)}" for k, v in modelli.items() for p, n in (v.get("capacities") or {}).items() if pool and n > pool.get(p, 0)]
    esito(not guasti, "server_voci", guasti, macchina=m, n=len(chat))
    return modelli


def installati(m):
    """i file della versione unica che su questa macchina ci sono: uguali a quelli costruiti?"""
    valori = MACCHINE[m]["valori"]
    base = [os.path.expanduser(valori["CARTELLA_OWUI"]), os.path.expanduser("~")]
    n, diversi = 0, []
    for f, t in uscita(m, valori["LINGUA"]).items():
        prima, resto = f.split("/", 1)
        for p in [os.path.join(base[0], resto)] if prima == "owui" else [os.path.join(os.path.dirname(base[0]), f), os.path.join(base[1], resto)]:
            if os.path.isfile(p):
                n += 1
                if open(p, encoding="utf-8").read() != t:
                    diversi.append(p)
                break
    return esito(not diversi, "server_file", diversi, macchina=m, n=n) if n else salta(testo("che_file"))


def servizi(m, config):
    v, k = MACCHINE[m]["valori"], chiave_llama(MACCHINE[m]["valori"])
    prove = {"llama-swap": (f"http://{v['LLAMA_HOST']}:8080/v1/models", k), "coda": (f"http://{v['LLAMA_HOST']}:8080/coda", k),
             "voci": (f"http://{v['LLAMA_IP']}:8086/v1/audio/voices", ""), "trascrizione": (f"http://{v['LLAMA_IP']}:8088/v1/models", "")}
    if not config:
        return salta(testo("che_servizi"))
    guasti, risposte = [], {}
    for nome, (url, chiave) in prove.items():
        try:
            risposte[nome] = chiedi(url, chiave)
        except (OSError, ValueError) as e:
            guasti.append(f"{nome}: {url}: {e}")
    voci = {x["id"] if isinstance(x, dict) else x for x in (risposte.get("voci") or {}).get("voices", [])}
    import lingue
    attese = json.load(open(os.path.join(lingue.QUI, f"voci.{v['LINGUA']}.json"), encoding="utf-8"))
    if voci and not set(attese["voci"]) <= voci:
        guasti.append(f"voci: {sorted(set(attese['voci']) - voci)}")
    esito(not guasti, "server_servizi", guasti, macchina=m, n=len(prove))


def open_webui(m):
    v = MACCHINE[m]["valori"]
    try:
        chiave = open(os.path.expanduser(v["OWUI_CHIAVE"])).read().strip()
    except OSError:
        return salta("Open WebUI")
    lingua, api = v["LINGUA"], lambda p: chiedi(v["OWUI_BASE"] + p, chiave, attesa=60)
    guasti = []
    versione = lambda t: re.search(r"(?m)^version: (.*)$", t).group(1)
    u = {os.path.basename(f): t for f, t in uscita(m, lingua).items()}
    attesi = {"musica_ace_step": "musica_acestep.py", "remix_ace_step": "remix_acestep.py", "suoni_stable_audio": "suoni_stable_audio.py", "video_sd_cpp": "video_sdcpp.py",
              "visi_photomaker": "visi_photomaker.py", "documenti": "documenti.py", "web": "web.py", "libri": "libri.py",
              **dict.fromkeys(("immagini_sd_cpp", "ritocchi_sd_cpp", "scritte_sd_cpp"), "openwebui-tool-immagini_sdcpp.py")}
    ci_sono = {t["id"]: ((t.get("meta") or {}).get("manifest") or {}).get("version") for t in api("/api/v1/tools/")}
    for i, f in attesi.items():
        if f in u and ci_sono.get(i) != versione(u[f]):
            guasti.append(f"{i}: {ci_sono.get(i)} / {versione(u[f])}")
        if f not in u and i in ci_sono:
            guasti.append(f"{i}: +")
    esito(not guasti, "server_strumenti", guasti, macchina=m, n=len(attesi))

    f = {x["id"]: x for x in api("/api/v1/functions/")}
    attese = {"auto_strumenti", "ora_corrente", "traduzione_hy_mt", "esporta_file", "tempi_risposta", "attiva_immagini", "attiva_ritocchi", "attiva_scritte", "attiva_documenti", "attiva_web"}
    guasti = [i for i in attese if not (f.get(i, {}).get("is_active") and f[i].get("is_global"))]
    vista = ((f.get("auto_strumenti", {}).get("meta") or {}).get("manifest") or {}).get("version")
    guasti += [] if vista == versione(u["auto_strumenti.py.modello"]) else [f"auto_strumenti: {vista}"]
    esito(not guasti, "server_funzioni", guasti, macchina=m, n=len(attese))

    voci = carica(u["voci_chat.py"], "voci_owui_server")
    elenco = {x["id"] for x in api("/api/models")["data"]}
    schede = {x["id"] for x in api("/api/v1/models/base") or []}
    cfg = api("/api/v1/configs/models")
    guasti = [f"scheda senza modello: {x}" for x in sorted(schede - elenco)] + [f"senza scheda: {x}" for x in voci.CHAT if x in elenco and x not in schede]
    guasti += [] if cfg["DEFAULT_MODELS"] in elenco else [cfg["DEFAULT_MODELS"]]
    guasti += [x for x in cfg["MODEL_ORDER_LIST"] if x not in elenco]
    esito(not guasti, "server_schede", guasti, macchina=m, n=len(schede))

    img = api("/api/v1/images/config")
    conn = {c["id"]: c["config"]["model_ids"] for c in img["IMAGE_CONNECTIONS"]}
    c, _, nome = str(img["IMAGE_GENERATION_DEFAULT_MODEL"]).partition(":")
    audio = api("/api/v1/audio/config")
    guasti = [] if nome in conn.get(c, []) else [img["IMAGE_GENERATION_DEFAULT_MODEL"]]
    guasti += [k for k, x in conn.items() if not x]
    guasti += [f"{k}: {audio[k].get('OPENAI_API_BASE_URL')}" for k in ("tts", "stt") if v["LLAMA_IP"] not in str(audio[k].get("OPENAI_API_BASE_URL"))]
    esito(not guasti, "server_immagini", guasti, macchina=m, n=len(conn))


def prova(macchine):
    for m in macchine:
        config = next((p for p in (*CONFIG, MACCHINE[m]["valori"]["CONFIG_LLAMA"]) if os.path.exists(p)), None)
        if config and config in CONFIG or config and os.path.isdir(os.path.expanduser("~/.local/share/ai")):
            configurazione(m, config)
        else:
            config = None
            salta("llama-swap")
        installati(m)
        servizi(m, config)
        open_webui(m)
