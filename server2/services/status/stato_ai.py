#!/usr/bin/env python3
"""Status of the local AI for the status bar of Open WebUI (user service stato-ai.service).

Every PASSO seconds (5) it writes uscita/stato.json (atomic write), which the open-webui container mounts read-only in
/app/backend/open_webui/static/stato (compose.yaml) and loader.js reads from /static/stato/stato.json while the page is visible.
- PC: memory, swap, CPU, load, CPU temperature (k10temp Tctl).
- Docker containers: CPU and memory from the cgroup v2 files (no `docker stats`, which is expensive); names from `docker ps`
  every 60 s.
- Models: state and requests from the event stream of llama-swap (/api/events), GiB declared in the capacity router, minutes to
  the TTL. A model is "at work" with a request in progress, with two or more requests in 8 s, or when its process (found from the
  port in /running) uses more than 1.5 cores: the calls through /upstream/<model> do not count as requests for llama-swap.
It only reads: no keys and no chat content in the file. Anyone who can open the page can read it: /static asks for no login."""
import http.client
import json
import os
import subprocess
import threading
import time

import yaml

AI = os.path.expanduser("~/.local/share/ai")
USCITA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "uscita")
PASSO = 5.0
LLAMA = ("127.0.0.1", 8080)
CONFIG = os.path.join(AI, "config/llama-swap/config.yaml")
CGROUP = "/sys/fs/cgroup/system.slice/docker-{}.scope"


def chiave():
    for riga in open(os.path.join(AI, ".env")):
        if riga.startswith("LLAMA_API_KEY="):
            return riga.split("=", 1)[1].strip().strip("\"'")
    return ""


class Llama:
    """Stato di llama-swap dal flusso di eventi (Server-Sent Events), aggiornato in un thread."""

    def __init__(self):
        self.modelli = {}        # id -> {"nome", "stato"}
        self.richieste = {}      # id richiesta -> modello
        self.ultima = {}         # modello -> ultima attività (fine di una richiesta o caricamento)
        self.collegato = False
        self.config_mtime = 0
        self.ttl, self.ram, self.tetto = {}, {}, 0
        self.inizi = {}
        self.pid = {}            # porta -> pid del processo del modello
        self.cpu_prima = {}      # pid -> (tick di CPU, istante)
        threading.Thread(target=self._ascolta, daemon=True).start()

    def leggi_config(self):
        try:
            m = os.path.getmtime(CONFIG)
            if m == self.config_mtime:
                return
            c = yaml.safe_load(open(CONFIG))
            globale = int(c.get("globalTTL") or 0)
            self.ttl = {k: int(v.get("ttl", globale) or 0) for k, v in (c.get("models") or {}).items()}
            self.ram = {k: (v.get("capacities") or {}).get("ram", 0) for k, v in (c.get("models") or {}).items()}
            router = (c.get("routing") or {}).get("router") or {}
            pools = ((router.get("settings") or {}).get("capacity") or {}).get("pools") or {}
            self.tetto = pools.get("ram", 0)
            self.config_mtime = m
        except Exception as e:
            print("config di llama-swap non letta:", e, flush=True)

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
                            print("evento non letto:", e, riga[:120], flush=True)
            except TimeoutError:
                if self.collegato and not nuovo:
                    continue
                print("llama-swap non risponde (timeout)", flush=True)
            except Exception as e:
                print("llama-swap non raggiungibile:", type(e).__name__, str(e)[:120], flush=True)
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

    def _processo(self, porta):
        """pid del processo di un container Docker che ha la porta nella riga di comando (cache; si rifà se non c'è più)."""
        pid = self.pid.get(porta)
        if pid and os.path.exists(f"/proc/{pid}"):
            return pid
        for p in os.listdir("/proc"):
            if not p.isdigit():
                continue
            try:
                if "/system.slice/docker-" not in open(f"/proc/{p}/cgroup").read():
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

    def stato(self):
        self.leggi_config()
        ora = time.time()
        corre = self._running()
        in_corso = {}
        for m in list(self.richieste.values()):
            in_corso[m] = in_corso.get(m, 0) + 1
        for m, t in list(self.inizi.items()):
            self.inizi[m] = [x for x in t if ora - x < 8]
            if len(self.inizi[m]) >= 2:
                in_corso[m] = max(in_corso.get(m, 0), 1)
        out, usata = [], 0
        for mid, m in sorted(self.modelli.items()):
            if m["stato"] in ("stopped", "shutdown", ""):
                continue
            porta = str(corre.get(mid, {}).get("proxy") or "").rsplit(":", 1)[-1]
            pid = self._processo(porta) if porta.isdigit() else None
            cpu = self._cpu_processo(pid) if pid else None
            if cpu is not None and cpu > 150 and m["stato"] == "ready":
                in_corso[mid] = max(in_corso.get(mid, 0), 1)
                self.ultima[mid] = ora
            ram = self.ram.get(mid, 0)
            usata += ram
            ttl = self.ttl.get(mid, 0)
            resta = None
            if ttl and not in_corso.get(mid) and m["stato"] == "ready":
                resta = max(0, round(ttl - (ora - self.ultima.get(mid, ora))))
            out.append({"id": mid, "nome": m["nome"], "stato": m["stato"], "richieste": in_corso.get(mid, 0),
                        "ram_gib": ram, "cpu": cpu, "ttl_s": ttl, "chiude_fra_s": resta})
        al_lavoro = [m for m in out if m["richieste"]]
        return {"collegato": self.collegato, "modelli": out, "pool_ram": [usata, self.tetto], "parallelo": len(al_lavoro) > 1}


class Pc:
    def __init__(self):
        self.cpu_prima = self._cpu()
        self.cont_prima = {}
        self.nomi, self.nomi_t = {}, 0
        self.temp = next((os.path.join(d, "temp1_input") for d in (f"/sys/class/hwmon/{x}" for x in os.listdir("/sys/class/hwmon"))
                          if open(os.path.join(d, "name")).read().strip() == "k10temp"), None)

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
        return {"ram_usata": mem["MemTotal"] - mem["MemAvailable"], "ram_totale": mem["MemTotal"],
                "swap_usata": mem.get("SwapTotal", 0) - mem.get("SwapFree", 0), "cpu": cpu, "cpu_n": os.cpu_count(),
                "carico": [round(x, 2) for x in os.getloadavg()], "temp": temp}

    def container(self):
        ora = time.monotonic()
        if ora - self.nomi_t > 60:
            try:
                r = subprocess.run(["docker", "ps", "--no-trunc", "--format", "{{.ID}} {{.Names}}"], capture_output=True, text=True, timeout=20)
                self.nomi = dict(x.split(" ", 1) for x in r.stdout.split("\n") if " " in x)
            except Exception as e:
                print("docker ps non riuscito:", e, flush=True)
            self.nomi_t = ora
        out, adesso = [], {}
        for cid, nome in self.nomi.items():
            base = CGROUP.format(cid)
            try:
                # come docker stats: memoria meno la cache inattiva (i modelli in mmap restano nella cache dei file)
                mst = dict(x.split() for x in open(base + "/memory.stat"))
                mem = int(open(base + "/memory.current").read()) - int(mst.get("inactive_file", 0))
                stat = dict(x.split() for x in open(base + "/cpu.stat"))
                uso = int(stat["usage_usec"])
            except (OSError, KeyError, ValueError):
                continue
            adesso[cid] = (ora, uso)
            prima = self.cont_prima.get(cid)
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
            dati = {"t": round(time.time()), "passo": PASSO, "pc": pc.stato(), "container": pc.container(), "coda": llama.coda(), **llama.stato()}
            tmp = os.path.join(USCITA, ".stato.json.tmp")
            with open(tmp, "w") as f:
                json.dump(dati, f, ensure_ascii=False, separators=(",", ":"))
            os.chmod(tmp, 0o644)
            os.replace(tmp, os.path.join(USCITA, "stato.json"))
        except Exception as e:
            print("giro non riuscito:", type(e).__name__, e, flush=True)
        time.sleep(max(0.5, PASSO - (time.monotonic() - inizio)))


if __name__ == "__main__":
    main()
