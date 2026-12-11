#!/usr/bin/env python3
"""Small client for the Open WebUI API (http://127.0.0.1:3000), with the admin API key in
~/.local/share/ai/.owui-chiave (never printed).
As a module (import owui; owui.api("GET", "/api/v1/tools/")) or from the command line:
  owui.py backup            copies the DB and exports models, tools and config to owui/backup-<date>/ (mode 700)
  owui.py get /path         prints the JSON (careful: the config contains keys)"""
import json, os, sqlite3, sys, time, urllib.request

BASE = os.environ.get("OWUI_BASE") or "http://127.0.0.1:3000"   # OWUI_BASE: un'altra istanza
CHIAVE = open(os.path.expanduser("~/.local/share/ai/.owui-chiave")).read().strip()
DB = os.path.expanduser("~/.local/share/ai/open-webui/data/webui.db")


def api(metodo, percorso, corpo=None, scadenza=600):
    dati = json.dumps(corpo).encode() if corpo is not None else None
    r = urllib.request.Request(BASE + percorso, data=dati, method=metodo,
                               headers={"Authorization": f"Bearer {CHIAVE}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(r, timeout=scadenza) as risp:
            testo = risp.read().decode()
    except urllib.error.HTTPError as e:
        raise SystemExit(f"{metodo} {percorso}: HTTP {e.code} {e.read().decode()[:500]}")
    return json.loads(testo) if testo else None


def backup():
    d = os.path.expanduser(time.strftime("~/.local/share/ai/owui/backup-%Y%m%d-%H%M%S"))
    os.makedirs(d, mode=0o700)
    src = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    dst = sqlite3.connect(os.path.join(d, "webui.db"))
    src.backup(dst); dst.close(); src.close()
    for nome, p in [("modelli", "/api/v1/models/export"), ("strumenti", "/api/v1/tools/export"),
                    ("config", "/api/v1/configs/export"), ("config-modelli", "/api/v1/configs/models"),
                    ("immagini", "/api/v1/images/config")]:
        with open(os.path.join(d, nome + ".json"), "w") as f:
            json.dump(api("GET", p), f, ensure_ascii=False, indent=1)
    for t in api("GET", "/api/v1/tools/"):
        with open(os.path.join(d, f"valvole-{t['id']}.json"), "w") as f:
            json.dump(api("GET", f"/api/v1/tools/id/{t['id']}/valves"), f, ensure_ascii=False, indent=1)
    os.system(f"chmod -R go-rwx {d}")
    print(d); os.system(f"ls -la {d}")


if __name__ == "__main__":
    if sys.argv[1] == "backup":
        backup()
    elif sys.argv[1] == "get":
        print(json.dumps(api("GET", sys.argv[2]), ensure_ascii=False, indent=1))
