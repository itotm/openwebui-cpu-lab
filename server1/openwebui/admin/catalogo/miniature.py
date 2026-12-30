#!/usr/bin/env python3
"""Makes the example thumbnails of the image menu and measures the time of each entry. Runs where llama-swap runs, with
the Python of ~/venv-sfondo plus Pillow, in a folder that holds a copy of catalogo/ and of voci_chat.py.

For every entry and style of the menu with a prompt in catalogo_immagini.ESEMPI: one image through llama-swap
(/upstream/<menu name>/sdcpp/v1/img_gen, as the Images tool does), with the LoRA and the prompt words of the valves,
seed 42, always at the area of 768×768 (880×672 at 4:3), fixed-size models too, so the times can be compared.
It saves png/<entry>.png and mini/<entry>.webp (720 px on the long side) and writes esempi.json with the seconds of each
image, read by genera_loader.py and aggiorna_tempi.py. Entries already done at that size and prompt are skipped, so it
can be stopped and started again. Exit code 1 if an entry failed.
Usage: python3 miniature.py [entry ...]"""
import base64
import io
import math
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

QUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(QUI, "catalogo"))
import catalogo_immagini as v  # noqa: E402
from PIL import Image  # noqa: E402

CHIAVE = next(r.split("=", 1)[1].strip() for r in open("/etc/llama/llama-swap.env") if r.startswith("LLAMA_API_KEY="))
URL = "http://127.0.0.1:8080"
AREA = (768, 768)
LATO = 720   # px del lato lungo: il riquadro del menu la mostra a 504 px
FORMATO = "4:3, Pixel art=1:1"


def forma(k, alias):
    """Proporzioni (a, b) del formato predefinito per la voce o lo stile k."""
    generale = (4, 3)
    for voce in FORMATO.split(","):
        if "=" in voce:
            parte, f = (x.strip() for x in voce.split("=", 1))
            if parte.lower() in k.lower() or parte.lower() in alias.lower():
                return tuple(int(x) for x in f.split(":"))
        elif voce.strip():
            generale = tuple(int(x) for x in voce.strip().split(":"))
    return generale


def misure(area, proporzione, multiplo):
    """Come _da_area e _arrotonda dello strumento Images."""
    a, b = proporzione
    rapporto = min(3.0, max(1 / 3, a / b))
    w = math.sqrt(area * rapporto)
    arr = lambda x: max(multiplo, int(round(x / multiplo)) * multiplo)
    return arr(w), arr(w / rapporto)


def scrivi(riga):
    print(time.strftime("%F %T ") + riga, flush=True)


def richiesta(metodo, url, corpo=None, attesa=900):
    dati = json.dumps(corpo).encode() if corpo is not None else None
    req = urllib.request.Request(url, dati, {"Content-Type": "application/json", "Authorization": f"Bearer {CHIAVE}"},
                                 method=metodo)
    with urllib.request.urlopen(req, timeout=attesa) as r:
        testo = r.read()
    try:
        return json.loads(testo) if testo.strip() else {}
    except ValueError:
        return {"testo": testo[:200].decode(errors="replace")}


def prima(valvola, sep, alias):
    for voce in valvola.split(sep):
        if "=" in voce:
            k, val = voce.split("=", 1)
            if k.strip() and k.strip().lower() in alias.lower():
                return val.strip()
    return ""


def lora_per(valvola, alias):
    uscita = []
    for parte in prima(valvola, ",", alias).split("+"):
        if parte.strip():
            file, _, forza = parte.strip().partition(":")
            uscita.append({"path": file, "multiplier": float(forza or 1.0)})
    return uscita


def voci_del_menu():
    """[(voce o stile, nome del menu)] presenti nel menu, raggruppati per voce di llama-swap (meno ricaricamenti)."""
    conf = open("/etc/llama-swap/config.yaml", encoding="utf-8").read()
    lora = set(os.listdir("/srv/modelli/immagini/lora"))
    presenti = {a for _, _, alias in v.gruppi_immagini(lambda k: re.search(rf"^  {re.escape(k)}:$", conf, re.M), lora)
                for a in alias}
    cons = v._consigliati()
    uscita = []
    for k, (_, prompt) in v.ESEMPI.items():
        if not prompt:
            continue
        alias = next((a for a in (v.menu_alias(k, k in cons), v.menu_alias(k)) if a in presenti), None)
        if alias:
            base = k if k in v.IMMAGINI else v._stile(k)[0]
            uscita.append((base, k, alias))
    uscita.sort(key=lambda x: x[0])
    return [(k, a) for _, k, a in uscita], v.valvole_immagini(lora)


def unisci(prefisso, prompt):
    """Come lo strumento Images 1.1.0: una descrizione lunga (finisce col punto) va davanti alla scena con uno spazio,
    un prefisso corto con la virgola."""
    if not prefisso:
        return prompt
    return f"{prefisso} {prompt}" if prefisso.rstrip().endswith(".") else f"{prefisso}, {prompt}"


def testo_per(alias, prompt, valvole):
    return unisci(prima(valvole["prompt_modelli"], ";", alias), prompt)


def genera(alias, prompt, valvole, proporzione=(1, 1)):
    radice = f"{URL}/upstream/{urllib.parse.quote(alias, safe='')}"
    t0 = time.time()
    cap = richiesta("GET", f"{radice}/sdcpp/v1/capabilities", attesa=900) or {}
    caricato = time.time() - t0
    testo = testo_per(alias, prompt, valvole)
    w, h = AREA
    try:
        multiplo = max(16, int(((cap.get("runtime") or {}).get("runtime_recipe") or {}).get("size_multiple") or 16))
    except (TypeError, ValueError, AttributeError):
        multiplo = 16
    w, h = misure(w * h, proporzione, multiplo)
    corpo = {"prompt": testo, "width": w, "height": h, "seed": 42, "batch_count": 1, "output_format": "png"}
    lora = lora_per(valvole["lora_modelli"], alias)
    if lora:
        corpo["lora"] = lora
    t1 = time.time()
    lavoro = richiesta("POST", f"{radice}/sdcpp/v1/img_gen", corpo)
    while True:
        time.sleep(2)
        j = richiesta("GET", f"{radice}/sdcpp/v1/jobs/{lavoro['id']}")
        if j.get("status") in ("completed", "failed", "cancelled"):
            break
        if time.time() - t1 > 1200:
            raise RuntimeError("più di 20 minuti")
    if j.get("status") != "completed":
        raise RuntimeError(f"lavoro {j.get('status')}: {json.dumps(j)[:300]}")
    return base64.b64decode(j["result"]["images"][0]["b64_json"]), caricato, time.time() - t1, testo


def main():
    os.makedirs(os.path.join(QUI, "png"), exist_ok=True)
    os.makedirs(os.path.join(QUI, "mini"), exist_ok=True)
    f_json = os.path.join(QUI, "esempi.json")
    try:
        fatti = json.load(open(f_json, encoding="utf-8"))
    except (OSError, ValueError):
        fatti = {}
    voci, valvole = voci_del_menu()
    solo = set(sys.argv[1:])
    errori = 0
    scrivi(f"{len(voci)} voci con un esempio nel menu")
    try:  # la RAM libera per i modelli di immagini: si chiudono quelli caricati in llama-swap
        richiesta("GET", f"{URL}/unload", attesa=120)
        scrivi("modelli di llama-swap chiusi")
    except Exception as e:
        scrivi(f"unload non riuscito: {e}")
    for k, alias in voci:
        if solo and k not in solo:
            continue
        nome = re.sub(r"[^a-z0-9]+", "-", k.lower()).strip("-")
        mini = f"mini/{nome}.webp"
        f = forma(k, alias)
        if not solo and k in fatti and os.path.exists(os.path.join(QUI, mini)) and fatti[k].get("forma") == f"{f[0]}:{f[1]}" \
                and fatti[k].get("area") == AREA[0] * AREA[1] \
                and fatti[k].get("prompt") == testo_per(alias, v.ESEMPI[k][1], valvole):
            continue
        try:
            png, caricato, secondi, testo = genera(alias, v.ESEMPI[k][1], valvole, f)
        except Exception as e:
            errori += 1
            scrivi(f"ERRORE {k} ({alias}): {e}")
            continue
        open(os.path.join(QUI, "png", f"{nome}.png"), "wb").write(png)
        im = Image.open(io.BytesIO(png)).convert("RGB")
        im.thumbnail((LATO, LATO), Image.LANCZOS)
        im.save(os.path.join(QUI, mini), "WEBP", quality=72, method=6)
        fatti[k] = {"alias": alias, "png": f"png/{nome}.png", "mini": mini, "prompt": testo,
                    "caricamento_s": round(caricato, 1), "secondi": round(secondi, 1),
                    "forma": f"{f[0]}:{f[1]}", "area": AREA[0] * AREA[1], "misure": "{}x{}".format(*Image.open(io.BytesIO(png)).size)}
        json.dump(fatti, open(f_json, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        scrivi(f"{k}: {round(secondi)} s (caricamento {round(caricato)} s), {os.path.getsize(os.path.join(QUI, mini)) // 1024} KiB")
    scrivi(f"fine: {len(fatti)} miniature, errori {errori}")
    return 1 if errori else 0


if __name__ == "__main__":
    sys.exit(main())
