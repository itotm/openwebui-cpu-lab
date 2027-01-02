#!/usr/bin/env python3
"""Makes the example thumbnails of the image menu and measures the time of each entry. Runs where llama-swap runs, with
the Python of ~/venv-background plus Pillow, in a folder that holds a copy of catalog/ and of chat_voices.py.

For every entry and style of the menu with a prompt in image_catalog.ESEMPI: one image through llama-swap
(/upstream/<menu name>/sdcpp/v1/img_gen, as the Images tool does), with the LoRA and the prompt words of the valves,
seed 42, always at the area of 768×768 (880×672 at 4:3), fixed-size models too, so the times can be compared.
It saves png/<entry>.png and mini/<entry>.webp (720 px on the long side) and writes examples.json with the seconds of each
image, read by generate_loader.py and update_times.py. Entries already done at that size and prompt are skipped, so it
can be stopped and started again. Exit code 1 if an entry failed.
Usage: python3 thumbnails.py [entry ...]"""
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

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "catalog"))
import image_catalog as v  # noqa: E402
from PIL import Image  # noqa: E402

KEY = next(r.split("=", 1)[1].strip() for r in open("/etc/llama/llama-swap.env") if r.startswith("LLAMA_API_KEY="))
URL = "http://127.0.0.1:8080"
AREA = (768, 768)
SIDE = 720   # px del lato lungo: il riquadro del menu la mostra a 504 px
FORMAT = "4:3, Pixel art=1:1"


def shape(k, alias):
    """Proporzioni (a, b) del formato predefinito per la voce o lo stile k."""
    general = (4, 3)
    for entry in FORMAT.split(","):
        if "=" in entry:
            part, f = (x.strip() for x in entry.split("=", 1))
            if part.lower() in k.lower() or part.lower() in alias.lower():
                return tuple(int(x) for x in f.split(":"))
        elif entry.strip():
            general = tuple(int(x) for x in entry.strip().split(":"))
    return general


def measures(area, ratio, multiple):
    """Come _da_area e _arrotonda dello strumento Images."""
    a, b = ratio
    ratio = min(3.0, max(1 / 3, a / b))
    w = math.sqrt(area * ratio)
    arr = lambda x: max(multiple, int(round(x / multiple)) * multiple)
    return arr(w), arr(w / ratio)


def write(line):
    print(time.strftime("%F %T ") + line, flush=True)


def request(method, url, body=None, wait=900):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data, {"Content-Type": "application/json", "Authorization": f"Bearer {KEY}"},
                                 method=method)
    with urllib.request.urlopen(req, timeout=wait) as r:
        text = r.read()
    try:
        return json.loads(text) if text.strip() else {}
    except ValueError:
        return {"text": text[:200].decode(errors="replace")}


def before(valve, sep, alias):
    for entry in valve.split(sep):
        if "=" in entry:
            k, val = entry.split("=", 1)
            if k.strip() and k.strip().lower() in alias.lower():
                return val.strip()
    return ""


def lora_per(valve, alias):
    output = []
    for part in before(valve, ",", alias).split("+"):
        if part.strip():
            file, _, force = part.strip().partition(":")
            output.append({"path": file, "multiplier": float(force or 1.0)})
    return output


def voci_del_menu():
    """[(voce o stile, nome del menu)] presenti nel menu, raggruppati per voce di llama-swap (meno ricaricamenti)."""
    conf = open("/etc/llama-swap/config.yaml", encoding="utf-8").read()
    lora = set(os.listdir("/srv/models/images/lora"))
    present = {a for _, _, alias in v.image_groups(lambda k: re.search(rf"^  {re.escape(k)}:$", conf, re.M), lora)
                for a in alias}
    cons = v._suggested()
    output = []
    for k, (_, prompt) in v.EXAMPLES.items():
        if not prompt:
            continue
        alias = next((a for a in (v.menu_alias(k, k in cons), v.menu_alias(k)) if a in present), None)
        if alias:
            base = k if k in v.IMAGES else v._style(k)[0]
            output.append((base, k, alias))
    output.sort(key=lambda x: x[0])
    return [(k, a) for _, k, a in output], v.image_valves(lora)


def unisci(prefix, prompt):
    """Come lo strumento Images 1.1.0: una descrizione lunga (finisce col punto) va davanti alla scena con uno spazio,
    un prefisso corto con la virgola."""
    if not prefix:
        return prompt
    return f"{prefix} {prompt}" if prefix.rstrip().endswith(".") else f"{prefix}, {prompt}"


def testo_per(alias, prompt, valves):
    return unisci(before(valves["model_prompt"], ";", alias), prompt)


def generate(alias, prompt, valves, ratio=(1, 1)):
    root = f"{URL}/upstream/{urllib.parse.quote(alias, safe='')}"
    t0 = time.time()
    cap = request("GET", f"{root}/sdcpp/v1/capabilities", wait=900) or {}
    caricato = time.time() - t0
    text = testo_per(alias, prompt, valves)
    w, h = AREA
    try:
        multiple = max(16, int(((cap.get("runtime") or {}).get("runtime_recipe") or {}).get("size_multiple") or 16))
    except (TypeError, ValueError, AttributeError):
        multiple = 16
    w, h = measures(w * h, ratio, multiple)
    body = {"prompt": text, "width": w, "height": h, "seed": 42, "batch_count": 1, "output_format": "png"}
    lora = lora_per(valves["model_lora"], alias)
    if lora:
        body["lora"] = lora
    t1 = time.time()
    job = request("POST", f"{root}/sdcpp/v1/img_gen", body)
    while True:
        time.sleep(2)
        j = request("GET", f"{root}/sdcpp/v1/jobs/{job['id']}")
        if j.get("status") in ("completed", "failed", "cancelled"):
            break
        if time.time() - t1 > 1200:
            raise RuntimeError("più di 20 minuti")
    if j.get("status") != "completed":
        raise RuntimeError(f"lavoro {j.get('status')}: {json.dumps(j)[:300]}")
    return base64.b64decode(j["result"]["images"][0]["b64_json"]), caricato, time.time() - t1, text


def main():
    os.makedirs(os.path.join(HERE, "png"), exist_ok=True)
    os.makedirs(os.path.join(HERE, "mini"), exist_ok=True)
    f_json = os.path.join(HERE, "examples.json")
    try:
        done = json.load(open(f_json, encoding="utf-8"))
    except (OSError, ValueError):
        done = {}
    voices, valves = voci_del_menu()
    only = set(sys.argv[1:])
    errors = 0
    write(f"{len(voices)} voci con un esempio nel menu")
    try:  # la RAM libera per i modelli di immagini: si chiudono quelli caricati in llama-swap
        request("GET", f"{URL}/unload", wait=120)
        write("modelli di llama-swap chiusi")
    except Exception as e:
        write(f"unload non riuscito: {e}")
    for k, alias in voices:
        if only and k not in only:
            continue
        name = re.sub(r"[^a-z0-9]+", "-", k.lower()).strip("-")
        mini = f"mini/{name}.webp"
        f = shape(k, alias)
        if not only and k in done and os.path.exists(os.path.join(HERE, mini)) and done[k].get("shape") == f"{f[0]}:{f[1]}" \
                and done[k].get("area") == AREA[0] * AREA[1] \
                and done[k].get("prompt") == testo_per(alias, v.EXAMPLES[k][1], valves):
            continue
        try:
            png, caricato, seconds, text = generate(alias, v.EXAMPLES[k][1], valves, f)
        except Exception as e:
            errors += 1
            write(f"ERRORE {k} ({alias}): {e}")
            continue
        open(os.path.join(HERE, "png", f"{name}.png"), "wb").write(png)
        im = Image.open(io.BytesIO(png)).convert("RGB")
        im.thumbnail((SIDE, SIDE), Image.LANCZOS)
        im.save(os.path.join(HERE, mini), "WEBP", quality=72, method=6)
        done[k] = {"alias": alias, "png": f"png/{name}.png", "mini": mini, "prompt": text,
                    "caricamento_s": round(caricato, 1), "seconds": round(seconds, 1),
                    "shape": f"{f[0]}:{f[1]}", "area": AREA[0] * AREA[1], "measures": "{}x{}".format(*Image.open(io.BytesIO(png)).size)}
        json.dump(done, open(f_json, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        write(f"{k}: {round(seconds)} s (caricamento {round(caricato)} s), {os.path.getsize(os.path.join(HERE, mini)) // 1024} KiB")
    write(f"fine: {len(done)} miniature, errori {errors}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
