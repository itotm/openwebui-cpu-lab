#!/usr/bin/env python3
"""Piccolo client per l'API di Open WebUI, con la chiave in ~/.owui-key (mai stampata).
Uso come modulo (import owui; owui.api("GET", "/api/v1/tools/")) o da riga di comando:
  owui.py backup            copia DB + export di modelli, strumenti e config in ~/owui/backup-<data>/ (modo 700)
  owui.py get /percorso     stampa il JSON (attenzione: la config contiene chiavi)
"""
import json, os, sqlite3, sys, time, urllib.request

BASE = os.environ.get("OWUI_BASE") or "@@OWUI_BASE@@"   # OWUI_BASE: copia di prova su un'altra porta
KEY = open(os.path.expanduser("@@OWUI_KEY@@")).read().strip()
DB = os.path.expanduser("@@OWUI_DB@@")


def api(method, path, body=None, deadline=600):
    data = json.dumps(body).encode() if body is not None else None
    r = urllib.request.Request(BASE + path, data=data, method=method,
                               headers={"Authorization": f"Bearer {KEY}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(r, timeout=deadline) as reply:
            text = reply.read().decode()
    except urllib.error.HTTPError as e:
        raise SystemExit(f"{method} {path}: HTTP {e.code} {e.read().decode()[:500]}")
    return json.loads(text) if text else None


def backup():
    d = os.path.expanduser(time.strftime("@@OWUI_FOLDER@@/backup-%Y%m%d-%H%M%S"))
    os.makedirs(d, mode=0o700)
    src = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    dst = sqlite3.connect(os.path.join(d, "webui.db"))
    src.backup(dst); dst.close(); src.close()
    for name, p in [("models", "/api/v1/models/export"), ("tools", "/api/v1/tools/export"),
                    ("config", "/api/v1/configs/export"), ("config-modelli", "/api/v1/configs/models"),
                    ("images", "/api/v1/images/config")]:
        with open(os.path.join(d, name + ".json"), "w") as f:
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
