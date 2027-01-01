"""Parti comuni delle prove AI: server di prova, comandi presi dalla config in uso, misure.
Si usa con @@PYTHON_PROVE@@ (serve YAML), nel container ai. Copiarlo o importarlo dalla cartella della prova: risultati e
log vanno lì (cartella dello script lanciato, oppure la variabile PROVA). Server di prova: 8095 modelli, 8097 immagini e video.
llama-swap non si tocca. I motori da confrontare li indica ogni prova, con cambia(cmd, motore=percorso)."""
import base64, json, os, re, shlex, signal, subprocess, sys, time, urllib.error, urllib.request, yaml
H = os.path.expanduser("~"); S = f"{H}/src"; I = "/srv/modelli/immagini"; V = "/srv/modelli/video"; L = "/srv/modelli/llm"
D = os.environ.get("PROVA") or os.path.dirname(os.path.abspath(sys.argv[0]))
THREAD = @@THREAD_AI@@   # core veri usati dai modelli su questa macchina
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from porta import aspetta
_c = yaml.safe_load(open("/etc/llama-swap/config.yaml"))
def comando(voce, porta):
    """Il comando di una voce del config, macro espanse, come lista."""
    t = _c["models"][voce]["cmd"]
    for _ in range(9):
        n = re.sub(r"\$\{(\w[\w-]*)\}", lambda m: str(porta) if m[1] == "PORT" else str(_c["macros"][m[1]]).strip(), t)
        if n == t: break
        t = n
    return shlex.split(t)
def cambia(cmd, **k):
    """Sostituisce il valore di un'opzione (steps=6 -> --steps 6; t=20 -> -t 20) o la aggiunge; motore= cambia l'eseguibile."""
    c = list(cmd)
    if "motore" in k:
        m = k.pop("motore"); i = next(i for i, x in enumerate(c) if x.endswith(os.path.basename(m))); c[i] = m
    for o, v in k.items():
        o = f"-{o}" if len(o) == 1 else "--" + (o if o == "llm_vision" else o.replace("_", "-"))
        if o in c: c[c.index(o) + 1] = str(v)
        else: c += [o, str(v)]
    return c
def serve(*file):
    """Esce con errore se manca un file: la prova non parte a metà."""
    m = [f for f in file if not os.path.exists(f)]
    if m: sys.exit("⟦messaggi.mancano⟧" + ", ".join(m))
def carica(f): return json.load(open(f"{D}/{f}")) if os.path.exists(f"{D}/{f}") else {}
def salva(f, o):
    json.dump(o, open(f"{D}/{f}.tmp", "w"), ensure_ascii=False, indent=1); os.replace(f"{D}/{f}.tmp", f"{D}/{f}")
class Srv:
    def __init__(s, cmd, nome, porta=8095, sonda="/health", limite=900, env=None):
        aspetta(porta); os.makedirs(f"{D}/log", exist_ok=True); s.u = f"http://127.0.0.1:{porta}"; s.log = f"{D}/log/{nome}.log"
        e = {**os.environ, **(env or {})}; e.pop("LLAMA_API_KEY", None)
        exe = next(x for x in cmd if x.endswith("-server") or x.endswith("_server"))
        if "sd-unsloth" in exe: e["LD_LIBRARY_PATH"] = os.path.dirname(exe)
        t = time.time(); s.p = subprocess.Popen(cmd, stdout=open(s.log, "w"), stderr=subprocess.STDOUT, env=e, start_new_session=True)
        while True:
            if s.p.poll() is not None: raise RuntimeError(f"⟦messaggi.uscito_con|nome=nome|s=s.p.returncode⟧" + open(s.log, errors="replace").read()[-400:])
            try: urllib.request.urlopen(s.u + sonda, timeout=5).read(); break
            except OSError: time.sleep(0.5)
            if time.time() - t > limite: s.chiudi(); raise RuntimeError(f"⟦messaggi.non_parte_in_s|nome=nome|limite=limite⟧")
        s.avvio = round(time.time() - t, 1)
    def ram(s):
        """Picco di memoria in GiB (VmHWM) del processo e dei figli."""
        x = 0
        for p in subprocess.run(["ps", "-o", "pid=", "-s", str(s.p.pid)], capture_output=True, text=True).stdout.split():
            try: x += int(re.search(r"VmHWM:\s+(\d+)", open(f"/proc/{p}/status").read())[1])
            except (OSError, TypeError): pass
        return round(x / 2**20, 1)
    def req(s, p, c=None, t=30):
        r = urllib.request.Request(s.u + p, json.dumps(c).encode() if c is not None else None, {"Content-Type": "application/json"})
        try: return json.load(urllib.request.urlopen(r, timeout=t))
        except urllib.error.HTTPError as e: raise RuntimeError(f"HTTP {e.code}: {e.read()[:300]!r}") from None
    def chiudi(s):
        for g, n in ((signal.SIGTERM, 30), (signal.SIGKILL, 10)):   # solo il gruppo avviato qui
            try: os.killpg(s.p.pid, g); s.p.wait(n); return
            except subprocess.TimeoutExpired: continue
            except ProcessLookupError: s.p.wait(); return
    def __enter__(s): return s
    def __exit__(s, *a): s.chiudi()
b64 = lambda f: base64.b64encode(open(f, "rb").read()).decode()
def lavoro(s, tipo, corpo, uscita):
    """Un lavoro asincrono di sd-server (img_gen, vid_gen): secondi, fasi, file scritto."""
    t = time.time(); j = s.req(f"/sdcpp/v1/{tipo}", corpo); fasi = []
    while True:
        if s.p.poll() is not None: raise RuntimeError(f"⟦messaggi.server_uscito_con|s=s.p.returncode⟧")
        st = s.req(f"/sdcpp/v1/jobs/{j['id']}"); f = json.dumps(st.get("progress") or st.get("status"))
        if not fasi or fasi[-1][1] != f: fasi.append((round(time.time() - t, 1), f))
        if st["status"] in ("completed", "failed", "cancelled"): break
        time.sleep(0.25)
    if st["status"] != "completed": raise RuntimeError(json.dumps(st.get("error") or st)[:400])
    r = st["result"]; d = r["images"][0]["b64_json"] if tipo == "img_gen" else r["b64_json"]
    if not d: raise RuntimeError("⟦messaggi.risultato_vuoto⟧" + json.dumps({k: (v if not isinstance(v, str) else v[:80]) for k, v in r.items()})[:300])
    open(uscita, "wb").write(base64.b64decode(d))
    return {"secondi": round(time.time() - t, 1), "fasi": fasi, **{k: r[k] for k in ("fps", "frame_count") if k in r}}
def chiedi(s, contenuto, n=400, **k):
    t = time.time(); d = s.req("/v1/chat/completions", {"model": "x", "messages": [{"role": "user", "content": contenuto}], "max_tokens": n, "temperature": 0, "seed": 1, "cache_prompt": False, **k}, 5400); t = time.time() - t
    u = d["usage"]; g = d.get("timings") or {}; j = u.get("janas") or {}; w = u["completion_tokens"]; m = d["choices"][0]["message"]
    return {"testo": m.get("content") or "", "ragionamento": m.get("reasoning_content") or "", "fine": d["choices"][0]["finish_reason"], "s": round(t, 1), "prompt": u["prompt_tokens"], "token": w,
            "leggi": round(g.get("prompt_per_second") or (u["prompt_tokens"] / j["input_seconds"] if j.get("input_seconds") else 0), 1),
            "scrivi": round(g.get("predicted_per_second") or (w / j["output_seconds"] if j.get("output_seconds") else 0), 2)}
