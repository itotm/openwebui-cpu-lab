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
  face_service.py --port ${PORT} --sd-server <sd-server> --model-dir /srv/models/images --base <SDXL checkpoint>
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
CHILD = None
SD_PORT = None
JOB_FOLDER = None
_insightface = {"app": None, "error": None}


# ----------------------------------------------------------------------------------------------
# sd-server figlio
# ----------------------------------------------------------------------------------------------
def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


async def start_sd_server():
    global CHILD, SD_PORT
    SD_PORT = free_port()
    command = [ARG.sd_server, "--listen-ip", "127.0.0.1", "--listen-port", str(SD_PORT), "-t", str(ARG.threads)]
    for folder in ARG.model_dir:
        command += ["--model-dir", folder]
    command += ARG.sd_extra
    if ARG.nice:
        command = ["nice", "-n", str(ARG.nice)] + command
    print("⟦face_service.startup⟧", " ".join(command), flush=True)
    # sd-server scrive in output/ della cartella di lavoro: una cartella sua
    os.makedirs(ARG.workdir, exist_ok=True)
    CHILD = await asyncio.create_subprocess_exec(*command, cwd=ARG.workdir)


async def sd_ready(session) -> bool:
    try:
        async with session.get(f"http://127.0.0.1:{SD_PORT}/v1/models", timeout=ClientTimeout(total=3)) as r:
            return r.status == 200
    except Exception:
        return False


def close_child(*_):
    if CHILD and CHILD.returncode is None:
        try:
            CHILD.terminate()
        except ProcessLookupError:
            pass


# ----------------------------------------------------------------------------------------------
# InsightFace (facoltativo: senza, c'è solo PhotoMaker v1 e niente ritaglio sul volto)
# ----------------------------------------------------------------------------------------------
def insightface():
    if _insightface["app"] is not None or _insightface["error"]:
        return _insightface["app"]
    try:
        from insightface.app import FaceAnalysis

        app = FaceAnalysis(name="buffalo_l", root=ARG.insightface_root, providers=["CPUExecutionProvider"],
                           allowed_modules=["detection", "recognition"])
        app.prepare(ctx_id=-1, det_size=(640, 640))
        _insightface["app"] = app
    except Exception as e:  # pacchetto o modelli mancanti
        _insightface["error"] = f"{type(e).__name__}: {e}"
    return _insightface["app"]


def analyze(app, rgb_image):
    """Volti trovati (il più grande per primo), riducendo la finestra di ricerca se serve (scripts/face_detect.py)."""
    import numpy as np

    bgr = np.asarray(rgb_image)[:, :, ::-1]
    for side in [640, 576, 512, 448, 384, 320, 256]:
        app.det_model.input_size = (side, side)
        faces = app.get(bgr)
        if faces:
            return sorted(faces, key=lambda f: (f.bbox[2] - f.bbox[0]) * (f.bbox[3] - f.bbox[1]), reverse=True)
    return []


def crop(image, bbox, margin: float = 1.8):
    """Ritaglio quadrato centrato sul volto, lato = margine × lato maggiore del riquadro del volto."""
    x0, y0, x1, y1 = [float(v) for v in bbox]
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2 - 0.1 * (y1 - y0)
    side = max(x1 - x0, y1 - y0) * margin
    side = min(side, max(image.size))
    sx, sy = max(0, cx - side / 2), max(0, cy - side / 2)
    ex, ey = min(image.width, sx + side), min(image.height, sy + side)
    return image.crop((int(sx), int(sy), int(ex), int(ey)))


# ----------------------------------------------------------------------------------------------
# Programma DGL (dal modello docs/dgl/photo_maker/photomaker-v1/v2-sdxl.dgl di sd.cpp)
# ----------------------------------------------------------------------------------------------
def dgl_string(text: str) -> str:
    return '"' + str(text).replace("\\", "\\\\").replace('"', '\\"').replace("\r", " ").replace("\n", " ") + '"'


def program(p: dict, folder: str, version: str) -> str:
    pm = ARG.pm_v2 if version == "v2" else ARG.pm_v1
    var_lines = {
        "weights": dgl_string(ARG.base),
        "vae_path": dgl_string(ARG.vae or ARG.base),
        "model_path": dgl_string(pm),
        "image_dir": dgl_string(folder),
        "embedding_path": dgl_string(os.path.join(folder, "id_embeds.npy")),
        "prompt": dgl_string(p["prompt"]),
        "negative_prompt": dgl_string(p.get("negative_prompt") or ""),
        "seed": str(int(p["seed"])),
        "width": str(int(p["width"])),
        "height": str(int(p["height"])),
        "steps": str(int(p["steps"])),
        "cfg_scale": repr(float(p["cfg"])),
        "method": dgl_string(ARG.method),
        "scheduler": dgl_string(ARG.scheduler),
        "style_strength": repr(float(p["style_strength"])),
    }
    var = "\n".join(f"    {k} = {v}" for k, v in var_lines.items())
    identity = "photomaker::encode_images(photomaker, images, id_embedding = tensor::load(embedding_path))" if version == "v2" else "photomaker::encode_images(photomaker, images)"
    # CFG 1: niente prompt negativo (sarebbe un secondo passaggio della rete a ogni passo, inutile)
    guide = (
        "    neg = predictor(unet, encode_prompt(text, negative_prompt, width = width, height = height))\n"
        "    guided = cfg(pos, neg, scale = cfg_scale)\n"
        if float(p["cfg"]) > 1.0
        else "    guided = pos\n"
    )
    return f"""# face-service: PhotoMaker {version}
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
    tokens = {identity}
    conditions = photomaker::encode_prompt(text, prompt, tokens, width = width, height = height)
    fused = photomaker::apply(conditions.condition, photomaker, tokens, conditions.mask)
    plain_predictor = predictor(unet, conditions.plain)
    identity_predictor = predictor(unet, fused)
    pos = switch_predictor(plain_predictor, identity_predictor, after_steps = math::floor(steps * style_strength / 100))
{guide}    base = tensor::zeros(latent_shape(vae, width = width, height = height))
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
def error(status: int, message: str):
    return web.json_response({"error": message}, status=status)


async def health(request):
    if CHILD is None or CHILD.returncode is not None:
        return error(503, "⟦face_service.sd_stopped⟧")
    if not await sd_ready(request.app["session"]):
        return error(503, "⟦face_service.sd_startup⟧")
    return web.json_response({"ok": True})


async def info(request):
    app = await asyncio.to_thread(insightface)
    versions = ["v1"] if os.path.isfile(ARG.pm_v1 or "") else []
    if app is not None and os.path.isfile(ARG.pm_v2 or ""):
        versions.append("v2")
    return web.json_response({
        "versions": versions,
        "insightface": app is not None,
        "insightface_error": _insightface["error"],
        "base": os.path.basename(ARG.base),
        "method": ARG.method, "scheduler": ARG.scheduler,
    })


async def create_job(request):
    from PIL import Image, ImageOps

    try:
        p = await request.json()
    except Exception:
        return error(400, "⟦face_service.json⟧")
    version = str(p.get("version") or "v1")
    images_b64 = [x for x in (p.get("images") or []) if isinstance(x, str) and x]
    if not str(p.get("prompt") or "").strip():
        return error(400, "⟦face_service.missing_prompt⟧")
    if " img" not in f" {p['prompt']}" and "img" not in str(p["prompt"]).split():
        return error(400, "⟦face_service.word_img⟧")
    if not images_b64:
        return error(400, "⟦face_service.missing_photo⟧")
    for key, default in (("width", 1024), ("height", 1024), ("steps", 6), ("cfg", 1.0), ("style_strength", 20.0), ("seed", -1)):
        p.setdefault(key, default)
    if int(p["seed"]) < 0:
        p["seed"] = int.from_bytes(os.urandom(4), "little") & 0x7FFFFFFF

    faces_app = await asyncio.to_thread(insightface) if (version == "v2" or p.get("crop", True)) else None
    if version == "v2" and faces_app is None:
        return error(400, f"⟦face_service.v2_no|error=_insightface['error']⟧")

    folder = tempfile.mkdtemp(prefix="pm-", dir=JOB_FOLDER)
    note, face_data = [], []
    try:
        for i, b64 in enumerate(images_b64[: int(ARG.max_photos)]):
            image = ImageOps.exif_transpose(Image.open(io.BytesIO(base64.b64decode(b64)))).convert("RGB")
            if faces_app is not None:
                faces = await asyncio.to_thread(analyze, faces_app, image)
                if not faces:
                    if version == "v2":
                        raise ValueError(f"⟦face_service.without_face|i=i + 1⟧")
                    note.append(f"no face found in photo {i + 1}: used whole")
                else:
                    if len(faces) > 1:
                        note.append(f"photo {i + 1} has {len(faces)} faces: the largest was used")
                    if p.get("crop", True):
                        image = crop(image, faces[0].bbox)
                    face_data.append(faces[0].embedding)
            if max(image.size) > 1024:
                image.thumbnail((1024, 1024), Image.LANCZOS)
            image.save(os.path.join(folder, f"{i:02d}.png"))
        # Con una foto sola PhotoMaker v1 (un posto per foto) dà un tensore senza la seconda dimensione, che sd.cpp rifiuta
        # ("PhotoMaker tokens must have shape [2048, slots]"): la stessa foto due volte occupa due posti.
        if version == "v1" and len(images_b64[: int(ARG.max_photos)]) == 1:
            shutil.copyfile(os.path.join(folder, "00.png"), os.path.join(folder, "01.png"))
        if version == "v2":
            import numpy as np

            np.save(os.path.join(folder, "id_embeds.npy"), np.stack([np.asarray(e, dtype=np.float32) for e in face_data]), allow_pickle=False)
    except (ValueError, OSError) as e:   # OSError: a file that is not an image
        shutil.rmtree(folder, ignore_errors=True)
        return error(400, str(e))

    source = program(p, folder, version)
    if not await wait_for_sd(request.app):  # dopo un annullamento sd-server può essere in riavvio
        shutil.rmtree(folder, ignore_errors=True)
        return error(503, "⟦face_service.sd_not_ready⟧")
    with open(os.path.join(folder, "programma.dgl"), "w") as f:
        f.write(source)
    async with request.app["session"].post(
        f"http://127.0.0.1:{SD_PORT}/sdcpp/v1/dgl/jobs",
        json={"source": source},
        headers={"Host": f"127.0.0.1:{SD_PORT}"},
    ) as r:
        text = await r.text()
        if r.status >= 400:
            shutil.rmtree(folder, ignore_errors=True)
            return web.Response(text=text, status=r.status, content_type="application/json")
        job = json.loads(text)
    request.app["folders"][str(job.get("id"))] = (folder, time.time())
    # Where to follow the job comes from sd-server (poll_url): master-1248 replaced /sdcpp/v1/dgl/jobs/<id> with /sdcpp/v1/jobs/<id>
    request.app["addresses"][str(job.get("id"))] = str(job.get("poll_url") or f"/sdcpp/v1/jobs/{job.get('id')}")
    job["seed"] = int(p["seed"])
    job["note"] = note
    job["photos_used"] = min(len(images_b64), int(ARG.max_photos))
    return web.json_response(job, status=202)


async def forward(request, method: str, path: str):
    async with request.app["session"].request(
        method, f"http://127.0.0.1:{SD_PORT}{path}", json={} if method == "POST" else None,
        headers={"Host": f"127.0.0.1:{SD_PORT}"},
    ) as r:
        return r.status, await r.read()


async def job_status(request):
    i = request.match_info["id"]
    if i in request.app["cancelled"]:
        return web.json_response({"id": i, "status": "cancelled"})
    code_, body = await forward(request, "GET", request.app["addresses"].get(i, f"/sdcpp/v1/jobs/{i}"))
    try:
        if json.loads(body).get("status") in ("completed", "failed", "cancelled"):
            clean(request.app, i)
    except Exception:
        pass
    return web.Response(body=body, status=code_, content_type="application/json")


async def cancel(request):
    i = request.match_info["id"]
    try:
        code_, body = await forward(request, "POST", f"/sdcpp/v1/jobs/{i}/cancel")
    except Exception:
        code_, body = 502, b"{}"
    if code_ < 400:
        return web.Response(body=body, status=code_, content_type="application/json")
    # lavoro DGL: sd-server non lo annulla; se è ancora in corso si ferma chiudendo sd-server
    try:
        st, text = await forward(request, "GET", request.app["addresses"].get(i, f"/sdcpp/v1/jobs/{i}"))
        status = json.loads(text).get("status") if st < 400 else None
    except Exception:
        status = None
    if status in ("completed", "failed", "cancelled") or status is None:
        return web.json_response({"id": i, "status": status or "unknown"})
    print(f"⟦face_service.cancel|i=i|status=status⟧", flush=True)
    # in background: il tool aspetta la risposta solo 5 s; i lavori nuovi aspettano la fine del riavvio
    request.app["restart"] = True
    asyncio.ensure_future(restart_sd_server(request.app))
    request.app["cancelled"].add(i)
    clean(request.app, i)
    return web.json_response({"id": i, "status": "cancelled", "note": "sd-server restarted"})


async def restart_sd_server(app):
    async with app["restart_lock"]:
        try:
            app["watch"].cancel()
            close_child()
            try:
                await asyncio.wait_for(CHILD.wait(), timeout=5)
            except asyncio.TimeoutError:
                CHILD.kill()
                await CHILD.wait()
            await start_sd_server()
            app["watch"] = asyncio.ensure_future(watch())
        finally:
            app["restart"] = False


async def wait_for_sd(app, deadline=180) -> bool:
    end_ = time.time() + deadline
    while time.time() < end_:
        if not app["restart"] and CHILD is not None and CHILD.returncode is None and await sd_ready(app["session"]):
            return True
        await asyncio.sleep(1)
    return False


async def watch():
    await CHILD.wait()
    print(f"⟦face_service.sd_ended|returncode=CHILD.returncode⟧", flush=True)
    os.kill(os.getpid(), signal.SIGTERM)


def clean(app, job_id=None):
    now = time.time()
    for i, (folder, when) in list(app["folders"].items()):
        if i == job_id or now - when > 6 * 3600:
            shutil.rmtree(folder, ignore_errors=True)
            app["folders"].pop(i, None)


async def at_startup(app):
    app["session"] = ClientSession(timeout=ClientTimeout(total=None, sock_connect=10, sock_read=600))
    app["folders"] = {}
    app["addresses"] = {}
    app["cancelled"] = set()
    app["restart"] = False
    app["restart_lock"] = asyncio.Lock()
    await start_sd_server()
    app["watch"] = asyncio.ensure_future(watch())


async def on_close(app):
    app["watch"].cancel()
    close_child()
    if CHILD:
        try:
            await asyncio.wait_for(CHILD.wait(), timeout=10)
        except asyncio.TimeoutError:
            CHILD.kill()
    await app["session"].close()
    shutil.rmtree(JOB_FOLDER, ignore_errors=True)


def main():
    global ARG, JOB_FOLDER
    a = argparse.ArgumentParser()
    a.add_argument("--port", type=int, required=True)
    a.add_argument("--host", default="127.0.0.1")
    a.add_argument("--sd-server", required=True)
    a.add_argument("--model-dir", action="append", default=[])
    a.add_argument("-t", "--threads", type=int, default=10)
    a.add_argument("--nice", type=int, default=19)
    a.add_argument("--base", required=True, help="⟦face_service.help_base⟧")
    a.add_argument("--vae", default="", help="⟦face_service.help_vae⟧")
    a.add_argument("--pm-v1", default="")
    a.add_argument("--pm-v2", default="")
    a.add_argument("--method", default="dpm++2m")
    a.add_argument("--scheduler", default="karras")
    a.add_argument("--max-photos", type=int, default=4)
    a.add_argument("--insightface-root", default=os.path.expanduser("~/.insightface"))
    a.add_argument("--workdir", default=os.path.expanduser("~/.cache/face-service"))
    a.add_argument("sd_extra", nargs="*", help="⟦face_service.help_others⟧")
    ARG = a.parse_args()
    JOB_FOLDER = tempfile.mkdtemp(prefix="lavori-", dir=os.makedirs(ARG.workdir, exist_ok=True) or ARG.workdir)

    app = web.Application(client_max_size=64 * 1024 * 1024)
    app.router.add_get("/health", health)
    app.router.add_get("/photomaker/info", info)
    app.router.add_post("/photomaker/jobs", create_job)
    app.router.add_get("/photomaker/jobs/{id}", job_status)
    app.router.add_post("/photomaker/jobs/{id}/cancel", cancel)
    app.on_startup.append(at_startup)
    app.on_cleanup.append(on_close)
    web.run_app(app, host=ARG.host, port=ARG.port, print=lambda *_: print(f"⟦face_service.listening|host=ARG.host|port=ARG.port⟧", flush=True))


if __name__ == "__main__":
    sys.exit(main())
