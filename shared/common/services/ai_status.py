#!/usr/bin/env python3
"""📊 Stato dell'AI locale per la barra di Open WebUI.

Gira sull'host come servizio utente (ai-status.service). Ogni PASSO secondi scrive USCITA/status.json (scrittura atomica), che Open WebUI
serve in /static/status e loader.js legge solo con la pagina visibile. Contenuto:
- PC: RAM, swap, CPU, carico, temperatura della CPU; container dei modelli con il suo tetto di memoria;
- container (cgroup v2, niente `stats`, che costa) e macchine virtuali qemu;
- llama-swap: modelli caricati, richieste in corso, minuti alla chiusura, memoria vera del processo di ogni modello (VmRSS) e GiB
  prenotati nel router capacity; la coda unica.
Il codice è lo stesso su ogni macchina: cambiano solo i valori qui sotto, da machines/<macchina>.json.
Solo letture: niente chiavi né contenuti delle chat nel file."""
import http.client
import json
import os
import subprocess
import threading
import time

OUTPUT = os.path.expanduser("@@STATUS_OUTPUT@@")
STEP = 5.0
LLAMA = ("@@LLAMA_HOST@@", 8080)
ENV = os.path.expanduser("@@ENV_FILE@@")
READ_CONFIG = @@READ_LLAMA_CONFIG@@   # comando che stampa la configurazione di llama-swap
CONTAINERS = "@@CONTAINERS@@"
CGROUP = "/sys/fs/cgroup"
CGROUP_CONTAINER = "@@CGROUP_CONTAINER@@"   # {id} del container, {uid} dell'utente
FIXED_CGROUP = @@FIXED_CGROUPS@@   # cgroup -> nome, per i container che CONTENITORI non elenca
CONTAINER_AI = "@@CONTAINER_AI@@"   # nome del container dove girano i modelli
SENSORS = ("coretemp", "k10temp")
TICK = os.sysconf("SC_CLK_TCK")


def key():
    for line in open(ENV):
        if line.startswith("LLAMA_API_KEY="):
            return line.split("=", 1)[1].strip().strip("\"'")
    return ""


def read_cg(base):
    """(memoria come docker stats: memory.current meno inactive_file, microsecondi di CPU) o None."""
    try:
        mst = dict(x.split() for x in open(base + "/memory.stat"))
        mem = int(open(base + "/memory.current").read()) - int(mst.get("inactive_file", 0))
        use = int(dict(x.split() for x in open(base + "/cpu.stat"))["usage_usec"])
        return mem, use
    except (OSError, KeyError, ValueError):
        return None


def rss(pid):
    try:
        for line in open(f"/proc/{pid}/status"):
            if line.startswith("VmRSS:"):
                return int(line.split()[1]) * 1024
    except OSError:
        pass
    return 0


class Llama:
    """Stato di llama-swap: eventi (modelStatus, inflight) in un thread, più /running a ogni giro per TTL e porta."""

    def __init__(self):
        self.models = {}        # id -> {"nome", "stato"}
        self.requests = {}      # id richiesta -> modello
        self.last = {}         # modello -> ultima attività (fine di una richiesta o caricamento)
        self.connected = False
        self.pid = {}            # porta -> pid del processo del modello
        self.cap, self.cap_read = (None, {}), 0   # router capacity: (tetto del pool ram, GiB per modello)
        self.ttl = {}            # modello -> secondi di permanenza, dalla configurazione
        # Images e gli altri strumenti di sd-server lanciano un lavoro e poi chiedono a che punto è (GET
        # /sdcpp/v1/jobs/<id> ogni 1-2 s): ogni richiesta dura un attimo. Due o più richieste negli ultimi 8 s = al lavoro.
        self.starts = {}          # modello -> istanti di inizio delle richieste recenti
        # Le chiamate a /upstream/<modello> (Images, Sounds, Video) non sono «inflight» per llama-swap: conta anche la CPU del
        # processo del modello, sopra 1,5 core nel giro = al lavoro
        self.cpu_before = {}      # pid -> (tick di CPU, istante)
        threading.Thread(target=self._listen, daemon=True).start()

    def _event(self, data):
        kind, value = data.get("type"), data.get("data")
        value = json.loads(value) if isinstance(value, str) else value
        if kind == "modelStatus":
            now = time.time()
            for m in value or []:
                before = self.models.get(m["id"], {}).get("status")
                if m.get("state") == "ready" and before != "ready":
                    self.last[m["id"]] = now
                self.models[m["id"]] = {"name": m.get("name") or m["id"], "status": m.get("state", "")}
        elif kind == "inflight":
            op = value.get("operation")
            if op == "snapshot":
                self.requests = {r["id"]: r.get("model", "") for r in value.get("requests") or []}
            elif op == "upsert" and value.get("request"):
                r = value["request"]
                if r["id"] not in self.requests:
                    self.starts.setdefault(r.get("model", ""), []).append(time.time())
                self.requests[r["id"]] = r.get("model", "")
            elif op == "remove":
                model = self.requests.pop(value.get("id"), None)
                if model:
                    self.last[model] = time.time()

    def _listen(self):
        while True:
            new = True   # finché non arriva la risposta al collegamento
            try:
                c = http.client.HTTPConnection(*LLAMA, timeout=120)
                c.request("GET", "/api/events", headers={"Authorization": "Bearer " + key(), "Accept": "text/event-stream"})
                r = c.getresponse()
                if r.status != 200:
                    raise RuntimeError(f"HTTP {r.status}")
                self.connected, new = True, False
                for line in r:
                    line = line.decode("utf-8", "replace").strip()
                    if line.startswith("data:"):
                        try:
                            self._event(json.loads(line[5:]))
                        except (ValueError, KeyError, TypeError) as e:
                            print("⟦messages.event_not_read⟧", e, line[:120], flush=True)
            except TimeoutError:
                # 120 s senza eventi sono normali a riposo, non un guasto: ci si ricollega subito senza dirlo
                # alla barra (llama-swap rimanda lo stato di modelli e richieste); se non risponde più, fallisce il collegamento nuovo
                if self.connected and not new:
                    continue
                print("⟦messages.llama_swap_does_not_answer_timeout⟧", flush=True)
            except Exception as e:
                print("⟦messages.llama_swap_not_reachable⟧", type(e).__name__, str(e)[:120], flush=True)
            self.connected = False
            self.requests = {}
            time.sleep(5)

    @staticmethod
    def _running():
        """/running di llama-swap: per ogni modello l'indirizzo del suo processo (proxy), da cui la porta."""
        try:
            c = http.client.HTTPConnection(*LLAMA, timeout=5)
            c.request("GET", "/running", headers={"Authorization": "Bearer " + key()})
            r = c.getresponse()
            return {m["model"]: m for m in json.loads(r.read()).get("running") or []} if r.status == 200 else {}
        except Exception:
            return {}

    @staticmethod
    def queue_():
        """La coda unica davanti a llama-swap ({"running": {...}, "waiting": [...]}); None se non c'è o non risponde."""
        try:
            c = http.client.HTTPConnection(*LLAMA, timeout=5)
            c.request("GET", "/queue", headers={"Authorization": "Bearer " + key()})
            r = c.getresponse()
            d = json.loads(r.read()) if r.status == 200 else None
            return d if isinstance(d, dict) and "waiting" in d else None
        except Exception:
            return None

    def _capabilities(self):
        """GiB prenotati per modello e tetto del pool ram, dalla configurazione di llama-swap (ogni 60 s). Con il router a gruppi
        restano vuoti."""
        if time.time() - self.cap_read < 60:
            return self.cap
        self.cap_read = time.time()
        try:
            import yaml
            text = subprocess.run([os.path.expanduser(x) for x in READ_CONFIG], capture_output=True, timeout=20, check=True).stdout
            c = yaml.safe_load(text) or {}
            router = (c.get("routing") or {}).get("router") or {}
            ceiling = (((router.get("settings") or {}).get("capacity") or {}).get("pools") or {}).get("ram") \
                if router.get("use") == "capacity" else None
            for_ = {k: (v.get("capacities") or {}).get("ram") for k, v in (c.get("models") or {}).items()}
            self.cap = (ceiling, for_ if ceiling else {})
            global_ = int(c.get("globalTTL") or 0)
            self.ttl = {k: int(v.get("ttl", global_) or 0) for k, v in (c.get("models") or {}).items()}
        except Exception as e:
            print("⟦messages.llama_swap_config_not_read⟧", type(e).__name__, str(e)[:120], flush=True)
        return self.cap

    def _process_cpu(self, pid):
        """CPU del processo (e dei suoi thread) dal giro prima, in % di una core."""
        try:
            fields = open(f"/proc/{pid}/stat").read().rsplit(")", 1)[1].split()
            tick = int(fields[11]) + int(fields[12])
        except (OSError, IndexError, ValueError):
            return None
        now = time.time()
        before = self.cpu_before.get(pid)
        self.cpu_before[pid] = (tick, now)
        if not before or now - before[1] <= 0:
            return None
        return round((tick - before[0]) / os.sysconf("SC_CLK_TCK") / (now - before[1]) * 100)

    def _process(self, port, group):
        """pid del processo del container dei modelli che ha la porta nella riga di comando (cache; si rifà se non c'è più)."""
        pid = self.pid.get(port)
        if pid and os.path.exists(f"/proc/{pid}"):
            return pid
        for p in os.listdir("/proc"):
            if not p.isdigit():
                continue
            try:
                if not (open(f"/proc/{p}/cgroup").read().strip().removeprefix("0::") + "/").startswith(group + "/"):
                    continue
                arg = open(f"/proc/{p}/cmdline", "rb").read().decode("utf-8", "replace").split("\0")
            except OSError:
                continue
            if arg and os.path.basename(arg[0]) in ("env", "nice", "sh", "bash"):
                continue
            if any(str(port) == b and "port" in a for a, b in zip(arg, arg[1:])):
                self.pid[port] = int(p)
                return int(p)
        return None

    def status(self, group):
        """gruppo: cgroup del container dei modelli, senza /sys/fs/cgroup (\"\" se non si conosce ancora)."""
        now = time.time()
        runs = self._running()
        in_progress = {}
        for m in list(self.requests.values()):
            in_progress[m] = in_progress.get(m, 0) + 1
        for m, t in list(self.starts.items()):
            self.starts[m] = [x for x in t if now - x < 8]
            if len(self.starts[m]) >= 2:
                in_progress[m] = max(in_progress.get(m, 0), 1)
        out, total, reserved = [], 0, 0
        ceiling, for_ = self._capabilities()
        for mid, m in sorted(self.models.items()):
            if m["status"] in ("stopped", "shutdown", ""):
                continue
            info = runs.get(mid, {})
            ttl = int(info["ttl"] or 0) if "ttl" in info else self.ttl.get(mid, 0)
            port = str(info.get("proxy") or "").rsplit(":", 1)[-1]
            pid = self._process(port, group) if port.isdigit() and group else None
            mem = rss(pid) if pid else 0
            cpu = self._process_cpu(pid) if pid else None
            if cpu is not None and cpu > 150 and m["status"] == "ready":
                in_progress[mid] = max(in_progress.get(mid, 0), 1)
                self.last[mid] = now
            total += mem
            left = None
            if ttl and not in_progress.get(mid) and m["status"] == "ready":
                left = max(0, round(ttl - (now - self.last.get(mid, now))))
            reserved += for_.get(mid) or 0
            out.append({"id": mid, "name": m["name"], "status": m["status"], "requests": in_progress.get(mid, 0),
                        "ram": mem, "ram_gib": for_.get(mid), "cpu": cpu, "ttl_s": ttl, "closes_in_s": left})
        at_work = [m for m in out if m["requests"]]
        return {"connected": self.connected, "models": out, "ram_models": total, "parallel": len(at_work) > 1,
                "pool_ram": [reserved, ceiling] if ceiling else None}


class Pc:
    def __init__(self):
        self.cpu_before = self._cpu()
        self.container_before = {}
        self.names, self.names_t = {}, 0
        self.temp = None
        for d in (f"/sys/class/hwmon/{x}" for x in os.listdir("/sys/class/hwmon")):
            if open(os.path.join(d, "name")).read().strip() in SENSORS:
                self.temp = os.path.join(d, "temp1_input")   # temp1 = tutto il processore

    def ai_group(self):
        """cgroup del container dei modelli, senza /sys/fs/cgroup."""
        self._names()
        return next((k[3:].removeprefix(CGROUP) for k, n in self.names.items() if n == CONTAINER_AI and k.startswith("cg:")), "")

    @staticmethod
    def _cpu():
        v = [int(x) for x in open("/proc/stat").readline().split()[1:]]
        return sum(v), v[3] + v[4]

    def status(self):
        mem = {}
        for line in open("/proc/meminfo"):
            k, v = line.split(":", 1)
            mem[k] = int(v.split()[0]) * 1024
        total, idle = self._cpu()
        dt, of = total - self.cpu_before[0], idle - self.cpu_before[1]
        self.cpu_before = (total, idle)
        cpu = round(100 * (1 - of / dt), 1) if dt else 0.0
        temp = None
        if self.temp:
            try:
                temp = round(int(open(self.temp).read()) / 1000)
            except OSError:
                pass
        group = self.ai_group()
        ai, ceiling = read_cg(CGROUP + group) if group else None, 0
        try:
            limit = open(CGROUP + group + "/memory.max").read().strip() if group else ""
            ceiling = int(limit) if limit.isdigit() else 0
        except OSError:
            pass
        return {"ram_used": mem["MemTotal"] - mem["MemAvailable"], "ram_total": mem["MemTotal"],
                "swap_used": mem.get("SwapTotal", 0) - mem.get("SwapFree", 0), "cpu": cpu, "cpu_n": os.cpu_count(),
                "load_average": [round(x, 2) for x in os.getloadavg()], "temp": temp,
                "ai_ram": ai[0] if ai else None, "ai_ceiling": ceiling}

    def _names(self):
        if time.monotonic() - self.names_t < 60:
            return
        self.names_t = time.monotonic()
        names = {"cg:" + CGROUP + k: n for k, n in FIXED_CGROUP.items()}
        try:
            r = subprocess.run([CONTAINERS, "ps", "--no-trunc", "--format", "{{.ID}} {{.Names}}"], capture_output=True, text=True, timeout=20)
            names.update({"cg:" + CGROUP + CGROUP_CONTAINER.format(id=i, uid=os.getuid()): n for i, n in (x.split(" ", 1) for x in r.stdout.split("\n") if " " in x)})
        except Exception as e:
            print(CONTAINERS, "⟦messages.ps_failed⟧", e, flush=True)
        for p in os.listdir("/proc"):   # macchine virtuali: processi qemu con «-name <vm>»
            if not p.isdigit():
                continue
            try:
                arg = open(f"/proc/{p}/cmdline", "rb").read().split(b"\0")
            except OSError:
                continue
            if arg and arg[0].endswith(b"qemu-system-x86_64") and b"-name" in arg:
                names["pid:" + p] = arg[arg.index(b"-name") + 1].decode().split(",")[0] + " (VM)"
        self.names = names

    def container(self):
        self._names()
        measured_at = time.monotonic()
        out, now = [], {}
        for k, name in self.names.items():
            if k.startswith("cg:"):
                v = read_cg(k[3:])
            else:
                try:
                    s = open(f"/proc/{k[4:]}/stat").read().rsplit(")", 1)[1].split()
                    v = (rss(k[4:]), (int(s[11]) + int(s[12])) * 1_000_000 // TICK)
                except (OSError, IndexError, ValueError):
                    v = None
            if not v:
                continue
            mem, use = v
            now[k] = (measured_at, use)
            before = self.container_before.get(k)
            cpu = round((use - before[1]) / 1e6 / (measured_at - before[0]) * 100 / os.cpu_count(), 1) if before and measured_at > before[0] else None
            out.append({"name": name, "cpu": cpu, "ram": mem})
        self.container_before = now
        return sorted(out, key=lambda x: -x["ram"])


def main():
    os.makedirs(OUTPUT, exist_ok=True)
    llama, pc = Llama(), Pc()
    time.sleep(1)
    while True:
        start = time.monotonic()
        try:
            data = {"t": round(time.time()), "step": STEP, "pc": pc.status(), "container": pc.container(), "queue": llama.queue_(), **llama.status(pc.ai_group())}
            tmp = os.path.join(OUTPUT, ".status.json.tmp")
            with open(tmp, "w") as f:
                json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
            os.chmod(tmp, 0o644)
            os.replace(tmp, os.path.join(OUTPUT, "status.json"))
        except Exception as e:
            print("⟦messages.round_failed⟧", type(e).__name__, e, flush=True)
        time.sleep(max(0.5, STEP - (time.monotonic() - start)))


if __name__ == "__main__":
    main()
