#!/usr/bin/env python3
"""Face service for PhotoMaker, started by llama-swap.

Why it exists: PhotoMaker in stable-diffusion.cpp runs only as a DGL program, and sd-server accepts DGL jobs only from
local requests (remote 127.0.0.1 and Host localhost/127.0.0.1: routes_dgl.cpp, local_origin). This service:
  1. starts its own child sd-server on a free local port (same options as the other entries, nice 19)
  2. receives simple requests (prompt, photos, parameters) from the Open WebUI "Faces" tool
  3. for PhotoMaker v2 computes the face embedding with InsightFace (buffalo_l, CPU only)
  4. writes the photos (cropped on the face) to a job folder, builds the DGL program and sends it to sd-server;
     then forwards the job status and the result

Endpoints (all JSON):
  GET  /health                     200 when sd-server is ready (llama-swap checkEndpoint)
  GET  /photomaker/info            available versions, InsightFace yes/no, files found
  POST /photomaker/jobs            {versione, prompt, negative_prompt, images[b64], width, height,
                                    steps, cfg, style_strength, seed, ritaglio} -> sd-server job
  GET  /photomaker/jobs/<id>       job status (forwarded from sd-server)
  POST /photomaker/jobs/<id>/cancel
       sd-server cannot cancel DGL jobs (404): the service then restarts its sd-server, so the job stops at once

Usage (from llama-swap):
  servizio_volti.py --port ${PORT} --sd-server <sd-server> --model-dir /srv/modelli/immagini --base <SDXL checkpoint>
                    --pm-v1 <file> --pm-v2 <file> -t 10"""

import argparse
import asyncio
import base64
import io
import json
import os
import shutil
import signal
import socket
import sys
import tempfile
import time

from aiohttp import ClientSession, ClientTimeout, web

ARG = None
FIGLIO = None
PORTA_SD = None
CARTELLA_LAVORI = None
_insightface = {"app": None, "errore": None}


# ----------------------------------------------------------------------------------------------
# sd-server figlio
# ----------------------------------------------------------------------------------------------
def porta_libera() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


async def avvia_sd_server():
    global FIGLIO, PORTA_SD
    PORTA_SD = porta_libera()
    comando = [ARG.sd_server, "--listen-ip", "127.0.0.1", "--listen-port", str(PORTA_SD), "-t", str(ARG.threads)]
    for cartella in ARG.model_dir:
        comando += ["--model-dir", cartella]
    comando += ARG.sd_extra
    if ARG.nice:
        comando = ["nice", "-n", str(ARG.nice)] + comando
    print("servizio-volti: avvio", " ".join(comando), flush=True)
    # sd-server scrive in output/ della cartella di lavoro: una cartella sua
    os.makedirs(ARG.workdir, exist_ok=True)
    FIGLIO = await asyncio.create_subprocess_exec(*comando, cwd=ARG.workdir)


async def sd_pronto(sessione) -> bool:
    try:
        async with sessione.get(f"http://127.0.0.1:{PORTA_SD}/v1/models", timeout=ClientTimeout(total=3)) as r:
            return r.status == 200
    except Exception:
        return False


def chiudi_figlio(*_):
    if FIGLIO and FIGLIO.returncode is None:
        try:
            FIGLIO.terminate()
        except ProcessLookupError:
            pass


# ----------------------------------------------------------------------------------------------
# InsightFace (facoltativo: senza, c'è solo PhotoMaker v1 e niente ritaglio sul volto)
# ----------------------------------------------------------------------------------------------
def insightface():
    if _insightface["app"] is not None or _insightface["errore"]:
        return _insightface["app"]
    try:
        from insightface.app import FaceAnalysis

        app = FaceAnalysis(name="buffalo_l", root=ARG.insightface_root, providers=["CPUExecutionProvider"],
                           allowed_modules=["detection", "recognition"])
        app.prepare(ctx_id=-1, det_size=(640, 640))
        _insightface["app"] = app
    except Exception as e:  # pacchetto o modelli mancanti
        _insightface["errore"] = f"{type(e).__name__}: {e}"
    return _insightface["app"]


def analizza(app, immagine_rgb):
    """Volti trovati (il più grande per primo), riducendo la finestra di ricerca se serve (scripts/face_detect.py)."""
    import numpy as np

    bgr = np.asarray(immagine_rgb)[:, :, ::-1]
    for lato in [640, 576, 512, 448, 384, 320, 256]:
        app.det_model.input_size = (lato, lato)
        volti = app.get(bgr)
        if volti:
            return sorted(volti, key=lambda f: (f.bbox[2] - f.bbox[0]) * (f.bbox[3] - f.bbox[1]), reverse=True)
    return []


def ritaglia(immagine, bbox, margine: float = 1.8):
    """Ritaglio quadrato centrato sul volto, lato = margine × lato maggiore del riquadro del volto."""
    x0, y0, x1, y1 = [float(v) for v in bbox]
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2 - 0.1 * (y1 - y0)
    lato = max(x1 - x0, y1 - y0) * margine
    lato = min(lato, max(immagine.size))
    sx, sy = max(0, cx - lato / 2), max(0, cy - lato / 2)
    ex, ey = min(immagine.width, sx + lato), min(immagine.height, sy + lato)
    return immagine.crop((int(sx), int(sy), int(ex), int(ey)))


# ----------------------------------------------------------------------------------------------
# Programma DGL (dal modello docs/dgl/photo_maker/photomaker-v1/v2-sdxl.dgl di sd.cpp)
# ----------------------------------------------------------------------------------------------
def stringa_dgl(testo: str) -> str:
    return '"' + str(testo).replace("\\", "\\\\").replace('"', '\\"').replace("\r", " ").replace("\n", " ") + '"'


def programma(p: dict, cartella: str, versione: str) -> str:
    pm = ARG.pm_v2 if versione == "v2" else ARG.pm_v1
    righe_var = {
        "weights": stringa_dgl(ARG.base),
        "vae_path": stringa_dgl(ARG.vae or ARG.base),
        "model_path": stringa_dgl(pm),
        "image_dir": stringa_dgl(cartella),
        "embedding_path": stringa_dgl(os.path.join(cartella, "id_embeds.npy")),
        "prompt": stringa_dgl(p["prompt"]),
        "negative_prompt": stringa_dgl(p.get("negative_prompt") or ""),
        "seed": str(int(p["seed"])),
        "width": str(int(p["width"])),
        "height": str(int(p["height"])),
        "steps": str(int(p["steps"])),
        "cfg_scale": repr(float(p["cfg"])),
        "method": stringa_dgl(ARG.metodo),
        "scheduler": stringa_dgl(ARG.scheduler),
        "style_strength": repr(float(p["style_strength"])),
    }
    var = "\n".join(f"    {k} = {v}" for k, v in righe_var.items())
    identita = "photomaker::encode_images(photomaker, images, id_embedding = tensor::load(embedding_path))" if versione == "v2" else "photomaker::encode_images(photomaker, images)"
    # CFG 1: niente prompt negativo (sarebbe un secondo passaggio della rete a ogni passo, inutile)
    guida = (
        "    neg = predictor(unet, encode_prompt(text, negative_prompt, width = width, height = height))\n"
        "    guided = cfg(pos, neg, scale = cfg_scale)\n"
        if float(p["cfg"]) > 1.0
        else "    guided = pos\n"
    )
    return f"""# servizio-volti: PhotoMaker {versione}
var {{
{var}
}}

fn main() {{
    base_unet = load_unet(weights)
    text = load_text_encoder(weights)
    vae = load_vae(vae_path)
    photomaker = photomaker::load(model_path, family = "sdxl")
    photomaker_lora = load_lora(model_path)
    unet = apply_lora(base_unet, photomaker_lora)
    images = image::load_dir(image_dir)
    tokens = {identita}
    conditions = photomaker::encode_prompt(text, prompt, tokens, width = width, height = height)
    fused = photomaker::apply(conditions.condition, photomaker, tokens, conditions.mask)
    plain_predictor = predictor(unet, conditions.plain)
    identity_predictor = predictor(unet, fused)
    pos = switch_predictor(plain_predictor, identity_predictor, after_steps = math::floor(steps * style_strength / 100))
{guida}    base = tensor::zeros(latent_shape(vae, width = width, height = height))
    sigmas = make_sigmas(guided, latent = base, steps = steps, scheduler = scheduler)
    rng = make_rng("cuda", seed = seed)
    start = add_noise(guided, base, tensor::randn_like(base, rng = rng), sigma = sigmas[0])
    latent = sample(start, sigmas, predict = guided, method = method, rng = rng)
    output = vae_decode(vae, unet_to_vae_latents(vae, latent))
    return image::encode(output)
}}
"""


# ----------------------------------------------------------------------------------------------
# HTTP
# ----------------------------------------------------------------------------------------------
def errore(stato: int, messaggio: str):
    return web.json_response({"error": messaggio}, status=stato)


async def health(request):
    if FIGLIO is None or FIGLIO.returncode is not None:
        return errore(503, "sd-server non è in esecuzione")
    if not await sd_pronto(request.app["sessione"]):
        return errore(503, "sd-server in avvio")
    return web.json_response({"ok": True})


async def info(request):
    app = await asyncio.to_thread(insightface)
    versioni = ["v1"] if os.path.isfile(ARG.pm_v1 or "") else []
    if app is not None and os.path.isfile(ARG.pm_v2 or ""):
        versioni.append("v2")
    return web.json_response({
        "versioni": versioni,
        "insightface": app is not None,
        "insightface_errore": _insightface["errore"],
        "base": os.path.basename(ARG.base),
        "metodo": ARG.metodo, "scheduler": ARG.scheduler,
    })


async def crea_lavoro(request):
    from PIL import Image, ImageOps

    try:
        p = await request.json()
    except Exception:
        return errore(400, "JSON non valido")
    versione = str(p.get("versione") or "v1")
    immagini_b64 = [x for x in (p.get("images") or []) if isinstance(x, str) and x]
    if not str(p.get("prompt") or "").strip():
        return errore(400, "manca il prompt")
    if " img" not in f" {p['prompt']}" and "img" not in str(p["prompt"]).split():
        return errore(400, "il prompt deve contenere la parola img dopo il soggetto (es. 'a woman img')")
    if not immagini_b64:
        return errore(400, "manca almeno una foto del volto")
    for chiave, predefinito in (("width", 1024), ("height", 1024), ("steps", 6), ("cfg", 1.0), ("style_strength", 20.0), ("seed", -1)):
        p.setdefault(chiave, predefinito)
    if int(p["seed"]) < 0:
        p["seed"] = int.from_bytes(os.urandom(4), "little") & 0x7FFFFFFF

    app_volti = await asyncio.to_thread(insightface) if (versione == "v2" or p.get("ritaglio", True)) else None
    if versione == "v2" and app_volti is None:
        return errore(400, f"PhotoMaker v2 richiede InsightFace, che qui non funziona ({_insightface['errore']}); usa la v1")

    cartella = tempfile.mkdtemp(prefix="pm-", dir=CARTELLA_LAVORI)
    note, dati_volto = [], []
    try:
        for i, b64 in enumerate(immagini_b64[: int(ARG.max_foto)]):
            immagine = ImageOps.exif_transpose(Image.open(io.BytesIO(base64.b64decode(b64)))).convert("RGB")
            if app_volti is not None:
                volti = await asyncio.to_thread(analizza, app_volti, immagine)
                if not volti:
                    if versione == "v2":
                        raise ValueError(f"nella foto {i + 1} non trovo un volto")
                    note.append(f"no face found in photo {i + 1}: used whole")
                else:
                    if len(volti) > 1:
                        note.append(f"photo {i + 1} has {len(volti)} faces: the largest was used")
                    if p.get("ritaglio", True):
                        immagine = ritaglia(immagine, volti[0].bbox)
                    dati_volto.append(volti[0].embedding)
            if max(immagine.size) > 1024:
                immagine.thumbnail((1024, 1024), Image.LANCZOS)
            immagine.save(os.path.join(cartella, f"{i:02d}.png"))
        # Con una foto sola PhotoMaker v1 (un posto per foto) dà un tensore senza la seconda dimensione, che sd.cpp rifiuta
        # ("PhotoMaker tokens must have shape [2048, slots]"): la stessa foto due volte occupa due posti.
        if versione == "v1" and len(immagini_b64[: int(ARG.max_foto)]) == 1:
            shutil.copyfile(os.path.join(cartella, "00.png"), os.path.join(cartella, "01.png"))
        if versione == "v2":
            import numpy as np

            np.save(os.path.join(cartella, "id_embeds.npy"), np.stack([np.asarray(e, dtype=np.float32) for e in dati_volto]), allow_pickle=False)
    except (ValueError, OSError) as e:   # OSError: a file that is not an image
        shutil.rmtree(cartella, ignore_errors=True)
        return errore(400, str(e))

    sorgente = programma(p, cartella, versione)
    if not await aspetta_sd(request.app):  # dopo un annullamento sd-server può essere in riavvio
        shutil.rmtree(cartella, ignore_errors=True)
        return errore(503, "sd-server non pronto")
    with open(os.path.join(cartella, "programma.dgl"), "w") as f:
        f.write(sorgente)
    async with request.app["sessione"].post(
        f"http://127.0.0.1:{PORTA_SD}/sdcpp/v1/dgl/jobs",
        json={"source": sorgente},
        headers={"Host": f"127.0.0.1:{PORTA_SD}"},
    ) as r:
        testo = await r.text()
        if r.status >= 400:
            shutil.rmtree(cartella, ignore_errors=True)
            return web.Response(text=testo, status=r.status, content_type="application/json")
        lavoro = json.loads(testo)
    request.app["cartelle"][str(lavoro.get("id"))] = (cartella, time.time())
    # Where to follow the job comes from sd-server (poll_url): master-1248 replaced /sdcpp/v1/dgl/jobs/<id> with /sdcpp/v1/jobs/<id>
    request.app["indirizzi"][str(lavoro.get("id"))] = str(lavoro.get("poll_url") or f"/sdcpp/v1/jobs/{lavoro.get('id')}")
    lavoro["seed"] = int(p["seed"])
    lavoro["note"] = note
    lavoro["foto_usate"] = min(len(immagini_b64), int(ARG.max_foto))
    return web.json_response(lavoro, status=202)


async def inoltra(request, metodo: str, percorso: str):
    async with request.app["sessione"].request(
        metodo, f"http://127.0.0.1:{PORTA_SD}{percorso}", json={} if metodo == "POST" else None,
        headers={"Host": f"127.0.0.1:{PORTA_SD}"},
    ) as r:
        return r.status, await r.read()


async def stato_lavoro(request):
    i = request.match_info["id"]
    if i in request.app["annullati"]:
        return web.json_response({"id": i, "status": "cancelled"})
    codice, corpo = await inoltra(request, "GET", request.app["indirizzi"].get(i, f"/sdcpp/v1/jobs/{i}"))
    try:
        if json.loads(corpo).get("status") in ("completed", "failed", "cancelled"):
            pulisci(request.app, i)
    except Exception:
        pass
    return web.Response(body=corpo, status=codice, content_type="application/json")


async def annulla(request):
    i = request.match_info["id"]
    try:
        codice, corpo = await inoltra(request, "POST", f"/sdcpp/v1/jobs/{i}/cancel")
    except Exception:
        codice, corpo = 502, b"{}"
    if codice < 400:
        return web.Response(body=corpo, status=codice, content_type="application/json")
    # lavoro DGL: sd-server non lo annulla; se è ancora in corso si ferma chiudendo sd-server
    try:
        st, testo = await inoltra(request, "GET", request.app["indirizzi"].get(i, f"/sdcpp/v1/jobs/{i}"))
        stato = json.loads(testo).get("status") if st < 400 else None
    except Exception:
        stato = None
    if stato in ("completed", "failed", "cancelled") or stato is None:
        return web.json_response({"id": i, "status": stato or "unknown"})
    print(f"servizio-volti: annullo il lavoro {i} ({stato}) riavviando sd-server", flush=True)
    # in background: il tool aspetta la risposta solo 5 s; i lavori nuovi aspettano la fine del riavvio
    request.app["riavvio"] = True
    asyncio.ensure_future(riavvia_sd_server(request.app))
    request.app["annullati"].add(i)
    pulisci(request.app, i)
    return web.json_response({"id": i, "status": "cancelled", "note": "sd-server restarted"})


async def riavvia_sd_server(app):
    async with app["blocco_riavvio"]:
        try:
            app["sorveglia"].cancel()
            chiudi_figlio()
            try:
                await asyncio.wait_for(FIGLIO.wait(), timeout=5)
            except asyncio.TimeoutError:
                FIGLIO.kill()
                await FIGLIO.wait()
            await avvia_sd_server()
            app["sorveglia"] = asyncio.ensure_future(sorveglia())
        finally:
            app["riavvio"] = False


async def aspetta_sd(app, scadenza=180) -> bool:
    fine = time.time() + scadenza
    while time.time() < fine:
        if not app["riavvio"] and FIGLIO is not None and FIGLIO.returncode is None and await sd_pronto(app["sessione"]):
            return True
        await asyncio.sleep(1)
    return False


async def sorveglia():
    await FIGLIO.wait()
    print(f"servizio-volti: sd-server terminato (codice {FIGLIO.returncode}), esco", flush=True)
    os.kill(os.getpid(), signal.SIGTERM)


def pulisci(app, id_lavoro=None):
    adesso = time.time()
    for i, (cartella, quando) in list(app["cartelle"].items()):
        if i == id_lavoro or adesso - quando > 6 * 3600:
            shutil.rmtree(cartella, ignore_errors=True)
            app["cartelle"].pop(i, None)


async def all_avvio(app):
    app["sessione"] = ClientSession(timeout=ClientTimeout(total=None, sock_connect=10, sock_read=600))
    app["cartelle"] = {}
    app["indirizzi"] = {}
    app["annullati"] = set()
    app["riavvio"] = False
    app["blocco_riavvio"] = asyncio.Lock()
    await avvia_sd_server()
    app["sorveglia"] = asyncio.ensure_future(sorveglia())


async def alla_chiusura(app):
    app["sorveglia"].cancel()
    chiudi_figlio()
    if FIGLIO:
        try:
            await asyncio.wait_for(FIGLIO.wait(), timeout=10)
        except asyncio.TimeoutError:
            FIGLIO.kill()
    await app["sessione"].close()
    shutil.rmtree(CARTELLA_LAVORI, ignore_errors=True)


def main():
    global ARG, CARTELLA_LAVORI
    a = argparse.ArgumentParser()
    a.add_argument("--port", type=int, required=True)
    a.add_argument("--host", default="127.0.0.1")
    a.add_argument("--sd-server", required=True)
    a.add_argument("--model-dir", action="append", default=[])
    a.add_argument("-t", "--threads", type=int, default=10)
    a.add_argument("--nice", type=int, default=19)
    a.add_argument("--base", required=True, help="checkpoint SDXL (un solo file con UNet, testo e VAE)")
    a.add_argument("--vae", default="", help="VAE separato (vuoto = quello del checkpoint)")
    a.add_argument("--pm-v1", default="")
    a.add_argument("--pm-v2", default="")
    a.add_argument("--metodo", default="dpm++2m")
    a.add_argument("--scheduler", default="karras")
    a.add_argument("--max-foto", type=int, default=4)
    a.add_argument("--insightface-root", default=os.path.expanduser("~/.insightface"))
    a.add_argument("--workdir", default=os.path.expanduser("~/.cache/servizio-volti"))
    a.add_argument("sd_extra", nargs="*", help="altre opzioni per sd-server, dopo --")
    ARG = a.parse_args()
    CARTELLA_LAVORI = tempfile.mkdtemp(prefix="lavori-", dir=os.makedirs(ARG.workdir, exist_ok=True) or ARG.workdir)

    app = web.Application(client_max_size=64 * 1024 * 1024)
    app.router.add_get("/health", health)
    app.router.add_get("/photomaker/info", info)
    app.router.add_post("/photomaker/jobs", crea_lavoro)
    app.router.add_get("/photomaker/jobs/{id}", stato_lavoro)
    app.router.add_post("/photomaker/jobs/{id}/cancel", annulla)
    app.on_startup.append(all_avvio)
    app.on_cleanup.append(alla_chiusura)
    web.run_app(app, host=ARG.host, port=ARG.port, print=lambda *_: print(f"servizio-volti: in ascolto su {ARG.host}:{ARG.port}", flush=True))


if __name__ == "__main__":
    sys.exit(main())
