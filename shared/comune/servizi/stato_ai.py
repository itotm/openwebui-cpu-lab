#!/usr/bin/env python3
"""📊 Stato dell'AI locale per la barra di Open WebUI.

Gira sull'host come servizio utente (stato-ai.service). Ogni PASSO secondi scrive USCITA/stato.json (scrittura atomica), che Open WebUI
serve in /static/stato e loader.js legge solo con la pagina visibile. Contenuto:
- PC: RAM, swap, CPU, carico, temperatura della CPU; container dei modelli con il suo tetto di memoria;
- container (cgroup v2, niente `stats`, che costa) e macchine virtuali qemu;
- llama-swap: modelli caricati, richieste in corso, minuti alla chiusura, memoria vera del processo di ogni modello (VmRSS) e GiB
  prenotati nel router capacity; la coda unica.
Il codice è lo stesso su ogni macchina: cambiano solo i valori qui sotto, da macchine/<macchina>.json.
Solo letture: niente chiavi né contenuti delle chat nel file."""
import http.client
import json
import os
import subprocess
import threading
import time

USCITA = os.path.expanduser("@@STATO_USCITA@@")
PASSO = 5.0
LLAMA = ("@@LLAMA_HOST@@", 8080)
ENV = os.path.expanduser("@@ENV_FILE@@")
LEGGI_CONFIG = @@LEGGI_CONFIG_LLAMA@@   # comando che stampa la configurazione di llama-swap
CONTENITORI = "@@CONTENITORI@@"
CGROUP = "/sys/fs/cgroup"
CGROUP_CONTAINER = "@@CGROUP_CONTAINER@@"   # {id} del container, {uid} dell'utente
CGROUP_FISSI = @@CGROUP_FISSI@@   # cgroup -> nome, per i container che CONTENITORI non elenca
CONTAINER_AI = "@@CONTAINER_AI@@"   # nome del container dove girano i modelli
SENSORI = ("coretemp", "k10temp")
TICK = os.sysconf("SC_CLK_TCK")


def chiave():
    for riga in open(ENV):
        if riga.startswith("LLAMA_API_KEY="):
            return riga.split("=", 1)[1].strip().strip("\"'")
    return ""


def leggi_cg(base):
    """(memoria come docker stats: memory.current meno inactive_file, microsecondi di CPU) o None."""
    try:
        mst = dict(x.split() for x in open(base + "/memory.stat"))
        mem = int(open(base + "/memory.current").read()) - int(mst.get("inactive_file", 0))
        uso = int(dict(x.split() for x in open(base + "/cpu.stat"))["usage_usec"])
        return mem, uso
    except (OSError, KeyError, ValueError):
        return None


def rss(pid):
    try:
        for riga in open(f"/proc/{pid}/status"):
            if riga.startswith("VmRSS:"):
                return int(riga.split()[1]) * 1024
    except OSError:
        pass
    return 0


class Llama:
    """Stato di llama-swap: eventi (modelStatus, inflight) in un thread, più /running a ogni giro per TTL e porta."""

    def __init__(self):
        self.modelli = {}        # id -> {"nome", "stato"}
        self.richieste = {}      # id richiesta -> modello
        self.ultima = {}         # modello -> ultima attività (fine di una richiesta o caricamento)
        self.collegato = False
        self.pid = {}            # porta -> pid del processo del modello
        self.cap, self.cap_letta = (None, {}), 0   # router capacity: (tetto del pool ram, GiB per modello)
        self.ttl = {}            # modello -> secondi di permanenza, dalla configurazione
        # Images e gli altri strumenti di sd-server lanciano un lavoro e poi chiedono a che punto è (GET
        # /sdcpp/v1/jobs/<id> ogni 1-2 s): ogni richiesta dura un attimo. Due o più richieste negli ultimi 8 s = al lavoro.
        self.inizi = {}          # modello -> istanti di inizio delle richieste recenti
        # Le chiamate a /upstream/<modello> (Images, Sounds, Video) non sono «inflight» per llama-swap: conta anche la CPU del
        # processo del modello, sopra 1,5 core nel giro = al lavoro
        self.cpu_prima = {}      # pid -> (tick di CPU, istante)
        threading.Thread(target=self._ascolta, daemon=True).start()

    def _evento(self, dati):
        tipo, valore = dati.get("type"), dati.get("data")
        valore = json.loads(valore) if isinstance(valore, str) else valore
        if tipo == "modelStatus":
            ora = time.time()
            for m in valore or []:
                prima = self.modelli.get(m["id"], {}).get("stato")
                if m.get("state") == "ready" and prima != "ready":
                    self.ultima[m["id"]] = ora
                self.modelli[m["id"]] = {"nome": m.get("name") or m["id"], "stato": m.get("state", "")}
        elif tipo == "inflight":
            op = valore.get("operation")
            if op == "snapshot":
                self.richieste = {r["id"]: r.get("model", "") for r in valore.get("requests") or []}
            elif op == "upsert" and valore.get("request"):
                r = valore["request"]
                if r["id"] not in self.richieste:
                    self.inizi.setdefault(r.get("model", ""), []).append(time.time())
                self.richieste[r["id"]] = r.get("model", "")
            elif op == "remove":
                modello = self.richieste.pop(valore.get("id"), None)
                if modello:
                    self.ultima[modello] = time.time()

    def _ascolta(self):
        while True:
            nuovo = True   # finché non arriva la risposta al collegamento
            try:
                c = http.client.HTTPConnection(*LLAMA, timeout=120)
                c.request("GET", "/api/events", headers={"Authorization": "Bearer " + chiave(), "Accept": "text/event-stream"})
                r = c.getresponse()
                if r.status != 200:
                    raise RuntimeError(f"HTTP {r.status}")
                self.collegato, nuovo = True, False
                for riga in r:
                    riga = riga.decode("utf-8", "replace").strip()
                    if riga.startswith("data:"):
                        try:
                            self._evento(json.loads(riga[5:]))
                        except (ValueError, KeyError, TypeError) as e:
                            print("⟦messaggi.evento_non_letto⟧", e, riga[:120], flush=True)
            except TimeoutError:
                # 120 s senza eventi sono normali a riposo, non un guasto: ci si ricollega subito senza dirlo
                # alla barra (llama-swap rimanda lo stato di modelli e richieste); se non risponde più, fallisce il collegamento nuovo
                if self.collegato and not nuovo:
                    continue
                print("⟦messaggi.llama_swap_non_risponde_timeout⟧", flush=True)
            except Exception as e:
                print("⟦messaggi.llama_swap_non_raggiungibile⟧", type(e).__name__, str(e)[:120], flush=True)
            self.collegato = False
            self.richieste = {}
            time.sleep(5)

    @staticmethod
    def _running():
        """/running di llama-swap: per ogni modello l'indirizzo del suo processo (proxy), da cui la porta."""
        try:
            c = http.client.HTTPConnection(*LLAMA, timeout=5)
            c.request("GET", "/running", headers={"Authorization": "Bearer " + chiave()})
            r = c.getresponse()
            return {m["model"]: m for m in json.loads(r.read()).get("running") or []} if r.status == 200 else {}
        except Exception:
            return {}

    @staticmethod
    def coda():
        """La coda unica davanti a llama-swap ({"lavora": {...}, "aspettano": [...]}); None se non c'è o non risponde."""
        try:
            c = http.client.HTTPConnection(*LLAMA, timeout=5)
            c.request("GET", "/coda", headers={"Authorization": "Bearer " + chiave()})
            r = c.getresponse()
            d = json.loads(r.read()) if r.status == 200 else None
            return d if isinstance(d, dict) and "aspettano" in d else None
        except Exception:
            return None

    def _capacita(self):
        """GiB prenotati per modello e tetto del pool ram, dalla configurazione di llama-swap (ogni 60 s). Con il router a gruppi
        restano vuoti."""
        if time.time() - self.cap_letta < 60:
            return self.cap
        self.cap_letta = time.time()
        try:
            import yaml
            testo = subprocess.run([os.path.expanduser(x) for x in LEGGI_CONFIG], capture_output=True, timeout=20, check=True).stdout
            c = yaml.safe_load(testo) or {}
            router = (c.get("routing") or {}).get("router") or {}
            tetto = (((router.get("settings") or {}).get("capacity") or {}).get("pools") or {}).get("ram") \
                if router.get("use") == "capacity" else None
            per = {k: (v.get("capacities") or {}).get("ram") for k, v in (c.get("models") or {}).items()}
            self.cap = (tetto, per if tetto else {})
            globale = int(c.get("globalTTL") or 0)
            self.ttl = {k: int(v.get("ttl", globale) or 0) for k, v in (c.get("models") or {}).items()}
        except Exception as e:
            print("⟦messaggi.config_di_llama_swap_non⟧", type(e).__name__, str(e)[:120], flush=True)
        return self.cap

    def _cpu_processo(self, pid):
        """CPU del processo (e dei suoi thread) dal giro prima, in % di una core."""
        try:
            campi = open(f"/proc/{pid}/stat").read().rsplit(")", 1)[1].split()
            tick = int(campi[11]) + int(campi[12])
        except (OSError, IndexError, ValueError):
            return None
        ora = time.time()
        prima = self.cpu_prima.get(pid)
        self.cpu_prima[pid] = (tick, ora)
        if not prima or ora - prima[1] <= 0:
            return None
        return round((tick - prima[0]) / os.sysconf("SC_CLK_TCK") / (ora - prima[1]) * 100)

    def _processo(self, porta, gruppo):
        """pid del processo del container dei modelli che ha la porta nella riga di comando (cache; si rifà se non c'è più)."""
        pid = self.pid.get(porta)
        if pid and os.path.exists(f"/proc/{pid}"):
            return pid
        for p in os.listdir("/proc"):
            if not p.isdigit():
                continue
            try:
                if not (open(f"/proc/{p}/cgroup").read().strip().removeprefix("0::") + "/").startswith(gruppo + "/"):
                    continue
                arg = open(f"/proc/{p}/cmdline", "rb").read().decode("utf-8", "replace").split("\0")
            except OSError:
                continue
            if arg and os.path.basename(arg[0]) in ("env", "nice", "sh", "bash"):
                continue
            if any(str(porta) == b and "port" in a for a, b in zip(arg, arg[1:])):
                self.pid[porta] = int(p)
                return int(p)
        return None

    def stato(self, gruppo):
        """gruppo: cgroup del container dei modelli, senza /sys/fs/cgroup (\"\" se non si conosce ancora)."""
        ora = time.time()
        corre = self._running()
        in_corso = {}
        for m in list(self.richieste.values()):
            in_corso[m] = in_corso.get(m, 0) + 1
        for m, t in list(self.inizi.items()):
            self.inizi[m] = [x for x in t if ora - x < 8]
            if len(self.inizi[m]) >= 2:
                in_corso[m] = max(in_corso.get(m, 0), 1)
        out, totale, prenotati = [], 0, 0
        tetto, per = self._capacita()
        for mid, m in sorted(self.modelli.items()):
            if m["stato"] in ("stopped", "shutdown", ""):
                continue
            info = corre.get(mid, {})
            ttl = int(info["ttl"] or 0) if "ttl" in info else self.ttl.get(mid, 0)
            porta = str(info.get("proxy") or "").rsplit(":", 1)[-1]
            pid = self._processo(porta, gruppo) if porta.isdigit() and gruppo else None
            mem = rss(pid) if pid else 0
            cpu = self._cpu_processo(pid) if pid else None
            if cpu is not None and cpu > 150 and m["stato"] == "ready":
                in_corso[mid] = max(in_corso.get(mid, 0), 1)
                self.ultima[mid] = ora
            totale += mem
            resta = None
            if ttl and not in_corso.get(mid) and m["stato"] == "ready":
                resta = max(0, round(ttl - (ora - self.ultima.get(mid, ora))))
            prenotati += per.get(mid) or 0
            out.append({"id": mid, "nome": m["nome"], "stato": m["stato"], "richieste": in_corso.get(mid, 0),
                        "ram": mem, "ram_gib": per.get(mid), "cpu": cpu, "ttl_s": ttl, "chiude_fra_s": resta})
        al_lavoro = [m for m in out if m["richieste"]]
        return {"collegato": self.collegato, "modelli": out, "ram_modelli": totale, "parallelo": len(al_lavoro) > 1,
                "pool_ram": [prenotati, tetto] if tetto else None}


class Pc:
    def __init__(self):
        self.cpu_prima = self._cpu()
        self.cont_prima = {}
        self.nomi, self.nomi_t = {}, 0
        self.temp = None
        for d in (f"/sys/class/hwmon/{x}" for x in os.listdir("/sys/class/hwmon")):
            if open(os.path.join(d, "name")).read().strip() in SENSORI:
                self.temp = os.path.join(d, "temp1_input")   # temp1 = tutto il processore

    def gruppo_ai(self):
        """cgroup del container dei modelli, senza /sys/fs/cgroup."""
        self._nomi()
        return next((k[3:].removeprefix(CGROUP) for k, n in self.nomi.items() if n == CONTAINER_AI and k.startswith("cg:")), "")

    @staticmethod
    def _cpu():
        v = [int(x) for x in open("/proc/stat").readline().split()[1:]]
        return sum(v), v[3] + v[4]

    def stato(self):
        mem = {}
        for riga in open("/proc/meminfo"):
            k, v = riga.split(":", 1)
            mem[k] = int(v.split()[0]) * 1024
        tot, idle = self._cpu()
        dt, di = tot - self.cpu_prima[0], idle - self.cpu_prima[1]
        self.cpu_prima = (tot, idle)
        cpu = round(100 * (1 - di / dt), 1) if dt else 0.0
        temp = None
        if self.temp:
            try:
                temp = round(int(open(self.temp).read()) / 1000)
            except OSError:
                pass
        gruppo = self.gruppo_ai()
        ai, tetto = leggi_cg(CGROUP + gruppo) if gruppo else None, 0
        try:
            limite = open(CGROUP + gruppo + "/memory.max").read().strip() if gruppo else ""
            tetto = int(limite) if limite.isdigit() else 0
        except OSError:
            pass
        return {"ram_usata": mem["MemTotal"] - mem["MemAvailable"], "ram_totale": mem["MemTotal"],
                "swap_usata": mem.get("SwapTotal", 0) - mem.get("SwapFree", 0), "cpu": cpu, "cpu_n": os.cpu_count(),
                "carico": [round(x, 2) for x in os.getloadavg()], "temp": temp,
                "ai_ram": ai[0] if ai else None, "ai_tetto": tetto}

    def _nomi(self):
        if time.monotonic() - self.nomi_t < 60:
            return
        self.nomi_t = time.monotonic()
        nomi = {"cg:" + CGROUP + k: n for k, n in CGROUP_FISSI.items()}
        try:
            r = subprocess.run([CONTENITORI, "ps", "--no-trunc", "--format", "{{.ID}} {{.Names}}"], capture_output=True, text=True, timeout=20)
            nomi.update({"cg:" + CGROUP + CGROUP_CONTAINER.format(id=i, uid=os.getuid()): n for i, n in (x.split(" ", 1) for x in r.stdout.split("\n") if " " in x)})
        except Exception as e:
            print(CONTENITORI, "⟦messaggi.ps_non_riuscito⟧", e, flush=True)
        for p in os.listdir("/proc"):   # macchine virtuali: processi qemu con «-name <vm>»
            if not p.isdigit():
                continue
            try:
                arg = open(f"/proc/{p}/cmdline", "rb").read().split(b"\0")
            except OSError:
                continue
            if arg and arg[0].endswith(b"qemu-system-x86_64") and b"-name" in arg:
                nomi["pid:" + p] = arg[arg.index(b"-name") + 1].decode().split(",")[0] + " (VM)"
        self.nomi = nomi

    def container(self):
        self._nomi()
        ora = time.monotonic()
        out, adesso = [], {}
        for k, nome in self.nomi.items():
            if k.startswith("cg:"):
                v = leggi_cg(k[3:])
            else:
                try:
                    s = open(f"/proc/{k[4:]}/stat").read().rsplit(")", 1)[1].split()
                    v = (rss(k[4:]), (int(s[11]) + int(s[12])) * 1_000_000 // TICK)
                except (OSError, IndexError, ValueError):
                    v = None
            if not v:
                continue
            mem, uso = v
            adesso[k] = (ora, uso)
            prima = self.cont_prima.get(k)
            cpu = round((uso - prima[1]) / 1e6 / (ora - prima[0]) * 100 / os.cpu_count(), 1) if prima and ora > prima[0] else None
            out.append({"nome": nome, "cpu": cpu, "ram": mem})
        self.cont_prima = adesso
        return sorted(out, key=lambda x: -x["ram"])


def main():
    os.makedirs(USCITA, exist_ok=True)
    llama, pc = Llama(), Pc()
    time.sleep(1)
    while True:
        inizio = time.monotonic()
        try:
            dati = {"t": round(time.time()), "passo": PASSO, "pc": pc.stato(), "container": pc.container(), "coda": llama.coda(), **llama.stato(pc.gruppo_ai())}
            tmp = os.path.join(USCITA, ".stato.json.tmp")
            with open(tmp, "w") as f:
                json.dump(dati, f, ensure_ascii=False, separators=(",", ":"))
            os.chmod(tmp, 0o644)
            os.replace(tmp, os.path.join(USCITA, "stato.json"))
        except Exception as e:
            print("⟦messaggi.giro_non_riuscito⟧", type(e).__name__, e, flush=True)
        time.sleep(max(0.5, PASSO - (time.monotonic() - inizio)))


if __name__ == "__main__":
    main()
