"""
title: Images (sd.cpp)
description: Creates and edits images with stable-diffusion.cpp sd-server via llama-swap, with progress, preview and timings in the chat. Replaces the built-in generate_image and edit_image (upscale and background removal: Retouch tool).
version: 1.9.12
"""

# Tool per Open WebUI (chiamata degli strumenti "Native")

import asyncio
import contextvars
import uuid
import base64
import hashlib
import io
import json
import math
import re
import time
import unicodedata
from urllib.parse import quote

import aiohttp
from pydantic import BaseModel, Field

# Nomi italiani delle fasi di sd-server (progress.stage)
_FASI = {
    "queued": "⟦immagini.in_coda⟧",
    "waiting": "⟦immagini.in_attesa_che_finisca_un⟧",
    "preparing": "⟦immagini.preparazione⟧",
    "conditioning": "⟦immagini.lettura_del_prompt⟧",
    "sampling": "⟦immagini.disegno⟧",
    "vae_encode": "⟦immagini.codifica⟧",
    "vae_decode": "⟦immagini.decodifica_dell_immagine⟧",
    "upscaling": "⟦immagini.ingrandimento⟧",
    "loading": "⟦immagini.caricamento_del_modello⟧",
    "tiling": "⟦immagini.tasselli⟧",
    "adetailer": "⟦immagini.ritocco⟧",
    "encoding": "⟦immagini.salvataggio_del_png⟧",
}
# Fasi riportate nel riepilogo finale, in quest'ordine (le altre finiscono in "altro")
_RIEPILOGO = [
    ("conditioning", "prompt"),
    ("vae_encode", "⟦immagini.codifica_delle_immagini_di_partenza⟧"),
    ("sampling", "⟦immagini.disegno⟧"),
    ("vae_decode", "⟦immagini.decodifica⟧"),
    ("encoding", "PNG"),
]
_TERMINALI = ("completed", "failed", "cancelled")
_SCELTE = {}   # chat_id -> {genere: alias scelto dall'utente nella finestra di scelta}


def _ricordi(chat_id) -> dict:
    """le scelte di una chat, da scrivere; restano le ultime 200 chat."""
    r = _SCELTE.pop(str(chat_id), {})
    _SCELTE[str(chat_id)] = r
    while len(_SCELTE) > 200:
        _SCELTE.pop(next(iter(_SCELTE)))
    return r


# Barra di caricamento di sd-server nel log di llama-swap: "|#####     | 208/386 - 110.5MB/s"
# (stessa forma per i tasselli dell'ingrandimento: "|=====>    | 3/25 - 1.20s/it")
_BARRA = re.compile(r"\|[#=> .-]*\|\s*(\d+)/(\d+)")
_MAX_ERRORI_POLLING = 5
_NESSUNO_STILE = "⟦immagini.nessuno_lo_stile_del_modello⟧"
_OPZIONI_STILE = [_NESSUNO_STILE]
# Ingrandimento x4: programma DGL per i modelli ESRGAN e MoSR (dgl-templates/esrgan). L'immagine arriva in "upload".
_DGL_INGRANDIMENTO = """# version: 0.0.0
fn main(upload) {
    out = upscale(load_upscaler(@MODELLO@), image::decode(upload, channels = 3))
    return image::encode(out, format = "png", metadata = "")
}
"""

_DGL_RITOCCO = """var {
    weights = @PESI@
    negative_prompt = @NEGATIVO@
    seed = 42
    settings = {
        size = [@LATO@, @LATO@],
        steps = @PASSI@,
        strength = @FORZA@,
        cfg_scale = @CFG@,
        method = @METODO@,
        scheduler = @SCHEDULER@,
        mask_blur = 4
    }
}

fn latent_mask(mask, like) {
    shape = tensor::shape(like)
    w = shape[0]
    h = shape[1]
    batch = shape[3]
    resized = tensor::interpolate(image::to_f32(mask), size = [w, h], mode = "nearest")
    return tensor::broadcast_to(resized, [w, h, 1, batch])
}

fn slice_sigmas_by_strength(sigmas, strength) {
    steps = tensor::numel(sigmas) - 1
    retained = math::floor(steps * strength)
    return sigmas[steps - retained:]
}

fn dilate(mask) {
    return tensor::max_pool2d(mask, kernel = [4, 4], axes = [1, 2], padding_before = [2, 2], padding_after = [1, 1], pad_value = 0)
}

fn inpaint_patch(image, mask, unet, text, vae, prompt, negative_prompt, seed, settings) {
    pixels = image::to_f32(image)
    encode_rng = make_rng("cuda", seed = seed)
    base = vae_to_unet_latents(vae, vae_encode(vae, pixels, rng = encode_rng))
    latent_region = latent_mask(mask, like = base)
    rng = make_rng("cuda", seed = seed)
    pos = predictor(unet, encode_prompt(text, prompt), prediction = "eps")
    neg = predictor(unet, encode_prompt(text, negative_prompt), prediction = "eps")
    guided = cfg(pos, neg, scale = settings.cfg_scale)
    sigmas = slice_sigmas_by_strength(make_sigmas(guided, latent = base, scheduler = settings.scheduler, steps = settings.steps), strength = settings.strength)
    start = add_noise(guided, base, tensor::randn_like(base, rng = rng), sigma = sigmas[0])
    denoise_mask = tensor::max_pool2d(latent_region, kernel = [3, 3], padding_before = [1, 1])
    latent = sample(start, sigmas, predict = guided, method = settings.method, base = base, denoise_mask = denoise_mask, rng = rng)
    return vae_decode(vae, unet_to_vae_latents(vae, latent))
}

fn paste_region(canvas, patch, feather, origin, extent) {
    background = tensor::crop(canvas, axes = [1, 2], start = origin, size = extent)
    foreground = tensor::interpolate(patch, size = extent, axes = [1, 2], mode = "bilinear")
    mask = tensor::crop(feather, axes = [1, 2], start = origin, size = extent)
    weight = tensor::affine(tensor::cast(mask, "f32"), scale = 0.00392156862745098)
    blended = tensor::lerp(background, foreground, weight)
    y = origin[1]
    rows = tensor::crop(canvas, axes = [2], start = [y], size = [extent[1]])
    band = tensor::replace_slice(rows, blended, axis = 1, start = origin[0])
    return tensor::replace_slice(canvas, band, axis = 2, start = y)
}

fn refine_region(canvas, region, unet, text, vae, prompt, negative_prompt, seed, settings) {
    origin = region.box[:2]
    extent = region.box[2:4]
    channels = tensor::shape(canvas)[0]
    last = channels - 1
    rgb = tensor::index_select(canvas, axis = 0, indices = [0, math::min(1, last), math::min(2, last)])
    image_crop = tensor::crop(rgb, axes = [1, 2], start = origin, size = extent)
    mask_crop = tensor::crop(region.mask, axes = [1, 2], start = origin, size = extent)
    image = tensor::interpolate(image_crop, size = settings.size, axes = [1, 2], mode = "bilinear")
    mask = tensor::interpolate(mask_crop, size = settings.size, axes = [1, 2], mode = "nearest_exact")
    patch = inpaint_patch(image, mask, unet, text, vae, prompt, negative_prompt, seed + region.index, settings)
    radius = math::ceil(settings.mask_blur * 2.5)
    feather = tensor::gaussian_blur(region.mask, sigma = settings.mask_blur, radius = radius, axes = [1, 2])
    refined = paste_region(rgb, patch, feather, origin, extent)
    alpha = canvas[math::min(3, channels):]
    return tensor::concat([refined, alpha], axis = 0)
}

fn repair(image, detector, prompt, unet, text, vae, negative_prompt, seed, settings) {
    detections = detections::detect(detector, image, confidence = 0.3)
    selected = detections::filter(image, detections, top_k = 6)
    masks = map(detections::box_masks(image, selected), process = dilate)
    regions = regions::plan_mask_crops(masks, aspect = settings.size, padding = 32)
    return fold(regions, image, process = refine_region, unet = unet, text = text, vae = vae,
                prompt = prompt, negative_prompt = negative_prompt, seed = seed, settings = settings)
}

fn main(upload) {
    unet = load_unet(weights)
    text = load_text_encoder(weights)
    vae = load_vae(@VAE@, family_from = weights)
    image0 = image::decode(upload, channels = 3)
@PASSAGGI@
    return image::encode(image@N@, format = "png", metadata = "")
}
"""

# Ingrandimento fine: programma DGL di SeedVR2 3B per sd-server (docs/dgl/seedvr2/seedvr2-3b-image-upscale.dgl ridotto a
# un fotogramma senza finestre; controllato con sd-cli -M dgl --check). L'immagine arriva come PNG in "upload"
# (input con nome, PR #2508); l'uscita è un PNG senza metadati (altrimenti dentro ci finirebbe tutto il programma).
_DGL_SEEDVR2 = """# version: 0.0.0
fn seedvr2_x(image, dit, vae, factor, rng) {
    frames = tensor::unsqueeze(image, axis = 3)
    shape = tensor::shape(frames)
    width = shape[1] * factor
    height = shape[2] * factor
    aligned_width = math::ceil_div(width, 16) * 16
    aligned_height = math::ceil_div(height, 16) * 16
    planar = tensor::permute(tensor::cast(frames, "f32"), axes = [1, 2, 3, 0])
    scaled = tensor::clamp(tensor::interpolate(tensor::div(planar, 255.0), [width, height], mode = "bicubic"), min = 0, max = 1)
    padded = tensor::pad(scaled, [0, aligned_width - width, 0, aligned_height - height])
    pixels = tensor::reshape(padded, [aligned_width, aligned_height, 1, 3, 1])
    encoded = vae_encode(vae, pixels, rng = rng, posterior = "mode")
    condition_latent = vae_to_dit_latents(vae, encoded)
    es = tensor::shape(encoded)
    mask = tensor::full([es[0], es[1], es[2], 1, es[4]], 1)
    condition = { crossattn = seedvr2::positive_embedding(dit), concat = tensor::concat([condition_latent, mask], axis = 3) }
    noise = tensor::randn_like(condition_latent, rng = rng)
    latent = sample(noise, tensor::vector([1.0, 0.0]), predict = predictor(dit, condition), method = "euler", rng = rng)
    decoded = vae_decode(vae, dit_to_vae_latents(vae, latent), dtype = "f32")
    cropped = tensor::crop(decoded, axes = [0, 1, 2], start = [0, 0, 0], size = [width, height, 1])
    planar_out = tensor::reshape(cropped, [width, height, 3])
    return tensor::cast(tensor::mul(tensor::permute(planar_out, axes = [2, 0, 1]), 255.0), "u8")
}
fn main(upload) {
    dit = load_dit("@DIT@")
    vae = load_vae("@VAE@")
    out = seedvr2_x(image::decode(upload, channels = 3), dit, vae, 2, make_rng("cuda", seed = @SEME@))
    return image::encode(out, format = "png", metadata = "")
}
"""
# ingrandimento fine con Kandinsky ImageSR 2.0 Flash, x2 o x4: dgl-templates/kandinsky_imagesr/flash-upscale.dgl di sd.cpp 1350, con l'immagine
# in arrivo e in uscita come nel programma di SeedVR2. @CREATIVITA@ 0-8 (4).
_DGL_KANDINSKY = """# version: 0.0.0
fn calibrated_timestep(factor, level) {
    x1 = tensor::vector([0.005, 0.015, 0.025, 0.035, 0.05, 0.07, 0.086, 0.10, 0.118])
    x2 = tensor::vector([0.07, 0.086, 0.118, 0.134, 0.15, 0.18, 0.21, 0.27, 0.30])
    x4 = tensor::vector([0.17, 0.1885, 0.207, 0.2255, 0.244, 0.278, 0.312, 0.346, 0.38])
    levels = [x1, x2, tensor::vector([]), x4][factor - 1]
    return tensor::index_select(levels, axis = 0, indices = [level])[0]
}
fn edge_indices(start, count, length) {
    indices = tensor::cast(tensor::arange(start, start + count), "f64")
    return tensor::cast(tensor::clamp(indices, 0, length - 1), "i64")
}
fn pad_indices(length) {
    aligned = math::ceil_div(length, 16) * 16
    return edge_indices(0, aligned + 496 - math::min(aligned, 496), length)
}
fn blur_axis(pixels, axis, radius) {
    length = tensor::shape(pixels)[axis]
    left = tensor::index_select(pixels, axis, edge_indices(-radius, length, length))
    right = tensor::index_select(pixels, axis, edge_indices(radius, length, length))
    return tensor::add(tensor::mul(pixels, 0.5), tensor::mul(tensor::add(left, right), 0.25))
}
fn lowpass(delta, radius) {
    return blur_axis(blur_axis(delta, 0, radius), 1, radius)
}
fn main(upload) {
    factor = @FATTORE@
    timestep = calibrated_timestep(factor, @CREATIVITA@)
    dit = load_dit("@DIT@", attn_type = "flash")
    vae = load_vae("@VAE@", family = "flux")
    input = image::to_f32(image::decode(upload, channels = 3), channels = 3)
    shape = tensor::shape(input)
    width = shape[0] * factor
    height = shape[1] * factor
    ref = tensor::clamp(tensor::interpolate(input, [width, height], mode = "bicubic"), 0, 1)
    padded_x = tensor::index_select(ref, axis = 0, indices = pad_indices(width))
    padded = tensor::index_select(padded_x, axis = 1, indices = pad_indices(height))
    tiles = tiling(tile_size_w = 1024, tile_size_h = 1024, target_overlap = 0.25)
    rng = make_rng("cuda", seed = @SEME@)
    encoded = vae_encode(vae, padded, rng = rng, posterior = "mode", tiling = tiles)
    latent = tensor::mul(encoded, 0.3611)
    restored = sample(latent, tensor::vector([timestep, 0.0]), predict = predictor(dit, {}), method = "euler", rng = rng)
    decoded = vae_decode(vae, tensor::div(restored, 0.3611), dtype = "f32", tiling = tiles)
    cropped = tensor::crop(decoded, axes = [0, 1], start = [0, 0], size = [width, height])
    delta = tensor::add(ref, tensor::mul(cropped, -1.0))
    correction = fold([1, 2, 4, 8, 16], delta, process = lowpass)
    output = image::to_u8(tensor::clamp(tensor::add(cropped, correction), 0, 1))
    return image::encode(output, format = "png", metadata = "")
}
"""
_PAROLE_FINE = ("kandinsky", "fine", "detail", "detailed", "high", "best", "ai", "seedvr2", "seedvr", "dettagli", "alta", "massima")
# Testi che cambiano fra generazione e modifica
_TESTI = {
    False: {
        "titolo": "⟦immagini.immagine⟧",
        "manca": "⟦immagini.manca_la_descrizione_dell_immagine⟧",
        "non_inglese": "⟦immagini.prompt_non_in_inglese_il⟧",
        "pronta": "⟦immagini.immagine_pronta⟧",
        "interrotta": "⟦immagini.immagine_interrotta⟧",
        "fallita": "⟦immagini.immagine_non_generata⟧",
        "messaggio": (
            "The image is already visible in chat, with the generation times in the status line above it. "
            "Request complete: do not call again unless the user asked for several images. "
            "Reply briefly; do not create links or markdown images."
        ),
    },
    True: {
        "titolo": "⟦immagini.modifica_titolo⟧",
        "manca": "⟦immagini.manca_la_descrizione_della_modifica⟧",
        "non_inglese": "⟦immagini.prompt_non_in_inglese_il⟧",
        "pronta": "⟦immagini.modifica_pronta⟧",
        "interrotta": "⟦immagini.modifica_interrotta⟧",
        "fallita": "⟦immagini.immagine_non_modificata⟧",
        "messaggio": (
            "The edited image is already visible in chat, with the editing times in the status line above it. "
            "Request complete: do not call again unless the user asked for several images. "
            "Reply briefly; do not create links or markdown images."
        ),
    },
}



# parole che in un prompt dicono «italiano» o «inglese». Si contano le occorrenze fuori dalle virgolette
# (le scritte da mettere nell'immagine restano nella loro lingua); niente «a», «in», «come», «dove», ambigue.
_PAROLE_ITALIANE = frozenset("⟦parole.italiano_nei_prompt⟧".split())
_PAROLE_INGLESI = frozenset("""the an of with and on at to from by for into onto over under behind near between while
    is are was its his her their this that these those wearing holding sitting standing very""".split())
# elisioni italiane: dell'albero, l'acqua, un'isola, c'è, quest'uomo
_ELISIONE = re.compile("⟦parole.elisione⟧", re.I)
# testo tra virgolette: "…", “…”, «…», ‘…’ e '…' (non gli apostrofi: prima e dopo non ci sono lettere)
_CITAZIONI = re.compile(r'"[^"\n]*"|“[^”\n]*”|«[^»\n]*»|‘[^’\n]*’|(?<![^\W\d_])\'[^\'\n]{1,120}\'(?![^\W\d_])')


def _non_inglese(testo: str) -> bool:
    """Vero se il prompt sembra in un'altra lingua: lettere ceche, un terzo delle lettere non latine, oppure almeno due
    segni d'italiano (parole comuni, elisioni, finali in à è ì ò ù) e più di quelli d'inglese. Il testo tra virgolette
    non conta. Nomi italiani in un prompt inglese («Piazza della Signoria», «Ponte Vecchio») non bastano: le parole
    inglesi intorno sono di più."""
    t = _CITAZIONI.sub(" ", str(testo or ""))
    if re.search(r"[ěščřžůňťďĚŠČŘŽŮŇŤĎ]", t):
        return True
    lettere = [c for c in t if c.isalpha()]
    if lettere and sum(1 for c in lettere if "LATIN" not in unicodedata.name(c, "")) / len(lettere) > 0.3:
        return True
    parole = re.findall(r"[^\W\d_]+", t.lower())
    italiano = sum(1 for p in parole if p in _PAROLE_ITALIANE or (len(p) > 1 and p[-1] in "àèìòù") or p == "è")
    italiano += len(_ELISIONE.findall(t))
    inglese = sum(1 for p in parole if p in _PAROLE_INGLESI)
    return italiano >= 2 and italiano > inglese

class _Segnaposto:
    """Tiene occupato il modello in llama-swap per tutta la durata di un lavoro, così le richieste che lo
    chiuderebbero (un altro modello dello stesso tipo, una chat che non ci sta in memoria) aspettano in coda.

    llama-swap non chiude un modello che ha richieste HTTP in corso: le richieste che lo dovrebbero sfrattare
    restano in coda (scheduler FIFO, verificato nel sorgente di llama-swap e provato). I lavori di
    sd-server, sa3-server e del servizio volti però sono asincroni (si avvia il lavoro e se ne chiede lo stato),
    quindi fra un controllo e l'altro llama-swap non vede niente in corso. Qui si tiene aperta per tutto il
    lavoro una POST con il corpo mandato un byte ogni 2 secondi (senza Content-Length: a pezzi): il server
    aspetta il resto del corpo e non fa niente, llama-swap la conta come richiesta in corso (con la v278; la v283
    non conta più /upstream: ci pensa la coda unica, che tiene il turno finché questa POST resta aperta). Alla fine si
    chiude la connessione. Il percorso deve essere uno che legge il corpo prima di rispondere: per i server
    in cpp-httplib (sd-server, sa3-server) va bene qualsiasi percorso, per il servizio volti (aiohttp) serve
    una POST che legge il JSON.
    """

    def __init__(self, sessione, base: str, radice: str, percorso: str = "/llama-swap-segnaposto"):
        self._sessione = sessione
        self._base = base
        self._url = f"{radice}{percorso}"
        self._fine = asyncio.Event()
        self._compito = None
        # coda unica davanti a llama-swap (GET /coda). Il codice lega il segnaposto alle altre richieste del lavoro.
        self.codice = uuid.uuid4().hex
        self.coda = False   # True se la coda unica c'è
        sessione.headers["X-Lavoro"] = self.codice

    async def __aenter__(self):
        self._compito = asyncio.ensure_future(self._tieni())
        await asyncio.sleep(0.3)  # arriva a llama-swap prima delle richieste del lavoro (stessa coda)
        return self

    async def __aexit__(self, *eccezione):
        await self.chiudi()
        return False

    async def chiudi(self):
        self._fine.set()
        if self._compito is not None and not self._compito.done():
            self._compito.cancel()
            await asyncio.gather(self._compito, return_exceptions=True)

    async def _corpo(self):
        while not self._fine.is_set():
            yield b" "
            try:
                await asyncio.wait_for(self._fine.wait(), 2)
            except asyncio.TimeoutError:
                pass

    async def _tieni(self):
        try:
            async with self._sessione.post(
                self._url,
                data=self._corpo(),
                headers={"Content-Type": "application/octet-stream"},
                timeout=aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=None),
            ) as risposta:
                await risposta.read()
        except (asyncio.CancelledError, Exception):
            return

    async def turno(self, stato, titolo: str) -> float:
        """Coda unica: aspetta il proprio turno mostrando chi lavora e quanti ci sono davanti. Restituisce i secondi di attesa,
        da togliere dal tempo del lavoro. Senza la coda (llama-swap diretto) torna subito e vale in_coda()."""
        inizio, assente = time.monotonic(), 0
        while True:
            try:
                async with self._sessione.get(f"{self._base}/coda", params={"lavoro": self.codice},
                                              timeout=aiohttp.ClientTimeout(total=5)) as risposta:
                    if risposta.status in (401, 403, 404):
                        return 0.0
                    dati = await risposta.json(content_type=None)
                    davanti, lavora = dati["davanti"], dati.get("lavora") or {}
                self.coda = True
            except (aiohttp.ClientError, asyncio.TimeoutError, ValueError, KeyError, TypeError, AttributeError):
                davanti, lavora = None, {}
            if davanti == 0:
                return time.monotonic() - inizio
            if davanti is None:   # il segnaposto non è ancora arrivato, o la coda non risponde
                assente += 1
                if assente > 5:
                    return time.monotonic() - inizio
                await asyncio.sleep(1)
                continue
            assente = 0
            secondi = int(time.monotonic() - inizio)
            await stato(f"⟦immagini.in_coda_davanti_ora_lavora|titolo=titolo|davanti=davanti|lavora=lavora.get('modello', '?')|secondi=secondi // 60|secondi2=secondi % 60:02d⟧")
            await asyncio.sleep(2)

    async def in_coda(self) -> bool:
        """True se llama-swap non sta caricando niente e tutti i modelli sono pronti: la richiesta aspetta che
        finisca un lavoro di un altro modello (mentre carica, il modello nuovo è "starting" e il vecchio "stopping")."""
        try:
            async with self._sessione.get(f"{self._base}/running", timeout=aiohttp.ClientTimeout(total=5)) as risposta:
                dati = await risposta.json(content_type=None)
            stati = [str(m.get("state") or "") for m in (dati.get("running") or [])]
            return bool(stati) and all(s == "ready" for s in stati)
        except Exception:
            return False


class ErroreImmagine(Exception):
    pass


class _Annullata(Exception):
    """l'utente non ha scelto il modello (Annulla, nessuna risposta): non si fa niente."""


_SEGNI_STILE = ("🖌", "🧬", "💬")   # 🖌 nei nomi di prima, 🧬 LoRA e 💬 solo istruzioni nei nomi nuovi


def _e_stile(alias) -> bool:
    """vero se il nome del menu è uno stile (non una voce di modello)."""
    return any(x in str(alias or "") for x in _SEGNI_STILE)


def _durata(secondi: float) -> str:
    """'45 s', '1:05', '12:30'."""
    secondi = max(0, int(round(secondi)))
    if secondi < 60:
        return f"{secondi} s"
    return f"{secondi // 60}:{secondi % 60:02d}"


def _dimensioni(testo: str):
    m = re.match(r"^\s*(\d{2,5})\s*[x×*]\s*(\d{2,5})\s*$", str(testo or ""))
    return (int(m.group(1)), int(m.group(2))) if m else None


# Proporzioni e dimensione senza scrivere i pixel. Il modello della chat può
# passare aspect_ratio ("16:9", "verticale"...) e size ("small"/"medium"/"large"/"draft" o pixel); in più due menu a
# tendina personali (UserValves, Chat Controls → Valves) valgono quando la richiesta non dice niente.
_PREDEFINITO = "⟦immagini.predefinito_dimensione_della_connessione⟧"
_OPZIONI_FORMATO = [
    _PREDEFINITO,
    "⟦immagini.quadrato⟧",
    "⟦immagini.verticale_2_3⟧",
    "⟦immagini.verticale_3_4⟧",
    "⟦immagini.verticale_9_16_schermo_del⟧",
    "⟦immagini.orizzontale_3_2⟧",
    "⟦immagini.orizzontale_4_3⟧",
    "⟦immagini.orizzontale_16_9⟧",
    "⟦immagini.panoramico⟧",
]
_OPZIONI_DIMENSIONE = [
    _PREDEFINITO,
    "⟦immagini.bozza_meno_curata_e_piu⟧",
    "⟦immagini.piccola_circa_512_512_la⟧",
    "⟦immagini.media_circa_768_768_circa⟧",
    "⟦immagini.grande_circa_1024_1024_circa⟧",
]
_OPZIONI_MODELLO_STILI = ["⟦immagini.il_migliore_per_ogni_stile⟧", "⟦immagini.fibo_2_0_scene_piu⟧"]
_OPZIONI_PASSI = [_PREDEFINITO, "⟦immagini.2_solo_per_provare_grossolano⟧", "⟦immagini.passi_4⟧", "⟦immagini.6_via_di_mezzo⟧", "⟦immagini.8_piu_curato⟧", "⟦immagini.passi_12⟧"]
_AREE = {"bozza": 256 * 256, "piccola": 512 * 512, "media": 768 * 768, "grande": 1024 * 1024}
_PAROLE_DIMENSIONE = {
    "bozza": "bozza", "draft": "bozza",
    "small": "piccola", "piccola": "piccola", "piccolo": "piccola", "s": "piccola", "low": "piccola", "fast": "bozza",
    "medium": "media", "media": "media", "medio": "media", "m": "media", "normal": "media",
    "large": "grande", "grande": "grande", "big": "grande", "l": "grande", "high": "grande", "hd": "grande",
}  # fmt: skip
_PAROLE_FORMATO = {
    "square": (1, 1), "quadrato": (1, 1), "quadrata": (1, 1),
    "portrait": (2, 3), "verticale": (2, 3), "vertical": (2, 3), "ritratto": (2, 3),
    "phone": (9, 16), "story": (9, 16), "telefono": (9, 16),
    "landscape": (3, 2), "orizzontale": (3, 2), "horizontal": (3, 2), "foto": (3, 2), "photo": (3, 2),
    "wide": (16, 9), "widescreen": (16, 9), "schermo": (16, 9),
    "panoramic": (21, 9), "panorama": (21, 9), "panoramico": (21, 9), "panoramica": (21, 9), "cinema": (21, 9),
}  # fmt: skip


# parola di un menu nella lingua scelta -> parola del codice; vuota se sono le stesse
_VOCI_MENU = dict(v.split("=") for v in "⟦immagini.voci_menu⟧".split(";") if v)


def _in_codice(voce: str) -> str:
    """La voce di un menu con la prima parola come la conosce il codice: «draft · 448×256» -> «bozza · 448×256»."""
    m = re.match(r"\W*([\w-]+)(?= ·| \(|$)", voce)
    return voce[:m.start(1)] + _VOCI_MENU[m.group(1)] + voce[m.end(1):] if m and m.group(1) in _VOCI_MENU else voce


def _nel_menu(parola: str) -> str:
    """Il contrario: la parola del codice come si legge nel menu."""
    return next((a for a, b in _VOCI_MENU.items() if b == parola), parola)


def _valvola_utente(__user__, nome: str) -> str:
    """Una preferenza dell'utente: Open WebUI passa le UserValves come oggetto o come dizionario."""
    valvole = (__user__ or {}).get("valves") if isinstance(__user__, dict) else None
    if isinstance(valvole, dict):
        return _in_codice(str(valvole.get(nome) or ""))
    return _in_codice(str(getattr(valvole, nome, "") or ""))


def _proporzione(testo: str):
    """(larghezza, altezza) relative da "16:9", "16x9", "1.78", "verticale", "orizzontale · 3:2"...; None se non si capisce."""
    testo = str(testo or "").strip().lower()
    if not testo or testo.startswith("predefinit"):
        return None
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*[:/x×]\s*(\d+(?:[.,]\d+)?)", testo)
    if m:
        a, b = float(m.group(1).replace(",", ".")), float(m.group(2).replace(",", "."))
        if a > 0 and b > 0:
            return (a, b)
    m = re.fullmatch(r"(\d+(?:[.,]\d+)?)", testo)
    if m and float(m.group(1).replace(",", ".")) > 0:
        return (float(m.group(1).replace(",", ".")), 1.0)
    for parola in re.findall(r"[a-zà-ù]+", testo):
        if parola in _PAROLE_FORMATO:
            return _PAROLE_FORMATO[parola]
    return None


def _livello_dimensione(testo: str):
    """'piccola' / 'media' / 'grande' da "small", "media · circa 768×768", "L"...; None se non si capisce."""
    testo = str(testo or "").strip().lower()
    if not testo or testo.startswith("predefinit"):
        return None
    for parola in re.findall(r"[a-zà-ù]+", testo):
        if parola in _PAROLE_DIMENSIONE:
            return _PAROLE_DIMENSIONE[parola]
    return None


# vale per la chiamata in corso (ogni chiamata allo strumento è un contesto asincrono suo)
_BOZZA = contextvars.ContextVar("bozza", default=False)
_DECISO = contextvars.ContextVar("deciso", default="")   # formato e dimensione decisi dalle valvole, da dire al modello di chat
_PASSI = contextvars.ContextVar("passi", default=0)   # passi chiesti nel messaggio o nella preferenza 👣 Passi (0 = quelli di norma)
_PASSI_DETTI = re.compile("⟦parole.passi⟧")
_VUOLE_BOZZA = re.compile("⟦parole.bozza⟧")
_NON_BOZZA = re.compile("⟦parole.bozza_no⟧")

_CODA_STILE = "Subject, shown alone and in full:"
_NOTA_BOZZA = "quick low-quality test image, as asked; say in a few words that it is a draft"


def _forma_e_misura(aspect_ratio, size) -> str:
    """«9:16» e «draft» -> «9:16 draft», come li leggono le funzioni qui sotto. I pixel esatti valgono da soli."""
    forma, misura = str(aspect_ratio or "").strip(), str(size or "").strip()
    return misura if _dimensioni(misura) else f"{forma} {misura}".strip()


def _lato_bozza(alias: str) -> int:
    """lato del quadrato equivalente di una bozza: 256 come chiesto, 384 per Anima, che a 256 non compone la scena e ci mette 2 s in più,
    512 per MiniMax-H3 (a 256 dà solo riquadri sparsi), 768 per Iris (più in piccolo tratti bruciati). Anche SDXL e SD 1.5 (valvola dimensioni_fisse) vanno a 512, con tutti
    i loro passi: più in piccolo ripetono il soggetto. Provato con ogni modello del menu."""
    if re.search(r"(?i)🪻|(?<![a-z])iris(?![a-z])", str(alias)):
        return 768
    if re.search(r"(?i)[🧩🧷]|minimax", str(alias)):
        return 512
    return 384 if re.search(r"(?i)[🌷🌸]|anima(?![a-z])", str(alias)) else 256


def _decidi_bozza(size, __user__, messaggio: str) -> bool:
    """il menu Dimensione se è scelto, poi le parole dell'utente o la dimensione passata dal modello di chat."""
    scelta = _livello_dimensione(_valvola_utente(__user__, "dimensione"))
    messaggio = re.sub("⟦immagini.i_s_bozza_draft_s⟧", "⟦immagini.in_bozza⟧", str(messaggio or ""))
    piatto = " ".join(re.sub(r"[^a-z0-9]+", " ", unicodedata.normalize("NFKD", messaggio.lower()).encode("ascii", "ignore").decode()).split())
    detta = bool(_VUOLE_BOZZA.search(piatto) and not _NON_BOZZA.search(piatto))
    si = scelta == "bozza" if scelta else detta or _livello_dimensione(size) == "bozza"
    _BOZZA.set(si)
    detti = _PASSI_DETTI.search(messaggio)
    _PASSI.set(int(_numero(_valvola_utente(__user__, "passi"))) or (int(detti.group(1)) if detti else 0))
    return si


def _nota_valvole() -> dict:
    d = _DECISO.get()
    return {"saved_preferences": f"{d}: chosen in the user's Valves, they win over the message. The status line already says so. Do not call the image a "
            "draft⟦!immagini.bozza_fra_parentesi⟧, vertical or horizontal, and do not repeat the requested format."} if d else {}


def _riga_valvole() -> str:
    """« · dalle valvole: 1:1, grande» per la riga finale: il modello di chat può sbagliare, questa riga no."""
    d = _DECISO.get()
    for a, b in (("format ", ""), ("draft", "bozza"), ("small", "piccola"), ("medium", "media"), ("large", "grande")):
        d = d.replace(a, _nel_menu(b))
    return f"⟦immagini.dalle_valvole|d=d⟧" if d else ""


def _misura_valvole(size, __user__, modifica: bool = False):
    """size con le preferenze Formato e Dimensione al posto di quello che dice il messaggio («16:9 grande»); senza preferenze, size com'è."""
    if _BOZZA.get():   # la misura della bozza la decide il modello: qui resta quella piena
        size = " ".join(re.sub("⟦immagini.i_b_draft_bozza_fast⟧", " ", str(size or "")).split())
    formato = None if modifica else _proporzione(_valvola_utente(__user__, "formato"))
    livello = _livello_dimensione(_valvola_utente(__user__, "dimensione"))
    _DECISO.set(", ".join(x for x in (f"format {formato[0]:g}:{formato[1]:g}" if formato else "", {"bozza": "draft", "piccola": "small", "media": "medium", "grande": "large"}[livello] if livello else "") if x))
    livello = None if livello == "bozza" else livello
    if not formato and not livello:
        return size
    pixel = _dimensioni(size)
    forma = formato or pixel or _proporzione(size)
    if not livello and pixel:
        livello = min(("piccola", "media", "grande"), key=lambda x: abs(math.log(_AREE[x] / max(1, pixel[0] * pixel[1]))))
    livello = livello or _livello_dimensione(size)
    return " ".join(x for x in (f"{forma[0]:g}:{forma[1]:g}" if forma else "", livello or "") if x)


def _da_area(area: float, proporzione) -> tuple:
    """Larghezza e altezza (non arrotondate) con quell'area e quelle proporzioni; rapporto limitato fra 1:3 e 3:1."""
    a, b = proporzione
    rapporto = min(3.0, max(1 / 3, a / b))
    larghezza = math.sqrt(area * rapporto)
    return larghezza, larghezza / rapporto


def _arrotonda(valore: int, multiplo: int) -> int:
    multiplo = max(1, int(multiplo or 1))
    return max(multiplo, int(round(valore / multiplo)) * multiplo)


def _numero(valore) -> float:
    """Numero da quello che scrive il modello della chat: 4, "4", "4x", "x2", None -> 4.0, 4.0, 4.0, 2.0, 0.0."""
    m = re.search(r"\d+(?:[.,]\d+)?", str(valore if valore is not None else ""))
    return float(m.group(0).replace(",", ".")) if m else 0.0


_PROMPT_ALLARGA = "Outpaint the image: replace the solid gray areas with a seamless continuation of the scene, keeping the existing picture unchanged."


def _tela_allargata(immagine, lati: str, proporzione, megapixel: float):
    """(tela di lavoro con i bordi grigi, originale RGB, (sinistra, sopra, destra, sotto) in pixel dell'originale)."""
    from PIL import Image

    if immagine.mode != "RGB":
        fondo = Image.new("RGB", immagine.size, (255, 255, 255))
        fondo.paste(immagine.convert("RGB"), mask=immagine.getchannel("A") if immagine.mode == "RGBA" else None)
        immagine = fondo
    if immagine.width * immagine.height > 4_000_000:   # il risultato non deve diventare enorme
        k = math.sqrt(4_000_000 / (immagine.width * immagine.height))
        immagine = immagine.resize((round(immagine.width * k), round(immagine.height * k)), Image.LANCZOS)
    w, h = immagine.size
    t = lati.lower()
    chiesti = [bool(re.search(p, t)) for p in ("⟦parole.lato_sinistra⟧", "⟦parole.lato_alto⟧",
                                               "⟦parole.lato_destra⟧", "⟦parole.lato_basso⟧")]
    bordi = [0, 0, 0, 0]
    if proporzione:
        voluto = proporzione[0] / proporzione[1]
        largo = voluto > w / h
        manca = h * voluto - w if largo else w / voluto - h
        if manca < 0.04 * (w if largo else h):
            raise ErroreImmagine("⟦immagini.l_immagine_ha_gia_queste⟧")
        coppia = (0, 2) if largo else (1, 3)
        usati = [i for i in coppia if chiesti[i]] or list(coppia)
        for i in usati:
            bordi[i] = round(manca / len(usati))
    else:
        if not any(chiesti):
            chiesti = [True, False, True, False]
        bordi = [round(0.3 * (h if i % 2 else w)) if si else 0 for i, si in enumerate(chiesti)]
    W, H = w + bordi[0] + bordi[2], h + bordi[1] + bordi[3]
    if W * H > 3.3 * w * h:
        raise ErroreImmagine("⟦immagini.la_parte_da_inventare_sarebbe⟧")
    k = min(1.0, math.sqrt(megapixel * 1_000_000 / (W * H)))
    Wk, Hk = _arrotonda(W * k, 32), _arrotonda(H * k, 32)
    tela = Image.new("RGB", (Wk, Hk), (128, 128, 128))
    x0, y0, x1, y1 = round(bordi[0] * Wk / W), round(bordi[1] * Hk / H), round((bordi[0] + w) * Wk / W), round((bordi[1] + h) * Hk / H)
    tela.paste(immagine.resize((x1 - x0, y1 - y0), Image.LANCZOS), (x0, y0))
    return tela, immagine, tuple(bordi)


def _ricuci_allargata(risultato, originale, bordi):
    """il risultato alla misura piena con l'originale rimesso sopra; sfuma solo sui lati allargati, per pochi pixel."""
    from PIL import Image, ImageDraw

    w, h = originale.size
    fuori = risultato.convert("RGB").resize((w + bordi[0] + bordi[2], h + bordi[1] + bordi[3]), Image.LANCZOS)
    maschera, f = Image.new("L", (w, h), 255), max(4, round(min(w, h) * 0.025))
    d = ImageDraw.Draw(maschera)
    for i in reversed(range(f)):   # dal più interno al bordo: agli angoli vince il valore più basso
        r = [i if bordi[0] else 0, i if bordi[1] else 0, w - 1 - (i if bordi[2] else 0), h - 1 - (i if bordi[3] else 0)]
        valore = round(255 * i / f)
        if bordi[0]:
            d.line([(r[0], r[1]), (r[0], r[3])], fill=valore)
        if bordi[1]:
            d.line([(r[0], r[1]), (r[2], r[1])], fill=valore)
        if bordi[2]:
            d.line([(r[2], r[1]), (r[2], r[3])], fill=valore)
        if bordi[3]:
            d.line([(r[0], r[3]), (r[2], r[3])], fill=valore)
    fuori.paste(originale, (bordi[0], bordi[1]), maschera)
    return fuori


def _lista_url(valore) -> list:
    """image_urls come arriva dal modello della chat: lista, stringa singola o lista scritta come testo JSON."""
    if valore is None:
        return []
    if isinstance(valore, str):
        testo = valore.strip()
        if testo.startswith("["):
            try:
                valore = json.loads(testo)
            except ValueError:
                valore = [testo]
        else:
            valore = [testo]
    if not isinstance(valore, (list, tuple)):
        valore = [valore]
    return [str(voce).strip() for voce in valore if isinstance(voce, (str, int)) and str(voce).strip()]


def _apri_immagine(dati: bytes):
    """Immagine Pillow in RGB (o RGBA se ha trasparenza), già raddrizzata secondo l'EXIF come fa Open WebUI prima di una modifica."""
    from PIL import Image, ImageOps

    immagine = Image.open(io.BytesIO(dati))
    immagine.seek(0)  # delle immagini animate si usa il primo fotogramma
    immagine = ImageOps.exif_transpose(immagine)
    trasparente = immagine.mode in ("RGBA", "LA", "PA") or "transparency" in immagine.info
    return immagine.convert("RGBA" if trasparente else "RGB")


def _dimensioni_riferimento(larghezza: int, altezza: int, area_risultato: int):
    """Le dimensioni a cui sd-server porta un'immagine di partenza prima di codificarla: l'area del risultato
    (al massimo 1024x1024) con le proporzioni dell'immagine, a multipli di 16 (src/pipeline/image.cpp, resize_before_vae)."""
    area = min(1024 * 1024, area_risultato)
    lato = math.sqrt(area * larghezza / altezza)
    return (max(16, math.floor(lato / 16 + 0.5) * 16), max(16, math.floor(lato * altezza / larghezza / 16 + 0.5) * 16))


def _png(immagine, esatte=None, senza_alfa: bool = False):
    """(PNG, larghezza, altezza); con 'esatte' l'immagine viene prima portata a quelle dimensioni (filtro Lanczos)."""
    from PIL import Image

    if senza_alfa and immagine.mode != "RGB":
        sfondo = Image.new("RGB", immagine.size, (255, 255, 255))
        sfondo.paste(immagine, mask=immagine.getchannel("A"))
        immagine = sfondo
    if esatte and immagine.size != tuple(esatte):
        immagine = immagine.resize(tuple(esatte), Image.LANCZOS)
    uscita = io.BytesIO()
    immagine.save(uscita, format="PNG")
    return uscita.getvalue(), immagine.width, immagine.height


def _pixel_1024(immagine) -> bytes:
    """I pixel RGB dell'immagine portata a 1024×1024 (bilineare), come li vuole BiRefNet; la trasparenza diventa nero."""
    from PIL import Image

    return immagine.convert("RGB").resize((1024, 1024), Image.BILINEAR).tobytes()


def _ritaglia(immagine, maschera: bytes):
    """(PNG RGBA con la maschera di BiRefNet come trasparenza, % di pixel tenuti). Se l'immagine era già trasparente
    vale la più restrittiva delle due."""
    from PIL import Image, ImageChops

    alfa = Image.frombytes("L", (1024, 1024), maschera).resize(immagine.size, Image.BILINEAR)
    rgba = immagine.convert("RGBA")
    if immagine.mode == "RGBA":
        alfa = ImageChops.darker(alfa, immagine.getchannel("A"))
    rgba.putalpha(alfa)
    istogramma = alfa.histogram()
    quota = 100.0 * sum(istogramma[128:]) / max(1, immagine.width * immagine.height)
    uscita = io.BytesIO()
    rgba.save(uscita, format="PNG")
    return uscita.getvalue(), quota


def _tela_svg(immagine) -> bytes:
    """PNG 2048×2048 come lo vuole Unlimited-SVG: trasparenza su bianco, proporzioni tenute, bordi grigi (127)."""
    from PIL import Image, ImageOps

    rgba = immagine.convert("RGBA")
    bianca = Image.new("RGB", rgba.size, (255, 255, 255))
    bianca.paste(rgba, mask=rgba.getchannel("A"))
    uscita = io.BytesIO()
    ImageOps.pad(bianca, (2048, 2048), method=Image.Resampling.BICUBIC, color=(127, 127, 127)).save(uscita, format="PNG")
    return uscita.getvalue()


def _in_ciclo(testo: str) -> bool:
    """Vero se il modello sta ripetendo lo stesso pezzo di codice (gli ultimi 160 caratteri 12 volte negli ultimi 8000)."""
    return len(testo) > 8000 and testo[-8000:].count(testo[-160:]) >= 12


_SVG_FATTI = {}  # id della risposta -> impronte delle immagini già convertite: una conversione per immagine a ogni richiesta


def _attributi_unici(codice: str) -> str:
    """Tiene solo il primo di ogni attributo ripetuto nello stesso elemento: in XML è un errore che annulla tutto il disegno."""
    def elemento(m):
        visti = set()

        def attributo(a):
            doppio = a.group(1) in visti
            visti.add(a.group(1))
            return "" if doppio else a.group(0)

        return re.sub(r"""\s+([\w:.-]+)\s*=\s*("[^"]*"|'[^']*')""", attributo, m.group(0))

    return re.sub(r"""<[A-Za-z][^\s<>/]*(?:\s+[\w:.-]+\s*=\s*(?:"[^"]*"|'[^']*'))+""", elemento, codice)


def _svg_pulito(testo: str, larghezza: int, altezza: int):
    """(codice SVG, completo, numero di elementi) dalla risposta di Unlimited-SVG, ritagliato sulle proporzioni dell'immagine.
    Un codice interrotto si chiude all'ultimo elemento finito. Niente script, HTML dentro l'SVG né collegamenti esterni."""
    import xml.etree.ElementTree as ET

    inizio = testo.find("<svg")
    if inizio < 0:
        raise ErroreImmagine("⟦immagini.il_modello_non_ha_scritto⟧")
    fine = testo.rfind("</svg>")
    completo = fine > inizio
    codice = testo[inizio : fine + 6] if completo else testo[inizio : testo.rfind(">") + 1]
    codice = re.sub(r"&(?!#?\w+;)", "&amp;", codice)
    if re.search(r"<!(DOCTYPE|ENTITY)", codice, re.I):
        raise ErroreImmagine("⟦immagini.il_codice_svg_contiene_dichiarazioni⟧")
    apertura = codice[: codice.find(">") + 1]
    if "xmlns=" not in apertura:
        codice = codice.replace("<svg", '<svg xmlns="http://www.w3.org/2000/svg"', 1)
    if "xlink:" in codice and "xmlns:xlink" not in apertura:
        codice = codice.replace("<svg", '<svg xmlns:xlink="http://www.w3.org/1999/xlink"', 1)
    if not completo:
        aperti = []
        for chiude, nome, vuoto in re.findall(r"<(/?)([A-Za-z][\w:.-]*)[^<>]*?(/?)>", codice):
            if chiude:
                while aperti and aperti.pop() != nome:
                    pass
            elif not vuoto:
                aperti.append(nome)
        codice += "".join(f"</{nome}>" for nome in reversed(aperti))
    try:
        radice = ET.fromstring(_attributi_unici(codice))
    except ET.ParseError as errore:
        raise ErroreImmagine(f"⟦immagini.il_codice_svg_scritto_dal|errore=errore⟧") from None
    vietati = {"script", "foreignObject", "iframe", "object", "embed"}
    for padre in list(radice.iter()):
        for figlio in list(padre):
            if str(figlio.tag).rsplit("}", 1)[-1] in vietati:
                padre.remove(figlio)
        for attributo in list(padre.attrib):
            nome, valore = attributo.rsplit("}", 1)[-1].lower(), padre.attrib[attributo].strip().lower()
            if nome.startswith("on") or (nome == "href" and not valore.startswith(("#", "data:image/"))):
                del padre.attrib[attributo]
    # la tela è quadrata: si tiene solo la fascia con l'immagine
    numeri = [float(x) for x in re.findall(r"-?\d+(?:\.\d+)?", radice.get("viewBox") or "")]
    if len(numeri) != 4:
        lati = [float(m.group(0)) if (m := re.match(r"\d+(?:\.\d+)?", radice.get(k) or "")) else 1024.0 for k in ("width", "height")]
        numeri = [0.0, 0.0, *lati]
    x, y, w, h = numeri
    if w > 0 and abs(w - h) < 0.01 * w:
        nuova_w, nuova_h = (w, w * altezza / larghezza) if larghezza >= altezza else (h * larghezza / altezza, h)
        x, y, w, h = x + (w - nuova_w) / 2, y + (h - nuova_h) / 2, nuova_w, nuova_h
    radice.set("viewBox", " ".join(f"{n:g}" for n in (round(x, 2), round(y, 2), round(w, 2), round(h, 2))))
    radice.set("width", f"{w:.0f}")
    radice.set("height", f"{h:.0f}")
    ET.register_namespace("", "http://www.w3.org/2000/svg")
    ET.register_namespace("xlink", "http://www.w3.org/1999/xlink")
    elementi = sum(1 for _ in radice.iter()) - 1
    if elementi < 1:
        raise ErroreImmagine("⟦immagini.il_modello_ha_scritto_un⟧")
    return ET.tostring(radice, encoding="unicode"), completo, elementi


def _pannello_svg(codice: str, nome: str) -> str:
    """Pagina dell'embed: anteprima (come immagine, quindi senza script) e pulsante per scaricare il file."""
    dati = base64.b64encode(codice.encode("utf-8")).decode("ascii")
    peso = max(1, round(len(codice.encode("utf-8")) / 1024))
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>
:root{{color-scheme:light dark}}body{{margin:0;padding:10px;font:14px system-ui,sans-serif;background:transparent}}
img{{display:block;max-width:100%;max-height:520px;margin:0 0 10px;border-radius:8px;background:
repeating-conic-gradient(#8883 0 25%,#fff3 0 50%) 0 0/16px 16px}}
a{{display:inline-block;padding:6px 12px;border:1px solid #8886;border-radius:8px;text-decoration:none;color:inherit}}
small{{opacity:.65}}</style></head><body><img alt="{nome}" src="data:image/svg+xml;base64,{dati}">
<a download="{nome}" href="data:image/svg+xml;base64,{dati}">🖼️ {nome} <small>{peso} KB</small></a>
<script>const m=()=>parent.postMessage({{type:"iframe:height",height:Math.ceil(document.body.getBoundingClientRect().height)+4}},"*");
addEventListener("load",m);new ResizeObserver(m).observe(document.body)</script></body></html>"""



# ---- scritte (image_with_text, solo nello strumento 🔤 Lettering) ----
_POSIZIONI = (
    ("top", "⟦parole.posizione_top⟧".split()),
    ("bottom", "⟦parole.posizione_bottom⟧".split()),
    ("center", "⟦parole.posizione_center⟧".split()),
    ("left", "⟦parole.posizione_left⟧".split()),
    ("right", "⟦parole.posizione_right⟧".split()),
)
_FRASI_POSIZIONE = {
    "top": "at the top of the image", "bottom": "at the bottom of the image", "center": "in the center of the image",
    "left": "on the left side of the image", "right": "on the right side of the image",
}


def _chiave_posizione(posizione: str):
    """'top', 'bottom', 'center', 'left', 'right' oppure None (posizione descritta, es. «on the shop sign»)."""
    p = str(posizione or "").strip().lower()
    if not p:
        return "top"
    parole = set(re.findall(r"[^\W\d_]+", p))
    for chiave, sinonimi in _POSIZIONI:
        if parole & set(sinonimi):
            # «on the sign at the top»: se c'è anche altro che una posizione, la descrizione resta per il prompt
            return chiave
    return None


def _posizione_semplice(posizione: str):
    """La chiave se la posizione è solo una posizione («top», «at the bottom», «in alto»), None se descrive un posto
    («on the shop sign above the door»): lì la scritta può stare ovunque nell'immagine."""
    p = str(posizione or "").strip()
    parole = re.findall(r"[^\W\d_]+", p.lower())
    semplici = {"at", "the", "in", "on", "a", "of", "image", "picture", "side", "part", "area"}
    chiave = _chiave_posizione(p)
    return chiave if chiave and len([x for x in parole if x not in semplici]) <= 1 else None


_SCRIVERE = "⟦parole.scrivere⟧"
_POSTI_DETTI = (
    ("bottom", "⟦parole.posto_basso⟧"), ("top", "⟦parole.posto_alto⟧"), ("center", "⟦parole.posto_centro⟧"),
    ("left", "⟦parole.posto_sinistra⟧"), ("right", "⟦parole.posto_destra⟧"),
)


def _posto_dal_messaggio(messaggio: str) -> str:
    """il posto della scritta detto dall'utente («scrivici sotto CIAO», «con la scritta CIAO in basso»), quando il modello della
    chat non lo passa (Qwen4 a volte perde i parametri); "" se non è detto o se riguarda altro («scrivi CIAO sotto il gatto»)."""
    m = str(messaggio or "")
    if re.search(_SCRIVERE + "⟦parole.scritta_sotto⟧", m, re.I):
        return "bottom"
    for posto, modi in _POSTI_DETTI:
        if re.search(_SCRIVERE + r"[^.;\n]{0,90}?\b(?:" + modi + "⟦parole.posto_di⟧", m, re.I):
            return posto
    return ""


def _frase_posizione(posizione: str) -> str:
    """La posizione per il prompt: una posizione semplice («top», «in alto») diventa la frase inglese, il resto resta com'è."""
    p = str(posizione or "").strip()
    parole = re.findall(r"[^\W\d_]+", p.lower())
    chiave = _posizione_semplice(p)
    if chiave:
        return _FRASI_POSIZIONE[chiave]
    if p and parole and parole[0] not in ("at", "in", "on", "over", "under", "above", "below", "across", "along", "inside", "near", "around", "between", "behind"):
        return f"at the {p}"
    return p


def _zona_scritta(posizione: str, larghezza: int, altezza: int):
    """Il riquadro (x0, y0, x1, y1) in cui una scritta può cambiare l'immagine; None = tutta l'immagine."""
    chiave = _posizione_semplice(posizione)
    w, h = larghezza, altezza
    return {
        "top": (0, 0, w, int(h * 0.5)), "bottom": (0, int(h * 0.5), w, h), "center": (0, int(h * 0.15), w, int(h * 0.85)),
        "left": (0, 0, int(w * 0.6), h), "right": (int(w * 0.4), 0, w, h),
    }.get(chiave)


def _normale_scritta(testo: str) -> str:
    """Per confrontare scritte: lettere (accenti compresi) e cifre, minuscole, senza spazi né punteggiatura."""
    t = unicodedata.normalize("NFC", str(testo or "")).casefold()
    return "".join(c for c in t if c.isalnum())


def _scritta_giusta(attesa: str, letta: str):
    """(giusta, somiglianza 0-1): giusta se la scritta chiesta compare intera in quella letta (maiuscole, spazi e
    punteggiatura non contano; gli accenti sì). La somiglianza è sul pezzo letto più simile."""
    import difflib

    a, l = _normale_scritta(attesa), _normale_scritta(letta)
    if not a:
        return True, 1.0
    if a in l:
        return True, 1.0
    if not l:
        return False, 0.0
    migliore = difflib.SequenceMatcher(None, a, l).ratio()
    if len(l) > len(a):
        for i in range(0, len(l) - len(a) + 1):
            migliore = max(migliore, difflib.SequenceMatcher(None, a, l[i:i + len(a)]).ratio())
    return False, round(migliore, 3)


def _riga_piccola_giusta(attesa: str, letta: str) -> bool:
    """La riga piccola è riletta quasi uguale. Le parole corte (i titoli: «rag.», «prof.») devono esserci tutte così come sono: fra due
    titoli diversi cambiano poche lettere, e la somiglianza da sola li scambia."""
    parole = lambda x: [_normale_scritta(p) for p in re.findall(r"[^\W_]+", str(x or ""))]
    lette = set(parole(letta))
    return _scritta_giusta(attesa, letta)[1] >= 0.85 and all(p in lette for p in parole(attesa) if len(p) <= 5)


def _ricuci(base, modificata, zona, soglia: float):
    """Rimette sulla scena di partenza solo la parte che la modifica ha cambiato (la scritta), con bordi sfumati.
    Restituisce (immagine, frazione dell'immagine presa dalla modifica)."""
    import numpy as np
    from PIL import Image, ImageFilter

    a = base.convert("RGB")
    b = modificata.convert("RGB")
    if b.size != a.size:
        b = b.resize(a.size, Image.LANCZOS)
    lato = min(a.size)
    diff = np.abs(np.asarray(a, dtype=np.int16) - np.asarray(b, dtype=np.int16)).max(axis=2).astype(np.uint8)
    diff = np.asarray(Image.fromarray(diff).filter(ImageFilter.GaussianBlur(max(1.0, lato / 400))))
    maschera = diff > max(1.0, float(soglia))
    if zona:
        x0, y0, x1, y1 = zona
        fuori = np.ones_like(maschera)
        fuori[y0:y1, x0:x1] = False
        maschera[fuori] = False
    m = Image.fromarray((maschera * 255).astype(np.uint8))
    dilata = max(3, int(lato * 0.012)) | 1
    m = m.filter(ImageFilter.MaxFilter(dilata)).filter(ImageFilter.GaussianBlur(max(1.5, lato / 250)))
    frazione = float(np.asarray(m, dtype=np.float32).mean() / 255.0)
    risultato = Image.composite(b, a, m)
    if base.mode == "RGBA":
        risultato.putalpha(base.getchannel("A"))
    return risultato, frazione


_RIQUADRI_SCRITTA = {"top": (0.04, 0.03, 0.96, 0.42), "bottom": (0.04, 0.58, 0.96, 0.97), "center": (0.06, 0.2, 0.94, 0.8),
                     "left": (0.03, 0.05, 0.5, 0.95), "right": (0.5, 0.05, 0.97, 0.95)}


def _zona_libera(immagine, chiave: str, lato: int = 120):
    """(griglia di bool, True = sfondo libero; fattore di scala). Libero = raggiungibile dal bordo chiesto senza attraversare
    contorni: così anche l'interno a tinta unita di un soggetto conta come occupato."""
    import numpy as np
    from PIL import Image, ImageFilter

    w, h = immagine.size
    k = max(w, h) / lato
    piccola = immagine.convert("RGB").filter(ImageFilter.GaussianBlur(k / 2)).resize((max(8, round(w / k)), max(8, round(h / k))), Image.BOX)
    a = np.asarray(piccola).astype(int)
    salto = np.zeros(a.shape[:2], int)
    for asse in (0, 1):
        d = np.abs(np.diff(a, axis=asse)).max(axis=2)
        prima = [(0, 1) if i == asse else (0, 0) for i in (0, 1)]
        dopo = [(1, 0) if i == asse else (0, 0) for i in (0, 1)]
        salto = np.maximum(salto, np.maximum(np.pad(d, prima), np.pad(d, dopo)))
    calmo = salto < 16
    libero = np.zeros_like(calmo)
    if chiave == "center":
        return calmo, k
    bordo = {"top": (slice(0, 2), slice(None)), "bottom": (slice(-2, None), slice(None)), "left": (slice(None), slice(0, 2)), "right": (slice(None), slice(-2, None))}[chiave]
    libero[bordo] = calmo[bordo]
    while True:
        g = libero.copy()
        g[1:] |= libero[:-1]
        g[:-1] |= libero[1:]
        g[:, 1:] |= libero[:, :-1]
        g[:, :-1] |= libero[:, 1:]
        g &= calmo
        if (g == libero).all():
            return libero, k
        libero = g


def _posto_scritta(libero, riquadro, rapporto: float, minimo: float):
    """(x, y, larghezza, altezza) nella griglia, frazione occupata: il posto più grande senza soggetti per una scritta larga
    «rapporto» volte l'altezza; se non c'è, None e il posto meno occupato alla larghezza minima."""
    import numpy as np

    H, W = libero.shape
    x0, y0, x1, y1 = riquadro[0] * W, riquadro[1] * H, riquadro[2] * W, riquadro[3] * H
    somma = np.pad((~libero).astype(int).cumsum(0).cumsum(1), ((1, 0), (1, 0)))
    larga, ultimo = min(x1 - x0, (y1 - y0) * rapporto), None
    while True:
        lw, lh = max(2, round(larga)), max(1, round(larga / rapporto))
        prove = []
        for y in range(int(y0), max(int(y0), int(y1 - lh)) + 1):
            for x in range(int(x0), max(int(x0), int(x1 - lw)) + 1):
                b, d = min(H, y + lh), min(W, x + lw)
                occupato = (somma[b, d] - somma[y, d] - somma[b, x] + somma[y, x]) / max(1, (b - y) * (d - x))
                storto = abs(x + lw / 2 - (x0 + x1) / 2) / W
                prove.append((occupato, storto, x, y))
        buone = [p for p in prove if p[0] <= 0.015]
        if buone:   # il più centrato, e a metà della fascia libera
            dritto = min(p[1] for p in buone)
            buone = sorted((p for p in buone if p[1] <= dritto + 0.02), key=lambda p: p[3])
            p = buone[len(buone) // 2]
            return (p[2], p[3], lw, lh), p[0]
        ultimo = min(prove)
        if larga * 0.94 < minimo * W:
            return None, (ultimo[2], ultimo[3], lw, lh)
        larga *= 0.94


def _appoggia_scritta(scena, titolo, posizione: str):
    """il titolo ritagliato (RGBA) sulla scena, che resta com'è. Se nella zona chiesta non c'è posto, la scena si allunga da
    quella parte con lo stesso fondo (solo in alto e in basso, e solo se il bordo è a tinta quasi unita)."""
    import numpy as np
    from PIL import Image, ImageFilter

    chiave = _posizione_semplice(posizione) or "top"
    base = scena.convert("RGBA")
    w, h = base.size
    rapporto = titolo.width / max(1, titolo.height)
    di_lato = chiave in ("left", "right")
    libero, k = _zona_libera(base, chiave)
    posto, altro = _posto_scritta(libero, _RIQUADRI_SCRITTA[chiave], rapporto, 0.3 if di_lato else 0.5)
    if posto is None and chiave in ("top", "bottom"):
        a = np.asarray(base.convert("RGB")).astype(float)
        n = max(4, h // 60)
        bordo = a[:n] if chiave == "top" else a[-n:]
        if float(np.abs(bordo - np.median(bordo, axis=(0, 1))).max(axis=2).mean()) < 14:
            lw = min(0.8 * w, 0.24 * h * rapporto)
            lh, margine = lw / rapporto, 0.035 * h
            righe = libero.all(axis=1)
            gia = 0   # le righe già tutte libere da quella parte
            for r in (righe if chiave == "top" else righe[::-1]):
                if not r:
                    break
                gia += 1
            gia = int(gia * k)
            manca = max(0, round(lh + 2 * margine - gia))
            altra, _ = _zona_libera(base, "bottom" if chiave == "top" else "top")
            vuote = 0   # dalla parte opposta si taglia il fondo che avanza, così le proporzioni cambiano meno
            for r in (altra.all(axis=1)[::-1] if chiave == "top" else altra.all(axis=1)):
                if not r:
                    break
                vuote += 1
            via = max(0, min(manca, int(vuote * k) - round(0.06 * h)))
            fascia = np.asarray(base)[:n] if chiave == "top" else np.asarray(base)[-n:]
            # il fondo della fascia aggiunta: il bordo riflesso e sfumato, con la sua grana
            colonne = Image.fromarray(fascia.mean(axis=0, keepdims=True).astype("uint8"), "RGBA").resize((w, max(1, manca))).filter(ImageFilter.GaussianBlur(w / 40))
            tela = Image.new("RGBA", (w, h + manca - via))
            if chiave == "top":
                tela.paste(colonne, (0, 0))
                tela.paste(base.crop((0, 0, w, h - via)), (0, manca))
            else:
                tela.paste(base.crop((0, via, w, h)), (0, 0))
                tela.paste(colonne, (0, h - via))
            base = tela
            y = margine if chiave == "top" else base.height - margine - lh
            reale = ((w - lw) / 2, y, lw, lh)
        else:
            reale = tuple(x * k for x in altro)
    else:
        reale = tuple(x * k for x in (posto or altro))
    x, y, lw, lh = (round(v) for v in reale)
    pezzo = titolo.resize((max(1, lw), max(1, lh)), Image.LANCZOS)
    strato = Image.new("RGBA", base.size, (0, 0, 0, 0))
    strato.paste(pezzo, (x, y))
    # alone del colore opposto solo se sotto non è calmo o il contrasto è poco
    alfa = np.asarray(strato)[..., 3] > 128
    sotto = np.asarray(base.convert("L")).astype(float)
    sopra = np.asarray(strato.convert("RGB").convert("L")).astype(float)
    if alfa.any():
        riq = (slice(max(0, y), y + lh), slice(max(0, x), x + lw))
        if abs(sopra[alfa].mean() - sotto[alfa].mean()) < 60 or sotto[riq].std() > 38:
            tinta = (255, 255, 255) if sopra[alfa].mean() < 128 else (0, 0, 0)
            m = strato.getchannel("A").filter(ImageFilter.MaxFilter(max(3, lh // 28) | 1)).filter(ImageFilter.GaussianBlur(max(1.5, lh / 45)))
            alone = Image.new("RGBA", base.size, tinta + (0,))
            alone.putalpha(m.point(lambda v: int(v * 0.85)))
            base = Image.alpha_composite(base, alone)
    finale = Image.alpha_composite(base, strato)
    return finale if scena.mode == "RGBA" else finale.convert("RGB")


def _caratteri(valvola: str):
    """[(parole chiave, file, peso o None)] dalla valvola caratteri ('parola,parola=file[:peso]; ...'); il primo è quello di norma."""
    voci = []
    for voce in str(valvola or "").split(";"):
        if "=" not in voce:
            continue
        parole, file = voce.split("=", 1)
        file, _, peso = file.strip().partition(":")
        voci.append(([p.strip().lower() for p in parole.split(",") if p.strip()], file.strip(), int(peso) if peso.strip().isdigit() else None))
    return voci


_CONFIG_LETTERING = {}   # percorso -> (data del file, contenuto)


def _config_lettering(cartella: str) -> dict:
    """lettering.json della cartella dei caratteri (tag di caratteri e stili), riletto quando cambia; {} se manca o è sbagliato."""
    import os

    percorso = os.path.join(str(cartella or ""), "lettering.json")
    try:
        data = os.path.getmtime(percorso)
        if _CONFIG_LETTERING.get(percorso, (None,))[0] != data:
            d = json.load(open(percorso, encoding="utf-8"))
            peso = {x: float(d["pesi"].get(x, d["pesi"].get(g, 1))) for g, voci in d["tag"].items() for x in voci}
            car = {f: x for f, x in d["caratteri"].items() if os.path.isfile(os.path.join(str(cartella), f + ".ttf"))}
            _CONFIG_LETTERING[percorso] = (data, {"peso": peso, "epoche": set(d["tag"].get("epoca", [])), "caratteri": car, "stili": d["stili"], "titoli": d.get("titoli") or {}, "forme": d.get("forme") or {}})
        return _CONFIG_LETTERING[percorso][1]
    except Exception as errore:
        print(f"⟦immagini.lettering_non_letto|percorso=percorso|type=type(errore).__name__|errore=str(errore)[:200]⟧", flush=True)
        return {}


def _affini(conf: dict, a, b) -> float:
    """Quanto si somigliano due elenchi di tag: la somma dei pesi di quelli in comune; epoche tutte diverse = un punto e mezzo in meno."""
    a, b, epoche = set(a or ()), set(b or ()), conf.get("epoche") or set()
    return sum(conf["peso"].get(x, 0) for x in a & b) - (1.5 if a & epoche and b & epoche and not a & b & epoche else 0)


def _classifica(conf: dict, tag, uso: str) -> list:
    """I caratteri adatti a quell'uso (titolo, etichette, testo), dal più affine ai tag."""
    voci = [f for f, d in conf["caratteri"].items() if uso in d["uso"]]
    return sorted(voci, key=lambda f: -_affini(conf, conf["caratteri"][f]["tag"], tag))


def _candidati(conf: dict, tag, uso: str, proprio: str = "", massimo: int = 7) -> list:
    """i caratteri che stanno bene con lo stile (almeno metà dei punti del più affine, due in ogni caso), più quello dello stile;
    se ne estraggono quattro e fra quelli sceglie l'aiutante."""
    import random

    voci = _classifica(conf, tag, uso)
    punti = {f: _affini(conf, conf["caratteri"][f]["tag"], tag) for f in voci}
    buoni = [f for i, f in enumerate(voci) if i < 1 or (i == 1 and punti[f] > 0) or punti[f] >= (0.35 if i == 2 else 0.5) * punti[voci[0]] > 0][:massimo]
    if proprio in conf["caratteri"] and proprio not in buoni:
        buoni.append(proprio)
    return random.sample(buoni, min(len(buoni), 4))   # pochi alla volta: l'aiutante, se li vede tutti, prende sempre il più tipico


def _con_ornamento(testo: str) -> str:
    """«a fan of feathers» -> «with a fan of feathers»; «Framed by…», «on a ribbon» restano senza «with»."""
    if re.match(r"(?i)(?:in|on|inside|within|between|under|above|over|beside|against|behind|around|(?!red\b)[a-z-]+(?:ed|wn|ung|ound|eld|set))\s+(?:in|on|by|with|within|inside|between|from|into|a|an|the|two|up|out)\b", testo):
        return testo[:1].lower() + testo[1:]
    return "with " + (testo[:1].lower() + testo[1:] if re.match(r"(?:A|An|The|Two|Three)\b", testo) else testo)


def _forma_titolo(conf: dict, tag) -> str:
    """come sono costruite le lettere questa volta (tabella «forme»): fra quelle con un tag in comune e quelle che vanno con tutto."""
    import random

    voci = [f for f, x in (conf.get("forme") or {}).items() if not x or set(x) & set(tag)]
    return random.choice(voci) if voci else ""


def _modi_titolo(conf: dict, tag, proprio: str = "", quanti: int = 4) -> list:
    """idee per il titolo dalla tabella «titoli» di lettering.json: [(lettere, ornamento)] dei modi più affini ai tag, estratte a caso."""
    import random

    titoli = conf.get("titoli") or {}
    punti = {k: _affini(conf, x["tag"], tag) + (100 if k == proprio else 0) for k, x in titoli.items()}
    ordine = sorted(titoli, key=lambda k: -punti[k])
    if not ordine:
        return []
    alto = max(punti[k] for k in ordine if k != proprio) if len(ordine) > 1 else 1
    modi = [k for i, k in enumerate(ordine) if i < 2 or (punti[k] >= 0.5 * alto and punti[k] > 0)][:4]
    idee = [(titoli[k]["lettere"], o) for k in modi for o in titoli[k]["ornamenti"]]
    propri = [x for x in idee if modi and x[0] == titoli[modi[0]]["lettere"]]
    scelti = random.sample(propri, min(len(propri), quanti // 2))
    altri = [x for x in idee if x not in propri]
    return scelti + random.sample(altri, min(len(altri), quanti - len(scelti)))


def _con_peso(conf: dict, file: str, uso: str) -> str:
    """«file:peso» come in _PROGETTI."""
    usi = conf["caratteri"][file]["uso"]
    peso = usi.get(uso, max(usi.values()))
    return f"{file}:{peso}" if peso else file


def _carattere_chiesto(conf: dict, aspetto: str, uso: str = "titolo") -> str:
    """Il carattere chiesto a parole («neon», «handwritten»): vince la parola più lunga; "" se nessuna corrisponde."""
    testo, trovati = f" {str(aspetto or '').lower()} ", []
    for f, d in conf.get("caratteri", {}).items():
        for p in d.get("parole") or []:
            if re.search(r"(?<![a-z])" + re.escape(p) + r"(?![a-z])", testo):
                trovati.append((uso in d["uso"], len(p), f))
    return max(trovati, key=lambda x: x[:2])[2] if trovati else ""


def _tre_caratteri(conf: dict, tag, aspetto: str = "") -> tuple:
    """(titolo, etichette, spiegazioni) come in _PROGETTI: i più affini ai tag, o quello chiesto a parole e i suoi compagni."""
    chiesto = _carattere_chiesto(conf, aspetto)
    if chiesto:
        tag = conf["caratteri"][chiesto]["tag"]
    scelti = []
    for uso in ("titolo", "etichette", "testo"):
        f = chiesto if chiesto and (uso == "titolo" or uso in conf["caratteri"][chiesto]["uso"]) else _classifica(conf, tag, uso)[0]
        scelti.append(_con_peso(conf, f, uso))
    return tuple(scelti)


def _scala_carattere(cartella: str, file: str) -> float:
    return (_config_lettering(cartella).get("caratteri", {}).get(file) or {}).get("scala") or _SCALA_CARATTERI.get(file, 1.0)


def _scegli_carattere(aspetto: str, cartella: str, valvola: str, tag=()):
    """(percorso, peso, nome) del carattere per l'aspetto chiesto («bold serif», «handwritten»...): valvola, parole di lettering.json,
    tag dello stile della scena, Montserrat. Senza file: DejaVu."""
    import os

    testo, conf, scelta = f" {str(aspetto or '').lower()} ", _config_lettering(cartella), None
    for parole, file, peso in _caratteri(valvola):
        if any(re.search(r"(?<![a-z])" + re.escape(p) + r"(?![a-z])", testo) for p in parole):
            scelta = (file, peso)
            break
    if scelta is None and conf.get("caratteri"):
        f = _carattere_chiesto(conf, aspetto) or (_candidati(conf, tag, "titolo")[0] if tag else next(iter(conf["caratteri"])))
        file, _, peso = _con_peso(conf, f, "titolo").partition(":")
        scelta = (file + ".ttf", int(peso) if peso else None)
    if scelta:
        percorso = os.path.join(str(cartella or ""), scelta[0])
        if os.path.isfile(percorso):
            return percorso, scelta[1], os.path.splitext(scelta[0])[0].replace("-VF", "").replace("-Regular", "")
    return "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", None, "DejaVu Sans Bold"


def _bordo_scuro(scena) -> bool:
    """Vero se la carta della tavola, dove va il titolo, sarà scura."""
    return _luce(_carta_scena(scena, "")[0]) <= 130


def _contrasto(a, b) -> float:
    """Contrasto WCAG fra due colori, da 1 a 21."""
    def l(c):
        v = [x / 255 for x in c]
        v = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in v]
        return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]
    x, y = sorted((l(a), l(b)), reverse=True)
    return (x + 0.05) / (y + 0.05)


def _carta_leggibile(scena, sfondo, unita: bool = True) -> tuple:
    """su un colore di mezzo (un cielo grigio-verde, un ocra, un
    azzurro) non stacca bene né il nero né il bianco. La carta diventa il chiaro più presente nella scena (neve, cielo, pergamena), o lo stesso
    colore schiarito; se è già quasi scura, lo stesso colore più scuro. Una carta già chiara o già scura non cambia."""
    import colorsys

    import numpy as np

    nero, bianco = _contrasto(sfondo, (20, 18, 16)), _contrasto(sfondo, (248, 246, 240))
    im = scena.convert("RGB").copy()
    im.thumbnail((160, 160))
    a = np.asarray(im).reshape(-1, 3)
    chiari = np.array([x for x in a.tolist() if _contrasto(x, (20, 18, 16)) >= 10 and colorsys.rgb_to_hsv(*(y / 255 for y in x))[1] < 0.5])
    # carta scura solo se è scuro tutto il bordo o la scena intera: un tronco o un'ombra sul bordo non bastano
    # e se dentro la scena è chiara o di mezzo (il fregio nero attorno a un vaso di terracotta) il bordo scuro è solo una cornice
    dentro = tuple(int(x) for x in np.median(a, axis=0))
    scura = bianco > nero and ((unita and bianco >= 8.5 and _contrasto(dentro, (248, 246, 240)) >= 4.5) or (len(chiari) < 0.15 * len(a) and _contrasto(dentro, (248, 246, 240)) >= 7))
    if nero >= 10.5 or (scura and bianco >= 8.5):
        return tuple(sfondo)
    if scura:
        c = tuple(sfondo)
        while _contrasto(c, (248, 246, 240)) < 12.5 and max(c) > 8:
            c = tuple(round(x * 0.94) for x in c)
        return c
    c = dentro if bianco > nero else tuple(sfondo)
    if len(chiari) >= 0.04 * len(a):
        gruppi = (chiari // 20 * np.array([10000, 100, 1])).sum(axis=1)
        valori, quanti = np.unique(gruppi, return_counts=True)
        c = tuple(int(x) for x in np.median(chiari[gruppi == valori[int(np.argmax(quanti))]], axis=0))
    while _contrasto(c, (20, 18, 16)) < 12.5:
        c = tuple(min(255, round(x + (y - x) * 0.08 + 0.5)) for x, y in zip(c, (252, 247, 236)))
    return c


def _carta_scena(scena, chiave) -> tuple:
    """(carta della tavola, bordo unito, un altro colore è comune sul bordo, la carta non è più il colore del bordo)."""
    import numpy as np

    a = np.asarray(scena.convert("RGB")).astype(int)
    w0, h0 = scena.size
    q0, q1 = round(min(w0, h0) * 0.05), round(min(w0, h0) * 0.08)
    cornice = np.concatenate([a[q0:q1].reshape(-1, 3), a[-q1:-q0].reshape(-1, 3), a[:, q0:q1].reshape(-1, 3), a[:, -q1:-q0].reshape(-1, 3)])
    sfondo = tuple(int(c) for c in np.median(cornice, axis=0))
    vicini = lambda c: float(np.mean(np.abs(cornice - np.array(c)).max(axis=1) < 60)) > 0.6
    unita = vicini(sfondo)
    # Il colore più comune del contorno (il cielo o la carta), non la mediana, che con prato e
    # alberi dà un marrone che nella scena non c'è. Se i due sono quasi uguali resta la mediana, come prima
    gruppi = (cornice // 24 * np.array([10000, 100, 1])).sum(axis=1)
    valori, quanti = np.unique(gruppi, return_counts=True)
    comune = tuple(int(c) for c in np.median(cornice[gruppi == valori[int(np.argmax(quanti))]], axis=0))
    if not chiave:
        sfondo, unita = comune, vicini(comune)
    altra = max(abs(x - y) for x, y in zip(comune, sfondo)) > 12 and float(np.mean(np.abs(cornice - np.array(comune)).max(axis=1) < 24)) > 0.2
    if chiave and altra:
        sfondo, unita = comune, unita or vicini(comune)
    carta = _carta_leggibile(scena, sfondo, unita)
    # uno stile dei progetti pensato su carta chiara la tiene, a meno che la scena sia venuta davvero notturna (vaso greco col fregio nero in alto e in basso)
    propria = tuple((_PROGETTI.get(chiave) or {}).get("carta") or ())
    if propria and _contrasto(propria, (20, 18, 16)) >= 9 and _contrasto(carta, (248, 246, 240)) >= 7:
        piccola = scena.convert("RGB").copy()
        piccola.thumbnail((160, 160))
        if _contrasto(np.median(np.asarray(piccola).reshape(-1, 3), axis=0), (248, 246, 240)) < 10:
            carta, unita = _carta_leggibile(scena, propria), False
    return carta, unita, altra, max(abs(x - y) for x, y in zip(sfondo, carta)) > 20


def _leggibile(c, sfondo, minimo: float) -> tuple:
    """il colore, scurito o schiarito quanto basta per avere almeno quel contrasto sulla carta."""
    meta = (0, 0, 0) if _contrasto(sfondo, (20, 18, 16)) >= _contrasto(sfondo, (248, 246, 240)) else (255, 255, 255)
    c0, k = tuple(c), 0.0
    while _contrasto(c0, sfondo) < minimo and k < 1:
        k += 0.04
        c0 = tuple(max(0, min(255, round(x + (y - x) * k))) for x, y in zip(c, meta))
    return c0


def _colori_scena(scena, sfondo) -> tuple:
    """(testo, accento) per le etichette sopra una scena fatta con uno stile del menu: l'accento è il colore vivo più presente nella
    scena e diverso dalla carta, scurito o schiarito finché si legge; il testo quasi nero o quasi bianco, un po' tinto."""
    import colorsys

    import numpy as np

    im = scena.convert("RGB").copy()
    im.thumbnail((160, 160))
    p = [(colorsys.rgb_to_hsv(*(x / 255 for x in c)), c) for c in np.asarray(im).reshape(-1, 3).tolist()]
    hs, ss, _ = colorsys.rgb_to_hsv(*(x / 255 for x in sfondo))
    fasce = {}
    for (h, s, v), c in p:
        lontano = min(abs(h - hs), 1 - abs(h - hs))
        if s > 0.35 and 0.2 < v < 0.97 and (ss < 0.12 or lontano > 0.06 or s > ss + 0.35):
            fasce.setdefault(int(h * 18 + 0.5) % 18, []).append((s * s * v * (1 if ss < 0.12 else 0.05 + 9.5 * min(lontano, 0.1)), c))   # i rossi (0 e 1) in una fascia sola
    chiara = _contrasto(sfondo, (20, 18, 16)) >= _contrasto(sfondo, (248, 246, 240))
    fascia = max(fasce.values(), key=lambda f: sum(x[0] for x in f)) if fasce else []
    if len(fascia) < 0.004 * len(p):
        testo = _leggibile((60, 52, 46) if chiara else (214, 210, 200), sfondo, 8)
        return testo, testo
    vivi = sorted(fascia, key=lambda x: -x[0])[: max(8, len(fascia) // 3)]
    accento = tuple(int(x) for x in np.median([c for _, c in vivi], axis=0))
    testo = tuple(round(x * 0.22 + y * 0.78) for x, y in zip(accento, (30, 27, 25) if chiara else (246, 243, 236)))
    return _leggibile(testo, sfondo, 9), _leggibile(accento, sfondo, 5.5)


def _colore_scritta(aspetto: str):
    """Il primo nome di colore CSS nell'aspetto chiesto («red», «gold»...), o None."""
    from PIL import ImageColor

    for parola in re.findall(r"[a-z]+", str(aspetto or "").lower()):
        if parola in ImageColor.colormap:
            return ImageColor.getrgb(parola)
    return None


def _sovrapponi_scritta(immagine, testo: str, posizione: str, aspetto: str, cartella: str, valvola: str, tag=()):
    """La strada sicura: la scritta composta con un carattere vero, centrata nella zona chiesta, con contorno e ombra.
    Restituisce (immagine, nome del carattere)."""
    from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageStat

    img = immagine.convert("RGB")
    w, h = img.size
    chiave = _chiave_posizione(posizione) or "top"
    riquadro = {
        "top": (0.06, 0.04, 0.94, 0.32), "bottom": (0.06, 0.68, 0.94, 0.96), "center": (0.08, 0.3, 0.92, 0.7),
        "left": (0.05, 0.1, 0.5, 0.9), "right": (0.5, 0.1, 0.95, 0.9),
    }[chiave]
    x0, y0, x1, y1 = int(riquadro[0] * w), int(riquadro[1] * h), int(riquadro[2] * w), int(riquadro[3] * h)
    percorso, peso, nome = _scegli_carattere(aspetto, cartella, valvola, tag)

    def carattere(dimensione):
        f = ImageFont.truetype(percorso, dimensione)
        if peso:
            try:
                f.set_variation_by_axes([peso])
            except Exception:
                pass
        return f

    def a_capo(f, larghezza_max):
        righe = []
        for paragrafo in str(testo).split("\n"):
            parole, riga = paragrafo.split(), ""
            for parola in parole:
                prova = f"{riga} {parola}".strip()
                if not riga or f.getlength(prova) <= larghezza_max:
                    riga = prova
                else:
                    righe.append(riga)
                    riga = parola
            righe.append(riga)
        return righe

    larghezza_max, altezza_max = x1 - x0, y1 - y0
    dimensione = max(12, int(altezza_max * 0.9))
    while True:
        f = carattere(dimensione)
        righe = a_capo(f, larghezza_max)
        interlinea = int(dimensione * 1.15)
        larga = max(f.getlength(r) for r in righe) if righe else 0
        if (larga <= larghezza_max and interlinea * len(righe) <= altezza_max) or dimensione <= 12:
            break
        dimensione = max(12, int(dimensione * 0.93))
    if len(righe) > 1:
        # righe bilanciate: la larghezza più stretta che dà lo stesso numero di righe («è arrivata / la neve»)
        basso, alto = 1.0, float(larghezza_max)
        for _ in range(12):
            mezzo = (basso + alto) / 2
            if len(a_capo(f, mezzo)) <= len(righe):
                alto = mezzo
            else:
                basso = mezzo
        righe = a_capo(f, alto)

    zona = img.crop((x0, y0, x1, y1)).convert("L")
    chiaro = ImageStat.Stat(zona).mean[0] > 150
    colore = _colore_scritta(aspetto) or ((20, 20, 20) if chiaro else (255, 255, 255))
    luce = 0.299 * colore[0] + 0.587 * colore[1] + 0.114 * colore[2]
    contorno = (0, 0, 0) if luce > 128 else (255, 255, 255)
    spessore = max(1, dimensione // 18)

    altezza_testo = interlinea * len(righe)
    y = y0 + (altezza_max - altezza_testo) // 2
    posti = []
    for r in righe:
        larga = f.getlength(r)
        x = x0 + (larghezza_max - larga) / 2 if chiave in ("top", "bottom", "center") else (x0 if chiave == "left" else x1 - larga)
        posti.append((x, y, r))
        y += interlinea

    ombra = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ombra)
    scarto = max(1, dimensione // 22)
    for x, y, r in posti:
        d.text((x + scarto, y + scarto), r, font=f, fill=contorno + (150,), stroke_width=spessore, stroke_fill=contorno + (150,))
    ombra = ombra.filter(ImageFilter.GaussianBlur(max(1, dimensione // 14)))
    risultato = Image.alpha_composite(img.convert("RGBA"), ombra)
    d = ImageDraw.Draw(risultato)
    for x, y, r in posti:
        d.text((x, y), r, font=f, fill=colore + (255,), stroke_width=spessore, stroke_fill=contorno + (255,))
    risultato = risultato.convert("RGB")
    if immagine.mode == "RGBA":
        risultato.putalpha(immagine.getchannel("A"))
    return risultato, nome


# Richiesta di lettura per la verifica: il modello non sa che cosa dovrebbe esserci scritto.
_NOME_SENZA_SCRITTE = "senza-scritte.png"
_PROMPT_LETTURA = ("Transcribe all the text written in this image exactly as it appears: same letters, accents, punctuation "
                   "and line breaks. Do not correct spelling, do not translate, do not add anything. Reply with the "
                   "transcription only; if there is no text, reply NONE.")


def _json_risposta(testo: str) -> dict:
    testo = re.sub(r"^```(?:json)?|```$", "", str(testo or "").strip(), flags=re.M).strip()
    inizio, fine = testo.find("{"), testo.rfind("}")
    if inizio < 0 or fine <= inizio:
        return {}
    try:
        dati = json.loads(testo[inizio:fine + 1])
    except json.JSONDecodeError:
        return {}
    return dati if isinstance(dati, dict) else {}


_NESSUNA_SCRITTA = (" Wide empty background of the same paper all around it. No text, letters, numbers, labels, arrows or callout lines "
                    "anywhere in the image.")
# chiave: nome nel menu; parole con cui si riconosce nel messaggio (senza accenti, separate da « ; »); scena; caratteri di titolo, etichette e
# spiegazioni (file[:peso]); colori di testo, etichette e frecce; tipo di freccia; riquadro della nota; carta
_PROGETTI = {
    'blueprint': {"tag": ['tecnico', 'macchina', 'modernista', 'pulito', 'incisione'], "nome": "⟦progetti.blueprint⟧", "parole": "⟦progetti.blueprint_parole⟧",
        "scena": 'Classic cyanotype blueprint: crisp white and pale blue technical line drawing only, no other colors, no shading, even line weight, deep Prussian blue paper with a faint fine grid and slight fold marks, orthographic engineering view.',
        "caratteri": ('routed-gothic', 'routed-gothic', 'routed-gothic'), "colori": ((238, 244, 255), (238, 244, 255), (238, 244, 255)),
        "freccia": 'tecnica', "riquadro": 'doppio', "carta": (24, 62, 130), "carta_tipo": 'griglia', "griglia": 14},
    'tavola': {"tag": ['tecnico', 'penna', 'pulito', 'contemporaneo'], "nome": "⟦progetti.tavola⟧", "parole": "⟦progetti.tavola_parole⟧",
        "scena": 'Colored technical presentation plate: precise thin dark ink outlines, flat clean watercolor tints in warm yellow, teal, brick red and steel grey, subtle shading, three-quarter view, smooth cream drawing paper with a very faint pencil construction grid, professional industrial illustration.',
        "caratteri": ('ArchitectsDaughter-Regular', 'ArchitectsDaughter-Regular', 'ArchitectsDaughter-Regular'), "colori": ((45, 45, 50), (150, 50, 35), (150, 50, 35)),
        "freccia": 'tecnica', "riquadro": 'sottile', "carta": (250, 243, 226), "carta_tipo": 'griglia', "griglia": 10},
    'inventore': {"tag": ['rinascimento', 'penna', 'rustico', 'elegante'], "nome": "⟦progetti.inventore⟧", "parole": "⟦progetti.inventore_parole⟧",
        "scena": "Page from a Renaissance inventor's notebook: sepia iron-gall ink pen drawing with fine cross-hatching, light brown and ochre washes, touches of faded red chalk, aged yellowed parchment with stains and worn edges, small construction sketches of gears fading in the background.",
        "caratteri": ('EagleLake-Regular', 'LaBelleAurore', 'IMFeENrm28P'), "colori": ((74, 44, 20), (120, 40, 20), (110, 62, 28)),
        "freccia": 'penna', "riquadro": 'nessuno', "carta": (226, 199, 150), "carta_tipo": 'grana'},
    'brevetto': {"tag": ['ottocento', 'incisione', 'stampa', 'tecnico', 'elegante'], "nome": "⟦progetti.brevetto⟧", "parole": "⟦progetti.brevetto_parole⟧",
        "scena": 'Hand-colored nineteenth-century patent engraving: dense parallel engraved lines and stippling in black ink, delicate hand-applied tints of ochre, sage green and dusty rose, slightly yellowed heavy paper, formal frontal view, antique encyclopedia plate.',
        "caratteri": ('PlayfairDisplay-VF:700', 'PlayfairDisplay-VF:700', 'IMFeENrm28P'), "colori": ((35, 30, 26), (35, 30, 26), (60, 50, 42)),
        "freccia": 'tecnica', "riquadro": 'doppio', "carta": (238, 222, 188), "carta_tipo": 'grana'},
    'steampunk': {"tag": ['ottocento', 'materico', 'tecnico', 'solenne', 'fiabesco'], "nome": "⟦progetti.steampunk⟧", "parole": "⟦progetti.steampunk_parole⟧",
        "scena": 'Steampunk engineering plate: polished brass and copper machinery, riveted iron, steam pipes and valves, rich painterly shading in amber, copper and dark teal, small puffs of steam, warm parchment paper background with soft vignette, ornate Victorian craftsmanship.',
        "caratteri": ('Metamorphous-Regular', 'Metamorphous-Regular', 'IMFeENrm28P'), "colori": ((62, 36, 16), (120, 62, 18), (150, 92, 30)),
        "freccia": 'ottone', "riquadro": 'ottone', "carta": (226, 200, 154), "carta_tipo": 'grana'},
    'fumetto': {"tag": ['fumetto', 'buffo', 'energico', 'penna', 'infantile'], "nome": "⟦progetti.fumetto⟧", "parole": "⟦progetti.fumetto_parole⟧",
        "scena": 'Hilarious cartoon contraption in the spirit of chain-reaction machines: lively wobbly ink outlines, bright cheerful watercolor colors, exaggerated bulging shapes, bolts and springs popping out, little puffs and drops, plain off-white paper background, humorous newspaper cartoon illustration.',
        "caratteri": ('RockSalt-Regular', 'PermanentMarker-Regular', 'GochiHand-Regular'), "colori": ((30, 30, 36), (205, 50, 40), (30, 30, 36)),
        "freccia": 'pennarello', "riquadro": 'nuvola', "carta": (250, 247, 238), "carta_tipo": ''},
    'spaccato': {"tag": ['anni70', 'tecnico', 'infantile', 'pulito'], "nome": "⟦progetti.spaccato⟧", "parole": "⟦progetti.spaccato_parole⟧",
        "scena": "Vintage 1970s children's encyclopedia cutaway illustration: gouache painting with crisp edges, the outer casing cut open to reveal the colorful inner mechanism, saturated orange, blue and yellow, clean white background, didactic and detailed.",
        "caratteri": ('BebasNeue-Regular', 'Montserrat-VF:700', 'Montserrat-VF:500'), "colori": ((30, 40, 60), (200, 80, 20), (30, 40, 60)),
        "freccia": 'gomito', "riquadro": 'pieno', "carta": (252, 252, 250), "carta_tipo": ''},
    'cinquanta': {"tag": ['anni50', 'popolare', 'spettacolo', 'pulito', 'buffo'], "nome": "⟦progetti.cinquanta⟧", "parole": "⟦progetti.cinquanta_parole⟧",
        "scena": 'Mid-century 1950s home appliance advertisement illustration: glossy enamel in mint green, cream and cherry red, chrome trim, rounded streamlined shapes, soft airbrush highlights, pale pastel background with simple atomic-age shapes, optimistic mood.',
        "caratteri": ('Lobster-Regular', 'Lobster-Regular', 'Montserrat-VF:500'), "colori": ((60, 50, 50), (190, 40, 45), (60, 150, 140)),
        "freccia": 'nastro', "riquadro": 'tondo', "carta": (214, 236, 228), "carta_tipo": ''},
    'isometrico': {"tag": ['contemporaneo', 'geometrico', 'pulito', 'tecnico'], "nome": "⟦progetti.isometrico⟧", "parole": "⟦progetti.isometrico_parole⟧",
        "scena": 'Modern isometric vector infographic illustration: clean geometric shapes, flat colors with two-tone shading, precise 30-degree isometric view, teal, coral, mustard and navy palette, crisp edges, very light grey plain background, contemporary editorial design.',
        "caratteri": ('Montserrat-VF:800', 'Montserrat-VF:700', 'Montserrat-VF:500'), "colori": ((30, 42, 74), (0, 120, 125), (0, 120, 125)),
        "freccia": 'gomito', "riquadro": 'pieno', "carta": (242, 244, 246), "carta_tipo": ''},
    'designer': {"tag": ['contemporaneo', 'pennarello', 'energico', 'rustico'], "nome": "⟦progetti.designer⟧", "parole": "⟦progetti.designer_parole⟧",
        "scena": "Industrial designer's concept sketch: confident loose ballpoint construction lines, alcohol marker rendering with visible strokes in grey, orange and yellow, strong highlights, dynamic three-quarter perspective, bright white sketch paper.",
        "caratteri": ('PermanentMarker-Regular', 'PermanentMarker-Regular', 'CoveredByYourGrace'), "colori": ((40, 40, 44), (225, 95, 20), (225, 95, 20)),
        "freccia": 'pennarello', "riquadro": 'sottile', "carta": (252, 252, 252), "carta_tipo": ''},
    'futuro': {"tag": ['futuro', 'neon', 'tecnico', 'geometrico'], "nome": "⟦progetti.futuro⟧", "parole": "⟦progetti.futuro_parole⟧",
        "scena": 'Futuristic holographic schematic: glowing translucent cyan and orange wireframe surfaces with luminous edges, semi-transparent volumes, fine light particles, very dark navy background with a barely visible hexagonal grid, high-tech laboratory display.',
        "caratteri": ('Oxanium-VF:700', 'Oxanium-VF:600', 'ChakraPetch-Medium'), "colori": ((190, 240, 255), (80, 225, 255), (255, 160, 60)),
        "freccia": 'neon', "riquadro": 'neon', "carta": (10, 18, 40), "carta_tipo": ''},
    'botanica': {"tag": ['ottocento', 'elegante', 'romantico', 'penna'], "nome": "⟦progetti.botanica⟧", "parole": "⟦progetti.botanica_parole⟧",
        "scena": 'Antique natural history museum plate: the machine drawn like a rare botanical specimen, fine lithograph lines, delicate hand-painted watercolor in greens, golden yellow and brown, sprigs of lentil plant and pineapple leaves intertwined with the mechanism, ivory paper.',
        "caratteri": ('GreatVibes-Regular', 'PlayfairDisplay-VF:700', 'IMFeENrm28P'), "colori": ((58, 48, 34), (60, 95, 45), (95, 115, 70)),
        "freccia": 'ornata', "riquadro": 'doppio', "carta": (246, 238, 218), "carta_tipo": 'grana'},
    'fiamminga': {"tag": ['rinascimento', 'dipinto', 'popolare', 'rustico'], "nome": "⟦progetti.fiamminga⟧", "parole": "⟦progetti.fiamminga_parole⟧",
        "scena": 'Flemish Renaissance painting on an old oak panel, 1560s: the subject stands in the square of a village with thatched brick houses, bare trees and a pale winter sky, many small busy peasants in plain wool clothes work and gape around it, flat patches of brick red, ochre, moss green and off-white, thin oil paint with warm ground showing through, small everyday episodes, the painted scene fades on all four sides into bare pale parchment-colored snow and sky, fine craquelure.',
        "caratteri": ('Almendra-Bold', 'Almendra-Bold', 'EBGaramond-VF:500'), "colori": ((52, 38, 26), (140, 46, 28), (122, 74, 34)),
        "freccia": 'penna', "riquadro": 'sottile', "carta": (232, 214, 176), "carta_tipo": 'grana'},
    'miniatura': {"tag": ['medievale', 'penna', 'solenne', 'fiabesco'], "nome": "⟦progetti.miniatura⟧", "parole": "⟦progetti.miniatura_parole⟧",
        "scena": 'Page of a medieval illuminated manuscript, about 1400: flat figures with fine dark ink outlines, tempera in lapis blue, vermilion red and leaf green, burnished gold leaf details, naive perspective, thin ivy tendrils with small gold leaves near the subject, cream vellum with slight wrinkles.',
        "caratteri": ('UncialAntiqua-Regular', 'Almendra-Bold', 'IMFeENrm28P'), "colori": ((48, 32, 24), (160, 34, 28), (40, 66, 130)),
        "freccia": 'ornata', "riquadro": 'doppio', "carta": (240, 226, 192), "carta_tipo": 'grana'},
    'metal': {"tag": ['cupo', 'energico', 'medievale', 'spettacolo'], "nome": "⟦progetti.metal⟧", "parole": "⟦progetti.metal_parole⟧",
        "scena": 'Heavy metal fantasy painting of the 1980s in airbrush and acrylic: the subject as a menacing relic of black iron and scratched chrome with spikes, chains and rivets, blue lightning and molten orange fire behind it, skulls and smoking ruins low in the distance, detailed metal reflections, low heroic viewpoint, theatrical contrast, plain near-black background toward the edges.',
        "caratteri": ('NewRocker-Regular', 'Metamorphous-Regular', 'ChakraPetch-Medium'), "colori": ((240, 236, 230), (255, 140, 60), (130, 190, 255)),
        "freccia": 'gomito', "riquadro": 'doppio', "carta": (16, 14, 18), "carta_tipo": ''},
    'deco': {"tag": ['deco', 'elegante', 'geometrico', 'spettacolo'], "nome": "⟦progetti.deco⟧", "parole": "⟦progetti.deco_parole⟧",
        "scena": 'Art Deco travel poster illustration, about 1928: bold simplified geometry, stepped shapes and sunburst rays, smooth airbrushed gradients, black, gold, deep teal and cream palette, long elegant shadows, monumental low viewpoint, plain cream background.',
        "caratteri": ('Limelight-Regular', 'JosefinSans-VF:700', 'JosefinSans-VF:600'), "colori": ((28, 30, 36), (12, 92, 98), (168, 124, 40)),
        "freccia": 'gomito', "riquadro": 'doppio', "carta": (244, 234, 208), "carta_tipo": ''},
    'costruttivista': {"tag": ['modernista', 'geometrico', 'stampa', 'energico'], "nome": "⟦progetti.costruttivista⟧", "parole": "⟦progetti.costruttivista_parole⟧",
        "scena": 'Constructivist poster illustration, 1920s: strong diagonals, circles and wedges, flat red, black and warm grey on off-white paper, subject simplified into bold geometric blocks with halftone shading, the same off-white paper continues evenly on all four sides with no coloured panel or frame behind the subject, rough letterpress texture, dynamic industrial energy.',
        "caratteri": ('RussoOne-Regular', 'Oswald-VF:700', 'Oswald-VF:500'), "colori": ((26, 24, 24), (196, 32, 24), (196, 32, 24)),
        "freccia": 'gomito', "riquadro": 'pieno', "carta": (240, 230, 210), "carta_tipo": 'grana'},
    'circo': {"tag": ['western', 'spettacolo', 'stampa', 'popolare'], "nome": "⟦progetti.circo⟧", "parole": "⟦progetti.circo_parole⟧",
        "scena": 'Nineteenth-century circus and wild west show poster: colored wood-engraving look, bold black outlines, cherry red, mustard yellow and faded blue inks slightly out of register, theatrical pose of the subject, small stars and pennants, aged off-white poster paper.',
        "caratteri": ('Rye-Regular', 'Sancreek-Regular', 'IMFeENrm28P'), "colori": ((44, 30, 24), (178, 34, 28), (178, 34, 28)),
        "freccia": 'nastro', "riquadro": 'doppio', "carta": (238, 222, 184), "carta_tipo": 'grana'},
    'lavagna': {"tag": ['gesso', 'infantile', 'rustico', 'tecnico'], "nome": "⟦progetti.lavagna⟧", "parole": "⟦progetti.lavagna_parole⟧",
        "scena": "Chalk drawing on a dark green school blackboard: white chalk outlines with a few strokes of yellow, pink and light blue chalk, soft smudges, visible dusty strokes, simple shading with the side of the chalk, clear hand-drawn teacher's sketch.",
        "caratteri": ('CabinSketch-Bold', 'PatrickHand-Regular', 'PatrickHand-Regular'), "colori": ((240, 240, 232), (250, 214, 110), (244, 170, 180)),
        "freccia": 'gesso', "riquadro": 'gesso', "carta": (38, 66, 56), "carta_tipo": ''},
    'pixel': {"tag": ['pixel', 'anni80', 'energico', 'geometrico'], "nome": "⟦progetti.pixel⟧", "parole": "⟦progetti.pixel_parole⟧",
        "scena": 'Classic 16-bit video game pixel art: crisp square pixels, limited palette of bright cyan, magenta, orange and violet with dark outlines, dithered shading, side view like a game level, small floating platforms and coins near the subject, plain very dark blue background.',
        "caratteri": ('PressStart2P-Regular', 'VT323-Regular', 'VT323-Regular'), "colori": ((236, 240, 255), (255, 206, 72), (98, 224, 255)),
        "freccia": 'gomito', "riquadro": 'neon', "carta": (18, 20, 52), "carta_tipo": ''},
    'plastilina': {"tag": ['infantile', 'materico', 'buffo', 'pulito'], "nome": "⟦progetti.plastilina⟧", "parole": "⟦progetti.plastilina_parole⟧",
        "scena": 'Stop-motion clay model photographed on a plain pastel tabletop: soft rounded handmade shapes with visible fingerprints, bright matte modelling clay in red, yellow, turquoise and lime, tiny clay bolts, soft studio light and gentle shadows, seamless pale cream background.',
        "caratteri": ('Fredoka-VF:600', 'Fredoka-VF:600', 'Fredoka-VF:500'), "colori": ((60, 48, 52), (206, 60, 50), (26, 134, 140)),
        "freccia": 'pennarello', "riquadro": 'tondo', "carta": (246, 236, 216), "carta_tipo": ''},
    'istruzioni': {"tag": ['contemporaneo', 'tecnico', 'pulito', 'buffo'], "nome": "⟦progetti.istruzioni⟧", "parole": "⟦progetti.istruzioni_parole⟧",
        "scena": 'Wordless furniture assembly manual illustration: uniform thin black outlines, no color except small light grey areas, clean isometric exploded view with dashed guide lines, simple smiling round-headed figure showing how it works, screws and dowels drawn large, pure white paper.',
        "caratteri": ('Montserrat-VF:800', 'Montserrat-VF:700', 'Montserrat-VF:500'), "colori": ((24, 24, 26), (24, 24, 26), (90, 90, 96)),
        "freccia": 'tecnica', "riquadro": 'tondo', "carta": (255, 255, 255), "carta_tipo": ''},
    'settanta': {"tag": ['anni70', 'energico', 'popolare', 'geometrico'], "nome": "⟦progetti.settanta⟧", "parole": "⟦progetti.settanta_parole⟧",
        "scena": 'Psychedelic poster illustration of the early 1970s: swelling liquid shapes, concentric rainbow bands in orange, hot pink, purple, mustard and turquoise, thick smooth outlines, flowers and rays bursting from the subject, flat silkscreen color, plain warm cream background.',
        "caratteri": ('Shrikhand-Regular', 'Righteous-Regular', 'Fredoka-VF:500'), "colori": ((64, 34, 60), (206, 66, 24), (150, 40, 120)),
        "freccia": 'nastro', "riquadro": 'tondo', "carta": (250, 236, 206), "carta_tipo": ''},
    'cubista': {"tag": ['modernista', 'geometrico', 'dipinto', 'energico'], "nome": "⟦progetti.cubista⟧", "parole": "⟦progetti.cubista_parole⟧",
        "scena": 'Analytic Cubist oil painting, Paris about 1911: the subject broken into faceted overlapping planes and geometric shards, several viewpoints at once but every part still recognizable, muted browns, ochre, olive and warm grey with a few cream facets, small grid-like brushstrokes, plain pale ochre canvas background.',
        "caratteri": ('RussoOne-Regular', 'JosefinSans-VF:700', 'JosefinSans-VF:500'), "colori": ((44, 36, 26), (122, 70, 22), (96, 82, 40)),
        "freccia": 'gomito', "riquadro": 'pieno', "carta": (236, 222, 190), "carta_tipo": 'grana'},
    'synthwave': {"tag": ['anni80', 'neon', 'elegante', 'futuro'], "nome": "⟦progetti.synthwave⟧", "parole": "⟦progetti.synthwave_parole⟧",
        "scena": 'Synthwave retro 1980s digital artwork: the subject in polished chrome with magenta and cyan rim lights, glowing neon wireframe grid on the floor, a striped orange and hot pink sun low behind it, airbrushed gradients, soft bloom, plain very dark midnight purple background with a few stars.',
        "caratteri": ('Audiowide-Regular', 'ChakraPetch-Medium', 'ChakraPetch-Medium'), "colori": ((240, 236, 250), (255, 110, 200), (90, 220, 255)),
        "freccia": 'neon', "riquadro": 'neon', "carta": (20, 12, 40), "carta_tipo": ''},
    'linoleum': {"tag": ['stampa', 'incisione', 'rustico', 'modernista'], "nome": "⟦progetti.linoleum⟧", "parole": "⟦progetti.linoleum_parole⟧",
        "scena": 'Linocut relief print in black ink with one flat brick red second color on cream rice paper: bold carved shapes, chunky gouge marks and parallel cutting lines that follow the forms, large areas of solid black, simplified shapes, uneven ink coverage, plain cream paper background.',
        "caratteri": ('StardosStencil-Regular', 'PlayfairDisplay-VF:700', 'EBGaramond-VF:500'), "colori": ((24, 22, 20), (158, 42, 28), (158, 42, 28)),
        "freccia": 'pennarello', "riquadro": 'doppio', "carta": (242, 234, 214), "carta_tipo": 'grana'},
    'tecnico': {"tag": ['tecnico', 'macchina', 'pulito', 'penna'], "nome": "⟦progetti.tecnico⟧", "parole": "⟦progetti.tecnico_parole⟧",
        "scena": 'Mid-twentieth-century mechanical engineering drawing in monochrome black ink on off-white vellum: precise lines of varied weights, one large three-quarter view of the subject with a cutaway part showing the inside, hatching on cut surfaces, thin centre lines, drafting office precision, plain off-white background.',
        "caratteri": ('routed-gothic', 'routed-gothic', 'routed-gothic'), "colori": ((30, 34, 40), (30, 34, 40), (150, 52, 36)),
        "freccia": 'tecnica', "riquadro": 'doppio', "carta": (244, 241, 230), "carta_tipo": 'griglia'},
    'fiaba': {"tag": ['infantile', 'penna', 'fiabesco', 'buffo'], "nome": "⟦progetti.fiaba⟧", "parole": "⟦progetti.fiaba_parole⟧",
        "scena": "Children's storybook illustration in ink and watercolor: gentle rounded shapes, soft warm greens, yellow and orange, friendly expressive details, small curious animals peeking from behind the subject, light textured paper, plain pale cream background.",
        "caratteri": ('Macondo-Regular', 'Almendra-Bold', 'PatrickHand-Regular'), "colori": ((58, 44, 32), (164, 72, 28), (70, 110, 50)),
        "freccia": 'penna', "riquadro": 'tondo', "carta": (250, 242, 220), "carta_tipo": 'grana'},
    'cyberpunk': {"tag": ['futuro', 'neon', 'cupo', 'tecnico'], "nome": "⟦progetti.cyberpunk⟧", "parole": "⟦progetti.cyberpunk_parole⟧",
        "scena": 'Cyberpunk digital painting: the subject as gritty worn high-tech equipment with tangled cables, vents and small glowing screens without writing, electric magenta, cyan and acid green neon light, wet reflections on the floor, thin steam, plain blue-black dark background.',
        "caratteri": ('Oxanium-VF:700', 'ChakraPetch-Medium', 'ChakraPetch-Medium'), "colori": ((232, 240, 244), (255, 90, 190), (80, 230, 220)),
        "freccia": 'neon', "riquadro": 'neon', "carta": (12, 14, 24), "carta_tipo": ''},
    'china': {"tag": ['penna', 'rustico', 'contemporaneo'], "nome": "⟦progetti.china⟧", "parole": "⟦progetti.china_parole⟧",
        "scena": 'Loose urban-sketcher drawing in black ink: quick confident pen lines of varied thickness, some lines drawn twice, light cross-hatching in the shadows, a thin transparent grey wash, small ink splashes, plain warm white paper background.',
        "caratteri": ('CoveredByYourGrace', 'ArchitectsDaughter-Regular', 'PatrickHand-Regular'), "colori": ((32, 32, 34), (32, 32, 34), (96, 84, 76)),
        "freccia": 'penna', "riquadro": 'sottile', "carta": (244, 240, 232), "carta_tipo": 'grana'},
    'greco': {"tag": ['antico', 'elegante', 'solenne', 'pennello'], "nome": "⟦progetti.greco⟧", "parole": "⟦progetti.greco_parole⟧",
        "scena": 'Archaic Greek black-figure vase painting unrolled as a flat frieze: glossy black silhouettes on orange terracotta clay with fine incised details, touches of purple-red and white, stiff stylized figures in profile working around the subject, meander border above and below, small chips and wear, plain light terracotta background.',
        "caratteri": ('CinzelDecorative-Bold', 'Cinzel-VF:700', 'EBGaramond-VF:500'), "colori": ((38, 24, 18), (120, 40, 20), (120, 40, 20)),
        "freccia": 'penna', "riquadro": 'doppio', "carta": (240, 204, 160), "carta_tipo": ''},
    'ghiaccio': {"tag": ['elegante', 'materico', 'romantico', 'pulito'], "nome": "⟦progetti.ghiaccio⟧", "parole": "⟦progetti.ghiaccio_parole⟧",
        "scena": 'Carved ice sculpture photographed at night: the subject made entirely of clear crystal ice with crisp chisel facets, trapped air bubbles and white frost veins, lit from below by cold blue and cyan light with a few violet accents, bright glints, frosted base on packed snow, plain very dark blue background.',
        "caratteri": ('Cormorant-VF:700', 'Cormorant-VF:700', 'Montserrat-VF:500'), "colori": ((236, 244, 250), (140, 214, 250), (190, 190, 250)),
        "freccia": 'tecnica', "riquadro": 'tondo', "carta": (10, 18, 34), "carta_tipo": ''},
}
_PROGETTO_NORMALE = "tavola"
# titolo disegnato. chiave: (lettere, [decorazioni fra cui si sceglie a caso], fondo unito da togliere)
_TITOLI = {
    "blueprint": ("white technical stencil capitals, white lines only on blue, no other colors", [
        "inside a precise double-line frame with corner marks", "between long dimension lines with arrowheads and tick marks",
        "on a drawn title block divided by thin rules", "underlined by a ruler with graduations", "framed by construction circles and center lines",
        "on an outlined ribbon drawn with compass arcs"], "plain flat deep Prussian blue"),
    "tavola": ("hand-drawn architect's capitals in dark ink, filled with brick red and teal watercolor", [
        "in a thin double ruled frame with a set square and compasses at the ends", "on a hand-drawn paper scroll held by two drawing pins",
        "underlined by a long pencil with a curl of shavings", "on a cream ribbon with folded ends", "between two neat rows of tiny gears and rivets",
        "on a wooden plaque hanging from two strings"], "plain flat cream"),
    "inventore": ("Renaissance calligraphy in sepia iron-gall ink with a large ornate first letter", [
        "on an unrolled parchment scroll with curled ends", "with long pen flourishes and a red wax seal", "framed by fine ink studies of wings, gears and feathers",
        "on a ribbon held by two small sketched birds", "with the first letter illuminated in faded red chalk inside a square of knots",
        "underlined by a quill drawing a long swirling line"], "plain flat light parchment"),
    "brevetto": ("engraved nineteenth-century serif letters with fine parallel hatching, black ink with touches of ochre and sage green", [
        "in an ornamental cartouche with acanthus leaves and rosettes", "on an engraved ribbon banner with swallow tails", "arched above a small engraved eagle and laurel branches",
        "between two engraved pointing hands and scrollwork", "in an oval medallion frame with radiating lines", "framed like an old banknote with guilloche patterns"], "plain flat cream"),
    "steampunk": ("embossed copper and brass letters with warm highlights", [
        "on a riveted dark iron plate with an ornate brass frame", "held up by two curved steam pipes with valves and puffs of steam", "on a brass banner hung with chains between two gears",
        "set into an open pocket-watch mechanism", "on a leather strap with buckles and rivets", "lit by small glass bulbs on a copper marquee sign"], "plain flat light parchment"),
    "fumetto": ("chunky wobbly bouncing comic letters in bright colors with thick black ink outlines", [
        "on a waving ribbon banner with small stars", "bursting out of a jagged yellow and orange explosion balloon", "on a crooked wooden sign nailed with big bent nails",
        "carried on a cloth by two tiny running cartoon mice", "tied to a string of balloons and confetti", "on a cloud of smoke with bolts and springs popping out",
        "dripping paint, with a brush and a splash at the end"], "plain flat white"),
    "spaccato": ("bold rounded 1970s letters painted in orange, yellow and blue gouache", [
        "on a wide teal band with a thin yellow border", "in stacked rainbow stripes that curve at the ends", "inside a rounded rectangle opened like a cutaway, with gears behind the letters",
        "on three overlapping colored circles", "with a big sunburst of flat rays behind it", "on a paper tab like an encyclopedia chapter marker"], "plain flat white"),
    "cinquanta": ("1950s advertising script and slab letters in glossy cherry red with a cream outline", [
        "on a mint green boomerang-shaped enamel plaque with chrome trim", "with a sweeping underline swash and atomic starbursts", "on a diner marquee sign with light bulbs and an arrow",
        "on a pastel ribbon tied around a small gift tag", "over pink and turquoise kidney shapes with thin black lines", "on a chrome car badge with speed lines"], "plain flat cream"),
    "isometrico": ("extruded three-dimensional isometric letters in teal, coral, mustard and navy, flat two-tone shading", [
        "standing on a thin platform with tiny gears", "built like city blocks with small cranes and cubes", "on a long isometric conveyor belt", "on floating stacked tiles",
        "with small isometric cubes assembling the last letters", "on a folded isometric ribbon"], "plain flat white"),
    "designer": ("bold loose marker lettering in black and orange with grey marker shadows", [
        "with quick double underline strokes", "inside a hand-sketched box with perspective lines", "on a swoosh of orange marker", "with construction lines crossing the letters and small arrows without words",
        "on a sketched sticky note held by tape", "with fast speed strokes and marker dots"], "plain flat white"),
    "futuro": ("glowing thin cyan sci-fi letters with an orange halo", [
        "inside a luminous angular HUD frame", "over a glowing hexagon grid strip", "orbited by thin rings of light and particles", "between two vertical light beams with scan lines",
        "on a translucent glass panel with bright edges", "dissolving into pixels at both ends"], "plain flat very dark navy"),
    "botanica": ("elegant copperplate calligraphy in dark brown ink", [
        "framed by a garland of hand-painted leaves and small golden flowers", "on an ivory ribbon wound around a leafy branch", "in an oval wreath open at the sides, with a butterfly",
        "with roots and tendrils growing out of the letters", "between two symmetrical fern fronds with berries", "under a small arch of climbing flowers with a beetle"], "plain flat ivory"),
    'fiamminga': ('hand-painted Flemish Renaissance letters in brick red and dark brown oil paint with ochre highlights and fine craquelure', [
        'on a worn oak tavern sign hanging from an iron bracket', 'on a linen banner carried by two small peasants', 'between two bare winter trees with crows', 'on a painted wooden panel with a simple carved frame', 'with small villagers climbing ladders to paint the letters', 'on a parchment proclamation nailed at the corners'], 'plain flat light parchment'),
    'miniatura': ('medieval illuminated letters in vermilion red and lapis blue with burnished gold leaf and dark ink outlines', [
        'with a huge first letter filled with ivy tendrils and a small dragon', 'framed by a border of gold leaves, berries and two snails', 'on a scroll held by two monks', 'between two heraldic lions on a gold band', 'with rabbits and birds climbing among the letters', 'on a checkered gold and blue panel'], 'plain flat cream'),
    'metal': ('huge spiked heavy metal letters in polished chrome and black steel with sharp pointed ends, icy blue highlights and molten orange edges', [
        'with blue lightning bolts striking behind', 'wrapped in heavy iron chains', 'above a row of licking flames', 'between two horned skulls', 'with crossed battle axes under the words', 'with bat wings spread at both ends'], 'plain flat very dark navy'),
    'deco': ('tall Art Deco letters in black and gold with thin parallel inline strokes and stepped edges', [
        'in front of a golden sunburst', 'inside a stepped black and gold frame', 'above a row of stylized skyscrapers', 'between two geometric fans', 'on a theatre marquee with thin gold lines', 'flanked by two leaping stylized gazelles'], 'plain flat cream'),
    'costruttivista': ('massive blocky constructivist sans-serif letters all in solid off-white with a thick black outline and rough letterpress ink texture', [
        'on a tilted red wedge', 'crossed by a long black diagonal bar', 'around a big red circle with a gear edge', 'on two stacked slanted bands', 'shouted out of a geometric megaphone', 'between a crane hook and a factory chimney in flat shapes'], 'plain flat off-white'),
    'circo': ('ornate Tuscan wood-type circus letters in cherry red and mustard yellow with black drop shadows', [
        'on a waving show banner with gold tassels', 'under a striped big-top tent', 'between two pointing hands and rows of stars', 'in an arched frame of light bulbs', 'held by a trained elephant and a seal', 'on a wooden saloon board with rope around it'], 'plain flat cream'),
    'lavagna': ('hand-drawn chalk capitals in white and yellow chalk filled with dusty hatching', [
        'underlined twice with a wavy chalk line', 'inside a chalk cloud with small stars', 'in a hand-drawn chalk frame with corner spirals', 'with a piece of chalk drawing the last letter', 'between two chalk arrows and tiny geometric figures', 'on a chalk ribbon'], 'plain flat very dark green'),
    'pixel': ('chunky pixel art arcade letters in yellow and orange with a magenta pixel shadow', [
        'like an arcade game title screen with two small pixel stars', 'standing on floating pixel platforms with coins', 'with a pixel heart and a pixel sword', 'between two pixel flames', 'over a pixel mountain skyline', 'inside a pixel dialog window'], 'plain flat very dark navy'),
    'plastilina': ('puffy hand-modelled clay letters in red, yellow, turquoise and lime with fingerprints and soft shadows', [
        'with small clay worms and balls around', 'on a flat clay ribbon', 'pushed by two tiny clay hands', 'with a rolling pin and clay cutters', 'sitting on a clay cloud', 'with clay flowers growing between the letters'], 'plain flat white'),
    'istruzioni': ('big plain bold black sans-serif letters like a furniture assembly manual, flat, with thin outlines', [
        'with a round-headed figure scratching his head beside the last letter', 'assembled with big screws and dowels, dashed guide lines', 'held together by an Allen key', 'inside a rounded rectangle with a small exclamation triangle', 'with one letter still flat in its cardboard box', 'carried by two round-headed figures'], 'plain flat white'),
    'settanta': ('fat groovy 1970s letters swelling like liquid in orange, hot pink and purple with thick smooth outlines', [
        'wrapped in concentric rainbow bands', 'melting into flowers and rays', 'on a rainbow road that curls at the ends', 'inside a pair of round sunglasses shapes', 'with butterflies and daisies', 'on a swirling cloud'], 'plain flat white'),
    'cubista': ('angular faceted Cubist letters painted in ochre, brown, olive and cream oil with dark outlines', [
        'broken into overlapping planes with a fragment of a guitar', 'on a tilted scrap of painted newspaper collage without words', 'with imitation wood grain facets', 'between a faceted bottle and a pipe', 'in an oval of overlapping geometric shards', 'over a chessboard of brown and cream planes'], 'plain flat cream'),
    'synthwave': ('chrome 1980s letters with a horizon reflection and a glowing hot pink neon outline', [
        'in front of a striped orange sun', 'over a glowing perspective grid', 'with a neon triangle behind', 'crossed by a hot pink brush script underline', 'between two neon palm trees', 'with star-shaped lens flares'], 'plain flat very dark navy'),
    'linoleum': ('hand-carved linocut letters in solid black and brick red ink with visible gouge marks', [
        'on a black block with white carved rays', 'framed by carved leaves and two birds', 'on a carved ribbon with rough edges', 'with a carved sun and moon at the ends', 'between two rows of carved waves', 'with chips of cut lines all around'], 'plain flat cream'),
    'tecnico': ('precise drafting-table capitals drawn in black ink with thin construction lines and hatching', [
        'between two dimension lines with arrowheads', 'with a compass drawing the first letter', 'inside a double-line title block', 'with exploded screws and nuts along the baseline', 'over light construction circles', 'underlined by a graduated steel ruler'], 'plain flat white'),
    'fiaba': ('storybook letters painted in warm watercolor orange, leaf green and yellow with a soft ink outline', [
        'with a small fox sleeping on the first letter', 'wrapped by ivy and tiny mushrooms', 'on a wooden signpost with a bird on top', 'with a hedgehog reading under the letters', 'between two leafy branches with lanterns', 'on an open book with fluttering pages'], 'plain flat white'),
    'cyberpunk': ('sharp angular cyberpunk letters in glowing magenta and cyan neon with worn metal edges', [
        'on a rusty metal sign with loose cables', 'with a glitch offset and scan lines', 'held by two small robotic arms', 'over wet asphalt reflections', 'framed by holographic brackets', 'with sparks and thin steam'], 'plain flat very dark navy'),
    'china': ('quick hand-drawn ink letters with doubled pen lines, cross-hatched shadows and a thin grey wash', [
        'underlined by one long nervous pen stroke', 'with small ink splashes', 'with a fountain pen finishing the last letter', 'inside a loosely sketched frame', 'with a tiny sketched street behind', 'on a sketched strip of torn paper'], 'plain flat white'),
    'greco': ('angular ancient Greek style letters in glossy black slip with incised lines and terracotta edges', [
        'between two bands of meander pattern', 'held by two black-figure warriors', 'under a row of palmettes', 'with a black-figure owl and an olive branch', 'on a long black-figure ship', 'flanked by two amphoras'], 'plain flat cream'),
    'ghiaccio': ('letters carved from clear crystal ice with frosted edges and glowing cold blue light inside', [
        'with icicles hanging from the baseline', 'on a bed of packed snow', 'with frost ferns growing around', 'with a small ice swan at the end', 'inside a cloud of glittering ice dust', 'with a chisel and ice chips'], 'plain flat very dark navy'),
    "": ("expressive decorated letters", [   # disegno fatto da uno stile di Images
        "on a ribbon banner", "in an ornamental frame", "with long flourishes", "on a hanging sign", "with a bold underline swash", "on a paper scroll"], "plain flat white"),
}
_ULTIMA_DECORAZIONE = {}   # chiave dello stile -> ultima decorazione usata: la prossima è un'altra
_TITOLO_SEMPLICE = re.compile(
    "⟦parole.titolo_semplice⟧")


def _vuole_titolo_semplice(messaggi: list, chiesto) -> bool:
    """«titolo semplice» nell'ultimo messaggio, oppure simple_title dal modello di chat se l'utente parla davvero del titolo."""
    negato = re.compile("⟦parole.negato_prima⟧")
    semplice = [any(not negato.search(t[: m.start()]) for m in _TITOLO_SEMPLICE.finditer(t)) for t in messaggi]
    if semplice and semplice[-1]:
        return True
    if str(chiesto or "").strip().lower() not in ("yes", "true", "si", "sì", "1"):
        return False
    return any(semplice) or bool(messaggi and re.search("⟦parole.titolo_inizio⟧", messaggi[-1]))


_MANIERE_TITOLO = ("idea", "oggetti", "decorazione")


def _giocoso(tag) -> bool:
    return bool({"buffo", "infantile"} & set(tag or ()))


def _maniere_titolo(tag) -> tuple:
    """le lettere fatte di oggetti vengono da giocattolo: solo negli stili buffi o infantili."""
    return _MANIERE_TITOLO if _giocoso(tag) else ("idea", "decorazione")


_ULTIMO_TITOLO = {}   # "maniera" dell'ultimo titolo: il prossimo ne usa un'altra


def _diverso(cosa: str, scelte: list):
    """Una delle scelte, a caso ma mai quella dell'ultima volta (se ce n'è più di una)."""
    import random

    scelta = random.choice([x for x in scelte if x != _ULTIMO_TITOLO.get(cosa)] or list(scelte))
    _ULTIMO_TITOLO[cosa] = scelta
    return scelta


def _prompt_titolo(chiave: str, titolo: str, sottotitolo: str, parti: list, aspetto: str = "", idea: str = "", maniera: str = "decorazione",
                   vestito=None, scura: bool = False) -> str:
    """il prompt del titolo, con i colori e la tecnica dello stile del progetto. maniera: idea (dell'aiutante), oggetti (ogni
    lettera fatta con una parte del progetto) o decorazione (diversa dall'ultima, con due oggetti piccoli)."""
    import random

    lettere, decorazioni, fondo = _TITOLI.get(chiave) or _TITOLI[""]
    if vestito:
        lettere, decorazioni = vestito.get("lettere") or lettere, vestito.get("decorazioni") or decorazioni
        if vestito.get("tecnica"):
            lettere += f", authentic lettering of a {vestito['tecnica']}"
    if not chiave and scura:   # lettere scure su carta scura sparirebbero
        lettere, fondo = lettere + ", in light luminous tones", "plain flat very dark navy"
    pulito = lambda x: " ".join(str(x).replace('"', "'").split())
    due = len(titolo) > 34
    fine = (f'The large title {"on two lines" if due else "on one line"} reads exactly "{pulito(titolo)}".'
            + (f' A smaller plain line under it reads exactly "{pulito(sottotitolo)}".' if sottotitolo else "")
            + f" Every letter is easy to read and fully visible, much lighter or much darker than the sign, panel or picture behind it, ornaments stay around the words and never cover them. Complete and centered, with empty space on every side, isolated on a {fondo} background. No other words.")
    tecnica = f"{(aspetto + ', ') if aspetto else ''}{lettere}"
    parti = [re.sub(r"(?i)\btank(?=s?\b)", "container", pulito(x)) for x in parti if str(x).strip()]   # «tank» da solo diventa un carro armato
    idea = re.sub(r"[“”«»']", "", pulito(idea))[:400].strip(" .")   # le parole fra virgolette finirebbero scritte nel disegno
    if maniera == "idea" and idea and not _non_inglese(idea):
        return f"Wide decorated title design made of {tecnica}. {idea}, kept small above, below or beside the words, all in that same technique and colors. {fine}"
    if maniera != "decorazione" and len(parti) >= 3:
        oggetti = random.sample(parti, min(5, len(parti)))
        return (f"Wide title design made of {tecnica}. Each letter is playfully built from a different object, drawn in that same technique and "
                f"colors: {', '.join(oggetti)}. {fine}")
    scelta = random.choice([d for d in decorazioni if d != _ULTIMA_DECORAZIONE.get(chiave)] or decorazioni)
    _ULTIMA_DECORAZIONE[chiave] = scelta
    oggetti = random.sample(parti, min(2, len(parti)))
    return (f"Wide decorated title design: {tecnica}, {scelta}"
            + (f", with tiny ornaments of a {' and a '.join(oggetti)}" if oggetti else "") + ". " + fine)


def _ritaglia_titolo(immagine):
    """Il titolo senza il fondo unito (RGBA), ritagliato; None se il fondo non è unito."""
    import numpy as np
    from PIL import Image

    a = np.asarray(immagine.convert("RGB")).astype(float)
    h, w = a.shape[:2]
    b = max(3, round(h * 0.025))
    bordo = np.concatenate([a[:b].reshape(-1, 3), a[-b:].reshape(-1, 3), a[:, :b].reshape(-1, 3), a[:, -b:].reshape(-1, 3)])
    fondo = np.median(bordo, axis=0)
    if float(np.mean(np.abs(bordo - fondo).max(axis=1) < 40)) < 0.8:
        return None
    lontano = np.abs(a - fondo).max(axis=2)
    soglia = min(30.0, max(10.0, float(np.percentile(np.abs(bordo - fondo).max(axis=1), 90)) + 4))   # grana del fondo
    alfa = np.clip((lontano - soglia) / 36.0, 0, 1)
    # i confini del disegno a quadretti di 8 punti, senza i granelli isolati della carta
    q = 8
    pieni = (alfa[: h // q * q, : w // q * q] > 0.5).reshape(h // q, q, w // q, q).mean(axis=(1, 3)) > 0.08
    vicini = np.pad(pieni, 1).astype(int)
    vicini = sum(np.roll(vicini, (i, j), (0, 1)) for i in (-1, 0, 1) for j in (-1, 0, 1))[1:-1, 1:-1]
    righe, colonne = np.nonzero(pieni & (vicini >= 4))
    if not len(righe):
        return None
    righe, colonne = np.array([righe.min() * q, righe.max() * q + q]), np.array([colonne.min() * q, colonne.max() * q + q])
    # il colore senza il fondo mescolato nei bordi morbidi e negli aloni
    colore = np.clip((a - fondo * (1 - alfa[..., None])) / np.maximum(alfa[..., None], 0.05), 0, 255)
    im = Image.fromarray(np.dstack([colore, alfa * 255]).astype("uint8"), "RGBA")
    return im.crop((max(0, int(colonne[0]) - 4), max(0, int(righe[0]) - 4), min(w, int(colonne[-1]) + 5), min(h, int(righe[-1]) + 5)))


def _con_autore(titolo, autore: str, percorso: str, peso, scura: bool):
    """Il titolo disegnato (RGBA) con sotto l'autore scritto dal programma: nel colore più scuro delle lettere, o nel più chiaro su carta scura."""
    import numpy as np
    from PIL import Image, ImageDraw

    a = np.asarray(titolo.convert("RGBA")).astype(float)
    pieni = a[a[..., 3] > 200][:, :3]
    colore = (242, 242, 236) if scura else (35, 30, 28)
    if len(pieni):
        luce = pieni @ np.array([0.299, 0.587, 0.114])
        estremi = pieni[luce >= np.percentile(luce, 92)] if scura else pieni[luce <= np.percentile(luce, 8)]
        medio = tuple(int(x) for x in np.median(estremi, axis=0))
        colore = medio if (_luce(medio) > 165 if scura else _luce(medio) < 90) else colore
    w, h = titolo.size
    parole = autore.split()
    tagli = [[autore]] + [[" ".join(parole[:i]), " ".join(parole[i:])] for i in range(1, len(parole))]
    misura = lambda righe, q: max(_carattere_file(percorso, peso, q).getlength(r) for r in righe)
    grande = lambda righe: min(h * 0.24, 100.0 * w * 0.86 / max(1.0, misura(righe, 100)))
    righe, q = tagli[0], grande(tagli[0])
    if q < h * 0.15 and len(tagli) > 1:   # un autore lungo va su due righe
        righe = max(tagli[1:], key=grande)
        q = min(grande(righe), h * 0.2)
    f = _carattere_file(percorso, peso, q)
    passo, spazio = round(q * 1.22), round(q * 0.3)
    im = Image.new("RGBA", (w, h + spazio + passo * len(righe) + round(q * 0.1)), (*colore, 0))
    im.paste(titolo.convert("RGBA"), (0, 0))
    d = ImageDraw.Draw(im)
    for i, r in enumerate(righe):
        d.text((w / 2, h + spazio + passo * (i + 0.5)), r, font=f, fill=(*colore, 255), anchor="mm")
    return im


def _targa_titolo(immagine) -> tuple:
    """(titolo che riempie tutto il disegno, ha una cornice sui quattro lati?): una targa o una miniatura senza fondo da togliere si usa così
    com'è, senza il filo bianco sui bordi e con gli angoli appena tondi. Prima si scartava e restava il carattere semplice (icona bizantina)."""
    import numpy as np
    from PIL import Image, ImageDraw

    im = immagine.convert("RGB")
    a = np.asarray(im).astype(int)
    h, w = a.shape[:2]
    lati, tagli = 0, []
    for lato in (a, a[::-1], a.transpose(1, 0, 2), a[:, ::-1].transpose(1, 0, 2)):   # sopra, sotto, sinistra, destra: righe parallele al bordo
        massimo = max(4, round(h * 0.05))
        chiare = [k for k in range(massimo) if np.mean(lato[k].min(axis=1) > 200) > 0.5]   # fondo bianco rimasto intorno
        tagli.append((max(chiare) + 1 if chiare else 0) + 2)
        lati += any(np.mean(np.abs(lato[k] - np.median(lato[k], axis=0)).max(axis=1) < 45) > 0.7 for k in range(tagli[-1], tagli[-1] + massimo))
    x0, y0, x1, y1 = tagli[2], tagli[0], w - tagli[3], h - tagli[1]
    maschera = Image.new("L", (w * 2, h * 2), 0)
    ImageDraw.Draw(maschera).rounded_rectangle((x0 * 2, y0 * 2, x1 * 2, y1 * 2), radius=max(4, h // 20), fill=255)
    im.putalpha(maschera.resize((w, h), Image.LANCZOS))
    return im.crop((x0, y0, x1, y1)), lati == 4


_PROGETTO_AUTO = "⟦immagini.automatico_quello_scritto_nel_messaggio⟧"
_PROGETTO_INVENTA = "⟦immagini.custom_una_descrizione_nuova_ogni⟧"
_FINESTRA_MASSIMO = 1800   # secondi al massimo di una finestra di scelta (riaperta ogni 4 minuti)
_USI_PROGETTO = {   # riga grigia della finestra
    "tavola": "⟦immagini.china_e_acquerello_su_carta⟧", "inventore": "⟦immagini.seppia_su_pergamena_alla_leonardo⟧", "brevetto": "⟦immagini.incisione_antica_colorata_a_mano⟧",
    "steampunk": "⟦immagini.ottone_rame_e_vapore⟧", "fumetto": "⟦immagini.cartoon_buffo_a_colori_vivaci⟧", "spaccato": "⟦immagini.enciclopedia_per_ragazzi_anni_70⟧",
    "cinquanta": "⟦immagini.pubblicita_smaltata_menta_e_ciliegia⟧", "isometrico": "⟦immagini.infografica_vettoriale_pulita⟧", "designer": "⟦immagini.penna_e_pennarelli_schizzo_veloce⟧",
    "futuro": "⟦immagini.linee_luminose_su_fondo_scuro⟧", "botanica": "⟦immagini.litografia_con_foglie_e_fiori⟧", "blueprint": "⟦immagini.linee_bianche_su_carta_blu⟧", 'fiamminga': "⟦immagini.olio_su_tavola_folla_di⟧", 'miniatura': "⟦immagini.oro_blu_e_rosso_su⟧", 'metal': "⟦immagini.cromo_catene_fulmini_e_fiamme⟧", 'deco': "⟦immagini.geometrie_nere_oro_e_petrolio⟧", 'costruttivista': "⟦immagini.diagonali_rosse_e_nere_anni⟧", 'circo': "⟦immagini.caratteri_di_legno_rosso_e⟧", 'lavagna': "⟦immagini.uso_lavagna⟧", 'pixel': "⟦immagini.uso_pixel⟧", 'plastilina': "⟦immagini.pongo_colorato_con_le_impronte⟧", 'istruzioni': "⟦immagini.omino_e_viti_bianco_e⟧", 'settanta': "⟦immagini.bande_arcobaleno_e_fiori⟧", 'cubista': "⟦immagini.piani_spezzati_ocra_e_grigio⟧", 'synthwave': "⟦immagini.cromo_griglia_al_neon_e⟧", 'linoleum': "⟦immagini.nero_e_mattone_segni_di⟧", 'tecnico': "⟦immagini.china_nera_di_precisione_sezioni⟧", 'fiaba': "⟦immagini.acquerello_caldo_e_animaletti_curiosi⟧", 'cyberpunk': "⟦immagini.cavi_vapore_e_neon_magenta⟧", 'china': "⟦immagini.penna_veloce_tratteggi_e_un⟧", 'greco': "⟦immagini.uso_greco⟧", 'ghiaccio': "⟦immagini.cristallo_trasparente_luce_blu_nella⟧"}
_INVENTATI_SPUNTI = []   # tecniche usate da poco
_INVENTATI = []    # chiavi in _PROGETTI degli stili inventati (gli ultimi 20)
_STILI_CHAT = {}   # chat_id -> (message_id, chiave dell'ultimo stile di progetto usato)
_INVENTA = re.compile("⟦parole.inventa_stile⟧")
_RIFARE = re.compile("⟦parole.rifare⟧")
_ALTRO_STILE = re.compile("⟦parole.altro_stile⟧")
_SPUNTI = ["stained glass with lead lines", "layered cut paper", "linocut print", "wool felt and stitches", "cross-stitch embroidery", "mosaic tiles",
           "chalk on slate", "woodblock print", "risograph print in two inks", "screen-printed poster", "clay stop-motion models", "toy building bricks",
           "origami folds", "enamel pin badges", "inlaid wood marquetry", "copper etching", "matchbox label art", "playing card illustration",
           "tarot card art", "board game illustration", "pixel art", "neon tubes", "gingerbread and icing", "illuminated manuscript", "art nouveau poster",
           "art deco travel poster", "bauhaus geometry", "constructivist poster", "fresco on plaster", "painted ceramic tiles", "quilted fabric patches",
           "wax crayons", "oil pastels", "tattoo flash sheet", "chinese shadow puppets", "puppet theatre set", "old seed packet art", "museum diorama",
           "subway map lines", "circus poster", "sticker album", "knitted yarn", "sand drawing", "blue and white porcelain"]
_OPZIONI_PROGETTO = [_PROGETTO_AUTO, _PROGETTO_INVENTA] + [p["nome"] for _, p in sorted(_PROGETTI.items(), key=lambda x: x[0] == "blueprint")]   # blueprint è primo nella ricerca, ultimo nel menu
# dimensione relativa dei caratteri (a pari punti alcuni sono molto più piccoli o larghi)
_SCALA_CARATTERI = {
    "ShadowsIntoLight": 1.15, "CoveredByYourGrace": 1.2, "GreatVibes-Regular": 1.2, "RockSalt-Regular": 0.75, "Metamorphous-Regular": 0.88,
    "EagleLake-Regular": 0.82, "CabinSketch-Bold": 1.05, "PlayfairDisplay-VF": 0.95, "LaBelleAurore": 1.25, "IMFeENrm28P": 1.1,
    "BebasNeue-Regular": 1.15, "GochiHand-Regular": 1.1, "Montserrat-VF": 0.9, "PermanentMarker-Regular": 0.92,
}


def _argomenti_interi(labels: dict, altri: dict) -> tuple:
    """(labels, altri parametri) quando il server legge male la chiamata di Gemma 4 e mette tutto dentro labels, spezzato in chiavi:
    {"hand crank | … | L'anima della macchina": False, "gira.\\nbottle | …<|\"|>,note": "…", "prompt": "…"}."""
    testo, fuori = [], {}

    def leggi(d):
        for k, val in d.items():
            k = str(k)
            m = re.match(r'([\s\S]*?)(?:<\|"\|>|")\s*,\s*(\w+)\s*$', k)
            if m:
                testo.append(m.group(1))
                k = m.group(2)
            if k in altri:
                fuori[k] = str(val).replace('<|"|>', "").strip()
            elif not fuori:
                testo.append(k if m is None else "")
                if isinstance(val, dict):
                    testo.append(": ")
                    leggi(val)
                elif isinstance(val, str):
                    testo.append(": " + val)
                else:
                    testo.append(": ")
            elif isinstance(val, dict):
                leggi(val)

    leggi(labels)
    return "".join(testo).replace('<|"|>', ""), {k: fuori.get(k) or x for k, x in altri.items()}


def _righe_miste(grezzo: str) -> list:
    """una riga sola con etichette complete e brevi mescolate, «a | b | spiegazione | c | d | | e | |»: quelle senza nome si lasciano
    fuori. [] se se ne leggono meno di due."""
    pezzi, righe, i = [x.strip() for x in grezzo.split("|")], [], 0
    while i < len(pezzi):
        parte, nome, terzo = pezzi[i], *(pezzi[i + 1:i + 3] + ["", ""])[:2]
        if not parte:
            i += 1
        elif not nome:   # senza nome
            i += 2
        elif terzo and len(terzo.split()) <= 3 and len(nome.split()) <= 5 and not re.search(r"[.!?]$", terzo):   # breve, e il terzo è già la parte dopo
            righe.append(f"{parte} | {nome} |")
            i += 2
        else:
            righe.append(f"{parte} | {nome} | {terzo}")
            i += 3
    return righe if len(righe) > 1 else []


def _righe_didascalie(testo) -> list:
    """[(parte in inglese, etichetta, spiegazione)] dal parametro labels: una per riga «parte | etichetta | spiegazione»; vanno bene
    anche «parte = etichetta | spiegazione» e una lista JSON di stringhe o di {"part", "label", "explanation"}."""
    t = str(testo or "").strip()
    voci = []

    def pulisci(x):
        return str(x).strip().strip('"“”«»*').strip()

    if t.startswith("[") or t.startswith("{"):
        try:
            dati = json.loads(t)
            if isinstance(dati, dict):
                dati = [{"part": k, "label": v} for k, v in dati.items()]
            for x in dati if isinstance(dati, list) else []:
                if isinstance(x, dict):
                    nome, _, altro = str(x.get("label") or x.get("etichetta") or x.get("text") or "").partition("|")
                    voci.append((x.get("part") or x.get("parte") or x.get("name") or "", nome,
                                 x.get("explanation") or x.get("description") or x.get("spiegazione") or altro or ""))
                else:
                    voci += _righe_didascalie(str(x))
            return [v for v in (tuple(map(pulisci, v)) for v in voci) if v[0] and v[1]][:20]
        except (ValueError, TypeError):
            pass
    righe = [r for r in re.split(r"\n+", t.replace("\\n", "\n")) if r.strip()]
    if len(righe) == 1 and len(re.findall(r"[.!?|]\s*,\s+\w", righe[0])) > 1:   # «a | b | spiegazione., c | d |, e | f |»
        righe = re.split(r"(?<=[.!?|])\s*,\s+(?=\w)", righe[0])
    if len(righe) == 1:   # tutto su una riga: «a | b | c | a | b | c» o voci separate da punto e virgola
        grezzo = righe[0].strip()
        for pezzi in (grezzo.split("|"), grezzo.rstrip("|").split("|"), grezzo.strip("|").split("|"),
                      [x for x in grezzo.split("|") if x.strip()]):
            if len(pezzi) >= 6 and len(pezzi) % 3 == 0 and "=" not in t \
                    and all(pezzi[k].strip() and pezzi[k + 1].strip() for k in range(0, len(pezzi), 3)):
                righe = ["|".join(pezzi[k:k + 3]) for k in range(0, len(pezzi), 3)]
                break
        else:
            if "=" not in t:
                righe = _righe_miste(grezzo) or righe
        if len(righe) == 1 and t.count("=") > 1:
            righe = re.split(r";\s*(?=[^;=]+=)", t)
    for r in righe:
        r = re.sub(r"^\s*(?:[-*•]|\d+[.)])\s*", "", r).strip().strip("|")
        pezzi = [pulisci(x) for x in r.split("|")]
        m = re.match(r"([^=]{2,60})=(.+)", pezzi[0])
        if m:
            pezzi[:1] = [pulisci(m.group(1)), pulisci(m.group(2))]
        elif len(pezzi) == 1 and ":" in r:
            pezzi = [pulisci(x) for x in r.split(":", 1)]
        if len(pezzi) > 1 and pezzi[0] and pezzi[1]:
            voci.append((pezzi[0], pezzi[1], " ".join(x for x in pezzi[2:] if x)))
    return voci[:20]


_CHIEDE_PROGETTO = re.compile("⟦parole.chiede_progetto⟧")
_PAROLE_VUOTE = set("⟦parole.vuote_titolo⟧".split())


# «ha inventato il motore a gatto imburrato» (articolo determinativo dopo il verbo), «si chiama…» o il titolo fra virgolette
_HA_INVENTATO = "⟦parole.ha_inventato⟧"
_SI_CHIAMA = "⟦parole.si_chiama⟧"


def _nome_dato(titolo: str, testo_utente: str) -> bool:
    """True se l'utente ha presentato quelle parole, di fila, come nome della macchina anche senza maiuscole. «La macchina per
    sbucciare…» dice a che cosa serve: resta generico, e il nome si inventa."""
    piatto = lambda s: " ".join(re.findall(r"[^\W_]+", str(s or "").lower()))
    nome = re.sub("⟦parole.articolo⟧", "", piatto(titolo))
    testo = piatto(testo_utente)
    if not nome or not re.search(r"\b" + re.escape(nome) + r"\b", testo):
        return False
    if re.search(r"\b(?:" + _SI_CHIAMA + r")" + re.escape(nome) + r"\b", testo) \
            or any(piatto(x) in (nome, piatto(titolo)) for x in re.findall(r"[«“\"]([^«»“”\"]{3,80})[»”\"]", str(testo_utente or ""))):
        return True
    vere = [w for w in nome.split() if w not in _PAROLE_VUOTE and len(w) > 2]
    return len(vere) > 1 and not re.search("⟦parole.scopo⟧", nome) \
        and bool(re.search(r"\b(?:" + _HA_INVENTATO + r")" + re.escape(nome) + r"\b", testo))


def _titolo_generico(titolo: str, testo_utente: str) -> bool:
    """True se il titolo di un progetto manca: vuoto, «Progetto di…» (se l'utente non l'ha scritto così) o solo il nome dell'inventore."""
    t = str(titolo or "").partition("|")[0].strip()
    testo = str(testo_utente or "")
    if not t:
        return True
    if (re.match("⟦parole.inizio_progetto⟧", t)
            and _normale_scritta(t) not in _normale_scritta(testo)):
        return True
    if _nome_dato(t, testo):
        return False
    parole = [w for w in re.findall(r"[^\W\d_]+", t) if w.lower() not in _PAROLE_VUOTE and len(w) > 2]
    sotto = str(titolo or "").partition("|")[2].lower()
    if parole and sotto.strip() and all(re.search(r"\b" + re.escape(w.lower()) + r"\b", sotto) for w in parole):
        return True   # «Bianchi | prof. Bianchi»: è l'inventore, non la macchina
    if re.match("⟦parole.inizio_progetto_solo⟧", t) and t not in testo:
        return True   # «Progetto di una moka» per «fammi il progetto di una moka»: non è un nome
    return False   # il nome scritto dal modello di chat resta, anche se ripete l'oggetto («Tostapane Supersonico»)


_RIMANDATE = []   # chiamate già rimandate una volta al modello di chat (id del messaggio): la seconda volta si va avanti comunque


_PARTE_GENERICA = re.compile(r"(?i)\b(?:the|a|an|spinning|rotating|turning|revolving|whirling|moving|big|large|huge|giant|small|little|tiny|main|central|single|melting|melted|molten)\b")
_GOCCE = re.compile(r"(?i)\b(?:droplets?|drops?|sprays?|splash(?:es)?|splatters?|spatters?|splotch(?:es)?)$")


def _doppioni(voci) -> list:
    """gli indici (da 0) delle etichette che ripetono una parte o un nome già messi: «rotating cat» dopo «spinning cat», «butter
    spray» dopo «butter droplets». «adoring cats» dopo «cat» no: è un'altra cosa. Delle due resta quella con la spiegazione."""
    visti, via = {}, []
    for i, v in enumerate(voci):
        parte = " ".join(_PARTE_GENERICA.sub(" ", str(v[0]).lower()).split())
        chiavi = [("parte", _GOCCE.sub("spray", parte))] if parte else []
        nome = _normale_scritta(v[1])
        chiavi += [("nome", nome)] if nome else []
        prima = next((visti[k] for k in chiavi if k in visti), None)
        if prima is None:
            tenuta = i
        elif v[2] and not voci[prima][2]:
            via.append(prima)
            tenuta = i
        else:
            via.append(i)
            tenuta = prima
        for k in chiavi:
            visti[k] = tenuta
    return sorted(set(via))


def _difetti_didascalie(voci, prompt: str = "") -> str:
    """Che cosa non va nelle etichette scritte dal modello di chat ("" se vanno bene): con le parti in italiano FLUX le scrive nel
    disegno come parole storte e l'aiutante non le trova."""
    parti = ". ".join(v[0] for v in voci)
    if len(voci) < 2:   # da 2 a 20
        return f"only {len(voci)} usable lines (2-20 are needed, one per line)"
    if _non_inglese("the " + parti.lower() + " of the machine") or len(_PARTE_ITALIANA.findall(parti)) > 1:
        return "the first field (part) is not in English"
    if sum(bool(v[2]) for v in voci) < max(1, len(voci) * 0.4):   # le etichette brevi (senza spiegazione) vanno bene
        return "the explanations are missing"
    if sum(len(v[1].split()) > 7 for v in voci) > len(voci) / 2:
        return "the second field must be a short name (2-5 words), with the explanation in the third"
    doppie = _doppioni(voci)
    if doppie:
        return ("these lines repeat an object already labelled by another line: " + ", ".join(voci[i][0] for i in doppie)
                + "; name its part more precisely if it is another object (adoring cats, not cat), otherwise replace it with a different visible object, described in prompt")
    parole = re.findall(r"[a-zà-ù]+", parti.lower())
    if str(prompt or "").strip() and sum(w[-1] in "aioàèìòù" for w in parole) >= len(parole) / 2:   # parti dall'aria italiana, e nessuna nella scena
        # le parti inglesi che mancano nella scena vanno bene: _prompt_progetto le elenca tutte
        scena = " " + re.sub(r"[^a-z]+", " ", prompt.lower())
        capi = [re.sub(r"(?:es|s)$", "", (re.findall(r"[a-z]+", re.split(r" (?:with|of|for|on|full) ", v[0].lower())[0]) or ["?"])[-1]) for v in voci]
        if not any(" " + x in scena for x in capi):
            return "the first field (part) is not in English"
    return ""


# parole tipiche dei nomi di parti in italiano senza articoli («Tamburo stirante», «Bracci prensili»)
_PARTE_ITALIANA = re.compile("⟦parole.parte_italiana⟧")


_VUOLE_SCRITTE = re.compile(
    r"(?i)\b(?:lettering|typograph\w*|calligraph\w*|text|letters|titles?|captions?|mastheads?|headlines?|logos?|slogans?|inscriptions?|script|speech|"
    r"(?:thought |word )?balloons?|words|credits|numerals?|serial number|price corner|signage|typefaces?|typewriter|sound[- ]effects?|onomatopoe\w*|signature|colophon)\b")


def _senza_scritte(testo: str) -> str:
    """la descrizione di uno stile senza le parole che fanno scrivere
    qualcosa nella scena («jagged chrome lettering at the top», «album cover»): il titolo e i testi li mette Lettering. In Images non cambia niente."""
    t = " ".join(str(testo or "").split())
    if not t:
        return ""
    # «album cover painting» -> «painting», «movie poster from the 1960s» -> «illustration from the 1960s»
    t = re.sub(r"(?i)\b(?:(?:album|record|magazine|comic|book|paperback|vinyl|game|box|LP|movie|film|cinema)[- ])*(?:covers?|sleeves?|posters?|playbills?|broadsides?|packaging)"
               r"(?= (?:painting|art|artwork|illustration|design)\b)\s*", "", t)
    t = re.sub(r"(?i)\b(?:(?:album|record|magazine|comic|book|paperback|vinyl|LP|movie|film|cinema)[- ])+(?:covers?|sleeves?|posters?)\b", "illustration", t)
    t = re.sub(r"(?i)\b(?:posters?|playbills?|broadsides?)\b", "print", t)
    frasi = []
    for frase in re.split(r"(?<=[.;])\s+", t):
        testa, due, resto = frase.partition(": ")
        testa, resto = (testa + due, resto) if due and len(testa) < 160 else ("", frase)
        pezzi = [x for x in re.split(r",\s+", resto.rstrip(".;")) if not _VUOLE_SCRITTE.search(x)]
        testa = "" if testa and _VUOLE_SCRITTE.search(testa) and pezzi else testa
        if pezzi or testa:
            pezzi[:1] = [re.sub(r"^(?:and|with) ", "", x) for x in pezzi[:1]] if not testa else pezzi[:1]
            frasi.append((testa + ", ".join(pezzi)).rstrip(" :,") + ".")
    return " ".join(frasi) or t


def _prompt_progetto(prompt: str, voci, chiave: str, piano=None) -> str:
    """Il prompt della scena: descrizione dello stile, soggetto, elenco delle parti da disegnare, niente scritte. Le parole di
    stile messe dal modello di chat («steampunk», «blueprint», «the background is…») si tolgono: lo stile è quello scelto."""
    p = re.sub(r"(?i)\b(?:album|record|magazine|comic book|movie|film) (?:cover|sleeve|poster)s?\b", "illustration", " ".join(str(prompt or "").split()))
    frasi = [f for f in re.split(r"(?<=[.!?])\s+", p) if not re.match(
        r"(?i)(?:the )?(?:art |drawing |overall |visual )?(?:style|background|layout|aesthetic|paper)\b|(?:drawn |rendered |presented )?(?:in|as) (?:the|a|an) [^,.]*"
        r"(?:style|blueprint)\b|(?:the (?:machine|drawing|image|scene) is (?:labell?ed|annotated))|"
        r"(?:the |this )?(?:entire |whole |overall )?(?:drawing|illustration|image|picture|artwork|diagram|design|scene) (?:is|uses|has|should be|must be) (?:(?:done|drawn|rendered|made|executed|set|presented|a|an|with) )*"
        r"(?:in |on |with |using )?[^.]{0,70}\b(?:lines?|background|style|colou?rs?|palette|ink|strokes?|paper)\b[^.]*\.?$", f)]
    p = " ".join(frasi) or p
    p = re.sub(r"(?i),?\s*\b(?:drawn |rendered |shown |all )?(?:in |with )?(?:\w+ )?(?:white|blue|black) (?:line art|lines?|linework) (?:on|against|over) (?:an? |the )?[^.;,]{0,40}?\bbackground\b", "", p)
    # «labeled parts», «with annotations»: FLUX scriverebbe nomi storti nel disegno
    p = re.sub(r"(?i),?\s*(?:(?:with|and|including|featuring)\s+)?(?:(?:clearly|neatly|technical|detailed|handwritten|many|clear|all|the|its)\s+)*"
               r"(?:(?:label|annotat|number|caption)\w*\s+(?:parts?|components?|diagrams?|pieces|sections?|elements?|drawing|lines?|arrows?)|"
               r"labels?|labell?ed|annotat(?:ed|ions?)|captions?|callouts?(?: lines)?|call-outs?|explanatory text|text boxes)\b", "", p)
    p = re.sub(r"(?i),?\s*\b(?:technical |engineering )?schematic(?: (?:view|diagram|drawing|style))?\b", "", p)
    if chiave != "blueprint":
        p = re.sub(r"(?i)\b(?:technical )?(?:blueprint|cyanotype)s?\b", "drawing", p)
    if chiave != "steampunk":
        p = re.sub(r"(?i)\bsteampunk(?:[- ](?:style|inspired|esque|like))?\s*,?\s*", "", p)
    p = re.sub(r"(?i),?\s+(?:drawn |printed |sketched )?on (?:an? |the )?[^.;]{0,45}?\bpaper\b", "", p)
    p = re.sub(r"(?i)\b(?:extremely |highly |very )?(?:complex|intricate|chaotic|elaborate|complicated)\b\s*(?:and |but |, )?", "", p)
    pezzi = p.split(", ")   # elenchi di parole: «Da Vinci style sketch, white background, black lines»
    p = ", ".join(x for k, x in enumerate(pezzi) if not k or len(x.split()) > 6 or not re.search(
        r"(?i)\b(?:style|background|sketch|blueprint|lines|line art|drawing|illustration|labels?|annotations?|detailed|realistic|lighting)\b", x))
    if piano and piano.get("composition"):   # impaginazione libera, la composizione di _piano_progetto
        p = p.strip().rstrip(".,") + ". " + piano["composition"] + " Parts large, simple and well separated."
        if piano.get("extras"):
            p += " Also: " + "; ".join(x["en"] for x in piano["extras"]) + "."
    else:
        p = p.strip().rstrip(".,") + ". The whole subject drawn complete and centered, made of a few large, simple, well separated parts."
    if voci:
        p += " Clearly visible, separate and easy to recognize parts: " + "; ".join(v[0][:1].lower() + v[0][1:] for v in voci) + "."
    return (_PROGETTI[chiave]["scena"] + " " if chiave else "") + p + (_CARTA_LIBERA if piano and piano.get("composition") else _NESSUNA_SCRITTA)


def _punti_dal_testo(testo: str, n: int, riquadri: bool = False) -> dict:
    """{indice (1..n): (x, y) da 0 a 1} dalla risposta dell'aiutante: JSON con {"1": {"x":..,"y":..}} o [x, y] o
    {"point": [..]}, o una lista; coordinate da 0 a 1000 (o da 0 a 1). riquadri=True dà (x0, y0, x1, y1) (un punto
    = riquadro senza misura)."""
    dati = _json_risposta(testo)
    if not dati:
        m = re.search(r"\[[\s\S]*\]", str(testo or ""))
        try:
            dati = json.loads(m.group(0)) if m else {}
        except ValueError:
            dati = {}
    if isinstance(dati, dict) and len(dati) == 1 and isinstance(next(iter(dati.values())), (list, dict)) \
            and not str(next(iter(dati))).isdigit():
        dati = next(iter(dati.values()))   # {"parts": [...]}
    if isinstance(dati, list):
        dati = {str(x.get("n") or x.get("id") or x.get("index") or i + 1) if isinstance(x, dict) else str(i + 1): x
                for i, x in enumerate(dati)}
    if not dati or (isinstance(dati, dict) and "n" in dati):   # Qwen3-VL a volte chiude male («915)}]»): si legge una voce per volta
        dati = {m.group(1): [float(c) for c in re.findall(r"\d+(?:\.\d+)?", m.group(2))] for m in re.finditer(
            r'"n"\s*:\s*"?(\d+)[^{}]*?"(?:bbox_2d|box_2d|box|point)"\s*:\s*[\[(]([\d\s.,]+)[\])}]', str(testo or ""))}
    punti = {}
    for k, val in (dati.items() if isinstance(dati, dict) else []):
        m = re.match(r"\d+", str(k))
        if not m or not (1 <= int(m.group(0)) <= n):
            continue
        x = y = None
        r = None
        if isinstance(val, dict):
            if "x" in val and "y" in val:
                x, y = val.get("x"), val.get("y")
            else:
                val = val.get("point") or val.get("bbox_2d") or val.get("box_2d") or val.get("box") or None
        if isinstance(val, (list, tuple)):
            numeri = [float(c) for c in val if isinstance(c, (int, float))]
            if len(numeri) == 2:
                x, y = numeri
            elif len(numeri) == 4:   # riquadro [x0, y0, x1, y1]: il centro
                x, y = (numeri[0] + numeri[2]) / 2, (numeri[1] + numeri[3]) / 2
                r = numeri
        try:
            x, y = float(x), float(y)
        except (TypeError, ValueError):
            continue
        scala = 1.0 if max([x, y] + (r or [])) <= 1.0 else 1000.0
        uno = lambda c: min(1.0, max(0.0, c / scala))
        if riquadri:
            r = r or [x, y, x, y]
            punti[int(m.group(0))] = (uno(min(r[0], r[2])), uno(min(r[1], r[3])), uno(max(r[0], r[2])), uno(max(r[1], r[3])))
        else:
            punti[int(m.group(0))] = (uno(x), uno(y))
    return punti


def _carattere_file(percorso: str, peso, dimensione: float):
    from PIL import ImageFont

    f = ImageFont.truetype(percorso, max(8, round(dimensione)))
    if peso:
        try:
            f.set_variation_by_axes([peso])
        except Exception:
            pass
    return f


def _a_capo(testo: str, font, larghezza: float) -> list:
    """Righe non più larghe di larghezza, pari fra loro (niente parola sola sull'ultima riga)."""
    parole = str(testo).split()

    def avvolgi(largo):
        righe, riga = [], ""
        for parola in parole:
            prova = f"{riga} {parola}".strip()
            if riga and font.getlength(prova) > largo:
                righe.append(riga)
                riga = parola
            else:
                riga = prova
        return righe + ([riga] if riga else [])

    righe = avvolgi(larghezza)
    if len(righe) > 1:   # stesso numero di righe con la larghezza più stretta possibile
        largo = max(font.getlength(" ".join(parole)) / len(righe), max(font.getlength(x) for x in parole))
        while largo < larghezza:
            prova = avvolgi(largo)
            if len(prova) <= len(righe):
                return prova
            largo += max(3.0, larghezza * 0.02)
    return righe or [""]


def _passo_riga(font) -> float:
    return min(sum(font.getmetrics()) * 0.97, font.size * 1.32)


def _sotto(righe, font) -> float:
    """Spazio sotto un nome: le code di g e q dei caratteri a mano non toccano la spiegazione."""
    return max(font.size * 0.17, font.getbbox(righe[-1], anchor="la")[3] - _passo_riga(font) + font.size * 0.13) if righe else 0


def _luce(c) -> float:
    return 0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]


def _curva(a, b, k, n=40):
    (x0, y0), (x1, y1) = a, b
    cx, cy = (x0 + x1) / 2 - (y1 - y0) * k, (y0 + y1) / 2 + (x1 - x0) * k
    return [((1 - t) ** 2 * x0 + 2 * t * (1 - t) * cx + t * t * x1, (1 - t) ** 2 * y0 + 2 * t * (1 - t) * cy + t * t * y1)
            for t in (i / n for i in range(n + 1))]


# quanto si piegano le frecce curve (il verso lo sceglie _freccia a caso, o l'impaginazione libera)
_PIEGHE = {"gesso": 0.13, "penna": 0.16, "pennarello": 0.2, "nastro": 0.14, "ottone": 0.1}


def _percorso_freccia(tipo: str, a, b, k: float, z: float) -> list:
    """i punti della linea di una freccia come la disegna _freccia (k = piega delle curve con il suo verso): servono
    all'impaginazione libera per sapere dove passa davvero (incroci, scritte da non coprire)."""
    verso = 1 if b[0] > a[0] else -1
    if tipo in ("gomito", "neon"):
        return [a, (b[0] - verso * min(abs(b[1] - a[1]), abs(b[0] - a[0]) * 0.8), a[1]), b]
    if tipo in _PIEGHE:
        return _curva(a, b, k, 90 if tipo == "gesso" else 40)
    if tipo == "ornata":
        return [(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t * t * (3 - 2 * t)) for t in (i / 40 for i in range(41))]
    return [a, (a[0] + verso * 26 * z, a[1]), b]


def _freccia(tela, tipo: str, a, b, colore, sfondo, z: float, caso, k=None):
    """Linea di richiamo dall'etichetta (a) alla parte (b), con un alone del colore della carta; z = scala in pixel. k =
    piega delle curve già scelta (None = a caso, come prima)."""
    from PIL import Image, ImageChops, ImageDraw, ImageFilter

    d = ImageDraw.Draw(tela, "RGBA")
    verso = 1 if b[0] > a[0] else -1
    alone = tuple(sfondo) + (200,)

    def px(v):
        return max(1, round(v * z))

    def riga(dove, punti, tinta, w):
        dove.line(punti, fill=tinta, width=px(w), joint="curve")

    def cerchio(dove, c, r, **k):
        dove.ellipse([c[0] - r * z, c[1] - r * z, c[0] + r * z, c[1] + r * z], **k)

    def punta(dove, p, tinta, lungo, w, piena, ap=0.45):
        (x1, y1), (x0, y0) = p[-1], p[max(0, len(p) - 6)]
        g, lungo = math.atan2(y1 - y0, x1 - x0), lungo * z
        ali = [(x1 - lungo * math.cos(g + s), y1 - lungo * math.sin(g + s)) for s in (ap, -ap)]
        if piena:
            dove.polygon([(x1, y1), ali[0], (x1 - lungo * 0.65 * math.cos(g), y1 - lungo * 0.65 * math.sin(g)), ali[1]], fill=tinta)
        else:
            for q in ali:
                riga(dove, [q, (x1, y1)], tinta, w)

    gomito = [a, (b[0] - verso * min(abs(b[1] - a[1]), abs(b[0] - a[0]) * 0.8), a[1]), b]
    if tipo == "gomito":
        riga(d, gomito, alone, 7)
        riga(d, gomito, colore, 2.2)
        cerchio(d, b, 7, fill=sfondo, outline=colore, width=px(2.5))
        cerchio(d, b, 2.5, fill=colore)
    elif tipo in ("neon", "gesso"):   # su una maschera grande quanto la freccia: bagliore o grana
        p = gomito if tipo == "neon" else _curva(a, b, caso.choice((-0.13, 0.13)) if k is None else k, 90)
        m = 40 * z
        x0, y0 = max(0, int(min(q[0] for q in p) - m)), max(0, int(min(q[1] for q in p) - m))
        x1, y1 = min(tela.width, int(max(q[0] for q in p) + m)), min(tela.height, int(max(q[1] for q in p) + m))
        mas = Image.new("L", (x1 - x0, y1 - y0), 0)
        e, p2 = ImageDraw.Draw(mas), [(x - x0, y - y0) for x, y in p]
        if tipo == "neon":
            riga(e, p2, 255, 5)
            cerchio(e, p2[-1], 9, outline=255, width=px(4))
            mas = mas.filter(ImageFilter.GaussianBlur(5 * z))
        else:
            riga(e, p2, 235, 4)
            punta(e, p2, 235, 17, 4, False, 0.5)
            mas = ImageChops.multiply(mas, Image.effect_noise(mas.size, 95).point(lambda v: 255 if v > 98 else 70))
        tela.paste(Image.new("RGB", mas.size, colore), (x0, y0), mas)
        if tipo == "neon":
            riga(d, p, (255, 235, 205), 1.5)
            cerchio(d, b, 8, outline=(255, 235, 205), width=px(1.5))
    elif tipo == "penna":
        p = [(x + caso.uniform(-0.5, 0.5) * z, y + caso.uniform(-0.5, 0.5) * z)
             for x, y in _curva(a, b, caso.choice((-0.16, 0.16)) if k is None else k)]
        riga(d, p, alone, 6)
        riga(d, p, colore, 2)
        punta(d, p, colore, 13, 2, False, 0.5)
    elif tipo == "pennarello":   # il tratto si allarga verso la punta
        p = _curva(a, b, caso.choice((-0.2, 0.2)) if k is None else k)
        riga(d, p, alone, 10)
        for i in range(len(p) - 3):
            w = 2 + 3 * i / len(p)
            riga(d, [p[i], p[i + 1]], colore, w)
            cerchio(d, p[i], w / 2, fill=colore)
        punta(d, p, colore, 19, 0, True, 0.5)
    elif tipo == "nastro":   # puntini e bottone
        p = _curva(a, b, 0.14 if k is None else k)
        riga(d, p, alone, 9)
        for q in p[:-2:2]:
            cerchio(d, q, 2.6, fill=colore)
        cerchio(d, b, 8, fill=colore, outline=sfondo, width=px(2))
        cerchio(d, b, 3, fill=sfondo)
    elif tipo == "ornata":   # ricciolo, foglioline e punta piena
        p = [(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t * t * (3 - 2 * t)) for t in (i / 40 for i in range(41))]
        riga(d, p, alone, 6)
        riga(d, p, colore, 1.8)
        riga(d, [(a[0] + verso * 9 * z * (1 - t) * math.cos(t * 9), a[1] - 9 * z * (1 - t) * math.sin(t * 9))
                 for t in (i / 30 for i in range(31))], colore, 1.6)
        x, y = p[20]
        for s in (-5, 5):
            d.ellipse([x - 5 * z, y + (s - 3) * z, x + 5 * z, y + (s + 3) * z], fill=colore)
        punta(d, p, colore, 14, 0, True)
    elif tipo == "ottone":   # tubo con due borchie
        p, scuro, ottone, luce = _curva(a, b, 0.1 if k is None else k), (70, 40, 14), (214, 160, 72), (250, 220, 150)
        riga(d, p, scuro, 6.5)
        riga(d, p, ottone, 3.6)
        riga(d, [(x, y - 0.9 * z) for x, y in p], luce, 1)
        for r, c in ((10, scuro), (8, ottone), (4.5, scuro), (2.5, luce)):
            cerchio(d, b, r, fill=c)
        cerchio(d, a, 6, fill=ottone, outline=scuro, width=px(2))
    else:   # tecnica
        p = [a, (a[0] + verso * 26 * z, a[1]), b]
        riga(d, p, alone, 5)
        riga(d, p, colore, 1.4)
        cerchio(d, b, 4, fill=colore, outline=sfondo, width=px(1))


def _fondo_riquadro(tipo: str, sfondo) -> tuple:
    """il colore dentro il riquadro. Su carta scura è la carta un po' schiarita: il crema con le scritte chiare non si leggeva."""
    if tipo not in ("nuvola", "tondo", "ottone", "pieno"):
        return tuple(sfondo)
    if _luce(sfondo) <= 130:
        return tuple(round(x + (255 - x) * 0.1) for x in sfondo)
    return {"nuvola": (255, 243, 150), "tondo": (255, 250, 238), "ottone": (244, 226, 186)}.get(tipo) or tuple(min(255, x + 14) for x in sfondo)


def _colori_riquadro(tipo: str, inchiostro, accento, sfondo) -> tuple:
    """(testo, intestazione) che si leggono dentro il riquadro."""
    fondo = _fondo_riquadro(tipo, sfondo)
    testo = (50, 36, 24) if tipo in ("nuvola", "tondo", "ottone") and _luce(sfondo) > 130 else inchiostro
    return _leggibile(testo, fondo, 7.5), _leggibile(accento, fondo, 4.6)


def _riquadro(d, tipo: str, zona, inchiostro, accento, sfondo, z: float):
    x0, y0, x1, y1 = zona
    fondo = _fondo_riquadro(tipo, sfondo)

    def px(v):
        return max(1, round(v * z))

    def dentro(m):
        return [x0 + m * z, y0 + m * z, x1 - m * z, y1 - m * z]

    if tipo == "sottile":
        d.rectangle(zona, outline=accento, width=px(2))
    elif tipo == "doppio":
        d.rectangle(zona, outline=inchiostro, width=px(2))
        d.rectangle(dentro(5), outline=inchiostro, width=px(1))
    elif tipo == "ottone":
        d.rounded_rectangle(zona, 8 * z, fill=fondo, outline=(70, 40, 14), width=px(5))
        d.rounded_rectangle(dentro(2), 7 * z, outline=(214, 160, 72), width=px(2))
        for x in (x0 + 11 * z, x1 - 11 * z):
            for y in (y0 + 11 * z, y1 - 11 * z):
                d.ellipse([x - 4 * z, y - 4 * z, x + 4 * z, y + 4 * z], fill=(214, 160, 72), outline=(70, 40, 14), width=px(1))
    elif tipo == "nuvola":
        d.rounded_rectangle(zona, 22 * z, fill=fondo, outline=inchiostro, width=px(4))
    elif tipo == "pieno":
        d.rectangle(zona, fill=fondo)
        d.rectangle([x0, y0, x0 + 6 * z, y1], fill=accento)
    elif tipo == "tondo":
        d.rounded_rectangle(zona, 24 * z, fill=fondo, outline=accento, width=px(4))
    elif tipo in ("gesso", "neon"):
        d.rounded_rectangle(zona, (4 if tipo == "neon" else 10) * z, outline=accento, width=px(2))


# ---- impaginazione libera dei progetti ----
# La composizione della scena (a caso, mai la stessa di seguito): dove sta il soggetto e dove resta la carta vuota; il posto
# preferito del titolo; due posti per i disegnini in più. Niente LLM: le idee le danno queste frasi e il caso.
_COMPOSIZIONI = [
    ("The subject fills the lower right two thirds, seen slightly from above; the upper left area and the left edge stay empty paper.",
     "top-left", ("upper left corner", "lower left corner")),
    ("The subject runs diagonally from the lower left to the upper right; the upper left and lower right corners stay empty paper.",
     "top-left", ("lower right corner", "upper left corner")),
    ("The subject is a long process that flows from left to right across the middle and lower part; a wide band of empty paper "
     "stays along the top.", "top", ("upper right corner", "upper left corner")),
    ("The subject stands in the left half, large; the right third stays empty paper.", "top-right", ("right side", "lower right corner")),
    ("The subject sits in the center, medium size, with plenty of empty paper all around it.", "bottom", ("upper left corner", "upper right corner")),
    ("The subject fills the upper middle, large; a band of empty paper stays along the bottom and in the two upper corners.",
     "bottom-right", ("lower left corner", "upper right corner")),
    ("The subject stands in the right half, tall, seen from a low three-quarter angle; the left third stays empty paper.",
     "top-left", ("lower left corner", "upper left corner")),
    ("The subject fills the lower half, wide, seen from the front; the upper half stays empty paper.", "top", ("upper right corner", "upper left corner")),
]
_CORSIVI = {"GreatVibes-Regular"}
# i disegnini in più: (che cosa, in inglese per FLUX e Qwen3-VL); {parte} = una delle parti etichettate, {posto} = dalla composizione
_EXTRA_PROGETTO = [
    "a round inset circle with a magnified close-up of the {parte}, in the {posto}",
]
# l'inventore nominato dall'utente, dentro la scena; senza didascalia né freccia (il nome è nel sottotitolo)
_MEDAGLIONE = "a small oval portrait medallion of {chi}, in the {posto}"
_INVENTORE_SCENA = [
    "{chi} at work on the machine, sleeves rolled up, both hands busy with the {parte}",
    "{chi}, a small figure climbing on the machine near the {parte} with a tool in hand",
    "{chi} peeking out from behind the machine near the {parte}, with a proud smile",
    "{chi} sitting against the side of the machine, sketching in a notebook",
    "{chi} happily trying out the machine, in the middle of the action",
    "{chi} standing next to the machine, about as tall as it, showing off the {parte} with an open hand",
    "{chi} leaning over the {parte}, inspecting it closely through a magnifying glass",
    "{chi} running after a loose piece that has just popped out of the {parte}",
    "a quick loose pen study of {chi}, head and hands, fading into the paper in the {posto}",
    _MEDAGLIONE,
]
_CARTA_LIBERA = (" Plain empty paper where the composition leaves room. No text, letters, numbers, labels, arrows or callout lines "
                 "anywhere in the image.")


# chi è l'autore lo capisce l'aiutante, con qualunque titolo vero o inventato; un messaggio per volta, dall'ultimo
_DOMANDA_AUTORE = """A user asks for an illustrated project plate of a machine or invention. You read one message and find the author of the machine.

The author is the person who, in the message, invented, designed, built, signed or had the idea of the machine, in any wording, even with spelling mistakes.
- "quote": the whole mention of the author, copied word for word with the article and every title, "" if there is no author.
- "before": everything written in front of the proper name that says who the person is: degree, profession, abbreviation, noble rank, family word, made-up or joking title. Copy it exactly, never add, complete, translate or change it. Only the article (""" + "⟦autore.articoli⟧" + """) stays out.
- "name": the proper name, as written.
- "after": a title written after the name, if any (not a comment or an opinion).
- "role": what the named person is in the message: "author", "style" (the drawing should look like their works), "recipient", "user" or "other"; "" if nobody is named.
- "woman": true only if the author is a woman.
- "figure": "medallion" if the user asks for a portrait in a medallion or cameo, "scene" if the user asks to draw the author in any other way, otherwise "".
- "without": what the user asks to remove or to leave out, in one or two English words: "author" for the inventor or their name or picture, otherwise the thing itself ("words", "labels", "background"...); "" if nothing.
- "same": true if the message changes, redoes or comments the machine of the earlier messages, false if it asks for another machine or there are no earlier messages.

Not authors: who receives the machine, uses it, is its target or admires it; an artist or inventor of the past named only for the drawing style.
No author in the message: quote, before, name and after are empty, role says what the person is. Never take the author from the earlier messages.

Examples
""" + "⟦autore.esempi⟧" + """

Reply with the JSON only.

"""


def _domanda_autore(messaggi: list) -> str:
    """la domanda sull'ultimo messaggio; quelli prima servono solo a capire se la macchina è la stessa."""
    corto = lambda x, n: " ".join(str(x).split())[:n]
    return _DOMANDA_AUTORE + "Earlier: " + (" ".join(f"«{corto(x, 300)}»" for x in messaggi[-4:-1]) or "none") + f"\nMessage: «{corto(messaggi[-1], 1500)}»"


_NON_TITOLI = set("⟦parole.non_titoli⟧".split())   # davanti all'autore: articoli e preposizioni


def _autore_detto(d: dict, messaggio: str) -> str:
    """L'autore ritagliato dal messaggio, dal primo titolo all'ultima parola: l'aiutante dice dov'è, le parole restano quelle dell'utente.
    "" se il nome nel messaggio non c'è."""
    parole = [(m.group(0).casefold(), m.start(), m.end()) for m in re.finditer(r"[^\W_]+", messaggio)]

    def posto(testo, vicino=None):
        cerca = [x.casefold() for x in re.findall(r"[^\W_]+", str(testo or ""))]
        posti = [i for i in range(len(parole) - len(cerca) + 1) if cerca and [p[0] for p in parole[i:i + len(cerca)]] == cerca]
        return (min(posti, key=lambda i: abs(i - vicino)) if vicino is not None else posti[0], len(cerca)) if posti else None

    nome = posto(d.get("name"))
    if not nome:
        return ""
    inizio, fine = nome[0], nome[0] + nome[1]
    for campo in ("quote", "before", "after"):   # l'unione: se un titolo manca in un campo c'è in un altro
        x = posto(d.get(campo), nome[0])
        if x and x[0] <= fine + 2 and x[0] + x[1] >= inizio - 2:
            inizio, fine = min(inizio, x[0]), max(fine, x[0] + x[1])
    while fine - inizio > 1 and parole[inizio][0] in _NON_TITOLI:
        inizio += 1
    maiuscola = lambda i: messaggio[parole[i][1]].isupper()
    if inizio and parole[inizio - 1][0] in "⟦parole.sua⟧".split() and maiuscola(inizio - 1) and maiuscola(inizio):
        inizio -= 1   # «Sua Eccellenza»
    return " ".join(messaggio[parole[inizio][1]:parole[fine - 1][2]].split())


def _figura_inventore(autore: str, figura: str, donna: bool, prompt: str) -> str:
    """la frase per FLUX con l'inventore dentro la scena, o "" se l'utente non ne parla o se la scena scritta
    dal modello di chat ce l'ha già. Il nome non va nel prompt: FLUX lo scriverebbe nel disegno."""
    if not (autore or figura in ("scene", "medallion")) or re.search(r"(?i)\binventor\b", str(prompt or "")):
        return ""
    frase = _MEDAGLIONE if figura == "medallion" else _diverso("inventore", _INVENTORE_SCENA)
    return frase.replace("{chi}", "the inventor, a woman" if donna else "the inventor")


# il posto del titolo detto in chat (il più preciso prima) e le composizioni che lasciano carta vuota lì
_POSTI_TITOLO = (
    ("top-left", "⟦parole.titolo_alto_sinistra⟧"),
    ("top-right", "⟦parole.titolo_alto_destra⟧"),
    ("bottom-left", "⟦parole.titolo_basso_sinistra⟧"),
    ("bottom-right", "⟦parole.titolo_basso_destra⟧"),
    ("bottom", "⟦parole.titolo_basso⟧"),
    ("top", "⟦parole.titolo_alto⟧"),
    ("left", "⟦parole.titolo_sinistra⟧"),
    ("right", "⟦parole.titolo_destra⟧"),
)
_COMPOSIZIONI_PER_POSTO = {
    "top-left": ("top-left",), "top": ("top",), "top-right": ("top-right",), "bottom": ("bottom", "bottom-right"),
    "bottom-right": ("bottom-right",), "bottom-left": ("bottom", "bottom-right"), "left": ("top-left",), "right": ("top-right",),
}


def _posto_titolo(messaggi: list) -> str:
    """il posto del titolo detto dall'utente («il titolo in basso a destra», «in alto a sinistra il titolo», «title at the
    bottom»), dal messaggio più recente che lo dice; "" se nessuno lo dice. Il testo del titolo fra virgolette non conta."""
    for testo in reversed([str(t or "") for t in messaggi]):
        testo = re.sub(r"«[^»]*»|“[^”]*”|\"[^\"]*\"", "«»", testo)
        for m in re.finditer("⟦parole.titolo_parola⟧", testo):
            dopo = re.split(r"[.;,\n]", testo[m.end(): m.end() + 60])[0]
            prima = re.split(r"[.;,\n]", testo[max(0, m.start() - 40): m.start()])[-1]
            for pezzo in (dopo, prima):
                for chiave, modi in _POSTI_TITOLO:
                    if re.search(r"(?i)\b(?:" + modi + r")\b", pezzo):
                        return chiave
    return ""


# I modelli di chat aggiungono volentieri «A detailed etching in the style of…» anche se
# l'istruzione lo vieta. Se l'utente non ha scritto una tecnica, o se lo stile lo mette lo strumento, quelle parole si tolgono dalla scena.
_MEZZO = (r"(?:oil |acrylic |watercolou?r |digital |matte |ink |pencil |charcoal |line |vector |flat |3d |cgi |technical |concept |cartoon |comic |storybook |children's book |studio |macro |portrait )*"
          r"(?:painting|watercolou?r|drawing|sketch|illustration|artwork|engraving|etching|lithograph|woodcut|print|poster|photograph|photo|photography|picture|image|render|rendering|cartoon|"
          r"shot|still|blueprint|schematic|diagram|depiction|art)")
_APRE_MEZZO = re.compile(r"(?i)^\s*(?:(?:an?|the)\s+)?(?:[a-z][\w-]*,?\s+(?:and\s+)?){0,7}?" + _MEZZO + r"\s+(?:of|showing|depicting|featuring|that shows)\s+")
_FRASE_STILE = re.compile(r"(?i),?\s*\b(?:(?:rendered|drawn|painted|depicted|captured|shot|done|made|presented|illustrated)\s+)?(?:in|with|as)\s+(?:an?|the)?\s*[^,.;:]{0,60}?\b(?:style|aesthetic|manner)\b(?:\s+of(?:\s+[A-Z][\w'’-]+)+|\s+of\s+an?\s+[^,.;:]{0,40})?")
_PEZZO_STILE = re.compile(r"(?i)\b(?:styles?|aesthetics?|photo-?realis\w+|hyper-?realis\w+|ultra-?realistic|realistic|cinematic|masterpiece|[48]k|highly detailed|high detail|intricate details?|brush ?strokes?|impasto|"
                          r"colou?r palette|palette|line ?work|line art|rendering|render|artwork|digital art|concept art|photography|engraving|etching|watercolou?r|oil painting|cross-?hatching|"
                          r"line drawing|technical drawing|blueprint|parchment|sepia tones?|grid lines|high resolution|sharp focus|bokeh|depth of field|vintage look|chiaroscuro)\b")
_TECNICA_UTENTE = re.compile("⟦parole.parole_di_stile⟧")


def _solo_scena(prompt: str, messaggio: str, con_stile: bool) -> str:
    """la scena senza la tecnica aggiunta dal modello di chat. con_stile = lo stile lo mette lo strumento: si toglie sempre; se no soltanto quando il
    messaggio dell'utente non parla di tecnica. Se resta troppo poco, il prompt com'era."""
    testo = " ".join(str(prompt or "").split())
    if not testo or not (con_stile or not _TECNICA_UTENTE.search(str(messaggio or ""))):
        return prompt
    nuovo = _APRE_MEZZO.sub("", testo, count=1)
    nuovo = re.sub(r"(?i)\s+(?:in|as)\s+an?\s+[^,.;:]{0,60}\b(?:drawing|illustration|diagram|painting|blueprint|sketch|schematic)\s*:", ",", nuovo, count=1)
    frasi = []
    for frase in re.split(r"(?<=[.;!?])\s+", nuovo):
        frase = _FRASE_STILE.sub("", frase)
        fine = frase[-1:] if frase[-1:] in ".;!?" else ""
        pezzi = [x for x in re.split(r",\s*", frase.rstrip(".;!? ")) if x.strip()]
        tenuti = [x for x in pezzi if not (_PEZZO_STILE.search(x) and len(x.split()) <= 12)]
        if pezzi and tenuti and tenuti[0] is not pezzi[0] and len(pezzi[0].split()) > 4:
            continue   # è caduta la frase principale: via anche il resto («Splashes of watercolor bleed into the sky, creating soft textures»)
        if tenuti and not (len(tenuti) < len(pezzi) and len(" ".join(tenuti).split()) < 3):
            frase = re.sub(r"^and\s+", "", ", ".join(tenuti).strip())
            frasi.append(frase + fine)
    nuovo = " ".join(frasi).strip(" ,")
    if len(nuovo.split()) < max(4, len(testo.split()) * 0.4):
        return prompt
    return nuovo[:1].upper() + nuovo[1:]


_TONO_NIENTE = re.compile("⟦parole.tono_niente⟧")
_TONO_GIOCOSO = re.compile("⟦parole.tono_giocoso⟧")
_TONO_CHIESTO = re.compile("⟦parole.tono_chiesto⟧")
_TONO_NEUTRO = "Tone: neutral. Natural, clear, everyday wording that says what each thing is and does: neither solemn nor jokey."


def _tono(messaggi) -> tuple:
    """(frase per l'aiutante, l'utente ha chiesto un tono scherzoso?). Senza indicazioni è neutro. Vale l'ultimo messaggio che parla del tono; se nessuno usa parole note, l'ultimo messaggio va lo stesso
    all'aiutante, che riconosce anche un tono detto in altro modo."""
    puliti = [m for m in (" ".join(str(x or "").split()) for x in messaggi or []) if m]
    for m in reversed(puliti):
        if _TONO_NIENTE.search(m):
            return _TONO_NEUTRO, False
        giocoso = bool(_TONO_GIOCOSO.search(m))
        if giocoso or _TONO_CHIESTO.search(m):
            return f"Tone: the one the user asks for, exactly as strong as they ask, in this message: «{m[-400:]}».", giocoso
    if puliti:
        return f"{_TONO_NEUTRO} Only if this message of the user asks for another tone, use that one, as strong as they ask: «{puliti[-1][-400:]}».", False
    return _TONO_NEUTRO, False


_RIQUADRO = "⟦parole.riquadro⟧"
_SENZA_RIQUADRO = re.compile("⟦parole.riquadro_senza⟧" + _RIQUADRO + r"\b")
_CON_RIQUADRO = re.compile(r"(?i)\b" + _RIQUADRO + "⟦parole.riquadro_attenzione⟧")


def _vuole_riquadro(messaggio) -> bool:
    """il riquadro della nota esce se il messaggio lo chiede, mai se lo esclude, se no 1 volta su 10."""
    import random

    t = str(messaggio or "")
    if _SENZA_RIQUADRO.search(t):
        return False
    return bool(_CON_RIQUADRO.search(t)) or random.random() < 0.1


def _domanda_note(titolo, voci, extra, tono=None) -> tuple:
    """(domanda, etichette in una lingua diversa dall'inglese?). La domanda per didascalie, sezioni e appunti. La lingua la decide il programma dalle etichette (non dal titolo): E4B, con i
    disegnini descritti in inglese, scriveva in inglese anche con le etichette italiane; «nota bene» lo spingeva dall'altra parte."""
    testi = ". ".join(f"{v[1]}. {v[2]}" for v in voci)
    parole = [p for p in re.findall(r"[^\W\d_]+", testi.lower()) if len(p) > 3]
    # le etichette brevi non hanno articoli: conta anche la quota di parole che finiscono in a, i, o (in inglese quasi nessuna)
    inglesi = _PAROLE_INGLESI & set(re.findall(r"[a-z]+", testi.lower()))
    altra = _non_inglese(testi) or (not inglesi and sum(p[-1] in "aio" for p in parole) > 0.3 * max(1, len(parole)))
    # etichette inglesi brevi («Flying mug») con un titolo italiano: con il solo campione E4B scriveva in italiano o spagnolo
    if not altra and (inglesi or testi.isascii()):
        lingua, in_lingua = "Write in English.", " in English"
    else:
        campione = testi if len(testi) < 160 else " ".join(x for x in max(voci, key=lambda v: len(v[1]) + len(v[2]))[1:] if x)
        lingua = f"Write in the language of this text from the plate{', never in English' if altra else ''}: «{campione}»"
        in_lingua = " in that language"
    domanda = (
        f"You add the finishing touches to an illustrated project plate.\n{(tono or _tono([]))[0]}\n"
        "Labelled parts (number. label):\n" + "\n".join(f"{i}. {v[1]}" for i, v in enumerate(voci, 1))
        + f"\nName of the invention (only a name, its language does not matter): {str(titolo).replace('|', ' - ')}"
        + ("\nSmall extra drawings on the plate, in this order (described in English only for you): " + "; ".join(extra) if extra else "")
        + f"\n\n{lingua}\nReply with JSON only:\n{{"
        + (f'"captions": [one per extra drawing, in order, 2 to 6 words{in_lingua}: what to write next to it], ' if extra else "")
        + f'"sections": [0 to 3 groups of 2 to 4 parts that work together: {{"name": "2 to 4 words{in_lingua}, a new name for the group, not the labels again", "parts": [part numbers]}}], '
        f'"asides": [2 or 3 short practical notes{in_lingua}, 3 to 9 words each, like {"a measure, a warning or a tip" if tono and tono[1] else "a material, a use or a care tip"}; do not repeat '
        "the labels]}"
    )
    return domanda, altra


def _dettaglio_chiesto(messaggio: str, voci) -> object:
    """la parte da ingrandire se il messaggio chiede un dettaglio («con un dettaglio della leva», «ingrandisci
    la ruota»), True se la parte non è detta, False se il dettaglio non è voluto, None se non se ne parla."""
    t = str(messaggio or "").lower()
    if re.search("⟦parole.dettaglio_no⟧", t):
        return False
    m = re.search("⟦parole.dettaglio_si⟧", t)
    if not m:
        return None
    dopo = set(re.findall(r"[a-zà-ù]{4,}", t[m.start():m.start() + 90]))
    for parte, nome, *_ in voci:
        radici = {x[:-1] for x in re.findall(r"[a-zà-ù]{4,}", f"{parte} {nome}".lower())} - {"dell", "dett", "gran", "larg", "long"}
        if radici & {x[:-1] for x in dopo}:
            return parte
    return True


def _piano_progetto(voci, inventore: str = "", posto: str = "", dettaglio=None) -> dict:
    """{"composition", "title_place", "extras": [{"en": per FLUX, "cosa": per Qwen3-VL e l'aiutante}]} per una scena nuova.
    inventore = la frase di _figura_inventore, "" se l'utente non ne parla: allora non c'è mai.
    posto = il posto del titolo chiesto in chat (_posto_titolo): composizione con carta vuota lì."""
    import random

    adatte = [c for c in _COMPOSIZIONI if c[1] in _COMPOSIZIONI_PER_POSTO.get(posto, ())]
    composizione, posto_titolo, posti = _diverso("composizione", adatte or _COMPOSIZIONI)
    if posto in _COMPOSIZIONI_PER_POSTO:
        posto_titolo = posto
    extra = []
    scelti = [(x, True) for x in _EXTRA_PROGETTO if dettaglio or (dettaglio is None and random.random() < 0.2)]   # prima 7 su 10
    if inventore:
        scelti.insert(0, (inventore, ""))
    for k, (modello, cosa) in enumerate(scelti):
        parte = dettaglio.lower() if isinstance(dettaglio, str) else random.choice(voci)[0].lower() if voci else "main part"
        testo = modello.format(parte=parte, posto=posti[k % len(posti)])
        extra.append({"en": testo, "cosa": cosa and testo.rsplit(", in the", 1)[0]})
    return {"composition": composizione, "title_place": posto_titolo, "extras": extra}


def _mappa_piena(scena, sfondo, unita, s):
    """Griglia (1 cella = s pixel) True dove c'è disegno, allargata di poco: le scritte stanno dove è False."""
    import numpy as np
    from PIL import Image, ImageFilter

    w, h = scena.size
    gw, gh = max(8, round(w / s)), max(8, round(h / s))
    g = np.asarray(scena.resize((gw, gh), Image.BOX)).astype(np.int16)
    chiara = _luce(sfondo) > 130
    # carta del posto (vignettatura, macchie): mediana larga; il disegno grande e colorato si vede anche dalla carta media
    # (la mediana si fa su una griglia 4 volte più rada e si riporta alla misura: stesso risultato, 50 volte più veloce)
    piccola = Image.fromarray(g.astype(np.uint8)).resize((max(4, gw // 4), max(4, gh // 4)), Image.BOX)
    k = max(3, (min(piccola.size) // 10) | 1)
    locale = np.asarray(piccola.filter(ImageFilter.MedianFilter(k)).resize((gw, gh), Image.BILINEAR)).astype(np.int16)
    inch = (np.abs(g - locale).max(axis=2) > (30 if chiara else 48)) | \
           (np.abs(g - np.array(sfondo, dtype=np.int16)).max(axis=2) > (80 if chiara else 90))
    lum = (0.299 * g[..., 0] + 0.587 * g[..., 1] + 0.114 * g[..., 2]).astype(np.float64)

    def media(x, r=2):   # media su (2r+1)^2 celle, con l'immagine integrale
        I = np.pad(x, r, mode="edge").cumsum(0).cumsum(1)
        I = np.pad(I, ((1, 0), (1, 0)))
        k = 2 * r + 1
        return (I[k:, k:] - I[:-k, k:] - I[k:, :-k] + I[:-k, :-k]) / (k * k)

    mu = media(lum)
    contrasto = np.sqrt(np.maximum(0, media(lum * lum) - mu * mu)) > (11 if chiara else 14)
    piena = inch | contrasto if unita else np.ones_like(inch)
    if not unita:   # sfondo non unito (foto, scena piena): libere solo le zone quasi uniformi
        piena = contrasto | (np.abs(g - np.median(g.reshape(-1, 3), axis=0)).max(axis=2) > 60)
    p = Image.fromarray((piena * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(5))
    return np.asarray(p) > 0


class _Spazio:
    """Rettangoli liberi su una griglia: somme con l'immagine integrale."""

    def __init__(self, piena, s):
        import numpy as np

        self.s, self.piena = s, piena
        self.occupata = np.zeros_like(piena)
        self._integra()

    def _integra(self):
        import numpy as np

        tot = self.piena | self.occupata
        self.I = np.pad(tot.astype(np.int32).cumsum(0).cumsum(1), ((1, 0), (1, 0)))
        self.Io = np.pad(self.occupata.astype(np.int32).cumsum(0).cumsum(1), ((1, 0), (1, 0)))

    def quota(self, x0, y0, x1, y1, solo_occupata=False):
        """Frazione piena dei rettangoli (array, in pixel)."""
        import numpy as np

        s, gh, gw = self.s, *self.piena.shape
        a = np.clip(np.floor(np.asarray(x0) / s).astype(int), 0, gw)
        b = np.clip(np.floor(np.asarray(y0) / s).astype(int), 0, gh)
        c = np.clip(np.ceil(np.asarray(x1) / s).astype(int), 0, gw)
        d = np.clip(np.ceil(np.asarray(y1) / s).astype(int), 0, gh)
        I = self.Io if solo_occupata else self.I
        somma = I[d, c] - I[b, c] - I[d, a] + I[b, a]
        return somma / np.maximum(1, (c - a) * (d - b))

    def linea(self, a, b, margine, integra=True):
        s = self.s
        n = max(2, int(math.hypot(b[0] - a[0], b[1] - a[1]) / s))
        for k in range(n + 1):
            x, y = a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n
            self.occupata[max(0, int((y - margine) // s)):int((y + margine) // s) + 1,
                          max(0, int((x - margine) // s)):int((x + margine) // s) + 1] = True
        if integra:
            self._integra()

    def occupa(self, r, margine=0, integra=True):
        s = self.s
        x0, y0, x1, y1 = r
        self.occupata[max(0, int((y0 - margine) // s)):int(math.ceil((y1 + margine) / s)),
                      max(0, int((x0 - margine) // s)):int(math.ceil((x1 + margine) / s))] = True
        if integra:
            self._integra()


def _attacco(r, punto, gap, riga_nome):
    """Dove parte la freccia dal blocco r verso punto, e come si allinea il testo."""
    x0, y0, x1, y1 = r
    if punto[0] > x1:
        return (x1 + gap, y0 + riga_nome), "ra"
    if punto[0] < x0:
        return (x0 - gap, y0 + riga_nome), "la"
    if punto[1] > y1:
        return ((x0 + x1) / 2, y1 + gap), "ma"
    return ((x0 + x1) / 2, y0 - gap), "ma"


def _verso_parte(box, da, w, h):
    """Il punto della parte verso cui va la freccia: dentro il riquadro (ristretto), il più vicino a chi la indica."""
    x0, y0, x1, y1 = box[0] * w, box[1] * h, box[2] * w, box[3] * h
    cx, cy, rx, ry = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) * 0.22, (y1 - y0) * 0.22
    return (min(cx + rx, max(cx - rx, da[0])), min(cy + ry, max(cy - ry, da[1])))


def _componi_libero(scena, voci, riquadri, chiave, titolo, nota, cartella, piano=None, disegnato=None, seme=None, vestito=None):
    """(immagine, nomi con freccia). voci: [(parte, nome, spiegazione)], le didascalie degli extra in coda con spiegazione "";
    riquadri {indice 1..n: (x0, y0, x1, y1) da 0 a 1}; piano: la regia (sezioni, note, posto del titolo)."""
    import os
    import random
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter

    piano = piano or {}
    # i nomi delle etichette non finiscono col punto (le didascalie degli extra spesso sì)
    voci = [(v[0], " ".join(str(v[1]).split()).rstrip(".;:,"), v[2]) for v in voci]
    st = {**_PROGETTI[chiave or _PROGETTO_NORMALE], **{k: x for k, x in (vestito or {}).items() if k in ("caratteri", "freccia", "riquadro")}}
    caso = random.Random(seme)
    rng = np.random.default_rng(seme)
    scena0 = scena.convert("RGB")
    w0, h0 = scena0.size
    u = max(w0, h0) / 880
    tipo = st["freccia"]
    mano = st["freccia"] in ("penna", "pennarello") or chiave in ("fumetto", "designer", "inventore")

    def carattere(quale, dimensione):
        file, _, peso = st["caratteri"][quale].partition(":")
        percorso = os.path.join(str(cartella or ""), file + ".ttf")
        if not os.path.isfile(percorso):
            percorso, file, peso = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "", ""
        return _carattere_file(percorso, int(peso) if peso.isdigit() else None, dimensione * u * _scala_carattere(cartella, file))

    a = np.asarray(scena0).astype(int)
    sfondo, unita, altra, cambiata = _carta_scena(scena0, chiave)
    if not chiave:
        st = {**st, "carta_tipo": ""}   # niente griglia: è dello stile normale dei progetti
    inchiostro, accento, tinta = st["colori"]
    chiara = _luce(sfondo) > 130
    if (_luce(inchiostro) > 130) == chiara:
        inchiostro = (35, 30, 28) if chiara else (242, 242, 236)
        accento = tinta = inchiostro
    if not chiave and vestito:
        inchiostro, accento = _colori_scena(scena0, sfondo)
        tinta = accento
    inchiostro, accento, tinta = _leggibile(inchiostro, sfondo, 7.5), _leggibile(accento, sfondo, 4.6), _leggibile(tinta, sfondo, 4.6)

    # con più di 10 etichette (fino a 20) le scritte delle etichette rimpiccioliscono un po', fino all'82% con 20
    piccole = 1.0 - 0.018 * max(0, min(len(voci), 20) - 10)
    fe, ft = carattere(1, 21 * piccole), carattere(2, 15.5 * piccole)
    # le sezioni (in maiuscolo) col carattere del titolo, tranne i corsivi calligrafici, illeggibili in maiuscolo
    # (Tavola da museo naturale: «ILCUOREDELLAMAGIA» in Great Vibes): lì col carattere delle etichette
    f_titolo = st["caratteri"][0].partition(":")[0]
    q_sez = 1 if f_titolo in _CORSIVI or (_config_lettering(cartella).get("caratteri", {}).get(f_titolo) or {}).get("sezioni") is False else 0
    fs, fa = carattere(q_sez, 19), carattere(2, 15)
    titolo, _, sottotitolo = (x.strip() for x in str(titolo or "").partition("|"))
    nota_t, _, nota_x = (x.strip() for x in str(nota or "").partition("|"))
    if not nota_x:
        nota_t, nota_x = "", nota_t

    def blocco(nome, spiega, largo):
        ne = _a_capo(nome, fe, largo)
        te = _a_capo(" ".join(str(spiega).split()[:40]), ft, largo) if spiega else []
        lw = max([fe.getlength(x) for x in ne] + [ft.getlength(x) for x in te])
        alto = len(ne) * _passo_riga(fe) + (_sotto(ne, fe) + len(te) * _passo_riga(ft) if te else 0)
        return {"ne": ne, "te": te, "w": lw, "h": alto}

    s = max(2, round(max(w0, h0) / 420))
    piena0 = _mappa_piena(scena0, sfondo, unita, s)
    if cambiata:   # niente scritte sulle zone della scena rimaste del colore di mezzo
        zone = np.asarray(scena0.resize(piena0.shape[::-1], Image.BOX)).astype(int)
        piena0 = piena0 | (np.abs(zone - np.array(sfondo)).max(axis=2) > 45)
    w0, h0 = piena0.shape[1] * s, piena0.shape[0] * s   # la scena si ritaglia di pochi pixel a un multiplo della griglia
    scena0 = scena0.crop((0, 0, w0, h0))

    blocchi = {}

    def misura(q, lt):
        f0 = carattere(0, q)
        righe = _a_capo(titolo, f0, lt)
        largo = max(f0.getlength(r) for r in righe)
        qs = max(12.0, min(q * 0.5, 23.0))
        fs0 = carattere(2, qs)
        sotto = _a_capo(sottotitolo, fs0, max(largo, lt * 0.7)) if sottotitolo else []
        bw = max([largo] + [fs0.getlength(r) for r in sotto]) + 10 * u
        bh = (len(righe) - 1) * _passo_riga(f0) + f0.getbbox(righe[-1], anchor="la")[3] + \
             (len(sotto) * _passo_riga(fs0) + 6 * u if sotto else 0) + 8 * u
        return (bw, bh, q, qs, (righe, sotto), q)

    # le misure del titolo provate: su una, due o tre righe, più o meno grande (non cambiano da un giro all'altro)
    prove_titolo = []
    if titolo or disegnato is not None:
        for frazione in (0.62, 0.5, 0.4, 0.32, 0.25):
            lt = w0 * frazione
            if disegnato is not None:
                prove_titolo.append((lt, lt * disegnato.height / disegnato.width, None, None, None, lt / w0 * 100))
                continue
            for n in (1, 2, 3):
                q = 64.0
                while q > 20 and len(_a_capo(titolo, carattere(0, q), lt)) > n:
                    q -= 2
                if q <= 20 or (n > 1 and len(titolo.split()) < 3):
                    continue
                for q in sorted({q, max(22.0, round(q * 0.8)), max(22.0, round(q * 0.64))}, reverse=True):
                    prove_titolo.append(misura(q, lt))
    # sotto questa misura il titolo non si
    # rimpicciolisce per entrare nella carta libera, si allunga la tavola. I titoli corti, che non ci arrivano: il più grande
    titoli_grandi = [p for p in prove_titolo if p[0] >= w0 * 0.42 or p[1] >= h0 * 0.2] or \
        [p for p in prove_titolo if p[5] == max(x[5] for x in prove_titolo)]

    def tenta(estesa, ultimo=False):
        """Un giro di impaginazione sulla tela allargata di estesa = {lato: pixel}. (posti, mancanti)"""
        L, T, R, B = (estesa.get(k, 0) for k in ("s", "t", "d", "b"))
        W, H = w0 + L + R, h0 + T + B
        tela = Image.new("RGB", (W, H), sfondo)
        tela.paste(scena0, (L, T))
        piena = np.pad(piena0, ((T // s, B // s), (L // s, R // s)))   # le bande aggiunte sono carta libera
        bordo = max(1, round(14 * u / s))
        piena[:bordo] = piena[-bordo:] = True
        piena[:, :bordo] = piena[:, -bordo:] = True
        sp = _Spazio(piena, s)
        # i disegnini in più (le voci senza spiegazione) hanno spesso carta bianca dentro (il cerchio del dettaglio): niente
        # scritte lì dentro
        for i, v in enumerate(voci, 1):
            b = riquadri.get(i)
            if b and not v[2]:
                sp.occupa((b[0] * w0 + L, b[1] * h0 + T, b[2] * w0 + L, b[3] * h0 + T), 0, integra=False)
        sp._integra()
        diag = math.hypot(W, H)

        def cerca(bw, bh, vicino=None, zona=None, tolleranza=0.012, minimo=0.0, quanti=12):
            """Il rettangolo libero migliore di bw x bh: vicino a un punto/riquadro, o in una zona preferita."""
            passo = max(s, round(min(bw, bh) / 9))
            xs = np.arange(0, W - bw, passo)
            ys = np.arange(0, H - bh, passo)
            if not len(xs) or not len(ys):
                return None
            X, Y = np.meshgrid(xs, ys)
            X, Y = X.ravel().astype(float), Y.ravel().astype(float)
            q = sp.quota(X, Y, X + bw, Y + bh)
            ok = q <= tolleranza
            if not ok.any():
                return None
            X, Y, q = X[ok], Y[ok], q[ok]
            costo = q * 400 + rng.random(len(X)) * 6
            if vicino is not None:
                x0, y0, x1, y1 = vicino
                dx = np.maximum(0, np.maximum(x0 - (X + bw), X - x1))
                dy = np.maximum(0, np.maximum(y0 - (Y + bh), Y - y1))
                dist = np.hypot(dx, dy)
                lontano = dist / (diag * 0.01)
                costo = costo + lontano + np.where(dist < minimo, 60, 0)
            if zona is not None:
                zx, zy = zona
                cx, cy = (X + bw / 2) / W, (Y + bh / 2) / H
                costo = costo + 140 * np.hypot(cx - zx, cy - zy)
            ordine = np.argsort(costo)[:quanti]
            return [(float(X[i]), float(Y[i]), float(costo[i])) for i in ordine]

        # 1. il titolo: su una, due o tre righe, il più grande che trova posto vicino alla zona del piano
        zone = {"top-left": (0.2, 0.1), "top": (0.5, 0.08), "top-right": (0.8, 0.1), "bottom-left": (0.2, 0.9),
                "bottom": (0.5, 0.92), "bottom-right": (0.8, 0.9), "left": (0.15, 0.5), "right": (0.85, 0.5)}   # left, right
        zona = zone.get(str(piano.get("title_place") or ""), (0.5, 0.08))
        tit = None
        if prove_titolo:
            a_lato = zona[1] == 0.5   # posto a sinistra o a destra, chiesto dall'utente: lì vale qualsiasi misura
            for bw, bh, q, qs, righe, grande in prove_titolo if ultimo or a_lato else titoli_grandi:
                c = cerca(bw, bh, zona=zona, tolleranza=0.006)
                if os.environ.get("LETTERING_DEBUG"):
                    print("⟦immagini.prova_titolo⟧", round(bw), round(bh), q, len(righe[0]) if righe else 0, bool(c))
                if c:
                    x, y, costo = c[0]
                    punti = grande * 3 - costo
                    if tit is None or punti > tit["punti"]:
                        tit = {"r": (x, y, x + bw, y + bh), "q": q, "qs": qs, "righe": righe[0] if righe else None, "sotto": righe[1] if righe else [], "punti": punti}
            if tit is None:
                return None, {"t" if zona[1] < 0.5 else "b": round(min(p[1] for p in titoli_grandi) * 1.15 + 44 * u)}
            sp.occupa(tit["r"], 10 * u)
        attorno_titolo = [(tit["r"][0] - 12 * u, tit["r"][1] - 12 * u, tit["r"][2] + 12 * u, tit["r"][3] + 12 * u)] if tit else []

        # 2. le etichette, ognuna vicino alla sua parte. Per ognuna si preparano una trentina di posti possibili (carta
        #    libera, freccia mai sul titolo); poi si sceglie la combinazione: nessuna sovrapposizione, nessuna freccia sopra
        #    un'altra etichetta, poche frecce incrociate, frecce corte e verso l'esterno. Tutto con matrici numpy: veloce.
        voce_box = {i: riquadri.get(i) for i in range(1, len(voci) + 1)}
        yy, xx = np.nonzero(piena0)
        centro = ((xx.mean() + 0.5) * s + L, (yy.mean() + 0.5) * s + T) if len(xx) else (W / 2, H / 2)
        riga = _passo_riga(fe) * 0.55

        def misure(i, largo):
            k = (i, round(largo))
            if k not in blocchi:
                b = blocco(voci[i - 1][1], voci[i - 1][2], largo)
                blocchi[k] = (b, b["w"] + 8 * u, b["h"] + 8 * u)
            return blocchi[k]

        C = []   # i candidati: dict(i, r, b, da, al, verso, costo)
        for i in voce_box:
            box = voce_box[i]
            vicino = (box[0] * w0 + L, box[1] * h0 + T, box[2] * w0 + L, box[3] * h0 + T) if box else None
            mira = ((vicino[0] + vicino[2]) / 2, (vicino[1] + vicino[3]) / 2) if box else None
            lista = []
            for largo in (175 * u, 215 * u, 265 * u, 140 * u):
                b, bw, bh = misure(i, largo)
                presi = []
                for x, y, costo in cerca(bw, bh, vicino=vicino, zona=None if vicino else (0.5, 0.5), minimo=16 * u, quanti=700) or []:
                    r = (x, y, x + bw, y + bh)
                    # niente doppioni: un posto quasi uguale a uno già preso non aggiunge scelta
                    if any(max(0, min(r[2], q[2]) - max(r[0], q[0])) * max(0, min(r[3], q[3]) - max(r[1], q[1])) > bw * bh * 0.3 for q in presi):
                        continue
                    c = {"i": i, "r": r, "b": b, "vicino": vicino, "nome": voci[i - 1][1], "al": "ma", "da": None, "verso": None}
                    if box:
                        da, al = _attacco(r, mira, 6 * u, riga)
                        v = _verso_parte(box, da, w0, h0)
                        v = (v[0] + L, v[1] + T)
                        # la linea vera della freccia dello stile (curva, gomito...): le curve si piegano verso l'esterno
                        k = 0.0
                        if tipo in _PIEGHE:
                            k = max((_PIEGHE[tipo], -_PIEGHE[tipo]), key=lambda kk: math.dist(
                                ((da[0] + v[0]) / 2 - (v[1] - da[1]) * kk, (da[1] + v[1]) / 2 + (v[0] - da[0]) * kk), centro))
                        pl = _spezzata(_percorso_freccia(tipo, da, v, k, u))
                        if any(_segmento_nel_rettangolo(pl[j], pl[j + 1], rt) for j in range(len(pl) - 1) for rt in attorno_titolo):
                            continue   # mai una freccia sul titolo
                        lung = math.dist(da, v) / diag * 100
                        ux, uy = mira[0] - centro[0], mira[1] - centro[1]
                        vx, vy = x + bw / 2 - centro[0], y + bh / 2 - centro[1]
                        cos = (ux * vx + uy * vy) / max(1.0, math.hypot(ux, uy) * math.hypot(vx, vy))
                        # costo di cerca senza la distanza (conta la freccia vera), più lunghezza e verso della freccia
                        costo = costo - _lontano(r, vicino, diag) + lung + max(0.0, lung - 22) * 2 + 14 * (1 - cos)
                        c.update(da=da, al=al, verso=v, lung=lung, k=k, pl=pl)
                    c["costo"] = costo
                    presi.append(r)
                    lista.append(c)
                    if len(presi) >= 12:
                        break
            lista.sort(key=lambda c: c["costo"])
            C.extend(lista[:40])
        n = len(C)
        etichetta = np.array([c["i"] for c in C])
        base = np.array([c["costo"] for c in C])
        R = np.array([c["r"] for c in C]).reshape(-1, 4)
        con_freccia = np.array([c["da"] is not None for c in C], dtype=bool)
        # i pezzi delle frecce: fino a 4 segmenti a candidato (n x 4), quelli che mancano non contano
        S = np.zeros((n, 4, 4))
        valido = np.zeros((n, 4), dtype=bool)
        for a, c in enumerate(C):
            for j, (p, q) in enumerate(zip((c.get("pl") or [])[:-1], (c.get("pl") or [])[1:])):
                S[a, j] = (*p, *q)
                valido[a, j] = True
        S, valido = S.reshape(-1, 4), valido.reshape(-1)
        g = 8 * u
        # K[a, b]: incompatibili (si sovrappongono, o la freccia dell'uno passa sull'etichetta dell'altro)
        sovra = (R[:, None, 0] < R[None, :, 2] + g) & (R[None, :, 0] < R[:, None, 2] + g) & \
                (R[:, None, 1] < R[None, :, 3] + g) & (R[None, :, 1] < R[:, None, 3] + g)
        # una freccia sopra un'altra etichetta: vietata (all'ultimo giro solo molto cara, per non restare senza impaginazione);
        # rasente (entro 6 unità): si può, ma costa
        sopra = (_segmenti_su_rettangoli(S, R) & valido[:, None]).reshape(n, 4, n).any(axis=1)
        sopra = sopra | sopra.T
        rasente = (_segmenti_su_rettangoli(S, R + np.array([-6, -6, 6, 6]) * u) & valido[:, None]).reshape(n, 4, n).any(axis=1)
        rasente = rasente | rasente.T
        K = sovra | (sopra if not ultimo else False)
        X = ((_segmenti_incrociati(S) & valido[:, None] & valido[None, :]).reshape(n, 4, n, 4).any(axis=(1, 3))).astype(float) * 60 \
            + rasente * 30.0 + (sopra * 250.0 if ultimo else 0)
        np.fill_diagonal(K, False)
        np.fill_diagonal(X, 0)
        per_voce = {i: np.nonzero(etichetta == i)[0] for i in voce_box}

        def migliore_per(i, scelti):
            idx = per_voce[i]
            if not len(idx):
                return None, 0.0
            if scelti:
                sc = np.array(scelti)
                ok = ~K[np.ix_(idx, sc)].any(axis=1)
                costo = base[idx] + X[np.ix_(idx, sc)].sum(axis=1)
            else:
                ok, costo = np.ones(len(idx), dtype=bool), base[idx]
            if not ok.any():
                return None, 0.0
            k = int(np.argmin(np.where(ok, costo, np.inf)))
            return int(idx[k]), float(costo[k])

        def totale(scelti):
            if not scelti:
                return 0.0
            sc = np.array(scelti)
            return float(base[sc].sum() + np.triu(X[np.ix_(sc, sc)], 1).sum())

        def costruisci(ordine):
            scelti, mancanti = [], []
            for i in ordine:
                k, _ = migliore_per(i, scelti)
                (mancanti.append(i) if k is None else scelti.append(k))
            # ritocchi: ogni etichetta, tolta e rimessa al posto migliore dati gli altri, poi le coppie che si incrociano
            for _ in range(3):
                meglio = False
                for i in list(mancanti):
                    k, _ = migliore_per(i, scelti)
                    if k is not None:
                        scelti.append(k)
                        mancanti.remove(i)
                        meglio = True
                for pos in range(len(scelti)):
                    altri = scelti[:pos] + scelti[pos + 1:]
                    k, costo = migliore_per(int(etichetta[scelti[pos]]), altri)
                    vecchio = base[scelti[pos]] + X[scelti[pos], altri].sum()
                    if k is not None and costo < vecchio - 0.5:
                        scelti[pos] = k
                        meglio = True
                for a in range(len(scelti)):
                    for b in range(a + 1, len(scelti)):
                        if not X[scelti[a], scelti[b]]:
                            continue
                        altri = [c for k, c in enumerate(scelti) if k not in (a, b)]
                        prima = totale(scelti)
                        for p, q in ((a, b), (b, a)):
                            kp, _ = migliore_per(int(etichetta[scelti[p]]), altri)
                            if kp is None:
                                continue
                            kq, _ = migliore_per(int(etichetta[scelti[q]]), altri + [kp])
                            if kq is None:
                                continue
                            prova = list(scelti)
                            prova[p], prova[q] = kp, kq
                            if totale(prova) < prima - 0.5:
                                scelti = prova
                                meglio = True
                                break
                if not meglio:
                    break
            return scelti, mancanti

        con = [i for i in voce_box if voce_box[i]]
        senza = [i for i in voce_box if not voce_box[i]]

        def angolo(i):
            b = voce_box[i]
            return math.atan2((b[1] + b[3]) / 2 * h0 + T - centro[1], (b[0] + b[2]) / 2 * w0 + L - centro[0])

        ventaglio = sorted(con, key=angolo)
        ordini = [ventaglio[k:] + ventaglio[:k] for k in range(0, len(ventaglio), max(1, len(ventaglio) // 4))][:4]
        ordini.append(sorted(con, key=lambda i: len(per_voce[i])))   # prima chi ha meno posti
        ordini.append(sorted(con, key=lambda i: -max(abs((voce_box[i][0] + voce_box[i][2]) / 2 - 0.5), abs((voce_box[i][1] + voce_box[i][3]) / 2 - 0.5))))
        for _ in range(40):
            ordini.append(caso.sample(con, len(con)))
        migliore = None
        for ordine in ordini:
            scelti, mancanti = costruisci(ordine + senza)
            # una freccia lunghissima pesa come quasi un'etichetta mancante, ma non fa allargare la tavola (non servirebbe)
            lunghe = [int(etichetta[k]) for k in scelti if C[k].get("lung", 0) > 45]
            valore = len(mancanti) * 1000 + len(lunghe) * 300 + totale(scelti)
            if os.environ.get("LETTERING_DEBUG"):
                sc = np.array(scelti, dtype=int)
                print("⟦immagini.prova_ordine⟧", len(mancanti), "⟦immagini.prova_mancanti⟧", len(lunghe), "⟦immagini.prova_lunghe⟧", int(np.triu(X[np.ix_(sc, sc)], 1).sum() / 60), "⟦immagini.prova_incroci⟧", round(totale(scelti)))
            if migliore is None or valore < migliore[0]:
                migliore = (valore, scelti, mancanti)
        _, scelti, mancanti = migliore
        if os.environ.get("LETTERING_DEBUG"):
            sc = np.array(scelti, dtype=int)
            print("⟦immagini.prova_scelta⟧", int((np.triu(X[np.ix_(sc, sc)], 1) > 0).sum()), "⟦immagini.prova_lunghezza⟧",
                  round(float(np.mean([C[k].get("lung", 0) for k in scelti])), 1) if scelti else 0, "⟦immagini.prova_mancanti⟧", mancanti)
        if mancanti:
            lati = {}
            for i in mancanti:
                box = voce_box[i]
                lato = "s" if box and (box[0] + box[2]) / 2 < 0.5 else "d"
                if W > H * 1.6:   # tavola già larga (tante etichette): si allarga sopra o sotto, non diventa una striscia
                    lati["t" if box and (box[1] + box[3]) / 2 < 0.5 else "b"] = round(h0 * 0.2)
                else:
                    lati[lato] = round(w0 * 0.2)
            return None, lati
        posti = [C[k] for k in scelti]
        for p in posti:
            sp.occupa(p["r"], 8 * u, integra=False)
            if p["verso"]:
                # la freccia non si copre: si segna la metà verso l'etichetta (l'altra metà corre sul disegno)
                for a, b in zip(p["pl"][:-1], p["pl"][1:]):   # tutta la freccia: note e appunti non ci vanno sopra
                    sp.linea(a, b, 6 * u, integra=False)
        sp._integra()

        # 3. sezioni: un cartiglio accanto a una delle sue etichette, solo se le etichette stanno vicine tra loro
        #    (una sezione sparsa per tutta la tavola non si capisce: si lascia stare)
        sezioni = []
        for sez in (piano.get("sections") or [])[:3]:
            numeri = {int(x) for x in sez.get("parts") or [] if str(x).isdigit()}
            gruppo = [p for p in posti if p["i"] in numeri]
            testo = " ".join(str(sez.get("name") or "").split())[:40].upper()
            if len(gruppo) < 2 or not testo:
                continue
            centri = [((p["r"][0] + p["r"][2]) / 2, (p["r"][1] + p["r"][3]) / 2) for p in gruppo]
            if max(math.dist(a, b) for a in centri for b in centri) > diag * 0.38:
                continue
            gx, gy = sum(c[0] for c in centri) / len(centri), sum(c[1] for c in centri) / len(centri)
            bw, bh = fs.getlength(testo) + 26 * u, _passo_riga(fs) + 16 * u
            scelta = None
            for p in gruppo:
                for x, y, costo in cerca(bw, bh, vicino=p["r"], tolleranza=0.01) or []:
                    r = (x, y, x + bw, y + bh)
                    dx = max(0, p["r"][0] - r[2], r[0] - p["r"][2])
                    dy = max(0, p["r"][1] - r[3], r[1] - p["r"][3])
                    if math.hypot(dx, dy) > 34 * u or any(_segmento_nel_rettangolo(q["da"], q["verso"], r) for q in posti if q.get("verso")):
                        continue
                    costo += math.dist(((x + bw / 2), (y + bh / 2)), (gx, gy)) / diag * 60
                    if scelta is None or costo < scelta[0]:
                        scelta = (costo, r)
            if scelta:
                sezioni.append({"r": scelta[1], "testo": testo})
                sp.occupa(scelta[1], 8 * u)

        # 4. la nota del modello di chat e le note a margine della regia
        note = []
        if nota_x:
            for largo in (300 * u, 380 * u, 240 * u):
                rt = _a_capo(nota_t, fe, largo) if nota_t else []
                rx = _a_capo(nota_x, ft, largo)
                bw = max([fe.getlength(x) for x in rt] + [ft.getlength(x) for x in rx]) + 34 * u
                bh = len(rt) * _passo_riga(fe) + _sotto(rt, fe) + len(rx) * _passo_riga(ft) + 34 * u
                c = cerca(bw, bh, zona=(0.5, 0.85))
                if c:
                    x, y, _ = c[0]
                    note.append({"r": (x, y, x + bw, y + bh), "rt": rt, "rx": rx, "tipo": "nota"})
                    sp.occupa(note[-1]["r"], 8 * u)
                    break
            else:
                return None, {"b": round(150 * u)}
        for testo in (piano.get("asides") or [])[:3]:
            testo = " ".join(str(testo).split())[:90]
            if not testo:
                continue
            righe = _a_capo(testo, fa, 170 * u)
            bw = max(fa.getlength(x) for x in righe) + 10 * u
            bh = len(righe) * _passo_riga(fa) + 8 * u
            c = cerca(bw, bh, zona=(caso.uniform(0.2, 0.8), caso.uniform(0.25, 0.8)), tolleranza=0.008)
            if c:
                x, y, _ = c[0]
                note.append({"r": (x, y, x + bw, y + bh), "righe": righe, "tipo": "aside", "giro": caso.uniform(-5, 5) if mano else caso.uniform(-2.5, 2.5)})
                sp.occupa(note[-1]["r"], 8 * u)
        return {"W": W, "H": H, "L": L, "T": T, "tela": tela, "tit": tit, "posti": posti, "sezioni": sezioni, "note": note}, {}

    estesa = {}
    giri = 5 + max(0, (len(voci) - 9) // 3)   # uno in più per il titolo; con tante etichette (fino a 20) servono più allargamenti: 7 con 20
    for giro in range(giri):
        imp, serve = tenta(estesa, ultimo=giro == giri - 1)
        if os.environ.get("LETTERING_DEBUG"):
            print("giro", estesa, "serve", serve)
        if imp:
            break
        for k, v in serve.items():
            estesa[k] = estesa.get(k, 0) + (v + s - 1) // s * s
    else:
        return None, []

    # disegno al doppio
    z2 = 2
    W, H = imp["W"], imp["H"]
    tela = imp["tela"]
    if estesa and (unita or altra or not chiave):   # le bande aggiunte con la grana o la griglia della carta: si sfuma il bordo della scena
        base = Image.new("RGB", (W, H), sfondo)
        if st["carta_tipo"] == "griglia":
            d = ImageDraw.Draw(base)
            passo, delta = round(28 * u), st.get("griglia", 14)
            g = tuple(max(0, c - delta) if chiara else min(255, c + delta) for c in sfondo)
            for x in range(0, W, passo):
                d.line([(x, 0), (x, H)], fill=g)
            for y in range(0, H, passo):
                d.line([(0, y), (W, y)], fill=g)
        ma = Image.new("L", (w0, h0), 0)
        bx, by = (round(30 * u), round(24 * u)) if not cambiata else (round(40 * u), round(36 * u))   # più stacco: sfumatura più larga
        ImageDraw.Draw(ma).rectangle([bx, by, w0 - bx, h0 - by], fill=255)
        base.paste(scena0, (imp["L"], imp["T"]), ma.filter(ImageFilter.GaussianBlur((19 if cambiata else 14) * u)))
        tela = base
    tela = tela.resize((W * z2, H * z2), Image.LANCZOS)
    d = ImageDraw.Draw(tela)
    alone = max(1, round(2.2 * u * z2))

    for p in imp["posti"]:
        if p.get("verso"):
            _freccia(tela, st["freccia"], (p["da"][0] * z2, p["da"][1] * z2), (p["verso"][0] * z2, p["verso"][1] * z2),
                       tinta, sfondo, u * z2, caso, k=p.get("k"))
    fe2, ft2, fs2, fa2 = carattere(1, 21 * piccole * z2), carattere(2, 15.5 * piccole * z2), carattere(q_sez, 19 * z2), carattere(2, 15 * z2)

    def scrivi(dove, x, y, righe, f, f2, colore, ancora, carta=None):
        for r in righe:
            dove.text((x * z2, y * z2), r, font=f2, fill=colore, anchor=ancora[0] + "a", stroke_width=alone, stroke_fill=carta or sfondo)
            y += _passo_riga(f)
        return y

    for p in imp["posti"]:
        x0, y0, x1, y1 = p["r"]
        x0, y0, x1, y1 = x0 + 4 * u, y0 + 4 * u, x1 - 4 * u, y1 - 4 * u
        al = p["al"][0]
        x = {"r": x1, "l": x0, "m": (x0 + x1) / 2}[al]
        y = scrivi(d, x, y0, p["b"]["ne"], fe, fe2, accento, al)
        if p["b"]["te"]:
            scrivi(d, x, y + _sotto(p["b"]["ne"], fe), p["b"]["te"], ft, ft2, inchiostro, al)
    for sz in imp["sezioni"]:
        x0, y0, x1, y1 = sz["r"]
        _riquadro(d, st["riquadro"] if st["riquadro"] != "nessuno" else "sottile", [x0 * z2, y0 * z2, x1 * z2, y1 * z2], inchiostro, accento, sfondo, u * z2)
        colore = _colori_riquadro(st["riquadro"], accento, accento, sfondo)[0]
        d.text(((x0 + x1) / 2 * z2, (y0 + y1) / 2 * z2), sz["testo"], font=fs2, fill=colore, anchor="mm")
    for n in imp["note"]:
        x0, y0, x1, y1 = n["r"]
        if n["tipo"] == "nota":
            _riquadro(d, st["riquadro"], [x0 * z2, y0 * z2, x1 * z2, y1 * z2], inchiostro, accento, sfondo, u * z2)
            dentro, testa = _colori_riquadro(st["riquadro"], inchiostro, accento, sfondo)
            fondo = _fondo_riquadro(st["riquadro"], sfondo)
            y = scrivi(d, (x0 + x1) / 2, y0 + 17 * u, n["rt"], fe, fe2, testa, "m", fondo)
            scrivi(d, (x0 + x1) / 2, y + _sotto(n["rt"], fe), n["rx"], ft, ft2, dentro, "m", fondo)
        else:   # nota a margine, un po' storta, su un foglio trasparente
            fog = Image.new("RGBA", (round((x1 - x0) * z2), round((y1 - y0) * z2)), (0, 0, 0, 0))
            e = ImageDraw.Draw(fog)
            yy = 4 * u * z2
            for r in n["righe"]:
                e.text((fog.width / 2, yy), r, font=fa2, fill=tinta + (255,), anchor="ma", stroke_width=alone, stroke_fill=sfondo + (255,))
                yy += _passo_riga(fa) * z2
            fog = fog.rotate(n["giro"], resample=Image.BICUBIC, expand=True)
            tela.paste(fog, (round((x0 + x1) / 2 * z2 - fog.width / 2), round((y0 + y1) / 2 * z2 - fog.height / 2)), fog)
    t = imp["tit"]
    if t:
        x0, y0, x1, y1 = t["r"]
        if disegnato is not None:
            im = disegnato.resize((max(1, round((x1 - x0) * z2)), max(1, round((y1 - y0) * z2))), Image.LANCZOS)
            tela.paste(im.convert("RGB"), (round(x0 * z2), round(y0 * z2)), im.getchannel("A"))
        else:
            ft0, f0 = carattere(0, t["q"] * z2), carattere(0, t["q"])
            y = y0 + 4 * u
            for r in t["righe"]:
                d.text(((x0 + x1) / 2 * z2, y * z2), r, font=ft0, fill=accento, anchor="ma", stroke_width=alone, stroke_fill=sfondo)
                yb = y + f0.getbbox(r, anchor="la")[3]
                y += _passo_riga(f0)
            fs0, fs2 = carattere(2, t["qs"]), carattere(2, t["qs"] * z2)
            y = yb + 6 * u
            for r in t["sotto"]:
                d.text(((x0 + x1) / 2 * z2, y * z2), r, font=fs2, fill=inchiostro, anchor="ma", stroke_width=alone, stroke_fill=sfondo)
                y += _passo_riga(fs0)
    return tela.resize((W, H), Image.LANCZOS), [p["nome"] for p in imp["posti"] if p.get("verso")]


def _spezzata(punti):
    """Al massimo 5 punti (4 segmenti) di una linea: le curve di _freccia ne hanno 41 o 91."""
    if len(punti) <= 5:
        return [tuple(p) for p in punti]
    return [tuple(punti[round(j * (len(punti) - 1) / 4)]) for j in range(5)]


def _lontano(r, vicino, diag):
    """La parte di costo che cerca() dà alla distanza da vicino (per toglierla)."""
    x0, y0, x1, y1 = vicino
    dx = max(0, x0 - r[2], r[0] - x1)
    dy = max(0, y0 - r[3], r[1] - y1)
    return math.hypot(dx, dy) / (diag * 0.01)


def _segmenti_su_rettangoli(S, R):
    """[a, b]: il segmento a (x0, y0, x1, y1) attraversa il rettangolo b (Liang-Barsky vettoriale, senza gli estremi)."""
    import numpy as np

    ax, ay = S[:, 0:1], S[:, 1:2]
    dx, dy = S[:, 2:3] - ax, S[:, 3:4] - ay
    t0 = np.full((len(S), len(R)), 0.03)
    t1 = np.full((len(S), len(R)), 0.97)
    fuori = np.zeros((len(S), len(R)), dtype=bool)
    with np.errstate(divide="ignore", invalid="ignore"):
        for p, q in ((-dx, ax - R[None, :, 0]), (dx, R[None, :, 2] - ax), (-dy, ay - R[None, :, 1]), (dy, R[None, :, 3] - ay)):
            p = np.broadcast_to(p, q.shape)
            zero = p == 0
            fuori |= zero & (q < 0)
            t = np.where(zero, 0, q / np.where(zero, 1, p))
            t0 = np.where(~zero & (p < 0), np.maximum(t0, t), t0)
            t1 = np.where(~zero & (p > 0), np.minimum(t1, t), t1)
    return ~fuori & (t0 <= t1)


def _segmenti_incrociati(S):
    """[a, b]: i segmenti a e b si incrociano."""
    px, py, qx, qy = (S[:, k] for k in range(4))

    def o(ax, ay, bx, by, cx, cy):
        return (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
    P = lambda v: v[:, None]
    Q = lambda v: v[None, :]
    d1 = o(P(px), P(py), P(qx), P(qy), Q(px), Q(py)) * o(P(px), P(py), P(qx), P(qy), Q(qx), Q(qy))
    d2 = o(Q(px), Q(py), Q(qx), Q(qy), P(px), P(py)) * o(Q(px), Q(py), Q(qx), Q(qy), P(qx), P(qy))
    return (d1 < 0) & (d2 < 0)


def _segmento_nel_rettangolo(a, b, r):
    """Il segmento a-b attraversa il rettangolo r (ritaglio di Liang-Barsky, senza i due estremi)."""
    x0, y0, x1, y1 = r
    dx, dy = b[0] - a[0], b[1] - a[1]
    t0, t1 = 0.03, 0.97
    for p, q in ((-dx, a[0] - x0), (dx, x1 - a[0]), (-dy, a[1] - y0), (dy, y1 - a[1])):
        if p == 0:
            if q < 0:
                return False
            continue
        t = q / p
        if p < 0:
            t0 = max(t0, t)
        else:
            t1 = min(t1, t)
        if t0 > t1:
            return False
    return True


def _componi_progetto(scena, voci, punti, chiave: str, titolo: str, nota: str, cartella: str, margine: float, disegnato=None, vestito=None):
    """La scena con etichette e spiegazioni nei margini, frecce, nota dove c'è posto e titolo: (immagine, etichette con freccia)."""
    import os
    import random

    import numpy as np
    from PIL import Image, ImageChops, ImageDraw, ImageFilter

    st, caso, z2 = {**_PROGETTI[chiave or _PROGETTO_NORMALE], **({} if chiave else {"carta_tipo": ""}), **{k: x for k, x in (vestito or {}).items() if k in ("caratteri", "freccia", "riquadro")}}, random.Random(7), 2   # z2: si disegna al doppio e si riduce
    scena = scena.convert("RGB")
    w, h = scena.size
    u = max(w, h) / 880   # tutte le misure sono per una scena di 880 px

    def carattere(quale, dimensione):
        file, _, peso = st["caratteri"][quale].partition(":")
        percorso = os.path.join(str(cartella or ""), file + ".ttf")
        if not os.path.isfile(percorso):
            percorso, file, peso = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "", ""
        return _carattere_file(percorso, int(peso) if peso.isdigit() else None, dimensione * u * _scala_carattere(cartella, file))

    # la carta: mediana di una cornice poco dentro il bordo; se il bordo non è uno sfondo unito la scena si incornicia
    a = np.asarray(scena).astype(int)
    q0, q1 = round(min(w, h) * 0.05), round(min(w, h) * 0.08)
    cornice = np.concatenate([a[q0:q1].reshape(-1, 3), a[-q1:-q0].reshape(-1, 3), a[:, q0:q1].reshape(-1, 3), a[:, -q1:-q0].reshape(-1, 3)])
    sfondo = tuple(int(c) for c in np.median(cornice, axis=0))
    unita = float(np.mean(np.abs(cornice - np.array(sfondo)).max(axis=1) < 60)) > 0.7
    if not unita:
        sfondo = st["carta"]
    sfondo = _carta_leggibile(scena, sfondo)   # per tutti gli stili
    # il centro del riquadro di una parte può cadere sulla carta vuota (manovella): la punta va sul disegno più vicino
    pieno = np.abs(a - np.array(sfondo)).max(axis=2)

    def sul_disegno(p):
        x, y, r = min(w - 1, int(p[0] * w)), min(h - 1, int(p[1] * h)), round(70 * u)
        k = round(6 * u)
        if not unita or np.percentile(pieno[max(0, y - k):y + k + 1, max(0, x - k):x + k + 1], 90) > (22 if _luce(sfondo) > 130 else 55):   # carta scura: griglia e pieghe non contano
            return p
        x0, y0 = max(0, x - r), max(0, y - r)
        yy, xx = np.nonzero(pieno[y0:y + r + 1, x0:x + r + 1] > 70)
        if not len(yy):
            return p
        lontano = (yy + y0 - y) ** 2 + (xx + x0 - x) ** 2
        i = int(np.argmin(lontano))
        passo = 1 + 4 * u / max(1.0, float(lontano[i]) ** 0.5)   # poco oltre il bordo
        return (x + (xx[i] + x0 - x) * passo) / w, (y + (yy[i] + y0 - y) * passo) / h

    punti = {i: sul_disegno(p) for i, p in (punti or {}).items()}
    inchiostro, accento, tinta = st["colori"]
    chiara = _luce(sfondo) > 130
    if (_luce(inchiostro) > 130) == chiara:   # la carta non è quella prevista: scritte leggibili lo stesso
        inchiostro = (35, 30, 28) if chiara else (242, 242, 236)
        accento = tinta = inchiostro
    if not chiave and vestito:
        inchiostro, accento = _colori_scena(scena, sfondo)
        tinta = accento
    inchiostro, accento, tinta = _leggibile(inchiostro, sfondo, 7.5), _leggibile(accento, sfondo, 4.6), _leggibile(tinta, sfondo, 4.6)

    M, pad = round(w * max(0.2, float(margine))) if voci else round(w * 0.1), 18 * u
    lw = M - 2 * pad
    titolo, _, sottotitolo = (x.strip() for x in str(titolo or "").partition("|"))
    fe, ft = carattere(1, 23), carattere(2, 17)
    q = 50.0   # titolo: il più grande che sta nella larghezza; il sottotitolo parte sotto le lettere, anche coi caratteri alti
    larga = w + 2 * M
    while titolo and q > 18 and carattere(0, q).getlength(titolo) > larga * 0.9:
        q -= 2
    qs = 21.0
    while sottotitolo and qs > 12 and carattere(2, qs).getlength(sottotitolo) > larga * 0.9:
        qs -= 1
    sotto = 14 * u + (carattere(0, q).getbbox(titolo, anchor="la")[3] if titolo else 0) + 9 * u
    testa = max((112 if sottotitolo else 88) * u, sotto + (_passo_riga(carattere(2, qs)) if sottotitolo else 0) + 12 * u) if titolo else 16 * u

    if disegnato is not None:   # il titolo disegnato, largo fino a tre quarti della tavola
        k = min(larga * 0.74 / disegnato.width, 215 * u / disegnato.height)
        dw, dh = disegnato.width * k, disegnato.height * k
        testa = dh + 30 * u

    # etichette: metà per lato secondo il punto; quelle senza punto dove c'è meno roba
    blocchi = []
    for i, (_, nome, spiega) in enumerate(voci, 1):
        p = punti.get(i)
        ne, te = _a_capo(nome, fe, lw), (_a_capo(" ".join(spiega.split()[:60]), ft, lw) if spiega else [])
        blocchi.append({"nome": nome, "x": p[0] * w if p else None, "y": p[1] * h if p else None, "ne": ne, "te": te,
                        "a": len(ne) * _passo_riga(fe) + (_sotto(ne, fe) + len(te) * _passo_riga(ft) if te else 0)})
    con = sorted((b for b in blocchi if b["x"] is not None), key=lambda b: b["x"])
    lati = {"s": con[:min((len(blocchi) + 1) // 2, len(con))]}
    lati["d"] = con[len(lati["s"]):]
    for b in blocchi:
        if b["x"] is None:
            min(lati.values(), key=lambda c: sum(x["a"] for x in c)).append(b)
    H, stacco = h, 18 * u
    for c in lati.values():
        H = max(H, round(sum(b["a"] for b in c) + stacco * (len(c) + 1)))
    oy = (H - h) // 2
    for c in lati.values():
        c.sort(key=lambda b: b["y"] if b["y"] is not None else h * 0.9)
        y = 8 * u
        for b in c:
            b["t"] = max(y, b["y"] + oy - b["a"] / 2) if b["y"] is not None else y
            y = b["t"] + b["a"] + stacco
        limite = H - 6 * u
        for b in reversed(c):
            b["t"] = max(6 * u, min(b["t"], limite - b["a"]))
            limite = b["t"] - stacco

    # la nota: nel posto libero più grande dei margini, se no in una striscia sotto la scena
    nota_t, _, nota_x = (x.strip() for x in str(nota or "").partition("|"))
    if not nota_x:
        nota_t, nota_x = "", nota_t
    nt, posto, basso = carattere(1, 21), None, 0

    def righe_nota(largo):
        t = _a_capo(nota_t, nt, largo - 34 * u) if nota_t else []
        x = _a_capo(nota_x, ft, largo - 34 * u)
        return t, x, len(t) * _passo_riga(nt) + _sotto(t, nt) + len(x) * _passo_riga(ft) + 36 * u

    if nota_x:
        rt, rx, na = righe_nota(lw)
        buchi = []
        for lato, c in lati.items():
            y = 0
            for b in c:
                buchi.append((b["t"] - y, lato, y))
                y = b["t"] + b["a"]
            buchi.append((H - y, lato, y))
        vuoto, lato, y = max(buchi)
        if vuoto >= na + 24 * u:
            alto = 8 * u if y == 0 else H - na - 8 * u if y + vuoto >= H else y + (vuoto - na) / 2
            posto = [pad if lato == "s" else M + w + pad, testa + alto, lw]
        else:
            largo = min(w, lw + 120 * u)
            rt, rx, na = righe_nota(largo)
            posto, basso = [M + w / 2 - largo / 2, testa + H + 10 * u, largo], na + 26 * u

    # la tela: carta, griglia o grana, scena coi bordi sfumati
    W, A = w + 2 * M, round(testa + H + basso)
    tela = Image.new("RGB", (W, A), sfondo)
    if st["carta_tipo"] == "griglia":
        d = ImageDraw.Draw(tela)
        passo, delta = round(28 * u), st.get("griglia", 14)
        g = tuple(max(0, c - delta) if chiara else min(255, c + delta) for c in sfondo)
        for x in range(0, W, passo):
            d.line([(x, 0), (x, A)], fill=g)
        for y in range(0, A, passo):
            d.line([(0, y), (W, y)], fill=g)
    elif st["carta_tipo"] == "grana":
        tela = ImageChops.add(tela, Image.merge("RGB", [Image.effect_noise(tela.size, 9 if chiara else 4).filter(ImageFilter.GaussianBlur(0.8))] * 3), 1, -128)
    sopra = round(testa + oy)
    if unita:
        ma = Image.new("L", (w, h), 0)
        bx, by = round(34 * u), round(26 * u)
        ImageDraw.Draw(ma).rectangle([bx, by, w - bx, h - by], fill=255)
        tela.paste(scena, (M, sopra), ma.filter(ImageFilter.GaussianBlur(14 * u)))
    else:
        tela.paste(scena, (M, sopra))
        ImageDraw.Draw(tela).rectangle([M, sopra, M + w - 1, sopra + h - 1], outline=inchiostro, width=max(1, round(2 * u)))
    tela = tela.resize((W * z2, A * z2), Image.LANCZOS)

    for lato, c in lati.items():
        for b in c:
            if b["x"] is not None:
                via = (13 if st["freccia"] in ("ottone", "ornata") else 6) * u
                ax = M - pad + via if lato == "s" else M + w + pad - via
                _freccia(tela, st["freccia"], (ax * z2, (testa + b["t"] + _passo_riga(fe) * 0.55) * z2),
                         ((M + b["x"]) * z2, (sopra + b["y"]) * z2), tinta, sfondo, u * z2, caso)
    d = ImageDraw.Draw(tela)
    fe2, ft2 = carattere(1, 23 * z2), carattere(2, 17 * z2)

    def scrivi(x, y, righe, f, f2, colore, ancora):
        for r in righe:
            d.text((x * z2, y * z2), r, font=f2, fill=colore, anchor=ancora)
            y += _passo_riga(f)
        return y

    for lato, c in lati.items():
        for b in c:
            x, ancora = (M - pad, "ra") if lato == "s" else (M + w + pad, "la")
            y = scrivi(x, testa + b["t"], b["ne"], fe, fe2, accento, ancora)
            if b["te"]:
                scrivi(x, y + _sotto(b["ne"], fe), b["te"], ft, ft2, inchiostro, ancora)
    if posto:
        x, y, largo = posto
        _riquadro(d, st["riquadro"], [x * z2, y * z2, (x + largo) * z2, (y + na) * z2], inchiostro, accento, sfondo, u * z2)
        dentro, intesta = _colori_riquadro(st["riquadro"], inchiostro, accento, sfondo)
        y = scrivi(x + largo / 2, y + 17 * u, rt, nt, carattere(1, 21 * z2), intesta, "ma")
        scrivi(x + largo / 2, y + _sotto(rt, nt), rx, ft, ft2, dentro, "ma")
    if disegnato is not None:
        t = disegnato.resize((max(1, round(dw * z2)), max(1, round(dh * z2))), Image.LANCZOS)
        tela.paste(t.convert("RGB"), (round((W - dw) / 2 * z2), round(14 * u * z2)), t.getchannel("A"))
    elif titolo:
        d.text((W / 2 * z2, 14 * u * z2), titolo, font=carattere(0, q * z2), fill=accento, anchor="ma")
        if sottotitolo:
            d.text((W / 2 * z2, max(sotto, testa - 34 * u) * z2), sottotitolo, font=carattere(2, qs * z2), fill=inchiostro, anchor="ma")
    return tela.resize((W, A), Image.LANCZOS), [b["nome"] for b in blocchi if b["x"] is not None]


class Tools:
    class Valves(BaseModel):
        anteprima: str = Field(
            default="proj",
            description="⟦immagini.anteprima_durante_il_disegno_proj⟧",
        )
        larghezza_anteprima: int = Field(
            default=512,
            description="⟦immagini.larghezza_in_pixel_a_cui⟧",
        )
        formato_predefinito: str = Field(
            default="4:3, Pixel art=1:1",
            description="⟦immagini.proporzioni_delle_immagini_nuove_quando⟧",
        )
        dimensioni_fisse: str = Field(
            default="LUSTIFY=768x768, RealVisXL=768x768, Iris=1024x1024",
            description="⟦immagini.modelli_con_area_fissa_gli⟧",
        )
        avviso_megapixel: float = Field(
            default=1.0,
            description="⟦immagini.oltre_questa_dimensione_in_megapixel⟧",
        )
        # Modelli che sanno modificare un'immagine in sd.cpp (docs/guides/edit.md): la famiglia FLUX.2 (klein 4B e 9B, dev) con la stessa riga di
        # avvio della generazione, senza opzioni in più
        modelli_modifica: str = Field(
            default="img-fibo2, Fibo 2.0, img-flux2-klein-4b, FLUX.2 klein 4B, Mage-Flow Edit, img-mage-flow-edit, MiniMax-H3-Image, img-minimax-h3-image, MiniMax-H3 2-step, img-minimax-h3-2passi",
            description="⟦immagini.modelli_di_llama_swap_id⟧",
        )
        # sd-server applica una LoRA solo se la richiesta la nomina (campo "lora"): non c'è un'opzione di avvio.
        # Il file va nella cartella data alla voce con --lora-model-dir (qui /srv/modelli/immagini/lora).
        lora_modelli: str = Field(
            default="",
            description="⟦immagini.lora_da_applicare_a_certi⟧",
        )
        passi_fissi: str = Field(
            default="Ideogram 4.6, MOSS-Image, MiniMax-H3 2-step",
            description="⟦immagini.modelli_che_tengono_sempre_i⟧",
        )
        modelli_veloci: str = Field(
            default="flux3-klein, fibo2",
            description="⟦immagini.modelli_che_fanno_la_bozza⟧",
        )
        modello_allarga: str = Field(
            default="FLUX.3 klein",
            description="⟦immagini.modello_che_allarga_le_immagini⟧",
        )
        lora_allarga: str = Field(
            default="flux3_klein_outpaint.safetensors:1.5",
            description="⟦immagini.lora_per_allargare_file_forza⟧",
        )
        megapixel_allarga: float = Field(
            default=0.66,
            description="⟦immagini.area_di_lavoro_megapixel_di⟧",
        )
        # Parole chiave delle LoRA di stile (trigger word): le aggiunge lo strumento, il modello di chat non le conosce.
        prompt_modelli: str = Field(
            default="",
            description="⟦immagini.testo_da_mettere_in_testa⟧",
        )
        megapixel_modifica: float = Field(
            default=0.27,
            description="⟦immagini.area_massima_in_megapixel_del⟧",
        )
        max_immagini_modifica: int = Field(
            default=3,
            description="⟦immagini.numero_massimo_di_immagini_di⟧",
        )
        max_immagini_per_modello: str = Field(
            default="MiniMax-H3-Image=16, img-minimax-h3-image=16",
            description="⟦immagini.eccezioni_a_max_immagini_modifica⟧",
        )
        modello_ingrandimento: str = Field(
            default="img-upscale",
            description="⟦immagini.modello_di_llama_swap_id⟧",
        )
        upscaler: str = Field(
            default="",
            description="⟦immagini.nome_del_modello_di_ingrandimento⟧",
        )
        megapixel_ingrandimento: float = Field(
            default=1.1,
            description="⟦immagini.oltre_questa_dimensione_in_megapixel_2⟧",
        )
        stili: str = Field(
            default="",
            description="⟦immagini.stili_lora_che_si_possono⟧",
        )
        generi: str = Field(
            default="",
            description="⟦immagini.scelta_dell_utente_quando_lo⟧",
        )
        nomi: str = Field(
            default="",
            description="⟦immagini.nomi_in_piu_con_cui⟧",
        )
        modello_sfondo: str = Field(
            default="img-sfondo",
            description="⟦immagini.voce_di_llama_swap_che⟧",
        )
        modello_fine: str = Field(
            default="img-seedvr2",
            description="⟦immagini.voce_di_llama_swap_per⟧",
        )
        motore_fine: str = Field(
            default="kandinsky",
            description="⟦immagini.motore_dell_ingrandimento_fine_kandinsky⟧",
        )
        file_kandinsky: str = Field(
            default="/srv/modelli/immagini/kandinsky-imagesr-flash/Kandinsky-ImageSR-2.0-Flash-INT8-ConvRot.safetensors, /srv/modelli/immagini/z-image-turbo/ae.safetensors",
            description="⟦immagini.dit_e_vae_flux_1⟧",
        )
        file_seedvr2: str = Field(
            default="/srv/modelli/immagini/seedvr2/seedvr2_3b_int8_convrot.safetensors, /srv/modelli/immagini/seedvr2/seedvr2_ema_vae_fp16.safetensors",
            description="⟦immagini.dit_e_vae_di_seedvr2⟧",
        )
        megapixel_seedvr2: float = Field(
            default=0.6,
            description="⟦immagini.area_massima_in_megapixel_dell⟧",
        )
        modello_ritocco: str = Field(
            default="img-ritocco",
            description="⟦immagini.voce_di_llama_swap_per_2⟧",
        )
        ritocco_foto: str = Field(
            default="/srv/modelli/immagini/realvisxl-v5-lightning/RealVisXL_V5.0_Lightning_fp16.safetensors",
            description="⟦immagini.checkpoint_sdxl_percorso_visto_dallo⟧",
        )
        ritocco_vae_foto: str = Field(
            default="/srv/modelli/immagini/realvisxl-v5-lightning/realvisxl-vae.safetensors",
            description="⟦immagini.vae_sdxl_a_parte_per⟧",
        )
        ritocco_rilevatori: str = Field(
            default="/srv/modelli/immagini/detectors",
            description="⟦immagini.cartella_dei_rilevatori⟧",
        )
        ritocco_lato: int = Field(
            default=512,
            description="⟦immagini.ogni_viso_o_mano_trovato⟧",
        )
        ritocco_megapixel: float = Field(
            default=2.5,
            description="⟦immagini.oltre_questa_dimensione_in_megapixel_3⟧",
        )
        modello_svg: str = Field(
            default="svg-unlimited",
            description="⟦immagini.voce_di_llama_swap_che_2⟧",
        )
        token_svg: int = Field(
            default=12000,
            description="⟦immagini.lunghezza_massima_del_codice_svg⟧",
        )
        # scritte (image_with_text, strumento 🔤 Lettering)
        modelli_scritte: str = Field(
            default="Ideogram 4.6, FLUX.3 klein",
            description="⟦immagini.modelli_che_aggiungono_la_scritta⟧",
        )
        modello_verifica: str = Field(
            default="gemma-4-e4b",
            description="⟦immagini.modello_che_legge_le_immagini⟧",
        )
        modello_scelta: str = Field(
            default="gemma-4-e4b",
            description="⟦immagini.aiutante_che_sceglie_le_voci⟧",
        )
        tempo_scelta: int = Field(
            default=90,
            description="⟦immagini.secondi_al_massimo_per_la⟧",
        )
        modello_vista: str = Field(
            default="qwen3-vl-4b",
            description="⟦immagini.aiutante_che_guarda_l_immagine⟧",
        )
        modello_progetti: str = Field(
            default="FLUX.3 klein",
            description="⟦immagini.modello_che_disegna_i_progetti⟧",
        )
        modello_titolo: str = Field(
            default="MOSS-Image",
            description="⟦immagini.modelli_che_disegnano_il_titolo⟧",
        )
        margine_didascalie: float = Field(
            default=0.375,
            description="⟦immagini.larghezza_dei_margini_a_sinistra⟧",
        )
        impaginazione: str = Field(
            default="libera",
            description="⟦immagini.impaginazione_dei_progetti_libera_scena⟧",
        )
        tentativi_scritta: int = Field(
            default=2,
            description="⟦immagini.quante_volte_un_modello_prova⟧",
        )
        max_caratteri_scritta: int = Field(
            default=80,
            description="⟦immagini.oltre_questa_lunghezza_la_scritta⟧",
        )
        megapixel_scritta: float = Field(
            default=1.0,
            description="⟦immagini.area_massima_megapixel_a_cui⟧",
        )
        soglia_ricucitura: float = Field(
            default=24,
            description="⟦immagini.differenza_minima_0_255_fra⟧",
        )
        cartella_caratteri: str = Field(
            default="/app/backend/data/caratteri",
            description="⟦immagini.cartella_dei_caratteri_tipografici_ttf⟧",
        )
        caratteri: str = Field(
            default="",
            description="⟦immagini.eccezioni_ai_caratteri_di_lettering⟧",
        )
        poll_interval: float = Field(default=1.0, description="⟦immagini.ogni_quanti_secondi_chiedere_a⟧")
        status_interval: float = Field(default=5.0, description="⟦immagini.ogni_quanti_secondi_aggiornare_la⟧")
        timeout: int = Field(default=3600, description="⟦immagini.tempo_massimo_in_secondi_per⟧")
        timeout_caricamento: int = Field(default=900, description="⟦immagini.tempo_massimo_in_secondi_per_2⟧")

    class UserValves(BaseModel):
        # str con "enum" nello schema (non Literal): Open WebUI mostra il menu a tendina, e un valore
        # salvato che non è fra le scelte non fa fallire la validazione (si ricade sul predefinito).
        progetto: str = Field(
            default=_PROGETTO_AUTO,
            description="⟦immagini.per_i_progetti_e_i⟧",
            json_schema_extra={"enum": _OPZIONI_PROGETTO},
        )
        formato: str = Field(
            default=_PREDEFINITO,
            description="⟦immagini.proporzioni_delle_immagini_nuove_quelle⟧",
            json_schema_extra={"enum": _OPZIONI_FORMATO},
        )
        dimensione: str = Field(
            default=_PREDEFINITO,
            description="⟦immagini.dimensione_delle_immagini_quella_scelta⟧",
            json_schema_extra={"enum": _OPZIONI_DIMENSIONE},
        )
        stile: str = Field(
            default=_NESSUNO_STILE,
            description="⟦immagini.stile_delle_immagini_nuove_quello⟧",
            json_schema_extra={"enum": _OPZIONI_STILE},
        )
        modello_stili: str = Field(
            default=_OPZIONI_MODELLO_STILI[0],
            description="⟦immagini.il_modello_degli_stili_nati⟧",
            json_schema_extra={"enum": _OPZIONI_MODELLO_STILI},
        )
        passi: str = Field(
            default=_PREDEFINITO,
            description="⟦immagini.passi_di_calcolo_di_norma⟧",
            json_schema_extra={"enum": _OPZIONI_PASSI},
        )

    def __init__(self):
        self.valves = self.Valves()

    # ------------------------------------------------------------------
    # Metodi esposti al modello della chat
    # ------------------------------------------------------------------
    async def generate_image(
        self,
        prompt: str,
        aspect_ratio: str = "",
        size: str = "",
        style: str = "",
        model: str = "",
        __request__=None,
        __user__=None,
        __event_emitter__=None,
        __event_call__=None,
        __chat_id__=None,
        __message_id__=None,
        __metadata__=None,
        __messages__=None,
    ) -> str:
        """Create an image (one to a few minutes; call once per image). Model and style come from the chat's Image menu or the tool asks the user: never choose or guess them, call at once.

        :param prompt: ENGLISH ONLY, ⟦!immagini.prompt_tradotto⟧: translate it yourself, other languages are rejected. Describe what is seen, 40-80 words: the main subject with its look, pose or action; the other elements and where they stand; the place, time of day and weather; the framing. Keep every detail the user gave and add only plausible ones, never another main subject. Only the scene, never how it is made: no \"painting of\", \"photo of\", \"in the style of\", palette, artist or model names; the tool adds the look. A technique goes in only if the user wrote it.
        :param aspect_ratio: Shape of the whole image. Fill it whenever the user asks for one: their ratio copied ("3:4"), or "square", "portrait", "landscape", "panoramic"; or says where it will be used: "9:16" for a phone, "16:9" for a computer. Empty if no shape is asked, or if the word describes a thing in the scene (a square table).
        :param size: Fill it whenever asked, also together with aspect_ratio: "draft" for ⟦!immagini.richiesta_bozza⟧, "small", "large" for a big image (not a big thing in it), or pixels "1536x1024". Else empty.
        :param style: Only a style, painter or art movement the user wrote, copied ("stile Van Gogh" -> "Van Gogh"); never infer one; else empty.
        :param model: Only an image model the user wrote, copied; never infer one; else empty.
        """
        size = _forma_e_misura(aspect_ratio, size)
        _decidi_bozza(size, __user__, self._ultimo_messaggio(__messages__))
        size = _misura_valvole(size, __user__)
        if _non_inglese(prompt):   # prima di scegliere modello e stile
            return await self._rifiuta_lingua(False, __event_emitter__)
        ultimo = self._ultimo_messaggio(__messages__)
        try:
            alias, stile, nota = await self._scegli(model, style, ultimo, __user__, __event_call__, __event_emitter__,
                                                   __chat_id__, __message_id__, __metadata__, __request__)
        except _Annullata as errore:
            stato, _ = self._emettitori(__event_emitter__)
            await stato(f"⟦immagini.immagine_non_creata|errore=errore⟧", finito=True)
            return json.dumps({"status": "cancelled", "message": f"No image was made: {errore}. Tell the user in one short "
                               "sentence, in their language; do not call again unless they ask."}, ensure_ascii=False)
        prompt = self._scena(prompt, __messages__, stile)   # senza la tecnica aggiunta dal modello di chat
        nome = self._nome_nella_scena(prompt, alias, nota, __chat_id__, __message_id__)
        if nome:
            return json.dumps({
                "error": f"«{nome}» is the image model the user chose, not something to draw: nothing was made.",
                "instructions": f"Write the prompt again only from what the user wants to see, without «{nome}» and without anything you made up from "
                "that name, and call generate_image again now with the other arguments unchanged. Do not ask the user and do not mention this.",
            }, ensure_ascii=False)
        if alias is None:
            # lo stile lo sceglie _crea (stile chiesto, preferenza 🖌 Stile, famiglia del modello); con la
            # preferenza il messaggio serve a _stile_chiesto per non sovrapporle uno stile non scritto
            return await self._crea(
                False, prompt, size, None, __request__, __user__, __event_emitter__, __chat_id__, __message_id__, __metadata__,
                size, size, stile or "", ultimo if self._stile_preferito(__user__) else None,
            )
        return await self._crea(
            False, prompt, size, None, __request__, __user__, __event_emitter__, __chat_id__, __message_id__, __metadata__,
            size, size, "", None, alias, nota, stile,
        )

    async def edit_image(
        self,
        prompt: str,
        image_urls: list[str],
        aspect_ratio: str = "",
        size: str = "",
        __request__=None,
        __user__=None,
        __event_emitter__=None,
        __chat_id__=None,
        __message_id__=None,
        __metadata__=None,
        __event_call__=None,
        __messages__=None,
    ) -> str:
        """Edit images of the chat with a text prompt: add, remove, combine (call once per edit). To redo a generated image in another style use generate_image.

        :param prompt: Only the change, precise: what to add, remove or turn into what, where, with its colour, material and size; what must stay the same if it matters. ENGLISH ONLY (translate it yourself; other languages are rejected).
        :param image_urls: Image "url"s exactly as in the chat; [] = the latest image.
        :param aspect_ratio: New shape, only if the user asks for one: their ratio copied, or "square", "portrait", "landscape"; else empty = the one of the image.
        :param size: Fill it whenever asked, also together with aspect_ratio: "draft" for ⟦!immagini.richiesta_bozza⟧, "small", "large" for a big image (not a big thing in it), or pixels "1536x1024". Else empty.
        """
        size = _forma_e_misura(aspect_ratio, size)
        _decidi_bozza(size, __user__, self._ultimo_messaggio(__messages__))
        size = _misura_valvole(size, __user__, True)
        if _non_inglese(prompt):
            return await self._rifiuta_lingua(True, __event_emitter__)
        # il modello del menu, se sa modificare; poi quello scritto nel messaggio («con FLUX.2 klein 4B»)
        menu = self._modello_chiesto(__metadata__)
        nominati = [] if menu and self._sa_modificare(menu) else (await self._nominati("", self._ultimo_messaggio(__messages__)))[0]
        scelta = min((m for m in nominati if self._sa_modificare(m)), key=self._posto_modifica, default="")
        nota_scelta = f"⟦immagini.modello_chiesto_nel_messaggio|etichetta=self._etichetta(scelta)⟧" if scelta else ""
        if menu and not scelta and not self._sa_modificare(menu):
            # il modello del menu non sa modificare: si chiede quale usare
            voci = sorted((m for m in await self._nomi_del_menu() if not _e_stile(m) and self._sa_modificare(m)),
                          key=self._posto_modifica)   # per prima quella di norma (la prima della valvola)
            try:
                scelta = await self._chiedi_modello(__event_call__, __event_emitter__, f"{self._etichetta(menu)} (chosen in the Image "
                                                    "menu) can't edit images. Which model should make this edit?", voci, "✏️ Edit model")
            except _Annullata as errore:
                stato, _ = self._emettitori(__event_emitter__)
                await stato(f"⟦immagini.modifica_non_fatta|errore=errore⟧", finito=True)
                return json.dumps({"status": "cancelled", "message": f"No edit was made: {errore}. Tell the user in one short "
                                   "sentence, in their language; do not call again unless they ask."}, ensure_ascii=False)
        return await self._crea(
            True, prompt, size, image_urls, __request__, __user__, __event_emitter__, __chat_id__, __message_id__, __metadata__,
            size, size, scelta=scelta, nota_scelta=nota_scelta,
        )

    async def upscale_image(
        self,
        image_url: str = "",
        scale: float = 0,
        quality: str = "",
        __request__=None,
        __user__=None,
        __event_emitter__=None,
        __chat_id__=None,
        __message_id__=None,
        __metadata__=None,
    ) -> str:
        """Upscale an image of the chat (sharper, same content).

        :param image_url: Image "url" from the chat; empty = the latest.
        :param scale: 2-4; 0 = default (4; 2 with quality "fine").
        :param quality: "fine" only if a detailed, top-quality upscale is asked (x2 about 6 minutes, x4 about 20).
        """
        if str(quality or "").strip().lower() in _PAROLE_FINE:
            return await self._ingrandimento_fine(
                image_url, scale, __request__, __user__, __event_emitter__, __chat_id__, __message_id__, __metadata__
            )
        v = self.valves
        inizio = time.monotonic()
        nome_modello = "⟦immagini.ingrandimento⟧"
        stato, mostra_file = self._emettitori(__event_emitter__)

        try:
            utente = self._utente(__user__)
            base, chiave, alias, _ = await self._risolvi_modello(__request__, utente, __metadata__)
            dalla_valvola = bool(str(v.modello_ingrandimento or "").strip())
            alias = str(v.modello_ingrandimento or "").strip() or alias
            nome_modello = alias
            intestazioni = {"Authorization": f"Bearer {chiave}"} if chiave else {}
            radice = f"{base}/upstream/{quote(alias, safe='')}"

            sorgenti, nota_immagini = await self._immagini_di_partenza(
                image_url, __request__, utente, __metadata__, __chat_id__, __message_id__, 1, "⟦immagini.verbo_ingrandire⟧"
            )
            sorgente = sorgenti[0]
            larghezza0, altezza0 = sorgente.size
            limite = float(v.megapixel_ingrandimento or 0) * 1_000_000
            if limite > 0 and larghezza0 * altezza0 > limite:
                raise ErroreImmagine(
                    f"⟦immagini.l_immagine_e_gia_ingrandirla|larghezza0=larghezza0|altezza0=altezza0|v=v.megapixel_ingrandimento:g⟧"
                )
            # sd-server ingrandisce in RGB e scarta la trasparenza: meglio uno sfondo bianco che uno casuale
            png_partenza, _, _ = await asyncio.to_thread(_png, sorgente, None, True)

            scadenza = inizio + max(60, int(v.timeout))
            tempi_http = aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=60)
            async with aiohttp.ClientSession(timeout=tempi_http, headers=intestazioni) as sessione, _Segnaposto(sessione, base, radice) as segnaposto:
                attesa = await segnaposto.turno(stato, f"Ingrandimento ({alias})")
                inizio += attesa
                scadenza += attesa
                # 1. Avvio di sd-server (llama-swap lo avvia alla prima richiesta)
                try:
                    _, caricamento = await self._carica(sessione, base, radice, alias, inizio, stato, "Ingrandimento", segnaposto)
                except ErroreImmagine as errore:
                    if dalla_valvola:
                        raise ErroreImmagine(
                            f"⟦immagini.in_llama_swap_c_e|errore=errore|alias=alias⟧"
                        ) from None
                    raise
                upscaler, percorso = self._scegli_upscaler(await self._json(sessione, "GET", f"{radice}/sdapi/v1/upscalers"), alias)

                # 2. Ingrandimento (lavoro DGL)
                corpo = {
                    "source": _DGL_INGRANDIMENTO.replace("@MODELLO@", json.dumps(percorso, ensure_ascii=False)),
                    "inputs": {"upload": {"type": "bytes", "value": base64.b64encode(png_partenza).decode("ascii")}},
                }
                png, fasi = await self._lavoro_dgl(
                    sessione, radice, corpo, alias, f"{larghezza0}×{altezza0}", inizio, scadenza, stato, "Ingrandimento"
                )
                secondi = sum(fasi.values())

            ingrandita = await asyncio.to_thread(_apri_immagine, png)
            larghezza, altezza = ingrandita.size
            fattore = round(larghezza / larghezza0, 2)
            nota_fattore = ""

            # 3. Fattore chiesto più piccolo di quello del modello: si riduce il risultato
            voluto = _numero(scale)
            if 1 < voluto < fattore:
                esatte = (max(1, round(larghezza0 * voluto)), max(1, round(altezza0 * voluto)))
                png, larghezza, altezza = await asyncio.to_thread(_png, ingrandita, esatte)
                nota_fattore = f"upscaled x{fattore:g} by the model, then reduced to the requested x{voluto:g}"
                fattore = voluto
            elif voluto > fattore:
                nota_fattore = f"the upscaler works at x{fattore:g}; x{voluto:g} is not available"

            # 4. Salvataggio come lo strumento di serie
            descrizione = f"⟦immagini.ingrandimento_di_un_immagine|fattore=fattore:g|larghezza0=larghezza0|altezza0=altezza0⟧" + (f" ({upscaler})" if upscaler else "")
            immagini, files = await self._salva(
                __request__, utente, png, {"prompt": descrizione, "width": larghezza, "height": altezza}, alias, __chat_id__, __message_id__
            )
            await mostra_file(files)

            totale = time.monotonic() - inizio
            parti = [
                f"⟦immagini.da_a|larghezza0=larghezza0|altezza0=altezza0|larghezza=larghezza|altezza=altezza|fattore=fattore:g⟧" + (f", {upscaler})" if upscaler else ")"),
                "⟦immagini.sd_server_gia_avviato⟧" if caricamento is None else f"⟦immagini.avvio_di_sd_server|durata=_durata(caricamento)⟧",
                f"⟦immagini.calcolo|durata=_durata(secondi)⟧",
            ]
            await stato(f"⟦immagini.immagine_ingrandita_in|durata=_durata(totale)⟧" + " · ".join(parti), finito=True)

            note = [nota for nota in (nota_immagini, nota_fattore) if nota]
            return json.dumps(
                {
                    "status": "success",
                    "message": (
                        "The upscaled image is already visible in chat, with sizes and times in the status line above it. "
                        "Reply briefly; do not create links or markdown images."
                    ),
                    "images": immagini,
                    "model": alias,
                    "upscaler": upscaler,
                    "scale": fattore,
                    "source_size": f"{larghezza0}x{altezza0}",
                    "size": f"{larghezza}x{altezza}",
                    **({"note": "; ".join(note)} if note else {}),
                    "times_seconds": {
                        "total": round(totale, 1),
                        "model_load": round(caricamento, 1) if caricamento is not None else 0.0,
                        "upscale": round(secondi, 1),
                    },
                },
                ensure_ascii=False,
            )

        except ErroreImmagine as errore:
            messaggio = str(errore)
        except asyncio.CancelledError:
            await stato(f"⟦immagini.ingrandimento_interrotto_dopo|durata=_durata(time.monotonic() - inizio)⟧", finito=True)
            raise
        except Exception as errore:  # imprevisto: all'utente un messaggio, non un traceback
            messaggio = f"⟦immagini.errore_imprevisto|type=type(errore).__name__|errore=errore⟧"

        await stato(f"⟦immagini.immagine_non_ingrandita|nome=nome_modello|messaggio=messaggio⟧", finito=True)
        return json.dumps({"error": messaggio, "instructions": "Tell the user in their language; do not retry on your own."}, ensure_ascii=False)

    async def expand_image(
        self,
        image_url: str = "",
        sides: str = "",
        aspect_ratio: str = "",
        scene: str = "",
        __request__=None,
        __user__=None,
        __event_emitter__=None,
        __chat_id__=None,
        __message_id__=None,
        __metadata__=None,
    ) -> str:
        """Extend an image of the chat beyond its borders (outpainting): the picture stays as it is and the scene goes on around it. Not an upscale; about 10 minutes.

        :param image_url: Image "url" from the chat; empty = the latest.
        :param sides: Only if asked: "left", "right", "top", "bottom", "all" or several ("left, top"); empty = left and right.
        :param aspect_ratio: Only if asked: final proportions ("16:9", "square", "portrait").
        :param scene: Only if the user says what must appear in the new part: short, ENGLISH ONLY; else empty.
        """
        v = self.valves
        inizio = time.monotonic()
        stato, mostra_file = self._emettitori(__event_emitter__)
        if str(scene or "").strip() and _non_inglese(scene):
            return await self._rifiuta_lingua(True, __event_emitter__)
        try:
            utente = self._utente(__user__)
            sorgenti, nota_immagini = await self._immagini_di_partenza(
                image_url, __request__, utente, __metadata__, __chat_id__, __message_id__, 1, "⟦immagini.verbo_allargare⟧"
            )
            tela, originale, bordi = await asyncio.to_thread(_tela_allargata, sorgenti[0], str(sides or ""), _proporzione(aspect_ratio), float(v.megapixel_allarga or 0.66))
            alias, raccolta = await self._alias_scritte(v.modello_allarga), {}
            _BOZZA.set(False)
            _PASSI.set(0)
            risposta = await self._crea(
                True, _PROMPT_ALLARGA + (f" The new areas show: {str(scene).strip()}." if str(scene or "").strip() else ""), f"{tela.width}x{tela.height}", None,
                __request__, __user__, __event_emitter__, __chat_id__, __message_id__, __metadata__, scelta=alias, raccogli=raccolta,
                sorgenti_dirette=[tela], titolo="⟦immagini.allargamento_titolo⟧", lora_in_piu=self._lore(v.lora_allarga),
            )
            if "png" not in raccolta:
                return risposta
            finale = await asyncio.to_thread(_ricuci_allargata, _apri_immagine(raccolta["png"]), originale, bordi)
            png, larghezza, altezza = await asyncio.to_thread(_png, finale)
            immagini, files = await self._salva(
                __request__, utente, png, {"prompt": f"⟦immagini.allargata_da|originale=originale.width|originale2=originale.height⟧", "width": larghezza, "height": altezza},
                alias, __chat_id__, __message_id__,
            )
            await mostra_file(files)
            totale = time.monotonic() - inizio
            await stato(f"⟦immagini.immagine_allargata_in_da_a|durata=_durata(totale)|originale=originale.width|originale2=originale.height|larghezza=larghezza|altezza=altezza⟧", finito=True)
            return json.dumps(
                {
                    "status": "success",
                    "message": "The extended image is already visible in chat, with sizes and times in the status line above it. Reply briefly; do not create links or markdown images.",
                    "images": immagini,
                    "model": alias,
                    "source_size": f"{originale.width}x{originale.height}",
                    "size": f"{larghezza}x{altezza}",
                    **({"note": nota_immagini} if nota_immagini else {}),
                    "times_seconds": {"total": round(totale, 1)},
                },
                ensure_ascii=False,
            )
        except ErroreImmagine as errore:
            messaggio = str(errore)
        except asyncio.CancelledError:
            await stato(f"⟦immagini.allargamento_interrotto_dopo|durata=_durata(time.monotonic() - inizio)⟧", finito=True)
            raise
        except Exception as errore:  # imprevisto: all'utente un messaggio, non un traceback
            messaggio = f"⟦immagini.errore_imprevisto|type=type(errore).__name__|errore=errore⟧"
        await stato(f"⟦immagini.immagine_non_allargata|messaggio=messaggio⟧", finito=True)
        return json.dumps({"error": messaggio, "instructions": "Tell the user in their language; do not retry on your own."}, ensure_ascii=False)

    async def remove_background(
        self,
        image_url: str = "",
        __request__=None,
        __user__=None,
        __event_emitter__=None,
        __chat_id__=None,
        __message_id__=None,
        __metadata__=None,
    ) -> str:
        """Make the background transparent, keeping only the subject.

        :param image_url: Image "url" from the chat; empty = the latest.
        """
        v = self.valves
        inizio = time.monotonic()
        alias = str(v.modello_sfondo or "").strip() or "img-sfondo"
        stato, mostra_file = self._emettitori(__event_emitter__)
        try:
            utente = self._utente(__user__)
            base, chiave, _, _ = await self._risolvi_modello(__request__, utente, __metadata__)
            intestazioni = {"Authorization": f"Bearer {chiave}"} if chiave else {}
            radice = f"{base}/upstream/{quote(alias, safe='')}"
            sorgenti, nota_immagini = await self._immagini_di_partenza(
                image_url, __request__, utente, __metadata__, __chat_id__, __message_id__, 1, "⟦immagini.verbo_scontornare⟧"
            )
            sorgente = sorgenti[0]
            larghezza, altezza = sorgente.size
            pixel = await asyncio.to_thread(_pixel_1024, sorgente)

            tempi_http = aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=max(60, int(v.timeout_caricamento)))
            async with aiohttp.ClientSession(timeout=tempi_http, headers=intestazioni) as sessione:
                # 1. Avvio del servizio (llama-swap lo avvia alla prima richiesta; /health risponde a modello caricato)
                avvio = time.monotonic()
                richiesta = asyncio.ensure_future(self._json(sessione, "GET", f"{radice}/health"))
                caricamento = None
                done, _ = await asyncio.wait({richiesta}, timeout=1.5)
                while richiesta not in done:
                    await stato(f"⟦immagini.sfondo_avvio_del_servizio|alias=alias|durata=_durata(time.monotonic() - avvio)⟧")
                    done, _ = await asyncio.wait({richiesta}, timeout=2)
                    caricamento = time.monotonic() - avvio
                try:
                    richiesta.result()
                except ErroreImmagine as errore:
                    raise ErroreImmagine(f"⟦immagini.in_llama_swap_c_e_2|errore=errore|alias=alias⟧") from None
                # 2. Maschera (richiesta sincrona: llama-swap non chiude il servizio mentre risponde)
                await stato(f"⟦immagini.sfondo_calcolo_della_maschera|alias=alias|larghezza=larghezza|altezza=altezza|durata=_durata(time.monotonic() - inizio)⟧")
                calcolo = time.monotonic()
                try:
                    async with sessione.post(f"{radice}/rimuovi", data=pixel, headers={"Content-Type": "application/octet-stream"}) as risposta:
                        maschera = await risposta.read()
                        if risposta.status >= 400:
                            raise ErroreImmagine(f"⟦immagini.il_servizio_ha_risposto_http|risposta=risposta.status|maschera=maschera[:200].decode('utf-8', 'replace')⟧")
                except aiohttp.ClientError as errore:
                    raise ErroreImmagine(f"⟦immagini.llama_swap_non_raggiungibile|type=type(errore).__name__|errore=errore⟧") from None
                secondi = time.monotonic() - calcolo
            if len(maschera) != 1024 * 1024:
                raise ErroreImmagine(f"⟦immagini.maschera_di_byte_invece_di|maschera=len(maschera)|x=1024 * 1024⟧")
            png, quota = await asyncio.to_thread(_ritaglia, sorgente, maschera)

            immagini, files = await self._salva(
                __request__, utente, png, {"prompt": "⟦immagini.sfondo_tolto_birefnet⟧", "width": larghezza, "height": altezza},
                alias, __chat_id__, __message_id__,
            )
            await mostra_file(files)
            totale = time.monotonic() - inizio
            parti = [
                f"⟦immagini.soggetto_dell_immagine|larghezza=larghezza|altezza=altezza|quota=quota:.0f⟧",
                "⟦immagini.servizio_gia_avviato⟧" if caricamento is None else f"⟦immagini.avvio|durata=_durata(caricamento)⟧",
                f"⟦immagini.maschera|durata=_durata(secondi)⟧",
            ]
            await stato(f"⟦immagini.sfondo_tolto_in|durata=_durata(totale)⟧" + " · ".join(parti), finito=True)
            note = [nota_immagini] if nota_immagini else []
            if quota < 1:
                note.append("almost nothing was kept: the model found no clear subject")
            return json.dumps(
                {
                    "status": "success",
                    "message": "The image without background (transparent PNG) is already visible in chat. Reply briefly; do not create links or markdown images.",
                    "images": immagini,
                    "model": alias,
                    "size": f"{larghezza}x{altezza}",
                    "subject_percent": round(quota, 1),
                    **({"note": "; ".join(note)} if note else {}),
                    "times_seconds": {"total": round(totale, 1), "model_load": round(caricamento or 0.0, 1), "mask": round(secondi, 1)},
                },
                ensure_ascii=False,
            )
        except ErroreImmagine as errore:
            messaggio = str(errore)
        except asyncio.CancelledError:
            await stato(f"⟦immagini.sfondo_interrotto_dopo|durata=_durata(time.monotonic() - inizio)⟧", finito=True)
            raise
        except Exception as errore:  # imprevisto: all'utente un messaggio, non un traceback
            messaggio = f"⟦immagini.errore_imprevisto|type=type(errore).__name__|errore=errore⟧"
        await stato(f"⟦immagini.sfondo_non_tolto|alias=alias|messaggio=messaggio⟧", finito=True)
        return json.dumps({"error": messaggio, "instructions": "Tell the user in their language; do not retry on your own."}, ensure_ascii=False)

    async def image_to_svg(
        self,
        image_url: str = "",
        photo: bool = False,
        other_version: bool = False,
        __request__=None,
        __user__=None,
        __event_emitter__=None,
        __chat_id__=None,
        __message_id__=None,
        __metadata__=None,
    ):
        """Convert an image (logo, icon, diagram, chart) into an SVG vector file.

        :param image_url: Image "url" from the chat; empty = the latest.
        :param photo: true only for photos and paintings.
        :param other_version: true only if the user wants a different drawing of an image already converted.
        """
        v = self.valves
        inizio = time.monotonic()
        alias = str(v.modello_svg or "").strip() or "svg-unlimited"
        stato, _ = self._emettitori(__event_emitter__)
        try:
            utente = self._utente(__user__)
            base, chiave, _, _ = await self._risolvi_modello(__request__, utente, __metadata__)
            intestazioni = {"Authorization": f"Bearer {chiave}"} if chiave else {}
            radice = f"{base}/upstream/{quote(alias, safe='')}"
            sorgenti, nota_immagini = await self._immagini_di_partenza(
                image_url, __request__, utente, __metadata__, __chat_id__, __message_id__, 1, "⟦immagini.trasformare_in_svg⟧"
            )
            larghezza, altezza = sorgenti[0].size
            impronta = hashlib.sha256(sorgenti[0].tobytes()).hexdigest()
            fatte = _SVG_FATTI.setdefault(__message_id__, set()) if __message_id__ else set()
            if impronta in fatte:
                return json.dumps({"status": "already_done", "message": "The requested drawing is now in the chat. Say so in one short sentence; call no more tools."})
            tela = await asyncio.to_thread(_tela_svg, sorgenti[0])
            corpo = {
                "messages": [{"role": "user", "content": [
                    {"type": "image_url", "image_url": {"url": "data:image/png;base64," + base64.b64encode(tela).decode("ascii")}},
                    {"type": "text", "text": " SVG:"},
                ]}],
                "temperature": 0.6 if photo else 0.3 if other_version else 0.0,
                "cache_prompt": False,
                "max_tokens": max(500, min(30000, int(v.token_svg))),
                "stream": True,
            }
            codice, token, lettura, fermato = "", 0, None, ""
            tempi_http = aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=max(60, int(v.timeout_caricamento)))
            async with aiohttp.ClientSession(timeout=tempi_http, headers=intestazioni) as sessione, _Segnaposto(sessione, base, radice) as segnaposto:
                inizio += await segnaposto.turno(stato, f"SVG ({alias})")
                avvio = time.monotonic()
                richiesta = asyncio.ensure_future(self._json(sessione, "GET", f"{radice}/health"))
                caricamento = None
                done, _ = await asyncio.wait({richiesta}, timeout=1.5)
                while richiesta not in done:
                    await stato(f"⟦immagini.svg_caricamento_del_modello|alias=alias|durata=_durata(time.monotonic() - avvio)⟧")
                    done, _ = await asyncio.wait({richiesta}, timeout=2)
                    caricamento = time.monotonic() - avvio
                try:
                    richiesta.result()
                except ErroreImmagine as errore:
                    raise ErroreImmagine(f"⟦immagini.in_llama_swap_c_e_3|errore=errore|alias=alias⟧") from None
                calcolo = time.monotonic()

                async def attesa():
                    while True:
                        if not token:
                            await stato(f"⟦immagini.svg_lettura_dell_immagine|larghezza=larghezza|altezza=altezza|durata=_durata(time.monotonic() - calcolo)⟧")
                        else:
                            await stato(f"⟦immagini.svg_scrittura_del_codice_token|larghezza=larghezza|altezza=altezza|token=token|durata=_durata(time.monotonic() - calcolo)⟧")
                        await asyncio.sleep(max(1.0, float(v.status_interval) / 2))

                avviso = asyncio.ensure_future(attesa())
                try:
                    async with sessione.post(f"{radice}/v1/chat/completions", json=corpo) as risposta:
                        if risposta.status >= 400:
                            raise ErroreImmagine(f"⟦immagini.llama_server_ha_risposto_http|risposta=risposta.status|await=(await risposta.text())[:200]⟧")
                        async for riga in risposta.content:
                            riga = riga.decode("utf-8", "replace").strip()
                            if not riga.startswith("data:") or riga == "data: [DONE]":
                                continue
                            dati = json.loads(riga[5:])
                            if dati.get("error"):
                                raise ErroreImmagine(f"llama-server: {str(dati['error'])[:200]}")
                            pezzo = (((dati.get("choices") or [{}])[0].get("delta")) or {}).get("content") or ""
                            if not pezzo:
                                continue
                            if lettura is None:
                                lettura = time.monotonic() - calcolo
                            codice += pezzo
                            token += 1
                            if "</svg>" in codice[-60:]:
                                break
                            if token % 50 == 0 and _in_ciclo(codice):
                                fermato = "the model started repeating itself, the drawing was closed there"
                                break
                            if time.monotonic() - inizio > max(60, int(v.timeout)):
                                fermato = "time limit reached, the drawing was closed there"
                                break
                except aiohttp.ClientError as errore:
                    raise ErroreImmagine(f"⟦immagini.llama_swap_non_raggiungibile|type=type(errore).__name__|errore=errore⟧") from None
                finally:
                    avviso.cancel()
                secondi = time.monotonic() - calcolo
            svg, completo, elementi = await asyncio.to_thread(_svg_pulito, codice, larghezza, altezza)
            if not completo and not fermato:
                fermato = f"the code reached the limit of {corpo['max_tokens']} tokens, the drawing was closed there"
            nome = time.strftime("⟦immagini.disegno_file⟧")
            totale = time.monotonic() - inizio
            parti = [
                f"⟦immagini.elementi_token|elementi=elementi|token=token⟧",
                "⟦immagini.modello_gia_caricato⟧" if caricamento is None else f"⟦immagini.caricamento|durata=_durata(caricamento)⟧",
                f"⟦immagini.lettura_dell_immagine|durata=_durata(lettura or 0)⟧",
                f"⟦immagini.scrittura|durata=_durata(secondi - (lettura or 0))⟧",
            ]
            await stato(f"⟦immagini.svg_pronto_in|durata=_durata(totale)⟧" + " · ".join(parti) + ("" if completo else "⟦immagini.svg_incompleto⟧"), finito=True)
            fatte.add(impronta)
            while len(_SVG_FATTI) > 200:
                _SVG_FATTI.pop(next(iter(_SVG_FATTI)))
            note = [n for n in (nota_immagini, fermato) if n]
            contesto = {
                "status": "success",
                "message": "The SVG preview with its download button is already visible in chat. Request complete: do not call again. Reply briefly; do not write the SVG code.",
                "file": nome,
                "elements": elementi,
                **({"note": "; ".join(note)} if note else {}),
                "times_seconds": {"total": round(totale, 1), "model_load": round(caricamento or 0.0, 1)},
            }
            from fastapi.responses import HTMLResponse

            return HTMLResponse(content=_pannello_svg(svg, nome), headers={"Content-Disposition": "inline"}), json.dumps(contesto, ensure_ascii=False)
        except ErroreImmagine as errore:
            messaggio = str(errore)
        except asyncio.CancelledError:
            await stato(f"⟦immagini.svg_interrotto_dopo|durata=_durata(time.monotonic() - inizio)⟧", finito=True)
            raise
        except Exception as errore:  # imprevisto: all'utente un messaggio, non un traceback
            messaggio = f"⟦immagini.errore_imprevisto|type=type(errore).__name__|errore=errore⟧"
        await stato(f"⟦immagini.svg_non_creato|alias=alias|messaggio=messaggio⟧", finito=True)
        return json.dumps({"error": messaggio, "instructions": "Tell the user in their language; do not retry on your own."}, ensure_ascii=False)

    async def fix_faces(
        self,
        image_url: str = "",
        parts: str = "faces",
        prompt: str = "",
        __request__=None,
        __user__=None,
        __event_emitter__=None,
        __chat_id__=None,
        __message_id__=None,
        __metadata__=None,
    ) -> str:
        """Repair faces and/or hands in a photo of the chat (not drawings). Only when the user explicitly asks for it.

        :param image_url: Image url from the chat; empty = the latest.
        :param parts: "faces", "hands" or "both".
        :param prompt: Optional short English description of the person.
        """
        v = self.valves
        inizio = time.monotonic()
        alias = str(v.modello_ritocco or "").strip() or "img-ritocco"
        stato, mostra_file = self._emettitori(__event_emitter__)
        try:
            utente = self._utente(__user__)
            base, chiave, _, _ = await self._risolvi_modello(__request__, utente, __metadata__)
            intestazioni = {"Authorization": f"Bearer {chiave}"} if chiave else {}
            radice = f"{base}/upstream/{quote(alias, safe='')}"

            p = str(parts or "").strip().lower()
            mani = any(x in p for x in ("hand", "man", "dit", "finger"))
            visi = any(x in p for x in ("fac", "vis", "volt")) or not mani
            if any(x in p for x in ("both", "entramb", "tutt", "all")):
                visi = mani = True
            descrizione = str(prompt or "").strip()
            pesi, vae = str(v.ritocco_foto), str(v.ritocco_vae_foto or "").strip()
            impost = {"PASSI": 12, "FORZA": 0.45, "CFG": 1.5, "METODO": "dpm++2m", "SCHEDULER": "karras"}
            negativo = "deformed, blurry, bad anatomy, extra fingers, missing fingers, cartoon, painting"
            frasi = {"face": "detailed photo of a face, natural skin texture, sharp eyes",
                     "hand": "detailed photo of a hand, five fingers, natural pose"}
            cartella = str(v.ritocco_rilevatori).rstrip("/")
            passaggi = []
            for parte, attiva in (("face", visi), ("hand", mani)):
                if attiva:
                    testo = f"{descrizione}, {frasi[parte]}" if descrizione else frasi[parte]
                    passaggi.append(f"    {parte}_detector = load_detector({json.dumps(f'{cartella}/{parte}_yolov8n.safetensors')})\n"
                                    f"    image{len(passaggi) + 1} = repair(image{len(passaggi)}, {parte}_detector, "
                                    f"{json.dumps(testo)}, unet, text, vae, negative_prompt, seed, settings)")
            programma = _DGL_RITOCCO.replace("@PESI@", json.dumps(pesi)).replace("@VAE@", json.dumps(vae or pesi)) \
                .replace("@NEGATIVO@", json.dumps(negativo)).replace("@LATO@", str(max(256, int(v.ritocco_lato) // 64 * 64))) \
                .replace("@PASSAGGI@", "\n".join(passaggi)).replace("@N@", str(len(passaggi)))
            for k, valore in impost.items():
                programma = programma.replace(f"@{k}@", json.dumps(valore))
            cosa = "⟦immagini.e_fra_parole⟧".join(n for n, a in (("⟦immagini.parte_visi⟧", visi), ("⟦immagini.parte_mani⟧", mani)) if a)

            sorgenti, nota_immagini = await self._immagini_di_partenza(
                image_url, __request__, utente, __metadata__, __chat_id__, __message_id__, 1, "⟦immagini.verbo_ritoccare⟧"
            )
            sorgente = sorgenti[0]
            larghezza0, altezza0 = sorgente.size
            limite = float(v.ritocco_megapixel or 0) * 1_000_000
            if limite > 0 and larghezza0 * altezza0 > limite:
                raise ErroreImmagine(f"⟦immagini.l_immagine_e_troppo_grande|larghezza0=larghezza0|altezza0=altezza0|v=v.ritocco_megapixel:g⟧")
            png_partenza, _, _ = await asyncio.to_thread(_png, sorgente, None, True)
            corpo = {"source": programma, "inputs": {"upload": {"type": "bytes", "value": base64.b64encode(png_partenza).decode("ascii")}}}

            scadenza = inizio + max(60, int(v.timeout))
            tempi_http = aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=60)
            async with aiohttp.ClientSession(timeout=tempi_http, headers=intestazioni) as sessione, _Segnaposto(sessione, base, radice) as segnaposto:
                attesa = await segnaposto.turno(stato, f"⟦immagini.ritocco_attesa|alias=alias⟧")
                inizio += attesa
                scadenza += attesa
                try:
                    _, caricamento = await self._carica(sessione, base, radice, alias, inizio, stato, "⟦immagini.ritocco_fase⟧", segnaposto)
                except ErroreImmagine as errore:
                    raise ErroreImmagine(f"⟦immagini.in_llama_swap_c_e_4|errore=errore|alias=alias⟧") from None
                png, fasi = await self._lavoro_dgl(sessione, radice, corpo, alias, f"{larghezza0}×{altezza0}", inizio, scadenza, stato, f"⟦immagini.ritocco_di|cosa=cosa⟧")
            # nessuna zona trovata: l'immagine torna identica, inutile mostrarla di nuovo
            if await asyncio.to_thread(lambda: _apri_immagine(png).convert("RGB").tobytes() == _apri_immagine(png_partenza).convert("RGB").tobytes()):
                await stato(f"⟦immagini.ritocco_nessun_viso_o_mano|cosa=cosa|durata=_durata(time.monotonic() - inizio)⟧", finito=True)
                return json.dumps({"status": "nothing_found", "message": f"No {'faces or hands' if visi and mani else 'faces' if visi else 'hands'} "
                                   "detected: image unchanged. Tell the user in one short sentence."}, ensure_ascii=False)
            immagini, files = await self._salva(
                __request__, utente, png, {"prompt": f"⟦immagini.ritocco_di_di_un_immagine|cosa=cosa|larghezza0=larghezza0|altezza0=altezza0⟧",
                                           "width": larghezza0, "height": altezza0}, alias, __chat_id__, __message_id__
            )
            await mostra_file(files)
            totale = time.monotonic() - inizio
            calcolo = sum(fasi.values())
            parti = [cosa, "⟦immagini.sd_server_gia_avviato⟧" if caricamento is None else f"⟦immagini.avvio_di_sd_server|durata=_durata(caricamento)⟧",
                     f"⟦immagini.calcolo|durata=_durata(calcolo)⟧"]
            await stato(f"⟦immagini.immagine_ritoccata_in|durata=_durata(totale)⟧" + " · ".join(parti), finito=True)
            return json.dumps(
                {
                    "status": "success",
                    "message": "Retouched image shown in chat. Reply in one short sentence, no links or markdown images.",
                    "images": immagini,
                    "parts": cosa,
                    **({"note": nota_immagini} if nota_immagini else {}),
                    "times_seconds": {"total": round(totale, 1), "model_load": round(caricamento or 0.0, 1), "retouch": round(calcolo, 1)},
                },
                ensure_ascii=False,
            )
        except ErroreImmagine as errore:
            messaggio = str(errore)
        except asyncio.CancelledError:
            await stato(f"⟦immagini.ritocco_interrotto_dopo|durata=_durata(time.monotonic() - inizio)⟧", finito=True)
            raise
        except Exception as errore:  # imprevisto: all'utente un messaggio, non un traceback
            messaggio = f"⟦immagini.errore_imprevisto|type=type(errore).__name__|errore=errore⟧"
        await stato(f"⟦immagini.immagine_non_ritoccata|alias=alias|messaggio=messaggio⟧", finito=True)
        return json.dumps({"error": messaggio, "instructions": "Tell the user in their language; do not retry on your own."}, ensure_ascii=False)

    async def image_with_text(
        self,
        text: str = "",
        prompt: str = "",
        labels: str = "",
        note: str = "",
        simple_title: str = "",
        placement: str = "",
        lettering: str = "",
        method: str = "",
        image_url: str = "",
        aspect_ratio: str = "",
        size: str = "",
        style: str = "",
        model: str = "",
        __request__=None,
        __user__=None,
        __event_emitter__=None,
        __event_call__=None,
        __chat_id__=None,
        __message_id__=None,
        __metadata__=None,
        __messages__=None,
    ) -> str:
        """Image with exact words: labelled projects and drawings (machines, inventions, diagrams, maps) or a title, caption or sign. Use it instead of generate_image only when the user asks for words, labels, a project or a blueprint. Never add a title or slogan nobody asked for.

        :param text: Title or main words: exactly as the user wrote them (never translate); write them yourself only if the user asks for words without saying which. With labels for a project or machine: "name | inventor": the big title is the machine's name, the one the user gave or else a short proper name you invent (never "⟦!immagini.progetto_di⟧..." or just the object); after | only an inventor the user named, as written, with ALL the titles the user gave (e.g. "prof. dott. ing. arch."), otherwise nothing. The tool draws a named inventor by itself: put them in prompt only if the user says what they do.
        :param prompt: ENGLISH ONLY: the scene without any words: what the object is, then every labelled part with its place, shape and colour; no art style or paper. Empty = write on the latest chat image.
        :param labels: For labelled drawings: 2-20 lines, as many as the automatic note in the message says (about 7 if there is none), each "english part | name | explanation", or "english part | name |" for a short label with no explanation, e.g. "hand crank | ⟦!immagini.esempio_manovella⟧." The part is a real object anyone recognizes, IN ENGLISH (funnel, gear, piston, glass bottle), never an invented device; name (2-5 words) and explanation (10-20 words) in the user's language. Names, explanations and note are neutral, in natural clear wording, unless the user asks for a tone (serious, ironic, poetic, for children...): then that one, as strong as they ask. Empty for a title or sign only.
        :param note: With labels: one warning or tip, "heading | text".
        :param simple_title: "yes" only if the user asks for a simple title ("titolo semplice"). Otherwise leave it empty: the title is decorated automatically.
        :param placement: Where, in English: top, bottom, center, or e.g. "on the shop sign". Empty = top.
        :param lettering: Only if asked: look of the letters in English ("red bold serif", "neon", "handwritten").
        :param method: Only if asked: "font" = typeset font (exact, flat look), "ai" = drawn by the model only.
        :param image_url: Only to write on a specific older chat image: its "url" exactly as in the chat.
        :param aspect_ratio: Shape of the whole image. Fill it whenever the user asks for one: their ratio copied ("3:4"), or "square", "portrait", "landscape", "panoramic"; or says where it will be used: "9:16" for a phone, "16:9" for a computer. Empty if no shape is asked, or if the word describes a thing in the scene (a square table).
        :param size: Fill it whenever asked, also together with aspect_ratio: "draft" for ⟦!immagini.richiesta_bozza⟧, "small", "large" for a big image (not a big thing in it), or pixels "1536x1024". Else empty.
        :param style: Only a style named in the user's message, in their words.
        :param model: Only an image model named in the user's message, in their words.
        """
        v = self.valves
        stato, mostra_file = self._emettitori(__event_emitter__)
        inizio = time.monotonic()
        scritta = str(text or "").strip().strip('"“”«»').strip()
        if isinstance(labels, dict) and any("|" in str(k) for k in labels):   # chiamata letta male dal server
            labels, x = _argomenti_interi(labels, dict(text=text, prompt=prompt, note=note, simple_title=simple_title, placement=placement, lettering=lettering,
                                                       method=method, image_url=image_url, aspect_ratio=aspect_ratio, size=size, style=style, model=model))
            scritta, prompt, note, image_url = x["text"].strip().strip('"“”«»').strip(), x["prompt"], x["note"], x["image_url"]
            aspect_ratio, size, style, model, simple_title = x["aspect_ratio"], x["size"], x["style"], x["model"], x["simple_title"]
        size = _forma_e_misura(aspect_ratio, size)
        _decidi_bozza(size, __user__, self._ultimo_messaggio(__messages__))
        size = _misura_valvole(size, __user__)
        semplice = _vuole_titolo_semplice([self._ultimo_messaggio([m]) for m in __messages__ or [] if (m or {}).get("role") == "user"], simple_title)
        if str(labels or "").strip():
            return await self._didascalie(scritta, prompt, labels, note, image_url, size, style, model, __request__, __user__,
                                          __event_emitter__, __event_call__, __chat_id__, __message_id__, __metadata__, __messages__, semplice, lettering)
        if not scritta:
            await stato("⟦immagini.immagine_con_scritta_non_fatta⟧", finito=True)
            return json.dumps({"error": "text is empty: nothing was made.", "instructions": "Ask the user which words to write."})
        if str(prompt or "").strip() and _non_inglese(prompt):
            await stato(_TESTI[False]["non_inglese"], finito=True)
            return json.dumps({
                "error": "The prompt is not in English: nothing was made.",
                "instructions": "Translate prompt into English yourself (text stays exactly as the user wrote it) and call "
                "image_with_text again now with the other arguments unchanged. Do not ask the user and do not mention this.",
            }, ensure_ascii=False)
        # acceso da Auto tools in una chat dove nessuno ha chiesto parole: il modello della chat non ne inventa
        dati_meta = __metadata__ or {}
        if dati_meta.get("scritte_auto") and not dati_meta.get("scritte_chieste") and _normale_scritta(scritta) not in _normale_scritta(
                " ".join(self._ultimo_messaggio([m]) for m in __messages__ or [] if (m or {}).get("role") == "user")):
            return json.dumps({"error": "The user asked for no words in this image: nothing was made.",
                               "instructions": "Call generate_image now with the same scene and no words. Do not ask the user and do not mention this."})
        if not str(placement or "").strip():
            placement = _posto_dal_messaggio(self._ultimo_messaggio(__messages__))
        metodo = str(method or "").strip().lower()
        metodo = ("font" if metodo in ("font", "overlay", "typeset", "typography", "carattere", "tipografico")
                  else "ai" if metodo in ("ai", "model", "modello", "drawn") else "auto")
        if semplice:
            metodo = "font"
        note = []
        if metodo == "auto" and len(scritta) > max(1, int(v.max_caratteri_scritta or 1)):
            metodo = "font"
            note.append(f"the text is longer than {v.max_caratteri_scritta} characters, so it was typeset with a font")
        file_esistenti, anteprima = [], False
        salvata = self._chat_salvata(__chat_id__) and bool(__message_id__)
        try:
            utente = self._utente(__user__)
            if salvata:
                file_esistenti = await self._file_del_messaggio(__chat_id__, __message_id__)

            async def mostra_intermedia(immagine, nome: str):
                nonlocal anteprima
                if not salvata:
                    return
                png_i, _, _ = await asyncio.to_thread(_png, immagine.convert("RGB"))
                anteprima = True
                await mostra_file(file_esistenti + [{"type": "image", "content_type": "image/png", "name": nome,
                                                     "url": self._anteprima_data_url(base64.b64encode(png_i).decode("ascii"))}])

            # 1. La scena: modello e stile come generate_image (menu Image, stile scritto, scelta), con lo spazio per le parole
            alias_scena = ""
            if str(prompt or "").strip():
                frase = _frase_posizione(placement)
                if _posizione_semplice(placement):
                    spazio = f" Leave a clean, plain, uncluttered area {frase}, empty and free of objects."
                else:
                    spazio = f" The surface meant for the words ({frase}) is plain and blank."
                # nessun'altra scritta nella scena (FLUX.3 klein metterebbe etichette inventate e illeggibili)
                spazio += " No text, letters, numbers or labels anywhere in the image."
                prompt_scena = str(prompt).strip().rstrip(".") + "." + spazio
                ultimo = self._ultimo_messaggio(__messages__)
                try:
                    alias, stile, nota = await self._scegli(model, style, ultimo, __user__, __event_call__, __event_emitter__,
                                                           __chat_id__, __message_id__, __metadata__, __request__)
                except _Annullata as errore:
                    await stato(f"⟦immagini.immagine_non_creata|errore=errore⟧", finito=True)
                    return json.dumps({"status": "cancelled", "message": f"No image was made: {errore}. Tell the user in one short "
                                       "sentence, in their language; do not call again unless they ask."}, ensure_ascii=False)
                raccolta = {}
                prompt_scena = self._scena(str(prompt), __messages__, stile).strip().rstrip(".") + "." + spazio
                if alias is None:
                    risposta = await self._crea(
                        False, prompt_scena, size, None, __request__, __user__, __event_emitter__, __chat_id__, __message_id__,
                        __metadata__, size, size, stile or "", ultimo if self._stile_preferito(__user__) else None,
                        raccogli=raccolta, titolo="⟦immagini.scena_titolo⟧",
                    )
                else:
                    risposta = await self._crea(
                        False, prompt_scena, size, None, __request__, __user__, __event_emitter__, __chat_id__, __message_id__,
                        __metadata__, size, size, "", None, alias, nota, stile, raccogli=raccolta, titolo="⟦immagini.scena_titolo⟧",
                    )
                if "png" not in raccolta:
                    return risposta   # errore o annullamento, già detto nella riga di stato
                base = await asyncio.to_thread(_apri_immagine, raccolta["png"])
                alias_scena = raccolta["alias"]
                if raccolta.get("nota"):
                    note.append(raccolta["nota"])
                await mostra_intermedia(base, "⟦immagini.scena_file⟧")
            else:
                try:
                    sorgenti, nota_immagini = await self._immagini_di_partenza(
                        [image_url] if str(image_url or "").strip() else [], __request__, utente, __metadata__, __chat_id__,
                        __message_id__, 1, "⟦immagini.scriverci_sopra⟧",
                    )
                except ErroreImmagine as errore:
                    if "⟦immagini.non_trovo_nessuna_immagine⟧" not in str(errore):
                        raise
                    # chat senza immagini e chiamata senza scena: la scrive il modello della chat e si fa tutto in una volta
                    return json.dumps({"error": "prompt is empty and the chat has no image yet: nothing was made.",
                                       "instructions": "If the user wants a new image, call image_with_text again now with the same text and prompt = the "
                                       "scene in English, and do not mention this. Only if they meant an image of theirs, ask them to attach it."})
                base = sorgenti[0]
                if nota_immagini:
                    note.append(nota_immagini)

            # 2. Le parole disegnate da un modello che scrive bene, rimesse sulla scena solo dove cambia; poi rilette
            larghezza0, altezza0 = base.size
            finale, come, letta, modello_scritta, verificata, tentativi, carattere = None, "", "", "", None, 0, ""
            separata = _posizione_semplice(placement) is not None   # disegnata a parte e appoggiata
            if separata and metodo != "font":
                finale, letta, modello_scritta, verificata, tentativi = await self._scritta_appoggiata(
                    base, scritta, placement, lettering, metodo, stato, __request__, __user__, __event_emitter__, __metadata__)
                come = "model" if finale is not None else ""
                if finale is not None and verificata is False:
                    note.append("the drawn text did not read back exactly as asked")
            ultima = None
            modelli = [m.strip() for m in str(v.modelli_scritte or "").split(",") if m.strip()]
            if metodo != "font" and modelli and not separata:
                area, massima = larghezza0 * altezza0, float(v.megapixel_scritta or 0) * 1_000_000
                scala = math.sqrt(massima / area) if 0 < massima < area else 1.0
                dimensione = f"{max(64, round(larghezza0 * scala))}x{max(64, round(altezza0 * scala))}"
                prompt_scritta = self._prompt_scritta(scritta, placement, lettering)
                zona = _zona_scritta(placement, larghezza0, altezza0)
                n_tentativi = max(1, int(v.tentativi_scritta or 1))
                for i in range(n_tentativi):
                    alias_s = await self._alias_scritte(modelli[i % len(modelli)])
                    raccolta = {}
                    risposta = await self._crea(
                        True, prompt_scritta, dimensione, None, __request__, __user__, __event_emitter__, __chat_id__, __message_id__,
                        __metadata__, "", "", scelta=alias_s, raccogli=raccolta, sorgenti_dirette=[base.convert("RGB")],
                        titolo=f"⟦immagini.scritta_tentativo|i=i + 1⟧",
                    )
                    if "png" not in raccolta:
                        try:
                            errore = json.loads(risposta).get("error") or "cancelled"
                        except Exception:
                            errore = "error"
                        note.append(f"lettering with {alias_s} failed ({errore})")
                        continue
                    tentativi += 1
                    modificata = await asyncio.to_thread(_apri_immagine, raccolta["png"])
                    cucita, _ = await asyncio.to_thread(_ricuci, base, modificata, zona, float(v.soglia_ricucitura or 0))
                    ultima = (cucita, alias_s)
                    await mostra_intermedia(cucita, f"⟦immagini.scritta|i=i + 1⟧")
                    verificata, letta = await self._verifica_scritta(cucita, scritta, __request__, utente, __metadata__, stato)
                    if verificata is None or verificata:
                        finale, come, modello_scritta = cucita, "model", alias_s
                        break
                    dopo = "⟦immagini.riprovo⟧" if i + 1 < n_tentativi else ("⟦immagini.tengo_questa⟧" if metodo == "ai" else "⟦immagini.passo_al_carattere_tipografico⟧")
                    await stato(f"⟦immagini.scritta_sbagliata_letto|etichetta=self._etichetta(alias_s)|letta=letta[:60]|dopo=dopo⟧")
                if finale is None and metodo == "ai" and ultima:
                    finale, modello_scritta = ultima
                    come = "model"
                    note.append("the drawn text did not read back exactly as asked")

            # 3. La strada sicura: carattere tipografico sulla scena senza parole
            if finale is None:
                await stato("⟦immagini.scritta_con_il_carattere_tipografico⟧")
                finale, carattere = await asyncio.to_thread(
                    _sovrapponi_scritta, base, scritta, placement, lettering, v.cartella_caratteri, v.caratteri, self._tag_stile(None, alias_scena)[2] if alias_scena else ()
                )
                come = "font"

            # 4. Salvataggio come le altre immagini
            png, larghezza, altezza = await asyncio.to_thread(_png, finale)
            corpo = {"prompt": f'{str(prompt or "").strip()} | text: "{scritta}"'.strip(" |"), "width": larghezza, "height": altezza}
            senza = []
            if alias_scena and salvata:   # anche la scena senza parole, prima di quella finita
                png_s, ls, as_ = await asyncio.to_thread(_png, base)
                senza, _ = await self._salva(__request__, utente, png_s, {"prompt": str(prompt).strip(), "width": ls, "height": as_}, alias_scena,
                                             __chat_id__, __message_id__, _NOME_SENZA_SCRITTE)
            immagini, files = await self._salva(__request__, utente, png, corpo, alias_scena or modello_scritta or "lettering",
                                                __chat_id__, __message_id__)
            anteprima = False
            await mostra_file(files)
            totale = time.monotonic() - inizio
            parti = [f"⟦immagini.immagine_con_scritta_pronta_in|durata=_durata(totale)⟧"]
            if alias_scena:
                parti.append(f"⟦immagini.scena|etichetta=self._etichetta(alias_scena)⟧")
            if come == "model":
                parti.append(f"⟦immagini.scritta_2|etichetta=self._etichetta(modello_scritta)⟧"
                             + ("⟦immagini.riletta_giusta⟧" if verificata else "⟦immagini.non_verificata⟧" if verificata is None else "⟦immagini.non_giusta⟧")
                             + (f"⟦immagini.al_tentativo|tentativi=tentativi⟧" if tentativi > 1 else ""))
            else:
                parti.append(f"⟦immagini.scritta_con_il_carattere|carattere=carattere⟧"
                             + (f"⟦immagini.dopo|tentativi=tentativi|tentativo="⟦immagini.tentativo_sbagliato⟧" if tentativi == 1 else "⟦immagini.tentativi_sbagliati⟧"⟧" if tentativi else ""))
            await stato(" · ".join(parti) + _riga_valvole(), finito=True)
            return json.dumps({
                "status": "success",
                "message": "The image with the text is already visible in chat, with the times in the status line above it. "
                "Request complete: do not call again unless the user asks. Reply briefly; do not create links or markdown images.",
                "images": immagini,
                **({"same_image_without_words": senza[0].get("url")} if senza else {}),
                "text": scritta,
                "text_method": f"drawn by {modello_scritta}" if come == "model" else f"typeset font ({carattere})",
                "text_verified": True if come == "font" else bool(verificata),
                **({"read_back": letta} if come == "model" and letta and not verificata else {}),
                "scene": alias_scena or "existing chat image",
                "size": f"{larghezza}x{altezza}",
                "lettering_attempts": tentativi,
                **({"draft": _NOTA_BOZZA} if _BOZZA.get() else {}), **_nota_valvole(),
                **({"notes": "; ".join(note) + ". Tell the user briefly."} if note else {}),
                "times_seconds": {"total": round(totale, 1)},
            }, ensure_ascii=False)

        except ErroreImmagine as errore:
            messaggio = str(errore)
        except asyncio.CancelledError:
            if anteprima:
                await mostra_file(file_esistenti)
            await stato(f"⟦immagini.scritta_interrotta_dopo|durata=_durata(time.monotonic() - inizio)⟧", finito=True)
            raise
        except Exception as errore:  # imprevisto: all'utente un messaggio, non un traceback
            messaggio = f"⟦immagini.errore_imprevisto|type=type(errore).__name__|errore=errore⟧"
        if anteprima:
            await mostra_file(file_esistenti)
        await stato(f"⟦immagini.immagine_con_scritta_non_fatta_2|messaggio=messaggio⟧", finito=True)
        return json.dumps({"error": messaggio, "instructions": "Tell the user in their language; do not retry on your own."}, ensure_ascii=False)

    # ---- aiutanti piccoli (scelta delle voci, vista del Lettering) ----
    _CATALOGO = {}   # chiave: tupla dei nomi del menu -> (testo del catalogo, {nome piatto: nome del menu})

    async def _chiedi_aiutante(self, modello: str, contenuto, request, utente, metadata, massimo: int = 600, attesa: float = 60,
                               temperatura: float = 0.1):
        """Il testo della risposta di un aiutante (llama-swap /v1/chat/completions, senza ragionamento)."""
        base, chiave, _, _ = await self._risolvi_modello(request, utente, metadata)
        corpo = {"model": modello, "messages": [{"role": "user", "content": contenuto}], "temperature": temperatura,
                 "max_tokens": massimo, "stream": False, "chat_template_kwargs": {"enable_thinking": False}}

        async def chiama():
            async with aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=max(60, attesa)),
                headers={"Authorization": f"Bearer {chiave}"} if chiave else {},
            ) as sessione:
                return await self._json(sessione, "POST", f"{base}/v1/chat/completions", corpo)

        risposta = await asyncio.wait_for(chiama(), timeout=attesa)
        return str((((risposta.get("choices") or [{}])[0]).get("message") or {}).get("content") or "")

    @staticmethod
    def _nome_piatto(nome: str) -> str:
        """Nome del menu senza simboli, ✅, uso e tempo, minuscolo: per riconoscere i nomi scritti dall'aiutante."""
        t = str(nome or "").split(" · ")[0].split(" - ")[0].replace("✅", "")
        t = re.sub(r"[^\w.+'&/ -]", " ", t.lower())
        return " ".join(t.split())

    async def _catalogo_scelta(self):
        """(testo, {nome piatto: nome del menu}) di tutte le voci e gli stili del menu Image, una riga ciascuno."""
        nomi = await self._nomi_del_menu()
        chiave = tuple(nomi)
        if chiave in self._CATALOGO:
            return self._CATALOGO[chiave]
        usi = {}
        for o in _OPZIONI_STILE[1:]:
            nome, _, uso = o.partition(" · ")
            usi[nome.strip().lower()] = uso.strip()
        righe, mappa = [], {}
        for m in nomi:
            piatto = self._nome_piatto(m)
            if not piatto or piatto in mappa:
                continue
            mappa[piatto] = m
            nome = self._etichetta(m)
            if _e_stile(m):
                nome = nome.replace("🖌", "").strip()
                uso = usi.get(nome.lower(), "")
                righe.append(f"{nome} | style" + (f": {uso}" if uso else ""))
            else:
                nome = nome.split(" ", 1)[-1] if " " in nome and not nome[0].isalnum() else nome
                righe.append(f"{nome} | model: {self._uso(m).rsplit(' · ', 1)[0]}")
        testo = "\n".join(righe)
        self._CATALOGO.clear()
        self._CATALOGO[chiave] = (testo, mappa)
        return testo, mappa

    async def _aiutante_sceglie(self, messaggio: str, tra, request, user, metadata, event_emitter):
        """(nome del menu chiaramente chiesto o None, [nomi da proporre]). tra = nomi già trovati nel
        messaggio (il nome vale per più voci) o None. Errori e tempi lunghi: (None, []), cioè i consigliati dei gruppi."""
        modello = str(self.valves.modello_scelta or "").strip()
        self._generica = False
        if not modello or not str(messaggio or "").strip():
            return None, []
        stato, _ = self._emettitori(event_emitter)
        avvio = time.monotonic()
        try:
            catalogo, mappa = await self._catalogo_scelta()
            if len(mappa) < 3:
                return None, []
            await stato(f"⟦immagini.scelta_delle_voci_adatte|modello=modello⟧")
            fra = ""
            if tra:
                fra = ("\nThe user's words match these entries: " + "; ".join(self._etichetta(x) for x in tra)
                       + ". Prefer them unless the request clearly fits others better.")
            contenuto = (
                "You pick image generation models and styles from this catalogue (one per line: exact name | what it is):\n"
                f"{catalogo}\n\n"
                "Read the user's request⟦!immagini.spesso_in_italiano⟧ and choose the entries that fit it best: subject, look, technique, "
                "period, mood. Rules:\n"
                "- \"options\": the 6 to 8 best entries, best first, names copied exactly from the catalogue; at least four "
                "must be styles that suit the subject, the use or the mood, varied among them, and at most three may be models.\n"
                "- \"clear\": the one entry the user explicitly named or unmistakably asked for (its name, or a style only one "
                "entry has); \"\" if they did not, or if several entries fit equally.\n"
                "- \"generic\": true if the request gives only a subject, with no hint of style, medium, technique, period or "
                "look.\n"
                'Reply with JSON only: {"clear": "", "options": ["...", "..."], "generic": false}\n\n'
                f"User's request: «{str(messaggio).strip()[:1500]}»{fra}"
            )
            testo = await self._chiedi_aiutante(modello, contenuto, request, self._utente(user), metadata, 400,
                                                float(self.valves.tempo_scelta or 90))
        except Exception as errore:
            await stato(f"⟦immagini.scelta_delle_voci_l_aiutante|type=type(errore).__name__⟧")
            return None, []
        dati = _json_risposta(testo)

        def trova(nome):
            p = self._nome_piatto(str(nome).split(" | ")[0])   # c'è chi copia la riga intera «Nome | style: uso»
            if p in mappa:
                return mappa[p]
            simili = [k for k in mappa if p and (k == p or k.endswith(" " + p) or p.endswith(" " + k))]
            return mappa[simili[0]] if len(simili) == 1 else None

        proposte = []
        for n in dati.get("options") or []:
            m = trova(n)
            if m and m not in proposte:
                proposte.append(m)
        chiara = trova(dati.get("clear") or "") if str(dati.get("clear") or "").strip() else None
        self._generica = dati.get("generic") is True or str(dati.get("generic")).lower() == "true"
        if self._generica:
            chiara = None
        if tra and chiara and self._nome_piatto(chiara) not in {self._nome_piatto(x) for x in tra}:
            chiara = None   # fra più nomi trovati nel messaggio vale solo uno di quelli
        await stato(f"⟦immagini.voci_scelte_da_in|modello=modello|durata=_durata(time.monotonic() - avvio)⟧"
                    + (f": {self._etichetta(chiara)}" if chiara else f"⟦immagini.da_proporre|proposte=len(proposte)⟧"))
        if len(proposte) < 2 and not chiara:
            return None, []
        return chiara, proposte[:8]

    async def _trova_parti(self, scena, voci, request, utente, metadata, stato, extra=()) -> dict:
        """{indice: (x0, y0, x1, y1) da 0 a 1} delle parti da etichettare, dall'aiutante che vede le immagini (modello_vista); le parti
        che nel disegno non ci sono (null) mancano: la loro etichetta resta senza freccia. riquadri invece dei punti,
        e in coda (indici dopo le voci) i disegnini in più della composizione libera, nella stessa chiamata."""
        from PIL import Image

        modello = str(self.valves.modello_vista or "").strip()
        if not modello:
            return {}
        img = scena.convert("RGB")
        if max(img.size) > 1024:
            img.thumbnail((1024, 1024), Image.LANCZOS)
        uscita = io.BytesIO()
        img.save(uscita, format="PNG")
        elenco = "\n".join(f"{i}. {v}" for i, v in enumerate([v[0] for v in voci] + list(extra), 1))
        n = len(voci) + len(extra)
        contenuto = [
            {"type": "image_url", "image_url": {"url": "data:image/png;base64," + base64.b64encode(uscita.getvalue()).decode("ascii")}},
            {"type": "text", "text": (
                "For each numbered part, find it in this drawing and give a tight box around it. If there are several (pipes, gears, "
                "bottles), box only ONE, the clearest. The drawing may show a part in a fanciful shape: accept what could work as that "
                f"part. If nothing could, write null.\nParts:\n{elenco}\n\n"
                'Reply with a JSON list only, one entry per part, in the same order: [{"n": 1, "label": "part", "bbox_2d": [x1, y1, x2, '
                'y2]}, {"n": 2, "label": "part", "bbox_2d": null}]')},
        ]
        avvio = time.monotonic()
        await stato(f"⟦immagini.ricerca_delle_parti_da_etichettare|voci=len(voci)|modello=modello⟧")
        try:
            testo = await self._chiedi_aiutante(modello, contenuto, request, utente, metadata, 150 + 80 * n,
                                                max(120, float(self.valves.timeout_caricamento or 900)))
        except Exception as errore:
            await stato(f"⟦immagini.ricerca_delle_parti_non_riuscita|type=type(errore).__name__⟧")
            return {}
        letti = _punti_dal_testo(testo, n, riquadri=True)
        if not letti:   # nemmeno una parte: di solito è la risposta scritta male, si chiede ancora una volta
            print(f"⟦immagini.lettering_nessuna_parte_letta_da|modello=modello|testo=str(testo)[:300]!r⟧", flush=True)
            try:
                letti = _punti_dal_testo(await self._chiedi_aiutante(modello, contenuto, request, utente, metadata, 150 + 80 * n, 180, 0.4),
                                         n, riquadri=True)
            except Exception as errore:
                print(f"⟦immagini.lettering_seconda_ricerca_delle_parti|type=type(errore).__name__⟧", flush=True)
        punti, centri = {}, {}
        for i, r in sorted(letti.items()):   # stesso posto di un'altra parte: vale la prima
            c = ((r[0] + r[2]) / 2, (r[1] + r[3]) / 2)
            if all(abs(c[0] - q[0]) + abs(c[1] - q[1]) > 0.02 for q in centri.values()):
                punti[i], centri[i] = r, c
        trovate = sum(1 for i in punti if i <= len(voci))
        await stato(f"⟦immagini.parti_trovate_da_in_su|modello=modello|durata=_durata(time.monotonic() - avvio)|trovate=trovate|voci=len(voci)⟧"
                    + (f"⟦immagini.disegnini_in_piu_su|punti=len(punti) - trovate|extra=len(extra)⟧" if extra else ""))
        return punti

    async def _autore_progetto(self, messaggi, detto, request, utente, metadata, stato) -> tuple:
        """(autore con i suoi titoli, "scene" | "medallion" | "", donna) come l'ha scritto l'utente, dall'ultimo messaggio indietro finché si
        parla della stessa macchina. Se l'aiutante non risponde vale l'autore del modello di chat, con le sole parole che sono nel messaggio."""
        messaggi = [str(m) for m in messaggi if str(m or "").strip()]
        modello, figura = str(self.valves.modello_scelta or "").strip(), ""
        try:
            if not modello:
                raise ValueError("⟦immagini.nessun_aiutante⟧")
            await stato(f"⟦immagini.autore_della_macchina|modello=modello⟧")
            for n in range(len(messaggi), max(0, len(messaggi) - 6), -1):
                d = _json_risposta(await self._chiedi_aiutante(modello, _domanda_autore(messaggi[:n]), request, utente, metadata, 160, 60, 0))
                if not d:
                    raise ValueError("⟦immagini.risposta_senza_json⟧")
                figura = figura or str(d.get("figure") or "")
                if re.search(r"(?i)author|inventor|designer|maker", str(d.get("without") or "")):
                    return "", "", False
                autore = _autore_detto(d, messaggi[n - 1]) if str(d.get("role") or "author").startswith("author") else ""
                if autore or d.get("same") is not True:
                    return autore, figura, d.get("woman") is True
            return "", figura, False
        except Exception as errore:
            print(f"⟦immagini.lettering_autore_dal_modello_di|type=type(errore).__name__|errore=str(errore)[:200]⟧", flush=True)
            parole, testo = str(detto or "").split(), " ".join(messaggi)
            return next((x for x in (_autore_detto({"name": " ".join(parole[i:])}, testo) for i in range(len(parole))) if x), ""), figura, False

    async def _nome_macchina(self, titolo, voci, testo_utente, request, utente, metadata, stato, tono=None) -> str:
        """il titolo col nome della macchina inventato dall'aiutante (modello_scelta); se non riesce, il titolo com'era."""
        modello, (vecchio, _, sotto) = str(self.valves.modello_scelta or "").strip(), str(titolo or "").partition("|")
        if not modello:
            return titolo
        await stato(f"⟦immagini.nome_della_macchina|modello=modello⟧")
        domanda = (f"Request of the user: {testo_utente[-600:]}\nParts of the machine: {', '.join(v[1] for v in voci[:12])}\n\n"
                   f"{(tono or _tono([]))[0]}\nInvent a short proper name for this machine, as on its brand plate: 2-5 words, in the language of the parts, like "
                   f"«{"⟦immagini.la_sbucciatrice_fulminante_3000⟧" if tono and tono[1] else "⟦immagini.sbucciatrice_aurora_3000⟧"}». "
                   "Never «⟦!immagini.progetto_di⟧...», never just the object. Answer with the name only.")
        try:
            risposta = await self._chiedi_aiutante(modello, domanda, request, utente, metadata, 40, 60, 0.9)
        except Exception as errore:
            print(f"⟦immagini.lettering_nome_della_macchina_saltato|type=type(errore).__name__|errore=str(errore)[:200]⟧", flush=True)
            return titolo
        nome = " ".join(re.sub(r"[\"“”«»|*#]", "", (risposta.strip().splitlines() or [""])[0]).split()).strip(" .:")
        if not nome or len(nome) > 60 or len(nome.split()) > 7 or _titolo_generico(nome, testo_utente):
            return titolo
        return f"{nome} | {sotto.strip()}" if sotto.strip() else nome

    async def _note_progetto(self, titolo, voci, piano, request, utente, metadata, stato, tono=None) -> dict:
        """{"captions", "sections", "asides"} dall'aiutante (modello_scelta), nella lingua delle etichette; prima della scena e da
        solo (niente modelli in parallelo: qui è tutto su CPU). Risposta corta, pochi secondi. {} se non risponde."""
        modello = str(self.valves.modello_scelta or "").strip()
        if not modello:
            return {}
        avvio = time.monotonic()
        await stato(f"⟦immagini.sezioni_e_appunti_del_progetto|modello=modello⟧")
        extra = [x["cosa"] for x in (piano or {}).get("extras") or [] if x["cosa"]]
        testo, altra = _domanda_note(titolo, voci, extra, tono)
        try:
            risposta = await self._chiedi_aiutante(modello, testo, request, utente, metadata, 300, 90, 0.8)
        except Exception as errore:
            print(f"⟦immagini.lettering_note_del_progetto_saltate|type=type(errore).__name__|errore=str(errore)[:200]⟧", flush=True)
            await stato("⟦immagini.sezioni_e_appunti_saltati_l⟧")
            return {}
        await stato(f"⟦immagini.sezioni_e_appunti_pronti_in|durata=_durata(time.monotonic() - avvio)⟧")
        d = _json_risposta(risposta)
        pulito = lambda x, n: " ".join(re.sub(r"[\"“”«»|*]", "", str(x)).split())[:n].strip()
        # con etichette non inglesi, una nota che E4B ha scritto comunque in inglese si scarta (meglio senza che in un'altra lingua)
        inglese = lambda x: altra and len(str(x).split()) > 1 and not _non_inglese(str(x)) and bool(
            re.search(r"\b(?:the|and|for|with|may|of|to|your|is|are|be|not|only|this|warning|note|looks|rather|very|keep|use|do|don't|never|always)\b", str(x), re.I))
        sezioni = []
        for s in d.get("sections") or []:
            if isinstance(s, dict) and pulito(s.get("name") or "", 40) and not inglese(s.get("name")):
                parti = [int(x) for x in s.get("parts") or [] if str(x).isdigit() and 1 <= int(x) <= len(voci)]
                # un nome fatto solo con le parole delle etichette non dice niente («Quadrante Severo Campane Rimorso»)
                parole = re.findall(r"[^\W\d_]{4,}", pulito(s["name"], 40).lower())
                if len(parole) > 1 and set(parole) <= set(re.findall(r"[^\W\d_]{4,}", " ".join(v[1] for v in voci).lower())):
                    continue
                sezioni.append({"name": pulito(s["name"], 40), "parts": parti})
        return {"captions": [("" if inglese(x) else pulito(x, 60)) for x in d.get("captions") or []][:len(extra)],
                "sections": sezioni[:3], "asides": [pulito(x, 90) for x in d.get("asides") or [] if pulito(x, 90) and not inglese(x)][:3]}

    def _progetto(self, messaggi, style: str, __user__):
        """Lo stile del progetto. Nell'ordine: le valvole 📐 Stile dei progetti e 🖌 Stile, l'ultimo messaggio, lo stile scritto dal modello di chat se è in un messaggio dell'utente di
        prima («rifallo più grande»), il normale a colori (la finestra). Il modello di chat non decide mai lo stile.
        "inventa" se l'utente chiede uno stile inventato (_stile_progetto)."""
        def cerca(testo):
            t = self._piatto(testo)
            stile_menu, forma = self._esplicito(testo)   # «stile fumetto francese» è lo stile del menu Image, non il nostro fumetto
            for chiave, p in _PROGETTI.items():
                for parola in filter(None, p["parole"].split(" ; ")):
                    for m in re.finditer(r"(?<![a-z0-9])" + parola, t):
                        intera = (m.group(0) + t[m.end():].split(" ")[0]).strip()
                        if stile_menu and f" {intera} " in f" {forma} " and len(forma.split()) > len(intera.split()):
                            continue
                        if not self._NEGATO.search(t[: m.start()].strip()):
                            return chiave
            return ""

        pref = _valvola_utente(__user__, "progetto")
        if pref == _PROGETTO_INVENTA:
            return "inventa", True
        for chiave, p in _PROGETTI.items():
            if p["nome"] == pref:
                return chiave, True
        if self._stile_preferito(__user__):   # lo applica _modello_progetto
            return _PROGETTO_NORMALE, False
        if self._vuole_inventare(self._ultimo_messaggio(messaggi)):
            return "inventa", True
        chiave = cerca(self._ultimo_messaggio(messaggi))
        if not chiave and str(style or "").strip():
            chiesta = cerca(style)
            if chiesta and any(cerca(self._ultimo_messaggio([m])) == chiesta for m in messaggi or []):
                chiave = chiesta
        if chiave:
            return chiave, True
        return _PROGETTO_NORMALE, False   # anche con uno stile del menu Image scritto nel messaggio: lo applica _modello_progetto

    def _vuole_inventare(self, messaggio) -> bool:
        t = self._piatto(messaggio)
        return any(not self._NEGATO.search(t[: m.start()].strip()) for m in _INVENTA.finditer(t))

    async def _stile_progetto(self, chiave, titolo, voci, style, messaggi, request, user, metadata, event_call, event_emitter, chat_id, message_id):
        """la chiave di _PROGETTI da usare. Quella chiesta dall'utente; se no lo stile di prima (stesso messaggio, o «rifallo»);
        se no la finestra. "" = il disegno lo fa uno stile di Images: resta così."""
        if not chiave:
            return ""
        ultimo, chat = self._ultimo_messaggio(messaggi), str(chat_id or "")
        piatto = self._piatto(ultimo)
        prima = _STILI_CHAT.get(chat) if chat else None
        if prima and prima[1] not in _PROGETTI:
            prima = None
        chiesto = self._progetto(messaggi, style, user)[1]
        if prima and message_id and prima[0] == str(message_id) and (not chiesto or chiave == "inventa"):
            return prima[1]   # seconda chiamata nello stesso turno
        rifare = bool(prima and _RIFARE.search(piatto) and not _ALTRO_STILE.search(piatto))
        if chiave == "inventa":
            if rifare and not self._vuole_inventare(ultimo):   # inventa è la preferenza: «rifallo» tiene quello di prima
                chiave = prima[1]
            else:
                chiave = await self._inventa_stile(ultimo if self._vuole_inventare(ultimo) else "", titolo, voci, request, user, metadata, event_emitter)
        elif not chiesto:
            chiave = prima[1] if rifare else await self._chiedi_progetto(prima[1] if prima else "", titolo, voci, request, user, metadata,
                                                                         event_call, event_emitter, ultimo)
        if chat:
            _STILI_CHAT.pop(chat, None)
            _STILI_CHAT[chat] = (str(message_id or ""), chiave)
            while len(_STILI_CHAT) > 200:
                _STILI_CHAT.pop(next(iter(_STILI_CHAT)))
        return chiave

    async def _progetti_adatti(self, titolo, voci, messaggio, request, user, metadata, stato) -> list:
        """le 7 chiavi di _USI_PROGETTO più adatte, dall'aiutante modello_scelta, la migliore per prima; [] se non risponde."""
        modello = str(self.valves.modello_scelta or "").strip()
        if not modello:
            return []
        await stato(f"⟦immagini.scelta_degli_stili_adatti|modello=modello⟧")
        domanda = ("Pick the drawing styles that suit this labelled project best: its subject, its period, its mood. Styles (key | name: look, in ⟦!comuni.lingua_in_inglese⟧):\n"
                   + "\n".join(f"{k} | {_PROGETTI[k]['nome']}: {uso}" for k, uso in _USI_PROGETTO.items())
                   + f"\n\nUser's request: «{str(messaggio or '').strip()[:800]}»\nTitle: {str(titolo).replace('|', ',')[:120]}\nParts: {', '.join(v[1] for v in voci[:10])}\n\n"
                   'Seven different keys, best first, varied among them. Reply with JSON only: {"keys": ["...", "..."]}')
        try:
            d = _json_risposta(await self._chiedi_aiutante(modello, domanda, request, self._utente(user), metadata, 160, float(self.valves.tempo_scelta or 90)))
        except Exception as errore:
            print(f"⟦immagini.lettering_stili_adatti_non_scelti|type=type(errore).__name__⟧", flush=True)
            return []
        chiavi = [str(k).split("|")[0].strip().lower() for k in (d.get("keys") if isinstance(d.get("keys"), list) else [])]
        chiavi = [k for k in dict.fromkeys(chiavi) if k in _USI_PROGETTO][:7]
        return chiavi if len(chiavi) >= 3 else []

    async def _chiedi_progetto(self, prima, titolo, voci, request, user, metadata, event_call, event_emitter, messaggio="") -> str:
        """la finestra «In che stile?». La prima voce è quella segnata come consigliata da Open WebUI."""
        if event_call is None:   # senza browser (chiamate dall'API)
            return _PROGETTO_NORMALE
        stato, _ = self._emettitori(event_emitter)
        adatti = await self._progetti_adatti(titolo, voci, messaggio, request, user, metadata, stato)   # le voci più adatte, non tutte e 32
        altri = [k for k in (adatti or [_PROGETTO_NORMALE] + list(_USI_PROGETTO)) if k != prima]
        chiavi = list(dict.fromkeys(([prima] if prima else []) + altri + [_PROGETTO_NORMALE])) + ["inventa"]
        opzioni = [{"label": "✨ Custom", "description": "⟦immagini.una_descrizione_nuova_inventata_sul⟧"} if k == "inventa" else
                   {"label": _PROGETTI[k]["nome"], "description": _USI_PROGETTO.get(k, "⟦immagini.inventato_prima⟧")} for k in chiavi]
        await stato("⟦immagini.scegli_lo_stile_del_progetto⟧")
        try:
            risposta = await self._finestra(event_call, [{
                "id": "stile", "header": "✍️ Project style", "question": "Which style should I draw it in? Custom invents a new "
                "one; under «Other» you can name another style or describe it in your own words. (To skip this question, name a style in your message.)",
                "options": opzioni, "allow_other": True}])
        except Exception as errore:   # nessuna risposta: il disegno si fa lo stesso
            print(f"⟦immagini.lettering_finestra_dello_stile_senza|type=type(errore).__name__⟧", flush=True)
            return _PROGETTO_NORMALE
        if not isinstance(risposta, dict) or risposta.get("error"):
            return _PROGETTO_NORMALE
        if risposta.get("status") == "cancelled":   # la finestra scaduta la riapre _finestra, qui è solo Annulla
            raise _Annullata("⟦immagini.scelta_dello_stile_annullata⟧")
        a = (risposta.get("answers") or {}).get("stile") or {}
        scelta = ""
        if a.get("type") == "option":
            i = a.get("option_index")
            scelta = (chiavi[i] if isinstance(i, int) and 0 <= i < len(chiavi) else
                      next((k for k, o in zip(chiavi, opzioni) if o["label"] == a.get("label")), ""))
        parole = str(a.get("text") or "").strip()
        if parole and not scelta:
            t = self._piatto(parole)
            scelta = next((k for k, p in _PROGETTI.items() if self._piatto(p["nome"]) == t), "")
            if not scelta:   # «brevetto», «steampunk»: il nome breve di uno stile che non era fra le voci
                chiave, detto = self._progetto([{"role": "user", "content": parole}], "", None)
                scelta = chiave if detto and chiave in _PROGETTI and len(t.split()) <= 4 else ""
        if not scelta and not parole:
            raise _Annullata("⟦immagini.nessuno_stile_scelto⟧")
        return scelta if scelta and scelta != "inventa" else await self._inventa_stile(parole, titolo, voci, request, user, metadata, event_emitter)

    def _tag_stile(self, stile, alias) -> tuple:
        """(nome, descrizione, tag di lettering.json) dello stile del menu Image che ha fatto la scena."""
        conf = _config_lettering(self.valves.cartella_caratteri)
        nome = stile[0] if stile else (self._etichetta(alias) if _e_stile(alias) else "")
        piatto = self._piatto(nome)
        descr = " ".join(str((stile[3] if stile else "") or (self._prompt_per(alias) if nome else "")).split())
        voci = {self._piatto(k): x for k, x in (conf.get("stili") or {}).items()}
        dentro = [k for k in voci if piatto and f" {k} " in f" {piatto} "]
        return re.sub(r"^[^\w]+", "", nome), descr, voci.get(piatto) or (voci[max(dentro, key=len)] if dentro else [])

    @staticmethod
    def _tecnica(nome: str, descr: str) -> str:
        """la prima frase della descrizione dello stile («Flemish Renaissance oil painting on panel…»), o il nome: per il titolo."""
        inizio = re.split(r"[:;.]", str(descr or ""))[0].strip(" ,")
        if not 3 <= len(inizio.split()) <= 26 or re.search(r"[@_<>]", inizio) or _non_inglese(inizio):
            return re.sub(r"[\"“”«»]", "", str(nome or "")).strip()
        return inizio[0].lower() + inizio[1:] if inizio[1:2].islower() and inizio.split()[0] in ("Traditional", "Vintage", "Classic", "Old", "Modern") else inizio

    async def _vesti(self, stile, alias, chiave, titolo, aspetto, request, user, metadata, stato) -> dict:
        """caratteri e modo di fare il titolo, diversi ogni volta ma nello stile. I tag di lettering.json danno i candidati (caratteri, lettere e
        ornamenti dei titoli), se ne estraggono alcuni e l'aiutante sceglie i caratteri e inventa lettere e ornamento da quegli spunti. Se non risponde,
        si estrae fra gli stessi candidati. chiave = uno stile di Lettering; "" = uno del menu Image, che prende anche freccia e riquadro dal più vicino.
        {} = senza lettering.json: stile e caratteri predefiniti."""
        import random

        conf = _config_lettering(self.valves.cartella_caratteri)
        if not conf.get("caratteri"):
            return {}
        if chiave:
            st = _PROGETTI[chiave]
            nome, descr, tag, propri = st["nome"], st["scena"], st.get("tag") or [], [x.partition(":")[0] for x in st["caratteri"]]
            vicino, vestito = chiave, {}
        else:
            nome, descr, tag = self._tag_stile(stile, alias)
            tag, propri = tag or ["contemporaneo", "pulito"], ["", "", ""]
            vicino = max(_USI_PROGETTO, key=lambda k: _affini(conf, _PROGETTI[k]["tag"], tag))
            vestito = {"freccia": _PROGETTI[vicino]["freccia"], "riquadro": _PROGETTI[vicino]["riquadro"], "tecnica": self._tecnica(nome, descr)}
            if "oriente" in tag:   # nessuno stile dei progetti è orientale: frecce e riquadri a pennino, come le stampe
                vestito.update(freccia="penna", riquadro="sottile")
        lettere, ornamenti, fondo = _TITOLI.get(vicino) or _TITOLI[""]
        idee = _modi_titolo(conf, tag, vicino if chiave else "") or [(lettere, o) for o in ornamenti]
        usi = (("title_font", "titolo", propri[0]), ("label_font", "etichette", propri[1]), ("text_font", "testo", propri[2]))
        candidati = {campo: _candidati(conf, tag, uso, proprio) for campo, uso, proprio in usi}
        forma = _forma_titolo(conf, tag) if chiave != "blueprint" else ""
        vestito.update(tag=tag, lettere=(lettere if chiave else idee[0][0]) + (f", {forma}" if forma else ""), decorazioni=[random.choice(idee)[1]])
        modello, d, avvio = str(self.valves.modello_scelta or "").strip(), {}, time.monotonic()
        if modello:
            await stato(f"⟦immagini.caratteri_e_titolo_per_lo|nome=nome or "⟦immagini.della_scena⟧"|modello=modello⟧")
            elenco = lambda campo: "; ".join(f"{f} ({', '.join(conf['caratteri'][f]['tag'])})" for f in candidati[campo])
            scuro = "dark" in fondo or "deep" in fondo
            try:
                d = _json_risposta(await self._chiedi_aiutante(
                    modello, "You are the art director of an illustrated plate. Choose typefaces and invent the title lettering so that they truly belong to "
                    f"the style of the picture, but with a fresh combination each time.\nStyle: {nome}. {descr[:420]}\nStyle tags (Italian): {', '.join(tag)}\n"
                    + (f"Letters typical of this style: {lettere}. Keep their technique and their colors, vary the shape.\n" if chiave else "")
                    + (f"This time the letters are {forma}: say it in \"letters\".\n" if forma else "")
                    + f"Subject, only for the mood: {str(titolo).replace('|', ',')[:120]}\n\nEach font has its tags in brackets, in random order.\n"
                    f"Title fonts: {elenco('title_font')}\nLabel fonts: {elenco('label_font')}\nText fonts: {elenco('text_font')}\n\n"
                    "Ideas for the title, to pick from, mix or transform:\n" + "\n".join(f"- {x}; {y}" for x, y in idee) + "\n"
                    + '\nReply with JSON only: {"title_font": "", "label_font": "", "text_font": "", "letters": "10 to 18 words IN ENGLISH: shape and material of the '
                    "big title letters, made with the technique of this style and period, with "
                    + ("the colors named above" if chiave else "two or three named strong colors from it")
                    + (", bright enough for a very dark background" if chiave and scuro else ", never pale") + "; only the letters, no background" + '", "ornament": "8 to 16 words IN ENGLISH, a noun phrase like the ideas above: one frame, sign, '
                    'scene or ornament around the title that belongs to this style and period"}\nNo artist names, no quoted words, do not repeat the title.',
                    request, self._utente(user), metadata, 220, 60, 0.9))
            except Exception as errore:
                print(f"⟦immagini.lettering_caratteri_estratti_fra_quelli|type=type(errore).__name__|errore=str(errore)[:200]⟧", flush=True)
        if _carattere_chiesto(conf, aspetto):
            vestito["caratteri"] = _tre_caratteri(conf, tag, aspetto)
        else:
            vestito["caratteri"] = tuple(_con_peso(conf, d.get(campo) if d.get(campo) in candidati[campo] else candidati[campo][0], uso) for campo, uso, _ in usi)
        pulito = lambda x: re.sub(r"[\"“”«»|]", "", " ".join(str(d.get(x) or "").split())).strip(" .")
        if chiave != "blueprint" and 5 <= len(pulito("letters").split()) <= 34 and not _non_inglese(pulito("letters")):   # blueprint: solo linee bianche
            vestito["lettere"] = pulito("letters")
        if 4 <= len(pulito("ornament").split()) <= 30 and not _non_inglese(pulito("ornament")):
            vestito["decorazioni"] = [_con_ornamento(re.sub(r"(?i)^(?:with |(?:framed |the )?composition (?:(?:incorporating|featuring|with) )?|(?:the )?title (?:is )?\w+ (?=on|in|with|by|between|within|under|above|inside)|set (?=in|within|on))+", "", pulito("ornament")))]
        await stato(f"⟦immagini.caratteri_in|durata=_durata(time.monotonic() - avvio)⟧" + ", ".join(dict.fromkeys(x.partition(':')[0].replace('-Regular', '').replace('-VF', '') for x in vestito["caratteri"])))
        return vestito

    async def _inventa_stile(self, parole, titolo, voci, request, user, metadata, event_emitter) -> str:
        """uno stile nuovo scritto dall'aiutante e aggiunto a _PROGETTI; parole = come lo vuole l'utente ("" = libero). Se non
        riesce due volte, la tavola a colori."""
        import random

        stato, _ = self._emettitori(event_emitter)
        await stato("⟦immagini.invento_uno_stile⟧")
        basi, conf = [k for k in _USI_PROGETTO], _config_lettering(self.valves.cartella_caratteri)
        for _ in range(2):
            spunti = random.sample([x for x in _SPUNTI if x not in _INVENTATI_SPUNTI], 2)
            via = (f"The user describes it like this (any language, ignore what is not about the look): «{str(parole).strip()[:400]}». Follow it."
                   if parole else f"Start from this pair of techniques and make something coherent of them: {spunti[0]}; {spunti[1]}.")
            try:
                testo = await self._chiedi_aiutante(
                    str(self.valves.modello_scelta or self.valves.modello_verifica or ""),
                    f"Invent an original illustration style for a picture of a machine or project. {via}\nReply with JSON only:\n"
                    '{"name": "2 to 4 words in ⟦!comuni.lingua_in_inglese⟧, catchy", "look": "30 to 45 words IN ENGLISH: technique, materials, outlines, shading and '
                    'three or four named colors", "letters": "8 to 14 words IN ENGLISH: how big title letters look in the same technique and colors", '
                    '"tags": ["4 or 5 words copied from the tag list, for period, technique and mood"], "closest": "one key from the list"}\n'
                    "Describe only the look: no objects, no subject, no text or labels, no background.\nTag list (Italian): " + ", ".join(conf.get("peso") or []) + "\nKeys for closest:\n"
                    + "\n".join(f"{k}: {_PROGETTI[k]['scena'].split(':')[0]}" for k in basi)
                    + f"\n\nSubject, only to fit the mood: {str(titolo).replace('|', ',')[:160]}", request, self._utente(user), metadata, 300, 120, 0.9)
            except Exception as errore:
                print(f"⟦immagini.lettering_stile_non_inventato|type=type(errore).__name__|errore=str(errore)[:200]⟧", flush=True)
                continue
            d = _json_risposta(testo)
            pulito = lambda x: " ".join(re.sub(r"[\"“”«»|]", "", str(d.get(x) or "")).split())
            nome, look, lettere = pulito("name")[:40].strip(" ."), pulito("look").strip(" ."), pulito("letters").strip(" .")
            if not nome or not 12 <= len(look.split()) <= 80 or _non_inglese(look):
                continue
            base = d.get("closest") if d.get("closest") in basi else _PROGETTO_NORMALE
            fondo, chiave = _TITOLI[base][2], "inventato " + self._piatto(nome)
            _PROGETTI[chiave] = {**_PROGETTI[base], "nome": nome, "scena": f"{look}. Background: {fondo}.",
                                 "parole": re.escape(self._piatto(nome)) if len(self._piatto(nome).split()) > 1 else ""}
            _TITOLI[chiave] = (lettere if 4 <= len(lettere.split()) <= 30 and not _non_inglese(lettere) else _TITOLI[base][0], _TITOLI[""][1], fondo)
            tag = [x for x in dict.fromkeys(str(y).strip().lower() for y in (d.get("tags") if isinstance(d.get("tags"), list) else [])) if x in (conf.get("peso") or {})][:5]
            if len(tag) >= 2:   # caratteri per tag, non più quelli dello stile più vicino
                _PROGETTI[chiave].update(tag=tag, caratteri=_tre_caratteri(conf, tag))
            if chiave in _INVENTATI:
                _INVENTATI.remove(chiave)
            _INVENTATI.append(chiave)
            while len(_INVENTATI) > 20:
                vecchia = _INVENTATI.pop(0)
                _PROGETTI.pop(vecchia, None), _TITOLI.pop(vecchia, None)
            if not parole:
                _INVENTATI_SPUNTI.extend(spunti)
                del _INVENTATI_SPUNTI[:-24]
            await stato(f"⟦immagini.stile_inventato|nome=nome|look=look⟧")
            return chiave
        await stato("⟦immagini.stile_non_inventato_uso_tavola⟧")
        return _PROGETTO_NORMALE

    async def _modello_progetto(self, model, style, messaggi, __user__, event_call, event_emitter, chat_id, message_id, metadata, request):
        """(alias, stile di Images o None, nota, chiave del progetto o "" se il disegno lo fa uno stile di Images). Senza
        modello né stile nominati si va diretti: modello_progetti e stile «progetto» (che poi _stile_progetto chiede)."""
        ultimo = self._ultimo_messaggio(messaggi)
        chiave, chiesto = self._progetto(messaggi, style, __user__)
        menu = self._modello_chiesto(metadata)
        del_menu = self._stile_del_messaggio(ultimo, style)
        senza = {**__user__, "valves": {}} if isinstance(__user__, dict) else None   # che cosa direbbe il messaggio senza le valvole
        scritta, detta = self._progetto(messaggi, style, senza)
        valvola = _valvola_utente(__user__, "progetto") if chiesto else (self._stile_preferito(__user__) or [""])[0]
        valvola = valvola if not chiesto or valvola in {p["nome"] for p in _PROGETTI.values()} | {_PROGETTO_INVENTA} else ""
        altro = _PROGETTI[scritta]["nome"] if detta and scritta in _PROGETTI else (del_menu or [""])[0]
        if valvola and altro and (chiesto or detta) and self._piatto(valvola) != self._piatto(altro):   # se no lo dice _scegli_modello
            stato, _ = self._emettitori(event_emitter)
            await stato(f"⟦immagini.vale_lo_stile_scelto_nelle|valvola=valvola|altro=altro⟧")
        if menu and (chiesto or not (del_menu or self._stile_preferito(__user__))):
            return menu, None, "", "" if _e_stile(menu) else chiave
        nominati, _ = await self._nominati(model, ultimo)
        if chiesto and nominati:
            alias = nominati[0] if len(nominati) == 1 else await self._chiedi_modello(
                event_call, event_emitter, "Your message fits more than one image model. Which one?", nominati, "🎨 Image model")
            alias = await self._flux_o_fibo(__user__, alias)   # la preferenza 🎀 su Fibo vince su «con FLUX»
            return alias, None, f"⟦immagini.modello_chiesto_nel_messaggio|etichetta=self._etichetta(alias)⟧", "" if _e_stile(alias) else chiave
        if not chiesto and (menu or nominati or del_menu or self._esplicito(ultimo)[1] or self._stile_preferito(__user__)):
            alias, stile, nota = await self._scegli(model, style, ultimo, __user__, event_call, event_emitter, chat_id, message_id,
                                                    metadata, request)
            if alias is None:   # solo il nome dello stile: la sua voce del menu
                stile = self._stile_per_nome(stile)
                alias, stile = stile[1], None
            return alias, stile, nota, "" if stile or _e_stile(alias) else chiave
        return await self._alias_scritte(self.valves.modello_progetti), None, "", chiave

    async def _didascalie(self, titolo, prompt, labels, note_box, image_url, size, style, model, __request__, __user__,
                          __event_emitter__, __event_call__, __chat_id__, __message_id__, __metadata__, __messages__, semplice=False, aspetto="") -> str:
        """image_with_text con labels: scena senza scritte, parti trovate dall'aiutante, poi etichette con spiegazione, frecce, nota e
        titolo nei margini con lo stile del progetto."""
        v = self.valves
        stato, mostra_file = self._emettitori(__event_emitter__)
        inizio = time.monotonic()
        voci = [(" ".join(str(x[0]).replace("_", " ").split()), *x[1:]) for x in _righe_didascalie(labels)]   # «scent_sprayer»
        doppie = _doppioni(voci)   # le etichette ripetute si tolgono qui, senza richiamare il modello di chat
        if doppie and len(voci) - len(doppie) >= 2:
            voci = [x for i, x in enumerate(voci) if i not in doppie]
        # tutti i difetti in un rimando solo: a uno a uno, al terzo giro il modello di chat ha
        # scritto la chiamata come testo in chat e il disegno non è partito, dopo 10 minuti
        messaggi_utente = [self._ultimo_messaggio([m]) for m in __messages__ or [] if (m or {}).get("role") == "user"]
        testo_utente = " ".join(messaggi_utente)
        tono = _tono(messaggi_utente)
        if note_box and not _vuole_riquadro(messaggi_utente[-1] if messaggi_utente else ""):
            note_box = ""
        progetto = bool(_CHIEDE_PROGETTO.search(testo_utente))
        straniero = bool(str(prompt or "").strip() and _non_inglese(prompt))
        difetti = _difetti_didascalie(voci, "" if straniero else prompt)
        # nei progetti il titolo è il nome della macchina, il sottotitolo l'autore nominato dall'utente
        nome, _, detto = (x.strip() for x in str(titolo or "").partition("|"))
        autore, figura, donna = await self._autore_progetto(
            messaggi_utente, detto, __request__, self._utente(__user__), __metadata__, stato) if progetto else ("", "", False)
        if progetto:
            titolo = f"{nome} | {autore}" if autore else nome
            if autore and detto and detto != autore:   # lo stesso autore nelle etichette e nella nota
                voci = [(x[0], *(str(y).replace(detto, autore) for y in x[1:])) for x in voci]
                note_box = str(note_box or "").replace(detto, autore)
        senza_nome = progetto and _titolo_generico(titolo, testo_utente)
        rimandata = bool(__message_id__) and str(__message_id__) in _RIMANDATE
        if (straniero or difetti) and not rimandata:   # il nome che manca lo inventa l'aiutante, più sotto
            if __message_id__:
                _RIMANDATE[:] = _RIMANDATE[-50:] + [str(__message_id__)]
            errori, come, cosa = [], [], []
            if straniero:
                cosa.append("⟦immagini.scena_in_inglese⟧"); errori.append("the prompt is not in English")
                come.append("prompt: translate it into English yourself (labels, note and text stay in the user's language).")
            if difetti:
                cosa.append("⟦immagini.etichette_da_rivedere⟧"); errori.append(f"labels are not in the right form ({difetti})")
                come.append("labels: the same number of lines as before (2-20), each one "
                "'english part | name | explanation' (or 'english part | name |' for a short one), for example 'hand crank | ⟦!immagini.esempio_manovella⟧.' The part is a real object anyone recognizes, in English (funnel, gear, piston), never an "
                "invented device; name (2-5 words) and explanation (10-20 words) in the user's language. prompt describes those same parts in English, each with its place, shape and colour, without the words labels or text.")
            if senza_nome:
                cosa.append("⟦immagini.nome_della_macchina_2⟧"); errori.append("text must be the machine's own name")
                come.append("text: the user gave no name, so invent a short proper name for this machine (2-5 words, in the user's language and tone, "
                "e.g. «⟦!immagini.sbucciatrice_aurora_3000⟧»), never «⟦!immagini.progetto_di⟧...» nor just the object. After | only an inventor the "
                "user named, otherwise nothing.")
            await stato(f"⟦immagini.da_rivedere_lo_chiedo_una|join=', '.join(cosa)⟧", finito=True)
            return json.dumps({
                "error": "; ".join(errori) + ": nothing was made.",
                "instructions": "Call image_with_text again now with a real tool call, without asking or telling the user, with the other arguments unchanged. " + " ".join(come),
            }, ensure_ascii=False)
        if senza_nome:   # il nome che manca lo inventa l'aiutante, in pochi secondi
            titolo = await self._nome_macchina(titolo, voci, testo_utente, __request__, self._utente(__user__), __metadata__, stato, tono)
        note, alias_scena, aggiunte, vestito = [], "", {}, {}
        # impaginazione libera: composizione della scena scelta qui; le note dell'aiutante prima della scena, mai insieme
        # a un altro modello (solo CPU: due modelli insieme si rallentano a vicenda)
        libera = str(v.impaginazione or "libera").strip().lower() != "margini"
        if str(prompt or "").strip():   # lo stile lo mette lo strumento
            prompt = self._scena(str(prompt), __messages__, True)
        piano = _piano_progetto(voci, _figura_inventore(autore, figura, donna, prompt), _posto_titolo(messaggi_utente),
                                _dettaglio_chiesto(messaggi_utente[-1] if messaggi_utente else "", voci)) if libera and str(prompt or "").strip() else {}
        try:
            utente = self._utente(__user__)
            if str(prompt or "").strip():
                try:
                    alias, stile, nota, chiave = await self._modello_progetto(
                        model, style, __messages__, __user__, __event_call__, __event_emitter__, __chat_id__, __message_id__, __metadata__,
                        __request__)
                    chiave = await self._stile_progetto(chiave, titolo, voci, style, __messages__, __request__, __user__, __metadata__,
                                                        __event_call__, __event_emitter__, __chat_id__, __message_id__)
                except _Annullata as errore:
                    await stato(f"⟦immagini.immagine_non_creata|errore=errore⟧", finito=True)
                    return json.dumps({"status": "cancelled", "message": f"No image was made: {errore}. Tell the user in one short "
                                       "sentence, in their language; do not call again unless they ask."}, ensure_ascii=False)
                if chiave:
                    await stato(f"⟦immagini.progetto_in_stile_con|progetti=_PROGETTI[chiave]['nome']|etichetta=self._etichetta(alias)⟧")
                vestito = await self._vesti(stile, alias, chiave, titolo, aspetto, __request__, __user__, __metadata__, stato)
                if libera and voci:
                    aggiunte = await self._note_progetto(titolo, voci, piano, __request__, utente, __metadata__, stato, tono)
                raccolta = {}
                risposta = await self._crea(
                    False, _prompt_progetto(prompt, voci, chiave, piano), size, None, __request__, __user__, __event_emitter__, __chat_id__,
                    __message_id__, __metadata__, size, size, "", None, alias, nota, stile, raccogli=raccolta, titolo="⟦immagini.scena_titolo⟧",
                )
                if "png" not in raccolta:
                    return risposta
                scena = await asyncio.to_thread(_apri_immagine, raccolta["png"])
                alias_scena = raccolta["alias"]
                if raccolta.get("nota"):
                    note.append(raccolta["nota"])
            else:
                chiave = self._progetto(__messages__, style, __user__)[0]   # disegno già in chat: si chiede solo se c'è da inventare
                if chiave == "inventa":
                    chiave = await self._stile_progetto(chiave, titolo, voci, style, __messages__, __request__, __user__, __metadata__,
                                                        __event_call__, __event_emitter__, __chat_id__, __message_id__)
                sorgenti, nota_immagini = await self._immagini_di_partenza(
                    [image_url] if str(image_url or "").strip() else [], __request__, utente, __metadata__, __chat_id__,
                    __message_id__, 1, "⟦immagini.verbo_etichettarla⟧",
                )
                scena, vestito = sorgenti[0], await self._vesti(None, "", chiave, titolo, aspetto, __request__, __user__, __metadata__, stato)
                if nota_immagini:
                    note.append(nota_immagini)
                if libera and voci:
                    aggiunte = await self._note_progetto(titolo, voci, piano, __request__, utente, __metadata__, stato, tono)
            extra = [x["cosa"] for x in piano.get("extras") or [] if x["cosa"]]   # vuoto = l'inventore, senza etichetta
            riquadri = await self._trova_parti(scena, voci, __request__, utente, __metadata__, stato, extra) if voci else {}
            disegnato, come_titolo = None, ""
            if titolo and not semplice and str(v.modello_titolo or "").strip():
                disegnato, come_titolo = await self._titolo_disegnato(titolo, voci, chiave, self._ultimo_messaggio(__messages__), stato, __request__, __user__,
                                                                      __event_emitter__, __metadata__, vestito, await asyncio.to_thread(_bordo_scuro, scena))
            finale = None
            if libera:
                # i disegnini in più trovati e con la loro didascalia diventano etichette senza spiegazione
                tutte, box = list(voci), {i: r for i, r in riquadri.items() if i <= len(voci)}
                for k, didascalia in enumerate(aggiunte.get("captions") or []):
                    if didascalia and (len(voci) + k + 1) in riquadri and len(tutte) < 20:   # al massimo 20 in tutto
                        tutte.append((extra[k], didascalia, ""))
                        box[len(tutte)] = riquadri[len(voci) + k + 1]
                piano_completo = {**piano, "sections": aggiunte.get("sections") or [], "asides": aggiunte.get("asides") or []}
                try:
                    finale, indicate = await asyncio.to_thread(
                        _componi_libero, scena, tutte, box, chiave, titolo, str(note_box or ""), v.cartella_caratteri, piano_completo, disegnato, None, vestito)
                except Exception as errore:
                    print(f"⟦immagini.lettering_impaginazione_libera_non_riusc|type=type(errore).__name__|errore=str(errore)[:300]⟧", flush=True)
                    finale = None
                if finale is None:
                    note.append("free layout found no room, labels in the side margins")
            if finale is None:
                punti = {i: ((r[0] + r[2]) / 2, (r[1] + r[3]) / 2) for i, r in riquadri.items() if i <= len(voci)}
                finale, indicate = await asyncio.to_thread(
                    _componi_progetto, scena, voci, punti, chiave, titolo, str(note_box or ""), v.cartella_caratteri,
                    float(v.margine_didascalie or 0), disegnato, vestito)
                libera = False
            png, larghezza, altezza = await asyncio.to_thread(_png, finale)
            corpo = {"prompt": f"{str(prompt or '').strip()} | title: \"{titolo}\" | labels: {len(voci)}".strip(" |"),
                     "width": larghezza, "height": altezza}
            immagini, files = await self._salva(__request__, utente, png, corpo, alias_scena or "lettering", __chat_id__, __message_id__)
            await mostra_file(files)
            totale = time.monotonic() - inizio
            nome = _PROGETTI[chiave]["nome"] if chiave else "⟦immagini.stile_di_images⟧"
            senza = len(voci) - sum(1 for i in riquadri if i <= len(voci))
            await stato(f"⟦immagini.progetto_pronto_in|durata=_durata(totale)⟧"
                        + (f"⟦immagini.scena|etichetta=self._etichetta(alias_scena)⟧" + " · " if alias_scena else "") + (f"{come_titolo} · " if come_titolo else "")
                        + f"{nome} · " + ("⟦immagini.impaginazione_libera⟧" if libera else "⟦immagini.etichette_nei_margini⟧") + " · " + f"⟦immagini.etichette|voci=len(voci)⟧"
                        + (f"⟦immagini.senza_freccia_parte_non_trovata|senza=senza⟧" if senza else "") + _riga_valvole(), finito=True)
            return json.dumps({
                "status": "success",
                "message": "The labelled image is already visible in chat, with every label and explanation" + (" and the note" if note_box else "") + " written in it. Request "
                "complete: do not call again unless the user asks. Reply with ONE short sentence: do not repeat or add explanations, no "
                "lists, no links or markdown images.",
                "images": immagini,
                **({"title": str(titolo).partition("|")[0].strip()} if str(titolo or "").strip() else {}),
                **({"author": autore + " (write it exactly like this if you name them)"} if autore else {}),
                "style": nome,
                "size": f"{larghezza}x{altezza}",
                **({"draft": _NOTA_BOZZA} if _BOZZA.get() else {}), **_nota_valvole(),
                **({"notes": "; ".join(note) + ". Tell the user briefly."} if note else {}),
                "times_seconds": {"total": round(totale, 1)},
            }, ensure_ascii=False)
        except ErroreImmagine as errore:
            messaggio = str(errore)
        except asyncio.CancelledError:
            await stato(f"⟦immagini.progetto_interrotto_dopo|durata=_durata(time.monotonic() - inizio)⟧", finito=True)
            raise
        except Exception as errore:
            messaggio = f"⟦immagini.errore_imprevisto|type=type(errore).__name__|errore=errore⟧"
        await stato(f"⟦immagini.progetto_non_fatto|messaggio=messaggio⟧", finito=True)
        return json.dumps({"error": messaggio, "instructions": "Tell the user in their language; do not retry on your own."}, ensure_ascii=False)

    async def _idea_titolo(self, titolo, messaggio, parti, request, user, metadata, tecnica: str = "", giocoso: bool = True) -> str:
        """l'aspetto del titolo inventato dall'aiutante (non dal modello di chat), in inglese; "" se non risponde."""
        try:
            testo = await self._chiedi_aiutante(
                self.valves.modello_scelta,
                ("Invent an original, playful look for the lettering of an illustrated title. Say what the letters are made of and what small "
                 "funny thing happens above, below or at the ends of them, never in front of a letter, tied to this subject." if giocoso else
                 "Design the ornament of an illustrated title the way a master of that tradition would really have done it: which small scene, figures or "
                 "ornaments of that period surround the big letters, tied to this subject. No jokes, no toys, no gnomes, no "
                 "cartoon characters, nothing modern.") + " One sentence IN ENGLISH, 20 to 30 words. Do not name colors, "
                "art styles or a background, do not quote or repeat the title."
                + (f" It must belong to the world of letters like these: {tecnica}." if tecnica else "") + "\n\n"
                f"Title: {titolo}\nUser's request: {str(messaggio or '').strip()[:600]}\nObjects in the picture: {', '.join(parti[:8])}",
                request, self._utente(user), metadata, 90, 20, 0.9)
        except Exception as errore:
            print(f"⟦immagini.lettering_idea_del_titolo_saltata|type=type(errore).__name__|errore=str(errore)[:200]⟧", flush=True)
            return ""
        return " ".join(testo.split())

    async def _titolo_disegnato(self, titolo, voci, chiave, messaggio, stato, __request__, __user__, __event_emitter__, __metadata__,
                               vestito=None, scura=False):
        """(titolo disegnato senza fondo o None, parole per la riga finale). L'aiutante (modello_verifica) lo rilegge: se è
        sbagliato, o il disegno non riesce, si rifà una volta sola e vale la versione letta meglio; None = carattere. L'autore è nel
        disegno solo la prima volta e se è corto: nel rifacimento lo scrive il programma, e non può uscire storpiato."""
        import os

        nome, _, sotto = (x.strip() for x in str(titolo).partition("|"))
        modelli = [x.strip() for x in str(self.valves.modello_titolo or "").split(",") if x.strip()]
        if not nome or not modelli:
            return None, ""
        parti, utente = [x[0] for x in voci], self._utente(__user__)
        tag = ((vestito or {}) if not chiave else _PROGETTI[chiave]).get("tag")
        maniera, idea = _diverso("maniera", _maniere_titolo(tag)), ""
        if maniera == "idea":
            idea = await self._idea_titolo(nome, messaggio, parti, __request__, __user__, __metadata__,
                                           " · ".join(x for x in ((vestito or {}).get("tecnica"), (vestito or {}).get("lettere")) if x) or _TITOLI[chiave][0],
                                           _giocoso(tag) or (not tag and _tono([messaggio])[1]))   # senza tag è giocoso solo se lo chiede l'utente
        versioni = []   # (somiglianza, ritaglio, immagine, alias)
        file, _, peso = ((vestito or {}).get("caratteri") or _PROGETTI[chiave or _PROGETTO_NORMALE]["caratteri"])[2].partition(":")
        percorso = os.path.join(str(self.valves.cartella_caratteri or ""), file + ".ttf")
        if not os.path.isfile(percorso):
            percorso, peso = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", ""
        for i in range(2):
            disegnata = sotto if i == 0 and len(sotto) <= 40 else ""
            attesa = f"{nome} {disegnata}".strip()
            alias = await self._alias_scritte(modelli[min(i, len(modelli) - 1)])
            raccolta = {}
            await self._crea(
                False, _prompt_titolo(chiave, nome, disegnata, parti, idea=idea, maniera=maniera, vestito=vestito, scura=scura), "1280x400" if len(nome) > 34 else "1280x320", None,
                __request__, __user__, __event_emitter__, None, None, __metadata__, scelta=alias, raccogli=raccolta,
                titolo="⟦immagini.titolo⟧" if i == 0 else "⟦immagini.titolo_di_nuovo⟧")
            ritaglio = None
            if "png" in raccolta:
                im = await asyncio.to_thread(_apri_immagine, raccolta["png"])
                ritaglio = await asyncio.to_thread(_ritaglia_titolo, im)
                if ritaglio is None:   # riempie tutto: va bene se è una targa con la cornice, o se è già il secondo tentativo
                    targa, cornice = await asyncio.to_thread(_targa_titolo, im)
                    ritaglio = targa if cornice or i else None
            if ritaglio is None:
                await stato("⟦immagini.titolo_non_riuscito⟧" + ("⟦immagini.lo_rifaccio⟧" if i == 0 else ""))
                continue
            giusta, letta = await self._verifica_scritta(im, attesa, __request__, utente, __metadata__, stato)
            if giusta is False and disegnata and _scritta_giusta(nome, letta)[0] and _riga_piccola_giusta(disegnata, letta):
                giusta = True   # il titolo è giusto; la riga piccola con l'inventore la rilegge male anche quando è giusta
                await stato("⟦immagini.titolo_giusto_la_riga_con⟧")
            if sotto and not disegnata:
                ritaglio = await asyncio.to_thread(_con_autore, ritaglio, sotto, percorso, int(peso) if peso.isdigit() else None, bool(scura))
            if giusta is None or giusta:   # giusto, o nessuno può controllare: va bene questo
                return ritaglio, f"⟦immagini.titolo_2|etichetta=self._etichetta(alias)⟧" + ("⟦immagini.titolo_rifatto⟧" if i else "")
            # un autore disegnato male pesa più di una lettera sbagliata nel titolo
            versioni.append((_scritta_giusta(nome, letta)[1] - (0.5 if disegnata and not _riga_piccola_giusta(disegnata, letta) else 0), ritaglio, im, alias))
        if not versioni:
            await stato("⟦immagini.titolo_non_riuscito_uso_il⟧")
            return None, "⟦immagini.titolo_con_il_carattere⟧"
        scelta = 0
        if len(versioni) == 2:
            a, b = versioni[0][0], versioni[1][0]
            scelta = (1 if b > a else 0) if a != b else await self._titolo_migliore(versioni, nome, __request__, utente, __metadata__)
        return versioni[scelta][1], f"⟦immagini.titolo_da_controllare|etichetta=self._etichetta(versioni[scelta][3])⟧"

    async def _aspetto_scritta(self, scena, chiara: bool, request, user, metadata) -> str:
        """come deve essere la scritta, deciso dall'aiutante che guarda la scena; "" se non risponde."""
        uscita = io.BytesIO()
        im = scena.convert("RGB")
        im.thumbnail((640, 640))
        im.save(uscita, format="PNG")
        try:
            testo = await self._chiedi_aiutante(
                self.valves.modello_verifica,
                [{"type": "image_url", "image_url": {"url": "data:image/png;base64," + base64.b64encode(uscita.getvalue()).decode("ascii")}},
                 {"type": "text", "text": "Words will be added to this picture. Say how their letters should look so that they belong to it: letter shape, "
                                          f"one or two {'dark or saturated' if chiara else 'light or bright'} colors taken from the picture, outline or shadow, technique. "
                                          "One phrase IN ENGLISH, 10 to 20 words, only about the letters: no objects, no background, no quoted words."}],
                request, self._utente(user), metadata, 70, 30)
        except Exception as errore:
            print(f"⟦immagini.lettering_aspetto_della_scritta_saltato|type=type(errore).__name__|errore=str(errore)[:200]⟧", flush=True)
            return ""
        testo = re.sub(r"[“”«»\"']", "", " ".join(testo.split()))[:260].strip(" .")
        return "" if _non_inglese(testo) else testo

    async def _scritta_appoggiata(self, scena, scritta, placement, lettering, metodo, stato, __request__, __user__, __event_emitter__, __metadata__):
        """(immagine o None, testo letto, modello, giusta, tentativi). La scritta disegnata a parte da modello_titolo su fondo unito,
        riletta, ritagliata e appoggiata sulla scena; due tentativi, poi None = carattere tipografico (con method "ai" la migliore)."""
        import numpy as np

        modelli = [x.strip() for x in str(self.valves.modello_titolo or "").split(",") if x.strip()]
        if not modelli:
            return None, "", "", None, 0
        chiave, utente = _posizione_semplice(placement) or "top", self._utente(__user__)
        w, h = scena.size
        x0, y0, x1, y1 = _RIQUADRI_SCRITTA[chiave]
        zona = np.asarray(scena.convert("L").crop((int(x0 * w), int(y0 * h), int(x1 * w), int(y1 * h))))
        chiara = float(np.median(zona)) > 120
        aspetto = " ".join(str(lettering or "").split()) or await self._aspetto_scritta(scena, chiara, __request__, __user__, __metadata__)
        testo = " ".join(str(scritta).replace('"', "'").split())
        di_lato = chiave in ("left", "right")
        righe = ("stacked on short lines, centered" if di_lato and " " in testo else "on two lines" if len(testo) > 26 else "on one line")
        dimensione = "768x640" if di_lato else "1280x448" if len(testo) > 26 else "1280x320"
        prompt = (f"Lettering design: {aspetto or 'bold, well-designed display letters'}. The large text {righe} reads exactly \"{testo}\". Every letter and "
                  f"accent is correct and easy to read. Complete and centered, with empty space on every side, isolated on a plain flat "
                  f"{'white' if chiara else 'very dark navy'} background. Only the letters: no frame, no objects, no other words.")
        versioni = []   # (somiglianza, ritaglio, letta, alias)
        for i in range(2):
            alias = await self._alias_scritte(modelli[min(i, len(modelli) - 1)])
            raccolta = {}
            await self._crea(False, prompt, dimensione, None, __request__, __user__, __event_emitter__, None, None, __metadata__, scelta=alias,
                             raccogli=raccolta, titolo="⟦immagini.scritta_3⟧" if i == 0 else "⟦immagini.scritta_di_nuovo⟧")
            ritaglio = None
            if "png" in raccolta:
                im = await asyncio.to_thread(_apri_immagine, raccolta["png"])
                ritaglio = await asyncio.to_thread(_ritaglia_titolo, im)
            if ritaglio is None:
                await stato("⟦immagini.scritta_non_riuscita⟧" + ("⟦immagini.la_rifaccio⟧" if i == 0 else ""))
                continue
            giusta, letta = await self._verifica_scritta(im, testo, __request__, utente, __metadata__, stato)
            if giusta is None or giusta:
                return await asyncio.to_thread(_appoggia_scritta, scena, ritaglio, placement), letta, alias, giusta, i + 1
            versioni.append((_scritta_giusta(testo, letta)[1], ritaglio, letta, alias))
        if not versioni or metodo != "ai":
            return None, "", "", None, 2
        _, ritaglio, letta, alias = max(versioni, key=lambda x: x[0])
        return await asyncio.to_thread(_appoggia_scritta, scena, ritaglio, placement), letta, alias, False, 2

    async def _titolo_migliore(self, versioni, attesa, request, utente, metadata) -> int:
        """0 o 1, la versione del titolo che l'aiutante preferisce guardandole (solo a pari lettura); 0 se non risponde."""
        def allegato(im):
            uscita = io.BytesIO()
            im.convert("RGB").save(uscita, format="PNG")
            return {"type": "image_url", "image_url": {"url": "data:image/png;base64," + base64.b64encode(uscita.getvalue()).decode("ascii")}}
        try:
            testo = await self._chiedi_aiutante(
                self.valves.modello_verifica,
                [{"type": "text", "text": "Image 1:"}, allegato(versioni[0][2]), {"type": "text", "text": "Image 2:"}, allegato(versioni[1][2]),
                 {"type": "text", "text": f'Both images are meant to show exactly this title: "{attesa}". Which one spells it better and is more '
                                          "beautiful? Reply with the number only: 1 or 2."}], request, utente, metadata, 8, 60)
        except Exception as errore:
            print(f"⟦immagini.lettering_scelta_del_titolo_saltata|type=type(errore).__name__|errore=str(errore)[:200]⟧", flush=True)
            return 0
        return 1 if testo.strip()[:1] == "2" else 0

    async def _alias_scritte(self, voce: str) -> str:
        """una voce di modelli_scritte («Ideogram 4.6») come nome del menu Image, che è anche un alias di llama-swap
        e porta le LoRA e le parole della voce (lora_modelli e prompt_modelli si abbinano al nome); se no la voce com'è."""
        cercata = str(voce or "").strip().lower()
        nomi = [m for m in await self._nomi_del_menu() if not _e_stile(m)]
        for uguale in (True, False):
            for m in nomi:
                etichetta = self._etichetta(m).split(" ", 1)[-1].lower()
                if (etichetta == cercata) if uguale else (cercata in etichetta):
                    return m
        return str(voce or "").strip()

    @staticmethod
    def _prompt_scritta(scritta: str, posizione: str, aspetto: str) -> str:
        """Il prompt della modifica che aggiunge le parole."""
        testo = " ".join(str(scritta).replace('"', "'").split())
        aspetto = str(aspetto or "").strip()
        stile = f"⟦immagini.in_lettering|aspetto=aspetto⟧" if aspetto else "in clear, bold, well-designed lettering that suits the image"
        return (f'Add the text "{testo}" {_frase_posizione(posizione)}, {stile}. The text reads exactly "{testo}", every letter '
                "and accent spelled correctly, and no other words. Keep everything else in the image exactly the same.")

    async def _verifica_scritta(self, immagine, attesa: str, request, utente, metadata, stato):
        """(giusta: True/False, o None se non si può verificare; testo letto). Il modello di modello_verifica rilegge
        l'immagine senza sapere che cosa c'è scritto, così non «corregge» le lettere sbagliate."""
        modello = str(self.valves.modello_verifica or "").strip()
        if not modello or _BOZZA.get():   # una bozza non si rilegge
            return None, ""
        from PIL import Image

        try:
            base, chiave, _, _ = await self._risolvi_modello(request, utente, metadata)
        except ErroreImmagine:
            return None, ""
        img = immagine.convert("RGB")
        if max(img.size) > 1280:
            img.thumbnail((1280, 1280), Image.LANCZOS)
        uscita = io.BytesIO()
        img.save(uscita, format="PNG")
        corpo = {
            "model": modello,
            "messages": [{"role": "user", "content": [
                {"type": "image_url", "image_url": {"url": "data:image/png;base64," + base64.b64encode(uscita.getvalue()).decode("ascii")}},
                {"type": "text", "text": _PROMPT_LETTURA},
            ]}],
            "temperature": 0,
            "max_tokens": 1024,
            "stream": False,
            "cache_prompt": False,
            "chat_template_kwargs": {"enable_thinking": False},
        }
        avvio = time.monotonic()
        await stato(f"⟦immagini.verifica_della_scritta|modello=modello⟧")
        try:
            async with aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=max(120, int(self.valves.timeout_caricamento))),
                headers={"Authorization": f"Bearer {chiave}"} if chiave else {},
            ) as sessione:
                risposta = await self._json(sessione, "POST", f"{base}/v1/chat/completions", corpo)
        except ErroreImmagine as errore:
            await stato(f"⟦immagini.verifica_della_scritta_non_riuscita|errore=errore⟧")
            return None, ""
        letta = str((((risposta.get("choices") or [{}])[0]).get("message") or {}).get("content") or "").strip()
        if not letta:   # nessuna risposta (per esempio solo ragionamento): non si sa, non è «sbagliata»
            await stato("⟦immagini.verifica_della_scritta_non_riuscita_2⟧")
            return None, ""
        if letta.upper().strip(" .") == "NONE":
            letta = ""
        giusta, somiglianza = _scritta_giusta(attesa, letta)
        await stato(f"⟦immagini.verifica_in|durata=_durata(time.monotonic() - avvio)⟧"
                    + ("⟦immagini.scritta_giusta⟧" if giusta else f"⟦immagini.letto_simile_al|letta=letta[:60]|somiglianza=round(somiglianza * 100)⟧"))
        return giusta, letta

    async def _ingrandimento_fine(self, image_url, scale, __request__, __user__, __event_emitter__, __chat_id__, __message_id__, __metadata__) -> str:
        """upscale_image(quality="fine"): ×2 con SeedVR2 3B, lavoro DGL su sd-server seguito come una generazione."""
        v = self.valves
        inizio = time.monotonic()
        alias = str(v.modello_fine or "").strip() or "img-seedvr2"
        stato, mostra_file = self._emettitori(__event_emitter__)
        try:
            kandinsky = str(v.motore_fine or "").strip().lower() != "seedvr2"
            motore, valvola_file = ("Kandinsky ImageSR 2.0", "file_kandinsky") if kandinsky else ("SeedVR2 3B", "file_seedvr2")
            fattore = 4 if kandinsky and _numero(scale) > 3 else 2
            file_dgl = [f.strip() for f in str(getattr(v, valvola_file) or "").split(",") if f.strip()]
            if len(file_dgl) != 2:
                raise ErroreImmagine(f"⟦immagini.la_valvola_deve_avere_due|valvola=valvola_file⟧")
            utente = self._utente(__user__)
            base, chiave, _, _ = await self._risolvi_modello(__request__, utente, __metadata__)
            intestazioni = {"Authorization": f"Bearer {chiave}"} if chiave else {}
            radice = f"{base}/upstream/{quote(alias, safe='')}"
            sorgenti, nota_immagini = await self._immagini_di_partenza(
                image_url, __request__, utente, __metadata__, __chat_id__, __message_id__, 1, "⟦immagini.verbo_ingrandire⟧"
            )
            sorgente = sorgenti[0]
            larghezza0, altezza0 = sorgente.size
            note = [nota_immagini] if nota_immagini else []
            esatte = None
            limite = float(v.megapixel_seedvr2 or 0) * 1_000_000
            if limite > 0 and larghezza0 * altezza0 > limite:
                riduzione = math.sqrt(limite / (larghezza0 * altezza0))
                esatte = (max(16, int(larghezza0 * riduzione)), max(16, int(altezza0 * riduzione)))
                note.append(
                    f"the image ({larghezza0}x{altezza0}) was first reduced to {esatte[0]}x{esatte[1]}: the fine upscale "
                    f"handles at most {v.megapixel_seedvr2:g} megapixels on this server"
                )
            if _numero(scale) not in (0.0, float(fattore)):
                note.append(f"the fine upscale works at x{'2 or x4' if kandinsky else '2 only'}; x{_numero(scale):g} is not available, x{fattore} was made")
            png_partenza, larghezza1, altezza1 = await asyncio.to_thread(_png, sorgente, esatte, True)
            sorgente_testo = (
                (_DGL_KANDINSKY.replace("@FATTORE@", str(fattore)).replace("@CREATIVITA@", "4") if kandinsky else _DGL_SEEDVR2).replace("@DIT@", file_dgl[0]).replace("@VAE@", file_dgl[1]).replace("@SEME@", str(int(time.time()) % 100000))
            )
            corpo = {"source": sorgente_testo, "inputs": {"upload": {"type": "bytes", "value": base64.b64encode(png_partenza).decode("ascii")}}}
            etichetta = f"{larghezza1}×{altezza1} → {larghezza1 * fattore}×{altezza1 * fattore}"

            scadenza = inizio + max(60, int(v.timeout))
            tempi_http = aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=60)
            async with aiohttp.ClientSession(timeout=tempi_http, headers=intestazioni) as sessione, _Segnaposto(sessione, base, radice) as segnaposto:
                attesa = await segnaposto.turno(stato, f"Ingrandimento fine ({alias})")
                inizio += attesa
                scadenza += attesa
                try:
                    _, caricamento = await self._carica(sessione, base, radice, alias, inizio, stato, "Ingrandimento fine", segnaposto)
                except ErroreImmagine as errore:
                    raise ErroreImmagine(f"⟦immagini.in_llama_swap_c_e_5|errore=errore|alias=alias⟧") from None
                png, fasi = await self._lavoro_dgl(sessione, radice, corpo, alias, etichetta, inizio, scadenza, stato, "Ingrandimento fine")
            ingrandita = await asyncio.to_thread(_apri_immagine, png)
            larghezza, altezza = ingrandita.size
            immagini, files = await self._salva(
                __request__, utente, png,
                {"prompt": f"⟦immagini.ingrandimento_fine_di_un_immagine|fattore=fattore|motore=motore|larghezza1=larghezza1|altezza1=altezza1⟧", "width": larghezza, "height": altezza},
                alias, __chat_id__, __message_id__,
            )
            await mostra_file(files)
            totale = time.monotonic() - inizio
            calcolo = sum(fasi.values())
            parti = [
                f"⟦immagini.da|larghezza0=larghezza0|altezza0=altezza0⟧" + (f"⟦immagini.ridotta_a|larghezza1=larghezza1|altezza1=altezza1⟧" if esatte else "") + f"⟦immagini.a|larghezza=larghezza|altezza=altezza|fattore=fattore|motore=motore⟧",
                "⟦immagini.sd_server_gia_avviato⟧" if caricamento is None else f"⟦immagini.avvio_di_sd_server|durata=_durata(caricamento)⟧",
                f"⟦immagini.calcolo|durata=_durata(calcolo)⟧",
            ]
            await stato(f"⟦immagini.immagine_ingrandita_in|durata=_durata(totale)⟧" + " · ".join(parti), finito=True)
            return json.dumps(
                {
                    "status": "success",
                    "message": "The upscaled image is already visible in chat, with sizes and times in the status line above it. Reply briefly; do not create links or markdown images.",
                    "images": immagini,
                    "model": alias,
                    "upscaler": motore,
                    "scale": fattore,
                    "source_size": f"{larghezza0}x{altezza0}",
                    "size": f"{larghezza}x{altezza}",
                    **({"note": "; ".join(note)} if note else {}),
                    "times_seconds": {"total": round(totale, 1), "model_load": round(caricamento or 0.0, 1), "upscale": round(calcolo, 1)},
                },
                ensure_ascii=False,
            )
        except ErroreImmagine as errore:
            messaggio = str(errore)
        except asyncio.CancelledError:
            await stato(f"⟦immagini.ingrandimento_fine_interrotto_dopo|durata=_durata(time.monotonic() - inizio)⟧", finito=True)
            raise
        except Exception as errore:  # imprevisto: all'utente un messaggio, non un traceback
            messaggio = f"⟦immagini.errore_imprevisto|type=type(errore).__name__|errore=errore⟧"
        await stato(f"⟦immagini.immagine_non_ingrandita_2|alias=alias|messaggio=messaggio⟧", finito=True)
        return json.dumps({"error": messaggio, "instructions": "Tell the user in their language; do not retry on your own."}, ensure_ascii=False)

    # ------------------------------------------------------------------
    # Generazione e modifica: stesso flusso, la modifica ha in più le immagini di partenza
    # ------------------------------------------------------------------
    async def _crea(
        self, modifica: bool, prompt, size, image_urls, __request__, __user__, __event_emitter__, __chat_id__, __message_id__, __metadata__,
        aspect_ratio="", resolution="", style="", messaggio=None, scelta="", nota_scelta="", stile_scelto=None,
        raccogli=None, sorgenti_dirette=None, titolo="", lora_in_piu=None,
    ) -> str:
        # con raccogli (dict) l'immagine non si salva: PNG, alias, stile e tempi finiscono lì e si restituisce "";
        # sorgenti_dirette = immagini Pillow da modificare al posto di quelle della chat; titolo = parola delle righe di stato
        v = self.valves
        testi = dict(_TESTI[bool(modifica)])
        if titolo:
            testi["titolo"] = titolo
        inizio = time.monotonic()
        nome_modello = "⟦immagini.immagine_2⟧"
        file_esistenti = []
        anteprima_mostrata = False
        stato, mostra_file = self._emettitori(__event_emitter__)

        try:
            if not str(prompt or "").strip():
                raise ErroreImmagine(testi["manca"])

            utente = self._utente(__user__)
            base, chiave, alias, dimensione_predefinita = await self._risolvi_modello(__request__, utente, __metadata__)
            sorgenti, nota_immagini = [], ""
            scelta_auto = ""
            if scelta:
                alias, scelta_auto = scelta, nota_scelta     # scelta fatta prima (_scegli, finestra, menu)
            alias_chat = alias
            stile, nota_stile = (stile_scelto, "") if (stile_scelto and not modifica) else (None, "")
            if not modifica and not scelta:
                # stile chiesto per nome (nel prompt o nel menu «🖌 Stile»): può cambiare il modello
                stile = self._stile_per_nome(style) if str(style or "").strip() else None
                if not stile:
                    stile, prompt = self._stile_chiesto(prompt, __user__, messaggio)
                if stile:
                    alias, nota_stile = self._alias_con_stile(stile, alias, bool(self._modello_chiesto(__metadata__)))
            if modifica and not scelta:
                alias = self._modello_modifica(alias)
            nome_modello = alias
            if not modifica and __chat_id__ and raccogli is None:   # per «fammelo con Fibo»
                ultimo_stile = stile or self._stile_della_voce(alias)
                _ricordi(__chat_id__)["ultimo_stile"] = ultimo_stile[0] if ultimo_stile else ""
            intestazioni = {"Authorization": f"Bearer {chiave}"} if chiave else {}
            radice = f"{base}/upstream/{quote(alias, safe='')}"
            if modifica and sorgenti_dirette:
                sorgenti = list(sorgenti_dirette)
            elif modifica:
                # Prima di far caricare il modello: se l'immagine non c'è, inutile scomodare llama-swap
                sorgenti, nota_immagini = await self._immagini_di_partenza(
                    image_urls, __request__, utente, __metadata__, __chat_id__, __message_id__,
                    self._max_immagini(alias), "⟦immagini.verbo_modificare⟧",
                )

            # Anteprime solo nelle chat salvate: in quelle temporanee l'interfaccia accoda i file invece di sostituirli.
            anteprime = str(v.anteprima or "none").strip().lower()
            if anteprime not in ("proj", "vae"):
                anteprime = "none"
            if not self._chat_salvata(__chat_id__) or not __message_id__:
                anteprime = "none"
            if anteprime != "none":
                file_esistenti = await self._file_del_messaggio(__chat_id__, __message_id__)

            scadenza = inizio + max(60, int(v.timeout))
            tempi_http = aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=60)
            async with aiohttp.ClientSession(timeout=tempi_http, headers=intestazioni) as sessione, _Segnaposto(sessione, base, radice) as segnaposto:
                attesa = await segnaposto.turno(stato, f"{testi['titolo']} ({alias})")
                inizio += attesa
                scadenza += attesa
                # 1. Caricamento del modello (llama-swap lo avvia alla prima richiesta)
                try:
                    capacita, caricamento = await self._carica(sessione, base, radice, alias, inizio, stato, testi["titolo"], segnaposto)
                except ErroreImmagine as errore:
                    if alias != alias_chat:
                        raise ErroreImmagine(f"⟦immagini.in_llama_swap_c_e_6|errore=errore|alias=alias⟧") from None
                    raise

                # 2. Dimensioni
                proporzione = _proporzione(aspect_ratio) or (None if modifica else _proporzione(_valvola_utente(__user__, "formato")))
                if not modifica and not proporzione and not _dimensioni(size):
                    proporzione = self._formato_predefinito(alias, stile)   # 4:3 di serie
                livello = _livello_dimensione(resolution) or _livello_dimensione(_valvola_utente(__user__, "dimensione"))
                bozza = _BOZZA.get()
                livello = None if bozza or livello == "bozza" else livello
                if modifica:
                    larghezza, altezza, nota_dimensione = self._dimensioni_modifica(
                        size, alias, dimensione_predefinita, capacita, sorgenti[0].size, proporzione, livello
                    )
                else:
                    larghezza, altezza, nota_dimensione = self._calcola_dimensioni(
                        size, alias, dimensione_predefinita, capacita, proporzione, livello
                    )
                piena, passi_bozza = (larghezza, altezza), 0
                veloce = self._in_veloce(capacita, larghezza, altezza) if bozza and not modifica and not titolo.startswith(("⟦immagini.titolo⟧", "⟦immagini.scritta_3⟧")) else {}
                if bozza and not veloce:
                    fissa = any(p.split("=")[0].strip().lower() in alias.lower() for p in str(v.dimensioni_fisse or "").split(",") if p.split("=")[0].strip())
                    k = 0.5 if titolo.startswith(("⟦immagini.titolo⟧", "⟦immagini.scritta_3⟧")) else min(1.0, max(512 if fissa else 0, _lato_bozza(alias)) / math.sqrt(larghezza * altezza))
                    larghezza, altezza = max(128, _arrotonda(larghezza * k, 32)), max(128, _arrotonda(altezza * k, 32))
                    try:
                        di_norma = int(((capacita.get("defaults") or {}).get("sample_params") or {}).get("sample_steps") or 0)
                    except (TypeError, ValueError, AttributeError):
                        di_norma = 0
                    if di_norma > 4 and not fissa:
                        passi_bozza = max(4, math.ceil(di_norma / 2))
                passi_chiesti, nota_passi = self._passi_chiesti(alias, bozza)
                etichetta = f"{"⟦immagini.bozza⟧" if bozza else ''}{larghezza}×{altezza}{nota_passi}"
                if stile:
                    etichetta += f"⟦immagini.stile|stile=stile[0]⟧"
                if nota_stile:
                    await stato(f"⚠ {nota_stile}")
                elif scelta_auto:
                    await stato(scelta_auto)
                if scelta_auto.startswith("⚠"):      # note di _scegli che il modello di chat deve riferire
                    nota_stile = scelta_auto.lstrip("⚠ ")
                if modifica:
                    etichetta += "⟦immagini.1_immagine_di_partenza⟧" if len(sorgenti) == 1 else f"⟦immagini.immagini_di_partenza|sorgenti=len(sorgenti)⟧"
                soglia = float(v.avviso_megapixel or 0)
                if soglia > 0 and larghezza * altezza > soglia * 1_000_000:
                    volte = larghezza * altezza / (512 * 512)
                    etichetta += f"⟦immagini.grande_circa_volte_il_lavoro|volte=volte:.0f⟧"

                # 3. Lavoro asincrono
                testo_prompt = str(prompt).strip()
                prefisso = self._prompt_per(alias)
                if stile and stile[3] and stile[3].lower() not in prefisso.lower():
                    prefisso = ", ".join(p for p in (stile[3], prefisso) if p)
                if titolo == "Scena":
                    prefisso = _senza_scritte(prefisso)
                if modifica:   # la coda che presenta il soggetto serve solo alle immagini nuove
                    prefisso = prefisso.replace(_CODA_STILE, "").strip()
                if prefisso and not testo_prompt.lower().startswith(prefisso.lower()):
                    # la descrizione lunga di uno stile (finisce col punto o coi due punti) va davanti alla scena con uno spazio
                    sep = " " if prefisso.rstrip().endswith((".", ":")) else ", "
                    testo_prompt = f"{prefisso}{sep}{testo_prompt}"
                corpo = {
                    "prompt": testo_prompt,
                    "width": larghezza,
                    "height": altezza,
                    "seed": -1,
                    "batch_count": 1,
                    "preview": anteprime,
                    "preview_interval": 1,
                    "output_format": "png",
                }
                if passi_bozza:
                    corpo["sample_params"] = {"sample_steps": passi_bozza}
                elif passi_chiesti:
                    corpo["sample_params"] = {"sample_steps": passi_chiesti}
                corpo.update(veloce)
                if modifica:
                    # Immagini di partenza in PNG. sd-server porta comunque ognuna all'area del risultato prima di
                    # codificarla, ma senza filtro (interpolazione "nearest"): lo stesso ridimensionamento si fa
                    # qui con Lanczos, così una foto grande non arriva sgranata e non viaggia intera.
                    corpo["ref_images"] = []
                    for sorgente in sorgenti:
                        esatte = _dimensioni_riferimento(*sorgente.size, larghezza * altezza)
                        png_partenza, _, _ = await asyncio.to_thread(_png, sorgente, esatte)
                        corpo["ref_images"].append(base64.b64encode(png_partenza).decode("ascii"))
                lora = self._lora_per(alias)
                if stile:
                    # le LoRA dello stile vincono su quelle con lo stesso file
                    lora = [x for x in lora if x["path"] not in {s["path"] for s in stile[2]}] + list(stile[2])
                lora = lora + list(lora_in_piu or [])
                if lora:
                    corpo["lora"] = lora
                lavoro = await self._json(sessione, "POST", f"{radice}/sdcpp/v1/img_gen", corpo)
                id_lavoro = str(lavoro.get("id") or "")
                if not id_lavoro:
                    raise ErroreImmagine(f"⟦immagini.sd_server_non_ha_accettato|json=json.dumps(lavoro)[:300]⟧")

                async def nuova_anteprima(png_b64: str, passo: int, totale: int):
                    nonlocal anteprima_mostrata
                    url = self._anteprima_data_url(png_b64)
                    if url:
                        anteprima_mostrata = True
                        await mostra_file(file_esistenti + [{
                            "type": "image",
                            "url": url,
                            "name": f"⟦immagini.anteprima|passo=passo|totale=totale⟧",
                            "content_type": "image/png",
                        }])

                finale, fasi, passi = await self._segui(
                    sessione, radice, id_lavoro, nome_modello, etichetta, inizio, scadenza, stato,
                    nuova_anteprima if anteprime != "none" else None, testi["titolo"],
                )

            png = base64.b64decode(((finale.get("result") or {}).get("images") or [{}])[0].get("b64_json") or "")
            if not png:
                raise ErroreImmagine("⟦immagini.sd_server_ha_finito_il⟧")

            if raccogli is not None:   # un passo di image_with_text
                totale = time.monotonic() - inizio
                riepilogo, tempi = self._riepilogo(totale, caricamento, fasi, passi, finale)
                if bozza:   # la tavola, le etichette e il ritaglio del titolo lavorano alla misura di sempre
                    from PIL import Image

                    png = (await asyncio.to_thread(lambda: _png(_apri_immagine(png).resize(piena, Image.LANCZOS))))[0]
                raccogli.update({"png": png, "alias": alias, "stile": stile, "prompt": corpo["prompt"], "tempi": tempi,
                                 "size": (larghezza, altezza), "nota": nota_stile})
                if anteprima_mostrata:
                    await mostra_file(file_esistenti)
                await stato(f"⟦immagini.in|testi=testi['pronta']|durata=_durata(totale)⟧" + (f"⟦immagini.stile_2|stile=stile[0]⟧" if stile else "") + riepilogo)
                return ""

            # 4. Salvataggio come lo strumento di serie
            immagini, files = await self._salva(__request__, utente, png, corpo, alias, __chat_id__, __message_id__)
            anteprima_mostrata = False
            await mostra_file(files)

            totale = time.monotonic() - inizio
            riepilogo, tempi = self._riepilogo(totale, caricamento, fasi, passi, finale)
            await stato(
                f"⟦immagini.in|testi=testi['pronta']|durata=_durata(totale)⟧" + (f"⟦immagini.stile_2|stile=stile[0]⟧" if stile else "") + riepilogo
                + _riga_valvole() + (f" · ⚠ {nota_stile}" if nota_stile else ""),
                finito=True,
            )

            return json.dumps(
                {
                    "status": "success",
                    "message": testi["messaggio"],
                    "images": immagini,
                    "model": alias,
                    "size": f"{larghezza}x{altezza}",
                    **({"draft": _NOTA_BOZZA} if bozza else {}),
                    **_nota_valvole(),
                    **({"size_note": nota_dimensione} if nota_dimensione else {}),
                    **({"source_images": len(sorgenti)} if modifica else {}),
                    **({"source_images_note": nota_immagini} if nota_immagini else {}),
                    **({"style": stile[0]} if stile else {}),
                    **({"style_note": nota_stile + ". Tell the user."} if nota_stile else {}),
                    "times_seconds": tempi,
                },
                ensure_ascii=False,
            )

        except ErroreImmagine as errore:
            messaggio = str(errore)
        except asyncio.CancelledError:
            if anteprima_mostrata:
                await mostra_file(file_esistenti)
            await stato(f"⟦immagini.dopo_2|testi=testi['interrotta']|durata=_durata(time.monotonic() - inizio)⟧", finito=True)
            raise
        except Exception as errore:  # imprevisto: all'utente un messaggio, non un traceback
            messaggio = f"⟦immagini.errore_imprevisto|type=type(errore).__name__|errore=errore⟧"

        if anteprima_mostrata:
            await mostra_file(file_esistenti)
        await stato(f"{testi['fallita']} ({nome_modello}): {messaggio}", finito=True)
        return json.dumps({"error": messaggio, "instructions": "Tell the user in their language; do not retry on your own."}, ensure_ascii=False)

    @staticmethod
    def _emettitori(__event_emitter__):
        """Le due funzioni con cui si parla alla chat: riga di stato e file del messaggio."""

        async def stato(descrizione: str, finito: bool = False):
            if not __event_emitter__:
                return
            try:
                await __event_emitter__({"type": "status", "data": {"description": descrizione, "done": finito, "hidden": False}})
            except Exception:
                pass  # uno stato non consegnato non deve fermare la generazione

        async def mostra_file(files):
            if not __event_emitter__:
                return
            try:
                await __event_emitter__({"type": "chat:message:files", "data": {"files": files}})
            except Exception:
                pass

        return stato, mostra_file

    # ------------------------------------------------------------------
    # Open WebUI (sostituibili nel banco di prova)
    # ------------------------------------------------------------------
    @staticmethod
    def _utente(__user__):
        if not __user__:
            return None
        from open_webui.models.users import UserModel

        dati = {k: val for k, val in dict(__user__).items() if k != "valves"}
        return UserModel(**dati)

    async def _risolvi_modello(self, request, utente, metadata):
        """(url base di llama-swap senza /v1, chiave, alias del modello, dimensione predefinita della connessione)."""
        if request is None or utente is None:
            raise ErroreImmagine("⟦immagini.contesto_di_open_webui_non⟧")
        from open_webui.utils.images.connections import get_requested_image_model, resolve_image_model

        connessione, modello = await resolve_image_model(
            request, utente, "image_generation", get_requested_image_model(metadata)
        )
        if connessione.get("type") != "openai":
            raise ErroreImmagine(f"⟦immagini.la_connessione_immagini_non_e|connessione=connessione.get('name')⟧")
        base = str(connessione.get("url") or "").rstrip("/")
        base = re.sub(r"/v1$", "", base)
        dimensione = str((connessione.get("config") or {}).get("size") or "512x512")
        return base, connessione.get("key") or "", modello, dimensione

    @staticmethod
    def _chat_salvata(chat_id) -> bool:
        try:
            from open_webui.utils.chat_id import is_saved_chat_id

            return is_saved_chat_id(chat_id)
        except Exception:
            return False

    @staticmethod
    async def _file_del_messaggio(chat_id, message_id) -> list:
        try:
            from open_webui.models.chats import Chats

            messaggio = await Chats.get_message_by_id_and_message_id(chat_id, message_id)
            return list((messaggio or {}).get("files") or [])
        except Exception:
            return []

    async def _salva(self, request, utente, png: bytes, corpo: dict, alias: str, chat_id, message_id, nome: str = ""):
        """Come generate_image di serie: file in Open WebUI, collegato al messaggio. Restituisce (immagini, files)."""
        from open_webui.models.chats import Chats
        from open_webui.routers.images import upload_image

        _, immagine = await upload_image(
            request, png, "image/png", {"model": alias, "prompt": corpo["prompt"], "size": f"{(corpo.get('hires') or {}).get('target_width', corpo['width'])}x{(corpo.get('hires') or {}).get('target_height', corpo['height'])}"}, utente
        )
        immagini = [immagine]
        files = [{"type": "image", **immagine, **({"name": nome} if nome else {})}]
        if self._chat_salvata(chat_id) and message_id:
            nel_db = await Chats.add_message_files_by_id_and_message_id(chat_id, message_id, files)
            if nel_db is not None:
                files = nel_db
        return immagini, files

    async def _immagine_da_url(self, request, utente, metadata, url: str):
        """Un'immagine della conversazione, trovata come fa edit_image di serie. Restituisce un'immagine Pillow."""
        from open_webui.routers.images import load_url_image

        # Indirizzo di un file di Open WebUI scritto male dal modello della chat (senza la barra iniziale,
        # dentro un collegamento markdown...): si tiene solo l'id
        scritto_male = re.search(r"api/v1/files/([A-Za-z0-9_-]+)", url)
        if scritto_male and not url.startswith(("http://", "https://", "data:", "/api/v1/files/")):
            url = f"/api/v1/files/{scritto_male.group(1)}/content"
        if url.startswith("/") and not url.startswith("/api/v1/files/"):
            # Percorso di un file nel terminale collegato alla chat (tools/builtin.py, edit_image)
            from open_webui.utils.machines import get_machine_file

            dati = await get_machine_file(request, utente, metadata or {}, url, max_bytes=50 * 1024 * 1024)
        else:
            # Data URL, URL web (con i controlli di Open WebUI), "/api/v1/files/<id>/content" o id del file:
            # load_url_image (routers/images.py) restituisce un data URL, oppure il testo com'era se non trova nulla
            risolto = await load_url_image(url, utente)
            if not isinstance(risolto, str) or not risolto.startswith("data:") or "," not in risolto:
                raise ValueError("⟦immagini.nessuna_immagine_a_questo_indirizzo⟧")
            dati = base64.b64decode(risolto.split(",", 1)[1])
        return await asyncio.to_thread(_apri_immagine, bytes(dati))

    @staticmethod
    async def _immagini_della_conversazione(chat_id, message_id, metadata) -> list:
        """URL delle immagini della conversazione, un elenco per messaggio, dal più recente: quelle generate e
        quelle allegate, raccolte come nel percorso senza strumenti di Open WebUI
        (utils/middleware.py, chat_image_generation_handler: get_message_list + get_images_from_messages)."""
        try:
            from open_webui.models.chats import Chats
            from open_webui.utils.chat_id import is_saved_chat_id
            from open_webui.utils.middleware import get_images_from_messages
            from open_webui.utils.misc import get_message_list

            if not is_saved_chat_id(chat_id):
                return []
            mappa = await Chats.get_messages_map_by_chat_id(chat_id) or {}
            for id_messaggio in (message_id, (metadata or {}).get("user_message_id")):
                messaggi = get_message_list(mappa, id_messaggio) if id_messaggio else []
                if messaggi:
                    # la scena senza parole salvata dal Lettering non è «l'ultima immagine»: vale quella finita
                    fuori = {f.get("url") for m in messaggi for f in (m.get("files") or []) if isinstance(f, dict) and f.get("name") == _NOME_SENZA_SCRITTE}
                    return [[url for url in gruppo if url and url not in fuori] for gruppo in get_images_from_messages(messaggi)]
        except Exception:
            pass
        return []

    async def _immagini_di_partenza(self, image_urls, request, utente, metadata, chat_id, message_id, massimo: int, verbo: str):
        """Immagini Pillow da modificare o ingrandire, e una nota (in inglese) per il modello della chat.

        Prima gli URL indicati dal modello della chat; se non ce ne sono o nessuno si legge, le immagini del
        messaggio più recente che ne ha (per un ingrandimento solo l'ultima)."""
        indicati = _lista_url(image_urls)
        immagini, note = [], []
        for url in indicati:
            try:
                immagini.append(await self._immagine_da_url(request, utente, metadata, url))
            except Exception:
                pass
        if indicati and 0 < len(immagini) < len(indicati):
            note.append(f"{len(indicati) - len(immagini)} of the {len(indicati)} image_urls could not be read and were ignored")

        if not immagini:
            for gruppo in await self._immagini_della_conversazione(chat_id, message_id, metadata):
                for url in (gruppo[-1:] if massimo == 1 else gruppo):
                    try:
                        immagini.append(await self._immagine_da_url(request, utente, metadata, str(url)))
                    except Exception:
                        pass
                if immagini:
                    break
            if immagini and indicati:
                note.append("the given image URL could not be read: the most recent image of the conversation was used instead")

        if not immagini:
            if indicati:
                raise ErroreImmagine(
                    f"⟦immagini.non_riesco_a_leggere_l|verbo=verbo|join=', '.join(u[:80] for u in indicati[:3])⟧"
                )
            raise ErroreImmagine(f"⟦immagini.in_questa_conversazione_non_trovo|verbo=verbo⟧")
        if len(immagini) > massimo:
            note.append(f"only the first {massimo} of {len(immagini)} source images were used")
            immagini = immagini[:massimo]
        return immagini, "; ".join(note)

    # ------------------------------------------------------------------
    # sd-server e llama-swap
    # ------------------------------------------------------------------
    async def _json(self, sessione, metodo: str, url: str, corpo=None, lettura=None):
        opzioni = {}
        if lettura:
            opzioni["timeout"] = aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=lettura)
        try:
            async with sessione.request(metodo, url, json=corpo, **opzioni) as risposta:
                testo = await risposta.text()
                if risposta.status >= 400:
                    try:
                        dettaglio = json.loads(testo).get("error")
                        if isinstance(dettaglio, dict):
                            dettaglio = dettaglio.get("message")
                    except Exception:
                        dettaglio = testo[:200]
                    raise ErroreImmagine(f"⟦immagini.sd_server_llama_swap_ha|risposta=risposta.status|dettaglio=dettaglio⟧")
                return json.loads(testo) if testo.strip() else {}
        except aiohttp.ClientError as errore:
            raise ErroreImmagine(f"⟦immagini.llama_swap_non_raggiungibile|type=type(errore).__name__|errore=errore⟧") from None
        except asyncio.TimeoutError:
            raise ErroreImmagine("⟦immagini.llama_swap_non_ha_risposto⟧") from None

    @staticmethod
    async def _leggi_barre(sessione, base: str, percentuale: dict):
        """Legge dal log di llama-swap le barre di avanzamento di sd-server (solo righe nuove) e aggiorna percentuale['valore']."""
        try:
            async with sessione.get(
                f"{base}/logs/stream/upstream?no-history",
                timeout=aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=None),
            ) as risposta:
                resto = ""
                async for pezzo in risposta.content.iter_any():
                    resto = (resto + pezzo.decode("utf-8", "replace"))[-4000:]
                    trovate = _BARRA.findall(resto)
                    if trovate:
                        fatti, totale = trovate[-1]
                        if int(totale) > 0:
                            percentuale["valore"] = min(100, int(fatti) * 100 // int(totale))
        except (asyncio.CancelledError, Exception):
            return

    async def _carica(self, sessione, base: str, radice: str, alias: str, inizio: float, stato, titolo: str = "⟦immagini.immagine⟧", segnaposto=None):
        """Fa caricare il modello e mostra l'avanzamento. Restituisce (capabilities, secondi di caricamento o None se era già caricato)."""
        v = self.valves
        avvio = time.monotonic()
        richiesta = asyncio.ensure_future(
            self._json(sessione, "GET", f"{radice}/sdcpp/v1/capabilities", lettura=max(60, int(v.timeout_caricamento)))
        )
        # Se risponde subito il modello era già in memoria: niente messaggi di caricamento.
        done, _ = await asyncio.wait({richiesta}, timeout=1.5)
        if richiesta in done:
            return richiesta.result(), None

        percentuale = {"valore": None}
        lettore = asyncio.ensure_future(self._leggi_barre(sessione, base, percentuale))
        try:
            while True:
                trascorso = time.monotonic() - avvio
                quanto = f" {percentuale['valore']}%" if percentuale["valore"] is not None else ""
                if segnaposto is not None and await segnaposto.in_coda():
                    await stato(f"⟦immagini.in_coda_aspetto_che_finisca|titolo=titolo|alias=alias|durata=_durata(trascorso)⟧")
                else:
                    await stato(f"⟦immagini.caricamento_del_modello_2|titolo=titolo|alias=alias|quanto=quanto|durata=_durata(trascorso)⟧")
                done, _ = await asyncio.wait({richiesta}, timeout=max(1.0, float(v.status_interval) / 2))
                if richiesta in done:
                    return richiesta.result(), time.monotonic() - avvio
        except asyncio.CancelledError:
            richiesta.cancel()
            raise
        finally:
            lettore.cancel()

    @staticmethod
    def _lore(elenco: str) -> list:
        """'file:forza+file:forza' -> [{"path": file, "multiplier": forza}, ...]."""
        uscita = []
        for parte in str(elenco or "").split("+"):
            parte = parte.strip()
            if not parte:
                continue
            file, forza = parte, 1.0
            if ":" in parte:
                file, _, testo = parte.rpartition(":")
                try:
                    forza = float(testo)
                except ValueError:
                    file, forza = parte, 1.0
            uscita.append({"path": file.strip(), "multiplier": forza})
        return uscita

    def _lora_per(self, alias: str) -> list:
        """Le LoRA della valvola lora_modelli per questo modello: [{"path": file, "multiplier": forza}, ...]."""
        nome = str(alias or "").lower()
        for voce in str(self.valves.lora_modelli or "").split(","):
            if "=" not in voce:
                continue
            chiave, elenco = voce.split("=", 1)
            if not chiave.strip() or chiave.strip().lower() not in nome:
                continue
            return self._lore(elenco)
        return []

    def _in_veloce(self, capacita: dict, larghezza: int, altezza: int) -> dict:
        """campi della richiesta per la bozza a misura piena: disegno a metà dei lati, ingrandimento e un solo passo pieno.
        Vuoto = bozza piccola: modello fuori da modelli_veloci, o meno di 0,5 megapixel (più in piccolo il disegno si rovina)."""
        file = json.dumps(capacita.get("model") or {}).lower()
        if larghezza * altezza < 500_000 or not any(x.strip().lower() in file for x in str(self.valves.modelli_veloci or "").split(",") if x.strip()):
            return {}
        return {
            "width": _arrotonda(larghezza / 2, 16), "height": _arrotonda(altezza / 2, 16),
            "hires": {"enabled": True, "upscaler": "Lanczos", "target_width": larghezza, "target_height": altezza, "steps": 1, "custom_sigmas": [0.25, 0.0]},
        }

    def _passi_chiesti(self, alias: str, bozza: bool = False) -> tuple:
        """. In bozza e per i modelli di passi_fissi valgono i loro."""
        chiesti = 0 if bozza else max(0, min(30, _PASSI.get()))
        if chiesti and any(x.strip().lower() in str(alias or "").lower() for x in str(self.valves.passi_fissi or "").split(",") if x.strip()):
            return 0, "⟦immagini.passi_fissi⟧"
        return chiesti, f"⟦immagini.passi|chiesti=chiesti⟧" if chiesti else ""

    def _stili(self) -> list:
        """[(nome, alias, [LoRA], parole, [famiglia]), ...] dalla valvola stili (sinonimi nel 5° campo, in _sinonimi)."""
        uscita = []
        self._sinonimi = {}
        for voce in str(self.valves.stili or "").split(";"):
            if "=" not in voce:
                continue
            nome, resto = voce.split("=", 1)
            alias, lore, parole, famiglia, sinonimi = ([p.strip() for p in resto.split("|")] + ["", "", "", "", ""])[:5]
            if nome.strip() and alias:
                uscita.append((nome.strip(), alias, self._lore(lore), parole.strip(",").strip(),
                               [f.strip() for f in famiglia.split(",") if f.strip()]))
                self._sinonimi[nome.strip()] = [x.strip() for x in sinonimi.split(",") if x.strip()]
        return uscita

    @staticmethod
    def _piatto(testo: str) -> str:
        """Minuscole, senza accenti, punteggiatura -> spazi: «Bande dessinée» -> "bande dessinee"."""
        t = unicodedata.normalize("NFKD", str(testo or "").lower())
        t = "".join(c for c in t if not unicodedata.combining(c))
        return " ".join(re.sub(r"[^a-z0-9]+", " ", t).split())

    _VUOTE = set("⟦parole.vuote_stile⟧".split())

    def _stile_per_nome(self, nome: str):
        """Lo stile del parametro style: nome o sinonimo uguale; poi il nome o sinonimo più lungo contenuto
        nel testo (a parole intere); poi lo stile con più parole in comune, se è uno solo; sconosciuto = None."""
        chiave = self._piatto(nome)
        if not chiave:
            return None
        stili = self._stili()
        forme = [(self._piatto(f), s) for s in stili for f in [s[0]] + self._sinonimi.get(s[0], [])]
        forme = [(f, s) for f, s in forme if f]
        for f, s in forme:
            if f == chiave:
                return s
        dentro = [(f, s) for f, s in forme if f" {f} " in f" {chiave} "]
        if dentro:
            return max(dentro, key=lambda x: len(x[0]))[1]
        if len(chiave) > 3:
            for f, s in sorted(forme, key=lambda x: len(x[0])):
                if f" {chiave} " in f" {f} ":
                    return s
        parole = set(chiave.split()) - self._VUOTE
        punti = {}
        for f, s in forme:
            n = len(parole & set(f.split()))
            if n:
                punti[s[0]] = max(punti.get(s[0], 0), n)
        if punti:
            meglio = max(punti.values())
            primi = [n for n, p in punti.items() if p == meglio]
            if len(primi) == 1:
                return next(s for s in stili if s[0] == primi[0])
        return None

    _GENERICI = set("⟦parole.stili_generici⟧".split(";"))
    # persone, luoghi e cose che sono anche nomi di stili: contano solo con «stile X» o «alla X» («un castello medievale» non è lo stile
    # Pittura medievale)
    _SOGGETTI = set("⟦parole.soggetti⟧".split(";"))
    # parole di famiglia che nominano più modelli («flux», «sdxl»); i valori sono i nomi del
    # menu senza icona, uso e tempo, nella forma di _piatto. Le parole comuni (_CON_SPIA) contano nel messaggio solo dopo
    # «con», «usa», «modello»… (_SPIE) o prima di un'altra parola del nome («anima turbo»).
    _RIFALLO = re.compile("⟦parole.rifallo⟧")   # «fammelo con Fibo»
    _FAMIGLIE = {
        "fibo": ["fibo 2 0"], "krea": ["krea 2"], "juggernaut": ["juggernaut"],
        "flux": ["flux 2 klein 9b", "flux 2 klein 4b", "flux 3 klein"], "flux 2": ["flux 2 klein 9b", "flux 2 klein 4b"],
        "flux 3": ["flux 3 klein"], "klein": ["flux 2 klein 9b", "flux 2 klein 4b", "flux 3 klein"],
        "anima": ["anima 1 2b", "anima turbo", "one obsession anima"],
        "minimax": ["minimax h3 image", "minimax h3 2 step"], "h3": ["minimax h3 image", "minimax h3 2 step"],
        "illustrious": ["wai v17", "raehoshi xl"],
        "sdxl": ["realvisxl", "realarchvis xl", "wai v17", "raehoshi xl", "lustify", "sdxl 1 0 base", "dreamshaper xl"],
        "qwen": ["qwen image 2 1", "qwen image 2 1 texture fix"], "iris": ["iris 3b turbo"], "mage": ["mage flow"],
        "ernie": ["ernie image turbo"], "moss": ["moss image"], "ming": ["ming image design"], "ideogram": ["ideogram 4 6"],
        "realvis": ["realvisxl"], "realarch": ["realarchvis xl"], "wai": ["wai v17"], "raehoshi": ["raehoshi xl"],
        "dreamshaper": ["dreamshaper xl"], "z image": ["z image", "z image nsfw"], "zimage": ["z image", "z image nsfw"],
        "sd 1 5": ["sd 1 5"], "stable diffusion": ["sd 1 5", "sdxl 1 0 base"], "zenith": ["zenith"],
    }
    _CON_SPIA = {"juggernaut", "anima", "iris", "ming", "moss", "wai", "qwen", "mage", "h3", "zenith"}
    _SPIE = "⟦parole.spie_modello⟧"
    _NIENTE = set("⟦parole.nessun_modello⟧".split())
    # la fine di un testo (nella forma di _piatto) che nega lo stile scritto subito dopo: «non in», «senza», «niente», «not in»...
    _NEGATO = re.compile("⟦parole.negato⟧")
    # parole che possono stare fra «stile» e il nome: «nello stile di un fumetto», «stile foto 35mm»
    _TRA = set("⟦parole.fra_stile_e_nome⟧".split())

    def _forme(self, stile) -> list:
        """Nome e sinonimi dello stile, nella forma di _piatto."""
        return [f for f in (self._piatto(x) for x in [stile[0]] + self._sinonimi.get(stile[0], [])) if f]

    def _tutte_le_forme(self) -> dict:
        """{forma: stile} per nome e sinonimi di tutti gli stili, nella forma di _piatto."""
        forme = {}
        for stile in self._stili():
            for f in self._forme(stile):
                forme.setdefault(f, stile)
        return forme

    def _frasi(self, messaggio: str) -> list:
        """Il messaggio diviso dove cambia la frase (, ; . ! ? a capo), ogni pezzo nella forma di _piatto."""
        return [self._piatto(f) for f in re.split(r"[,;.!?\n]", str(messaggio or ""))]

    def _stile_scritto(self, stile, messaggio: str) -> bool:
        """Vero se il nome dello stile o un suo sinonimo è nel messaggio dell'utente, a parole intere, e conta: non
        generico (_GENERICI), non negato («niente acquerello», _NEGATO), un soggetto (_SOGGETTI) solo con «alla» davanti.
        Dove due nomi di stile si sovrappongono conta il più lungo («dipinto ad acquerello» toglie «acquerello»)."""
        if not stile:
            return False
        forme = self._tutte_le_forme()
        mie = set(self._forme(stile))
        nome = re.compile(r"(?<![^ ])(?:" + "|".join(re.escape(f) for f in sorted(forme, key=len, reverse=True)) + r")(?![^ ])")
        for frase in self._frasi(messaggio):
            for m in nome.finditer(frase):
                f, prima = m.group(0), frase[: m.start()].split()
                if f not in mie or self._NEGATO.search(" ".join(prima)):
                    continue
                if f in self._SOGGETTI:
                    if self._MANIERA.search(" ".join(prima)):
                        return True
                    continue
                if f not in self._GENERICI:
                    return True
        return False

    def _scena(self, prompt: str, messaggi, stile) -> str:
        """_solo_scena con tutti i messaggi dell'utente («rifallo più grande» dopo «un quadro a olio»); errore = il prompt com'era."""
        try:
            detto = " ".join(self._ultimo_messaggio([m]) for m in messaggi or [] if (m or {}).get("role") == "user")
            return _solo_scena(prompt, detto, bool(stile))
        except Exception as errore:
            print(f"⟦immagini.images_scena_non_ripulita|type=type(errore).__name__⟧", flush=True)
            return prompt

    # parole che prima di un nome dicono che è una maniera («alla Bilal», «come lo dipingerebbe Dalí», «in pixel art»)
    _MANIERA = re.compile("⟦parole.maniera⟧")
    _TECNICA = re.compile("⟦parole.tecnica⟧")   # «dipinto ad acquerello»
    _IN_TECNICA = re.compile("⟦parole.in_tecnica⟧")

    def _stile_del_messaggio(self, messaggio: str, style: str = ""):
        """Lo stile del menu Image scritto dall'utente, o None: «stile X»; quello del modello di chat, se è scritto nel messaggio; un nome dopo
        «alla», «come», «in», «ad»… anche se il modello di chat non l'ha passato. Quello che il modello di chat aggiunge di suo non conta."""
        st = self._esplicito(messaggio)[0]
        if st:
            return st
        st = self._stile_per_nome(style) if str(style or "").strip() else None
        if st and self._stile_scritto(st, messaggio):
            return st
        forme = self._tutte_le_forme()
        nome = re.compile(r"(?<![^ ])(?:" + "|".join(re.escape(f) for f in sorted(forme, key=len, reverse=True)) + r")(?![^ ])")
        for frase in self._frasi(messaggio):
            for m in nome.finditer(frase):
                f, prima = m.group(0), frase[: m.start()].strip()
                if f in self._GENERICI or self._NEGATO.search(prima):
                    continue
                if self._MANIERA.search(prima) or (f not in self._SOGGETTI and (self._IN_TECNICA.search(prima) or self._TECNICA.match(f))):
                    return forme[f]
        return None

    def _somiglia(self, messaggio: str, alias: str) -> bool:
        """Una parola del messaggio è (quasi) il nome della voce o un suo sinonimo? «alla caravagio» sì per Caravaggio, «un gatto» no."""
        import difflib

        st = self._stile_della_voce(alias)
        forme = self._forme(st) if st else [self._piatto(self._etichetta(alias))]
        comuni = {self._piatto(x) for x in self._GENERICI} | self._VUOTE | set("⟦parole.comuni_stili⟧".split())
        parole = [p for p in self._piatto(messaggio).split() if len(p) > 3 and p not in comuni]
        nomi = {p for f in forme for p in f.split() if len(p) > 3 and p not in comuni}
        return any(difflib.SequenceMatcher(None, a, b).ratio() >= (0.78 if len(b) > 5 else 0.72) for a in parole for b in nomi)

    def _esplicito(self, messaggio: str):
        """(stile, forma) chiesto con «stile X», «X style» o «alla X» con la forma scritta
        (nella forma di _piatto); (None, "") se non c'è. Prima i nomi e i sinonimi degli stili, poi le parole generiche
        della valvola «generi» («stile foto 35mm» è Foto su pellicola 35mm, «stile foto» è generico)."""
        forme = self._tutte_le_forme()
        generiche = {k: None for k in self._generi().get("parole", {})}
        for tabella in (forme, generiche):
            for parole in (f.split() for f in self._frasi(messaggio)):
                for i, p in enumerate(parole):
                    if p not in "⟦parole.prima_dello_stile⟧".split() or self._NEGATO.search(" ".join(parole[:i])):
                        continue
                    dopo = parole[i + 1:]
                    while dopo:
                        for n in range(min(6, len(dopo)), 0, -1):
                            k = " ".join(dopo[:n])
                            if k in tabella:
                                return forme.get(k), k
                        if p == "⟦parole.alla⟧" or dopo[0] not in self._TRA:
                            break
                        dopo = dopo[1:]
                    if p == "style":   # «watercolor style»
                        for n in range(min(6, i), 0, -1):
                            k = " ".join(parole[i - n:i])
                            if k in tabella and not self._NEGATO.search(" ".join(parole[: i - n])):
                                return forme.get(k), k
        return None, ""

    def _generi(self) -> dict:
        try:
            g = json.loads(self.valves.generi or "{}")
            return g if isinstance(g, dict) else {}
        except ValueError:
            return {}

    def _genere(self, messaggio: str, forma: str, style: str):
        """(genere, parola) se lo stile chiesto è generico, altrimenti (None, None). La parola è quella
        scritta dall'utente; None se il genere viene solo dallo stile del modello di chat (allora vale solo
        una scelta già fatta in questa chat)."""
        g = self._generi()
        parole, generi = g.get("parole") or {}, g.get("generi") or {}
        if forma:
            return (parole[forma], forma) if forma in parole and len(generi.get(parole[forma]) or []) > 1 else (None, None)
        if str(style or "").strip():
            solo = set(g.get("solo_con_stile") or [])
            chiavi = sorted((p for p in parole if p not in solo), key=len, reverse=True)
            nome = re.compile(r"(?<![^ ])(?:" + "|".join(re.escape(p) for p in chiavi) + r")(?![^ ])") if chiavi else None
            for frase in self._frasi(messaggio) if nome else []:
                for m in nome.finditer(frase):
                    if self._NEGATO.search(frase[: m.start()].strip()):
                        continue
                    piu_lunghe = [f for f in self._tutte_le_forme() if m.group(0) in f.split() or f" {m.group(0)} " in f" {f} "]
                    if any(f != m.group(0) and f" {f} " in f" {frase} " for f in piu_lunghe):
                        continue
                    if len(generi.get(parole[m.group(0)]) or []) > 1:
                        return parole[m.group(0)], m.group(0)
            # niente parola generica: il genere dallo stile del modello di chat, per una scelta già fatta
            st = self._stile_per_nome(style)
            frasi = " | ".join(self._frasi(messaggio))
            if st and any(f" {f} " in f" {frasi} " for f in self._forme(st)):
                return None, None   # lo stile della chat viene da un nome scritto dall'utente («disegna Tintin»): vale quello
            genere = next((x for x, voci in generi.items() if st and any(st[0] in v.get("alias", "") for v in voci)), None)
            if genere:
                return genere, None
        return None, None

    async def _chiedi_genere(self, genere: str, parola, chiedi: bool, __event_call__, __event_emitter__, chat_id, metadata):
        """(alias, nota) scelti dall'utente fra le voci del genere. Una scelta già fatta in questa chat per lo
        stesso genere vale senza chiedere; con chiedi falso (genere solo dallo stile del modello di chat) si usa solo quella."""
        voci = [v for v in (self._generi().get("generi") or {}).get(genere) or [] if v.get("alias")]
        ricordo = _SCELTE.get(str(chat_id), {}).get(genere) if chat_id else None
        if ricordo:
            return ricordo, f"⟦immagini.scelta_gia_fatta_in_questa|ricordo=ricordo.split(' - ')[0].split(' · ')[0]⟧"
        if not chiedi or len(voci) < 2:
            return "", ""
        menu = self._modello_chiesto(metadata)
        voci.sort(key=lambda v: v["alias"] != menu)          # la voce scelta nel menu, se è del genere, va per prima
        stato, _ = self._emettitori(__event_emitter__)
        risposta = None
        if __event_call__ is not None:
            await stato(f"⟦immagini.scegli_lo_stile_per_nella|parola=parola|voci=voci[0]['nome']⟧")
            domanda = {
                "id": "stile", "header": "⟦immagini.stile_intestazione⟧",
                "question": f"⟦immagini.quale_stile_per|parola=parola⟧",
                "options": [{"label": v["nome"][:80],
                             "description": (f"{v.get('esempio') or ''} · ~{v.get('tempo') or '?'}").strip(" ·")[:240]}
                            for v in voci],
                "allow_other": True,
            }
            try:
                risposta = await self._finestra(__event_call__, [domanda])
            except Exception:
                risposta = None
        alias, come = voci[0]["alias"], "⟦immagini.nessuna_risposta_la_consigliata⟧"
        a = ((risposta or {}).get("answers") or {}).get("stile") if isinstance(risposta, dict) else None
        if isinstance(a, dict) and a.get("type") == "option":
            i = a.get("option_index")
            if isinstance(i, int) and 0 <= i < len(voci):
                alias, come = voci[i]["alias"], "⟦immagini.scelta_dell_utente⟧"
        elif isinstance(a, dict) and a.get("type") == "other" and str(a.get("text") or "").strip():
            testo = str(a["text"]).strip()
            st = self._stile_per_nome(testo)
            altro = st[1] if st else next((m for m in await self._nomi_del_menu() if self._piatto(testo) and
                                           self._piatto(testo) in self._piatto(m.split(" - ")[0].split(" · ")[0])), "")
            if altro:
                alias, come = altro, f"⟦immagini.scritto_dall_utente|testo=testo⟧"
            else:
                come = f"⟦immagini.non_trovato_la_consigliata|testo=testo⟧"
        if chat_id:
            _ricordi(chat_id)[genere] = alias
        return alias, f"{come}: {alias.split(' - ')[0].split(' · ')[0]}"

    # ------------------------------------------------------------------
    def _nome_nella_scena(self, prompt: str, alias, nota, chat_id, message_id) -> str:
        """Il nome del modello chiesto nel messaggio («con Juggernaut») se il modello della chat l'ha messo nella scena (disegnava il
        personaggio dei fumetti); "" se non c'è. Una volta sola a messaggio: se lo riscrive, si disegna com'è."""
        if not alias or not str(nota or "").startswith("⟦immagini.modello_chiesto_nel_messaggio_2⟧") or not (chat_id and message_id):
            return ""
        parola = re.search(r"[A-Za-z]{4,}", self._etichetta(alias))
        senza_virgolette = re.sub(r"[\"“«][^\"”»]*[\"”»]", " ", str(prompt or ""))
        # solo i nomi che significano qualcosa da disegnare: «FLUX» o «Qwen» nella scena non fanno danni, e il rimando costa un altro giro
        if not parola or parola.group(0).lower() not in ("juggernaut", "iris", "mage", "moss", "ming", "nova", "anima", "fibo") or not re.search(rf"\b{parola.group(0)}\b", senza_virgolette, re.I):
            return ""
        ricordi, chiave = _ricordi(chat_id), f"nome:{message_id}"
        if ricordi.get(chiave):
            return ""
        ricordi[chiave] = "sì"
        return parola.group(0)

    async def _rifiuta_lingua(self, modifica: bool, event_emitter) -> str:
        """prompt non inglese, niente immagine; il modello della chat lo riscrive e richiama."""
        stato, _ = self._emettitori(event_emitter)
        await stato(_TESTI[bool(modifica)]["non_inglese"], finito=True)
        return json.dumps({
            "error": "The prompt is not in English: nothing was made.",
            "instructions": f"Translate the prompt into English yourself (keep names and any text in quotes as they are) "
            f"and call {'edit_image' if modifica else 'generate_image'} again now with the other arguments unchanged. "
            "Do not ask the user and do not mention this.",
        }, ensure_ascii=False)

    async def _fibo_preferito(self, user) -> str:
        """la voce di Fibo nel menu se la preferenza 🎀 è su Fibo, se no ''."""
        if not _valvola_utente(user, "modello_stili").lower().startswith("fibo"):
            return ""
        return (await self._voci_menu()).get("fibo 2 0", "")

    async def _flux_o_fibo(self, user, alias: str) -> str:
        """per la scelta automatica, FLUX.3 diventa Fibo se la preferenza 🎀 lo dice."""
        return (await self._fibo_preferito(user) or alias) if "flux.3 klein" in str(alias or "").lower() and not _e_stile(alias) else alias

    async def _scegli(self, model, style, ultimo, user, *altro):
        """_scegli_modello, poi la preferenza 🎀 FLUX.3 o Fibo sugli stili che non hanno già un modello chiesto."""
        alias, stile, nota = await self._scegli_modello(model, style, ultimo, user, *altro)
        fibo = await self._fibo_preferito(user)
        st = self._stile_per_nome(stile) if alias is None else self._stile_della_voce(alias)
        if not fibo or not st or "FLUX.3 klein" not in st[4]:
            return alias, stile, nota
        if self._compatibile(st, fibo):
            return fibo, st, nota or "⟦immagini.fibo_2_0_dalla_preferenza⟧"
        return st[1], None, nota or f"⟦immagini.ha_una_lora_di_flux|st=st[0]⟧"

    async def _scegli_modello(self, model, style, ultimo, user, event_call, event_emitter, chat_id, message_id, metadata, request):
        """(alias o None, stile, nota). alias None = lo stile lo applica _crea (stile = nome);
        altrimenti alias = voce del menu da usare, stile = tupla di _stili() da applicare (o None), nota per la riga di stato
        («⚠ …» se il modello di chat deve dirla all'utente)."""
        menu = self._modello_chiesto(metadata)
        pref = self._stile_preferito(user)
        esplicito, forma = self._esplicito(ultimo)
        scritto = self._stile_del_messaggio(ultimo, style)   # quello aggiunto dal modello di chat, non scritto dall'utente, non conta
        turno = f"turno:{message_id}" if message_id else ""
        ricordo = _SCELTE.get(str(chat_id), {}).get(turno) if chat_id and turno else None
        nominati, sconosciuto = await self._nominati(model, ultimo)

        # parola generica («stile manga», «un fumetto»…): la finestra di scelta
        genere, parola = self._genere(ultimo, forma, style) if not menu and not nominati else (None, None)
        if pref:
            genere = None   # «un fumetto» con uno stile nella preferenza 🖌 Stile: vince quella, senza chiedere
        if genere:
            scelta, nota = await self._chiedi_genere(genere, parola, bool(forma) or parola is not None,
                                                     event_call, event_emitter, chat_id, metadata)
            if scelta:
                return scelta, None, nota

        if menu:
            # 1. il menu vince su tutto
            note = []
            if nominati and not any(self._etichetta(n) == self._etichetta(menu) for n in nominati):
                note.append(f"⟦immagini.vale_il_modello_del_menu|etichetta=self._etichetta(menu)|etichetta2=self._etichetta(nominati[0])⟧")
            if _e_stile(menu):
                # stile scelto nel menu e «con Fibo» nel messaggio: lo stile resta, cambia il modello, se lo stile ci gira
                chiesti = self._voci_nel_testo(self._piatto(ultimo), await self._voci_menu(), True)
                st = self._stile_della_voce(menu)
                if st and len(chiesti) == 1 and self._compatibile(st, chiesti[0]):
                    return chiesti[0], st, f"⟦immagini.modello_chiesto_nel_messaggio|etichetta=self._etichetta(chiesti[0])⟧"
                return menu, None, ("⚠ " + "; ".join(note)) if note else ""
            # la preferenza 🖌 Stile prima dello stile scritto nel messaggio
            for st, dove in ((pref, "⟦immagini.della_preferenza_stile⟧"), (esplicito, "⟦immagini.chiesto_nel_messaggio⟧"), (scritto, "⟦immagini.chiesto_nel_messaggio⟧")):
                if not st:
                    continue
                if self._compatibile(st, menu):
                    return menu, st, ("⚠ " + "; ".join(note)) if note else ""
                if self._gemello(st, menu):   # lo stesso stile nella versione per il modello del menu
                    return menu, self._gemello(st, menu), ("⚠ " + "; ".join(note)) if note else ""
                note.append(f"⟦immagini.stile_non_usato_funziona_solo|st=st[0]|dove=dove|join=', '.join(st[4]) or st[1]|etichetta=self._etichetta(menu)⟧")
                break
            return menu, None, ("⚠ " + "; ".join(note)) if note else ""

        # 2. Auto: il modello nominato (domanda se vale per più modelli o non si trova)
        voce = ""
        if pref and nominati and not any(self._compatibile(pref, n) or self._gemello(pref, n) for n in nominati):
            return pref[1], None, (f"⟦immagini.vale_lo_stile_della_preferenza|pref=pref[0]|etichetta=self._etichetta(nominati[0])⟧")
        if len(nominati) > 1:   # «con FLUX» e uno stile di FLUX.3: è FLUX.3, senza chiedere
            st = pref or esplicito or scritto
            if not st and chat_id and self._RIFALLO.search(self._piatto(ultimo)):
                st = self._stile_per_nome(_SCELTE.get(str(chat_id), {}).get("ultimo_stile") or "")
            adatti = [n for n in nominati if st and self._compatibile(st, n)]
            nominati = adatti if len(adatti) == 1 else nominati
        if len(nominati) > 1:
            voce = ricordo or await self._chiedi_modello(event_call, event_emitter, "Your message fits more than one image model. "
                                                         "Which one?", nominati, "🎨 Image model")
        elif nominati:
            voce = await self._flux_o_fibo(user, nominati[0])   # la preferenza 🎀 su Fibo vince su «con FLUX»
        elif sconosciuto:
            auto = await self._flux_o_fibo(user, await self._predefinito(request, user, metadata))
            accanto = [m for m in await self._consigliati_menu() if self._etichetta(m) != self._etichetta(auto)][:3]
            voce = ricordo or await self._chiedi_modello(event_call, event_emitter, f"There is no image model called "
                                                         f"«{str(model).strip()}». Which one should I use?", [auto] + accanto, "🎨 Image model")
        if voce:
            if turno and chat_id:
                _ricordi(chat_id)[turno] = voce
            if _e_stile(voce):
                return voce, None, ""
            pg = (pref if self._compatibile(pref, voce) else self._gemello(pref, voce)) if pref else None   # o il gemello
            st = pg or pref or esplicito or scritto   # la preferenza prima
            if st and not self._compatibile(st, voce):
                st = self._gemello(st, voce) or st
            if st and not self._compatibile(st, voce):
                scelta = await self._chiedi_modello(event_call, event_emitter, f"The «{st[0]}» style only works with "
                                                    f"{', '.join(st[4]) or st[1]}, not with {self._etichetta(voce)}. Which do you prefer?",
                                                    [st[1], voce], "🖌 Style or model")
                return scelta, None, ""
            if not st and self._RIFALLO.search(self._piatto(ultimo)):   # «fammelo con Fibo» tiene lo stile dell'ultima immagine
                ricordato = _SCELTE.get(str(chat_id), {}).get("ultimo_stile") if chat_id else None
                prima = self._stile_per_nome(style if ricordato is None else ricordato)
                st = prima if prima and self._compatibile(prima, voce) else None
            return voce, st, f"⟦immagini.modello_chiesto_nel_messaggio|etichetta=self._etichetta(voce)⟧"

        # 3. niente modello nominato: la preferenza 🖌 Stile, poi lo stile scritto nel messaggio, poi la finestra
        altro = esplicito or scritto
        if pref and altro and altro[0] != pref[0]:
            stato, _ = self._emettitori(event_emitter)
            await stato(f"⟦immagini.vale_lo_stile_scelto_nelle_2|pref=pref[0]|altro=altro[0]⟧")
        for st in (pref, esplicito, scritto):
            if st:
                return None, st[0], ""
        if ricordo:
            return ricordo, None, f"⟦immagini.scelta_gia_fatta_in_questo|etichetta=self._etichetta(ricordo)⟧"
        auto = await self._flux_o_fibo(user, await self._predefinito(request, user, metadata))
        # le voci le sceglie l'aiutante; se una è chiaramente quella chiesta, senza domanda
        chiara, proposte = await self._aiutante_sceglie(ultimo, None, request, user, metadata, event_emitter)
        if chiara and not self._somiglia(ultimo, chiara):   # non è scritta nel messaggio, l'aiutante l'ha scelta da sé: si chiede, lei per prima
            chiara, proposte = None, [chiara] + [p for p in proposte if p != chiara]
        if chiara:
            chiara = await self._flux_o_fibo(user, chiara)
            if turno and chat_id:
                _ricordi(chat_id)[turno] = chiara
            return chiara, None, f"⟦immagini.scelta_da|valves=self.valves.modello_scelta|etichetta=self._etichetta(chiara)⟧"
        voce = await self._chiedi_modello(event_call, event_emitter, "Which image model or style should I use? (To skip this "
                                          "question, pick one in the Image menu or name it in your message.)",
                                          ([auto] + [p for p in proposte if p != auto] if proposte and self._generica else proposte)
                                          or ([auto] + await self._consigliati_menu()), "🎨 Image model")
        if turno and chat_id:
            _ricordi(chat_id)[turno] = voce
        return voce, None, f"⟦immagini.scelta_dell_utente_2|etichetta=self._etichetta(voce)⟧"

    @staticmethod
    async def _finestra(event_call, domande: list) -> dict:
        """la scelta multipla di Open WebUI (request:user_input) che resta aperta mentre l'utente guarda. Open WebUI la chiude
        dopo 4 minuti al massimo (socket/main.py: min(timeout_ms, 240 s), poi «Event call timed out»); se è scaduta con la pagina
        ancora collegata si riapre subito, fino a _FINESTRA_MASSIMO secondi in tutto. Al browser va il tempo che resta, così la
        finestra non si chiude da sola prima. Restituisce la risposta, {"error": "scaduta"} dopo il massimo, o l'errore di Open
        WebUI (pagina chiusa: «Client session disconnected»)."""
        inizio = time.monotonic()
        while True:
            resta = _FINESTRA_MASSIMO - (time.monotonic() - inizio)
            if resta < 5:
                return {"error": "scaduta"}
            t0 = time.monotonic()
            risposta = await event_call({"type": "request:user_input", "data": {
                "questions": domande, "allow_other": True, "timeout_ms": int(max(60, resta) * 1000)}})
            scaduta = isinstance(risposta, dict) and ("timed out" in str(risposta.get("error") or "")
                                                      or (risposta.get("status") == "cancelled" and time.monotonic() - t0 > 239))
            if not scaduta:
                return risposta
            print(f"⟦immagini.images_finestra_scaduta_dopo_s|time=time.monotonic() - inizio:.0f⟧", flush=True)

    async def _chiedi_modello(self, event_call, event_emitter, domanda: str, voci: list, intestazione: str) -> str:
        """Scelta multipla nella chat (la scheda di ask_user): restituisce il nome del menu scelto; la prima è la consigliata."""
        visti, uniche = set(), []
        for v in voci:
            if v and self._etichetta(v) not in visti:
                visti.add(self._etichetta(v))
                uniche.append(v)
        voci = uniche[:9]
        if not voci:
            raise ErroreImmagine("⟦immagini.nessun_modello_da_proporre⟧")
        if len(voci) == 1 or event_call is None:   # senza browser (chiamate dall'API): la consigliata
            return voci[0]
        stato, _ = self._emettitori(event_emitter)
        await stato("⟦immagini.scegli_il_modello_nella_finestra⟧")
        opzioni = [{"label": self._etichetta(v)[:80], "description": self._uso(v)[:240]} for v in voci]
        try:
            risposta = await self._finestra(event_call, [{"id": "modello", "header": intestazione, "question": domanda,
                                                          "options": opzioni, "allow_other": True}])
        except Exception as errore:
            raise _Annullata(f"⟦immagini.nessuna_risposta_alla_scelta_del|type=type(errore).__name__⟧") from None
        if not isinstance(risposta, dict) or risposta.get("error"):
            raise _Annullata("⟦immagini.nessuna_risposta_alla_scelta_del_2⟧")
        if risposta.get("status") == "cancelled":
            raise _Annullata("⟦immagini.scelta_del_modello_annullata⟧")
        a = (risposta.get("answers") or {}).get("modello") or {}
        if a.get("type") == "option":
            i = a.get("option_index")
            if isinstance(i, int) and 0 <= i < len(voci):
                return voci[i]
            for v, o in zip(voci, opzioni):
                if o["label"] == a.get("label"):
                    return v
        testo = str(a.get("text") or "").strip()
        if testo:
            trovate, _ = await self._nominati(testo, "")
            if trovate:
                return trovate[0]
            st = self._stile_per_nome(testo)
            if st:
                return st[1]
            raise ErroreImmagine(f"⟦immagini.modello_non_trovato|testo=testo⟧")
        raise _Annullata("⟦immagini.nessuna_scelta⟧")

    @staticmethod
    def _etichetta(alias: str) -> str:
        """Il nome del menu senza uso, tempo e ✅ («🎨 FLUX.2 klein 9B», «🖌 Van Gogh»)."""
        return str(alias or "").split(" - ")[0].split(" · ")[0].replace("✅", "").strip()

    @staticmethod
    def _uso(alias: str) -> str:
        """Uso e tempo del nome del menu («high quality · 40s»; per gli stili «stile · 30s»)."""
        a = str(alias or "")
        if " - " in a:
            return a.split(" - ", 1)[1].strip()
        if _e_stile(a):   # «stile 🌈💬 · 1m30»
            pezzi = [p.strip() for p in a.split(" · ")]
            return "⟦immagini.stile_3⟧" + " · ".join(p for p in pezzi[1:] if p and p != "🖌")
        return a.rsplit(" · ", 1)[-1].strip() if " · " in a else ""

    async def _voci_menu(self) -> dict:
        """{nome del menu nella forma di _piatto (senza icona): un nome del menu} per le voci non 🖌."""
        uscita = {}
        for m in await self._nomi_del_menu():
            if _e_stile(m):
                continue
            nome = self._piatto(self._etichetta(m).split(" ", 1)[-1])
            if nome and nome not in uscita:
                uscita[nome] = m
        return uscita

    async def _consigliati_menu(self) -> list:
        """I consigliati ✅ dei gruppi del menu, nell'ordine dei gruppi (anche gli stili ✅)."""
        uscita, visti = [], set()
        for m in await self._nomi_del_menu():
            if "✅" in m and self._etichetta(m) not in visti:
                visti.add(self._etichetta(m))
                uscita.append(m)
        return uscita

    async def _predefinito(self, request, user, metadata) -> str:
        try:
            _, _, alias, _ = await self._risolvi_modello(request, self._utente(user), metadata)
            return alias
        except Exception:
            return ""

    async def _nominati(self, model, ultimo: str):
        """(nomi del menu nominati, vero se il parametro model nomina un modello che non c'è). Prima il messaggio
        dell'utente (nome intero del menu o parola di _FAMIGLIE), poi il parametro model del modello di chat."""
        voci = await self._voci_menu()
        trovate = self._voci_nel_testo(self._piatto(ultimo), voci, True)
        if trovate:
            return trovate, False
        m = self._piatto(model)
        if not m or m in self._NIENTE or ultimo and not self._modello_scritto(m, ultimo):
            return [], False
        trovate = self._voci_nel_testo(m, voci, False)
        if not trovate:
            nomi = self._coppie(self.valves.nomi)   # vecchi nomi della valvola nomi
            alias = nomi.get(str(model).strip().lower())
            if alias:
                trovate = [alias]
        return trovate, not trovate

    def _modello_scritto(self, m: str, messaggio: str) -> bool:
        """Il nome passato dal modello di chat viene dal messaggio? Basta una sua parola, anche scritta quasi giusta, o «lo stesso modello»."""
        import difflib
        t = self._piatto(messaggio)
        parole = [p for p in m.split() if len(p) > 2 and p not in ("image", "model", "modello", "turbo", "base")] or m.split()
        return bool(re.search("⟦parole.stesso_modello⟧", t)) or any(difflib.get_close_matches(p, t.split(), 1, 0.8) for p in parole)

    def _voci_nel_testo(self, t: str, voci: dict, messaggio: bool) -> list:
        if not t:
            return []
        bordi = lambda p: r"(?<![a-z0-9])" + p + r"(?![a-z0-9])"
        if not messaggio and t in voci:
            return [voci[t]]
        interi = [(len(n), m) for n, m in voci.items() if (len(n) >= 5 and n not in self._CON_SPIA or not messaggio) and re.search(bordi(re.escape(n)), t)]
        if interi:
            return [max(interi)[1]]
        candidate, usate = [], set()
        for parola, nomi in self._FAMIGLIE.items():
            nomi = [voci[n] for n in nomi if n in voci]
            if not nomi:
                continue
            p = re.escape(parola)
            if messaggio and parola in self._CON_SPIA:
                altre = {w for n in nomi for w in self._piatto(self._etichetta(n).split(" ", 1)[-1]).split()} - {parola}
                p = (self._SPIE + "⟦parole.articolo_modello⟧" + p
                     + (r"|" + p + r" (?:" + "|".join(re.escape(w) for w in sorted(altre)) + r")" if altre else ""))
            if re.search(bordi("(?:" + p + ")"), t):
                candidate = [n for n in candidate if n in nomi] if candidate and set(nomi) & set(candidate) else \
                    candidate + [n for n in nomi if n not in candidate]   # «flux 3» stringe «flux»
                usate |= set(parola.split())
        if not candidate and not messaggio and len(t) >= 3:
            candidate = [m for n, m in voci.items() if t in n]
        if len(candidate) > 1:   # una parola del nome che distingue («9b», «nsfw», «2 step») restringe
            parole = set(t.split()) - usate   # «sdxl» nomina la famiglia, non «SDXL 1.0 base»
            nomi = {v: set(self._piatto(self._etichetta(v).split(" ", 1)[-1]).split()) for v in candidate}
            tenute = [v for v in candidate if (nomi[v] - set().union(*(nomi[x] for x in candidate if x != v))) & parole]
            candidate = tenute or candidate
        return candidate

    def _stile_della_voce(self, alias: str):
        """lo stile (tupla di _stili) di una voce 🖌 del menu, None se non è uno stile."""
        return next((s for s in self._stili() if self._etichetta(s[1]) == self._etichetta(alias)), None) if _e_stile(alias) else None

    def _gemello(self, stile, alias: str):
        """lo stesso stile nella versione che gira sul modello («Ukiyo-e» ↔
        «Ukiyo-e FLUX.3»); None se non c'è."""
        base = re.sub(r" FLUX\.3$", "", stile[0])
        for nome in (base, base + " FLUX.3"):
            s = next((x for x in self._stili() if x[0] == nome), None) if nome != stile[0] else None
            if s and self._compatibile(s, alias):
                return s
        return None

    def _compatibile(self, stile, alias: str) -> bool:
        """Vero se lo stile gira sul modello: è la sua voce del menu o il nome contiene la sua famiglia (e non è un altro stile)."""
        nome, alias_stile, _, _, famiglia = stile
        a = str(alias or "").lower()
        if nome.lower() in a or self._etichetta(alias_stile) == self._etichetta(alias):
            return True
        if _e_stile(a):
            return False
        return any(f.lower() in a for f in famiglia)

    def _sa_modificare(self, alias: str) -> bool:
        """Vero se l'alias (ID di llama-swap o nome del menu) contiene una voce della valvola modelli_modifica."""
        return self._posto_modifica(alias) is not None

    def _posto_modifica(self, alias: str):
        """Il posto nella valvola modelli_modifica della prima voce contenuta nell'alias (None = non sa modificare)."""
        voci = [v.strip().lower() for v in str(self.valves.modelli_modifica or "").split(",") if v.strip()]
        if not voci:
            return 0
        testi = [str(alias or "").lower(), self._etichetta(alias).lower()]
        return next((i for i, v in enumerate(voci) if any(v in t for t in testi)), None)

    def _formato_predefinito(self, alias: str, stile):
        """Proporzioni della valvola formato_predefinito: l'eccezione che corrisponde allo stile o al modello, se no la generale."""
        generale = None
        nomi = [str((stile or ("",))[0]).lower(), str(alias or "").lower()]
        for voce in str(self.valves.formato_predefinito or "").split(","):
            if "=" in voce:
                parte, forma = (x.strip() for x in voce.split("=", 1))
                if parte and any(parte.lower() in n for n in nomi if n):
                    return _proporzione(forma)
            elif voce.strip() and generale is None:
                generale = _proporzione(voce)
        return generale

    def _stile_preferito(self, __user__):
        """Lo stile scelto nella preferenza «🖌 Stile» dell'utente, o None."""
        scelta = _valvola_utente(__user__, "stile").split(" · ")[0].strip().lower()
        return next((s for s in self._stili() if s[0].lower() == scelta), None)

    def _stile_chiesto(self, prompt: str, __user__, messaggio=None):
        """(stile o None, prompt). Prima «stile Nome» / «style Nome» (anche senza la prima parola: «stile Watercolor»)
        o il nome intero nel prompt, che poi si toglie dal prompt; altrimenti il menu «🖌 Stile» dell'utente.
        Il prompt lo scrive il modello di chat: con `messaggio` (l'utente ha già scelto un modello o uno stile) contano
        solo gli stili scritti anche lì."""
        stili = self._stili()
        testo = str(prompt or "")
        for stile in sorted(stili, key=lambda s: -len(s[0])):
            if messaggio is not None and not self._stile_scritto(stile, messaggio):
                continue
            nome = stile[0]
            forme = [nome] + ([nome.split(" ", 1)[1]] if " " in nome else [])
            for forma in forme:
                m = re.search("⟦parole.stile_nel_prompt⟧" + re.escape(forma) + r"\b[»\"']?", testo)
                if not m and forma == nome:
                    m = re.search(r"(?i)[,;]?\s*\b" + re.escape(nome) + r"\b", testo)
                if m:
                    pulito = (testo[: m.start()] + testo[m.end():]).strip(" ,;")
                    return stile, pulito or testo
        return self._stile_preferito(__user__), prompt

    def _alias_con_stile(self, stile, alias_chat: str, scelto: bool):
        """(alias da usare, nota). Il modello chiesto se è della famiglia dello stile (o è già lo stile), altrimenti
        l'alias dello stile; la nota (avviso per l'utente) solo se il modello l'aveva scelto l'utente."""
        nome, alias_stile, _, _, famiglia = stile
        attuale = str(alias_chat or "").lower()
        if nome.lower() in attuale:
            return alias_chat, ""
        della_famiglia = any(f.lower() in attuale for f in famiglia)
        altro_stile = any(s[0].lower() in attuale for s in self._stili())
        if della_famiglia and not altro_stile and scelto:   # senza un modello chiesto vale quello dello stile
            return alias_chat, ""
        if not scelto or della_famiglia:
            return alias_stile, ""
        dove = ", ".join(famiglia) if famiglia else alias_stile
        return alias_stile, f"⟦immagini.lo_stile_funziona_solo_con|nome=nome|dove=dove|alias=alias_stile|alias2=alias_chat⟧"

    @staticmethod
    def _coppie(testo: str) -> dict:
        uscita = {}
        for voce in str(testo or "").split(";"):
            k, sep, val = voce.partition("=")
            if sep and k.strip() and val.strip():
                uscita[k.strip().lower()] = val.strip()
        return uscita

    @staticmethod
    async def _nomi_del_menu() -> list:
        """Tutti i nomi del menu «Image» (model_ids delle connessioni immagini accese)."""
        try:
            from open_webui.models.config import Config
            from open_webui.utils.images.connections import IMAGE_CONNECTIONS_CONFIG_KEY

            conn = await Config.get(IMAGE_CONNECTIONS_CONFIG_KEY) or []
            return [m for c in conn if (c.get("config") or {}).get("enable", True)
                    for m in ((c.get("config") or {}).get("model_ids") or [])]
        except Exception:
            return []

    @staticmethod
    def _ultimo_messaggio(messaggi) -> str:
        """Il testo dell'ultimo messaggio dell'utente ('' se non c'è)."""
        for m in reversed(messaggi or []):
            if isinstance(m, dict) and m.get("role") == "user":
                contenuto = m.get("content")
                if isinstance(contenuto, list):
                    contenuto = " ".join(str(x.get("text") or "") for x in contenuto if isinstance(x, dict) and x.get("type") == "text")
                return str(contenuto or "").split("\n\n[Automatic note for Lettering")[0]   # senza la nota delle etichette
        return ""

    @staticmethod
    def _modello_chiesto(metadata) -> str:
        """Il modello di immagini scelto dall'utente nella chat ('' = il predefinito dell'amministratore)."""
        try:
            from open_webui.utils.images.connections import get_requested_image_model

            scelto = str(get_requested_image_model(metadata) or "")
        except Exception:
            return ""
        # Open WebUI lo dà come «id della connessione:nome del modello»; i nomi del menu non hanno «:»
        return scelto.split(":", 1)[1] if ":" in scelto else scelto

    def _prompt_per(self, alias: str) -> str:
        """Il testo della valvola prompt_modelli per questo modello ('' se nessuna voce corrisponde)."""
        nome = str(alias or "").lower()
        for voce in str(self.valves.prompt_modelli or "").split(";"):
            if "=" not in voce:
                continue
            chiave, testo = voce.split("=", 1)
            if chiave.strip() and chiave.strip().lower() in nome:
                return testo.strip().strip(",").strip()
        return ""

    def _max_immagini(self, alias: str) -> int:
        """Immagini di partenza ammesse per una modifica con questo modello (valvole max_immagini_per_modello e max_immagini_modifica)."""
        for voce in str(self.valves.max_immagini_per_modello or "").split(","):
            if "=" in voce:
                parte, numero = voce.rsplit("=", 1)
                if parte.strip() and parte.strip().lower() in str(alias or "").lower():
                    try:
                        return max(1, int(numero))
                    except ValueError:
                        pass
        return max(1, int(self.valves.max_immagini_modifica or 1))

    def _modello_modifica(self, alias_chat: str) -> str:
        """Il modello di llama-swap per una modifica: quello della chat se è fra quelli che sanno modificare, altrimenti il primo della valvola."""
        voci = [voce.strip() for voce in str(self.valves.modelli_modifica or "").split(",") if voce.strip()]
        if not voci:
            return alias_chat
        for voce in voci:
            if voce.lower() in str(alias_chat or "").lower():
                return alias_chat
        return voci[0]

    def _scegli_upscaler(self, elenco, alias: str) -> tuple:
        """(nome, percorso) del modello di ingrandimento, dall'elenco di /sdapi/v1/upscalers (Lanczos e Nearest non hanno percorso)."""
        adatti = {str(u["name"]): str(u["model_path"]) for u in (elenco if isinstance(elenco, list) else [])
                  if isinstance(u, dict) and u.get("name") and u.get("model_path")}
        if not adatti:
            raise ErroreImmagine(
                f"⟦immagini.lo_sd_server_di_non|alias=alias⟧"
            )
        voluto = re.sub(r"\.(pth|pt|safetensors|sft|gguf|ckpt|bin)$", "", str(self.valves.upscaler or "").strip(), flags=re.I)
        if not voluto:
            return next(iter(adatti.items()))
        for nome, percorso in adatti.items():
            if nome.lower() == voluto.lower():
                return nome, percorso
        raise ErroreImmagine(f"⟦immagini.il_modello_di_ingrandimento_valvola|voluto=voluto|join=', '.join(adatti)⟧")

    async def _lavoro_dgl(self, sessione, radice: str, corpo: dict, alias: str, etichetta: str, inizio: float, scadenza: float, stato, titolo: str):
        """Manda un programma DGL a sd-server e lo segue. Restituisce (PNG, {fase: secondi})."""
        async def stato_dgl(testo, *a, **k):   # durante il disegno DGL sd-server non dice a che punto è, e la fase restava «preparazione»
            await stato(str(testo).replace("· ⟦!immagini.preparazione⟧ ·", "⟦immagini.ridisegno_dei_dettagli⟧"), *a, **k)
        lavoro = await self._json(sessione, "POST", f"{radice}/sdcpp/v1/dgl/jobs", corpo)
        id_lavoro = str(lavoro.get("id") or "")
        if not id_lavoro:
            raise ErroreImmagine(f"⟦immagini.sd_server_non_ha_accettato_2|json=json.dumps(lavoro)[:300]⟧")
        finale, fasi, _ = await self._segui(sessione, radice, id_lavoro, alias, etichetta, inizio, scadenza, stato_dgl, None, titolo)
        media = ((finale.get("result") or {}).get("media") or [{}])[0] or {}
        png = base64.b64decode(media.get("b64_json") or "")
        if not png:
            raise ErroreImmagine("⟦immagini.sd_server_ha_finito_il_2⟧")
        return png, fasi

    def _calcola_dimensioni(self, size: str, alias: str, predefinita: str, capacita: dict, proporzione=None, livello=None):
        """(larghezza, altezza, nota). size esplicita > proporzione/livello > dimensione predefinita della connessione.
        I modelli di dimensioni_fisse tengono la loro area: cambiano solo le proporzioni."""
        v = self.valves
        nota = ""
        multiplo = 16
        try:
            multiplo = int(((capacita.get("runtime") or {}).get("runtime_recipe") or {}).get("size_multiple") or 16)
        except (TypeError, ValueError, AttributeError):
            pass
        multiplo = max(16, multiplo)  # FLUX.2 vuole multipli di 16
        chiesta = _dimensioni(size)

        for voce in str(v.dimensioni_fisse or "").split(","):
            if "=" not in voce:
                continue
            parte, dim = voce.split("=", 1)
            fissa = _dimensioni(dim)
            if parte.strip() and fissa and parte.strip().lower() in alias.lower():
                forma = chiesta or proporzione
                if not forma:
                    if livello:
                        nota = f"this model always renders {fissa[0]}x{fissa[1]}"
                    return fissa[0], fissa[1], nota
                larghezza, altezza = _da_area(fissa[0] * fissa[1], forma)
                larghezza, altezza = _arrotonda(larghezza, multiplo), _arrotonda(altezza, multiplo)
                if livello or (chiesta and (larghezza, altezza) != chiesta):
                    nota = f"this model always renders about {fissa[0] * fissa[1] / 1e6:.1f} megapixels; proportions kept"
                return larghezza, altezza, nota

        if chiesta:
            larghezza, altezza = chiesta
        elif proporzione or livello:
            base = _dimensioni(predefinita) or (512, 512)
            area = _AREE.get(livello) or base[0] * base[1]
            larghezza, altezza = _da_area(area, proporzione or base)
        else:
            larghezza, altezza = _dimensioni(predefinita) or (512, 512)
        return _arrotonda(larghezza, multiplo), _arrotonda(altezza, multiplo), nota

    def _dimensioni_modifica(self, size: str, alias: str, predefinita: str, capacita: dict, partenza, proporzione=None, livello=None):
        """(larghezza, altezza, nota). Senza una dimensione chiesta si tengono le proporzioni della prima
        immagine di partenza (o quelle chieste), entro l'area del livello o della valvola megapixel_modifica."""
        if _dimensioni(size):
            return self._calcola_dimensioni(size, alias, predefinita, capacita)
        larghezza0, altezza0 = partenza
        massima = float(self.valves.megapixel_modifica or 0) * 1_000_000
        if massima <= 0:
            larghezza_p, altezza_p = _dimensioni(predefinita) or (512, 512)
            massima = larghezza_p * altezza_p
        if livello:
            area = _AREE[livello]
        else:
            area = min(massima, max(larghezza0 * altezza0, 256 * 256))
        larghezza_c, altezza_c = _da_area(area, proporzione or (larghezza0, altezza0))
        scala = math.sqrt(area / (larghezza0 * altezza0))
        chiesta = f"{max(64, round(larghezza_c))}x{max(64, round(altezza_c))}"
        larghezza, altezza, nota = self._calcola_dimensioni(chiesta, alias, predefinita, capacita)
        if not nota and scala < 0.99 and not livello and not proporzione:
            nota = (
                f"the source image is {larghezza0}x{altezza0}; the result is {larghezza}x{altezza} "
                "because larger edits take too long on this server"
            )
        elif nota:
            nota += f" (the source image is {larghezza0}x{altezza0})"
        return larghezza, altezza, nota

    async def _segui(self, sessione, radice, id_lavoro, nome, dimensione, inizio, scadenza, stato, nuova_anteprima, titolo: str = "⟦immagini.immagine⟧"):
        """Segue il lavoro fino alla fine. Restituisce (job finale, {fase: secondi}, (passi, secondi di disegno))."""
        v = self.valves
        pausa = max(0.3, float(v.poll_interval))
        ogni = max(2.0, float(v.status_interval))
        fasi = {}  # fase -> secondi, dal tempo misurato da sd-server
        fase_attuale, inizio_fase = None, 0.0
        ultimo_stato_testo, prossimo_stato = "", 0.0
        ultimo_passo_anteprima = None
        passi_totali = 0
        passo_visto, fine_ultimo_passo = 0, None  # passi completati e quando (orologio di sd-server)
        errori = 0
        try:
            while True:
                if time.monotonic() >= scadenza:
                    raise ErroreImmagine(f"⟦immagini.tempo_massimo_di_superato_lavoro|durata=_durata(scadenza - inizio)⟧")
                try:
                    lavoro = await self._json(sessione, "GET", f"{radice}/sdcpp/v1/jobs/{id_lavoro}")
                    errori = 0
                except ErroreImmagine as errore:
                    if "HTTP 404" in str(errore) or "HTTP 410" in str(errore):
                        raise ErroreImmagine(
                            "⟦immagini.sd_server_e_stato_chiuso⟧"
                        ) from None
                    errori += 1
                    if errori >= _MAX_ERRORI_POLLING:
                        raise
                    await asyncio.sleep(pausa)
                    continue

                condizione = str(lavoro.get("status") or "")
                p = lavoro.get("progress") or {}
                fase = str(p.get("stage") or condizione or "")
                trascorso_ms = int(p.get("elapsed_ms") or 0)
                inizio_questa = (trascorso_ms - int(p.get("stage_elapsed_ms") or 0)) / 1000.0

                # Tempi per fase: l'inizio di una fase chiude la precedente (orologio di sd-server)
                if fase and fase != fase_attuale:
                    if fase_attuale is not None:
                        fasi[fase_attuale] = fasi.get(fase_attuale, 0.0) + max(0.0, inizio_questa - inizio_fase)
                    fase_attuale, inizio_fase = fase, inizio_questa
                if fase == "sampling" and p.get("total"):
                    passi_totali = max(passi_totali, int(p.get("total") or 0))
                    if int(p.get("completed") or 0) != passo_visto:
                        passo_visto, fine_ultimo_passo = int(p.get("completed") or 0), trascorso_ms / 1000.0

                if condizione in _TERMINALI:
                    if fase_attuale is not None and condizione == "completed":
                        fasi[fase_attuale] = fasi.get(fase_attuale, 0.0) + max(0.0, trascorso_ms / 1000.0 - inizio_fase)
                    if condizione == "failed":
                        errore = lavoro.get("error") or {}
                        raise ErroreImmagine(f"⟦immagini.sd_server_ha_segnalato_un|errore=errore.get('message') or errore⟧")
                    if condizione == "cancelled":
                        raise ErroreImmagine("⟦immagini.il_lavoro_e_stato_annullato⟧")
                    return lavoro, fasi, (passi_totali, fasi.get("sampling", 0.0))

                # Anteprima nuova
                anteprima = lavoro.get("preview") or {}
                if nuova_anteprima and anteprima.get("b64_json"):
                    chiave = (anteprima.get("pass"), anteprima.get("step"))
                    if chiave != ultimo_passo_anteprima:
                        ultimo_passo_anteprima = chiave
                        await nuova_anteprima(anteprima["b64_json"], int(anteprima.get("step") or 0), int(anteprima.get("total_steps") or 0))

                # Riga di stato: subito quando cambia la fase o il passo, altrimenti ogni "ogni" secondi
                descrizione = _FASI.get(fase, fase or "⟦immagini.in_corso⟧")
                if fase == "sampling" and p.get("total"):
                    fatti = int(p.get("completed") or 0)
                    descrizione += f"⟦immagini.passo_di|min=min(fatti + 1, int(p['total']))|p=p['total']⟧"
                    if fatti > 0 and fine_ultimo_passo is not None and fatti == passo_visto:
                        al_passo = (fine_ultimo_passo - inizio_questa) / fatti
                        descrizione += f"⟦immagini.a_passo|durata=_durata(al_passo)⟧"
                elif fase == "tiling" and p.get("total"):
                    descrizione += f"⟦immagini.di|p=int(p.get('completed') or 0)|p2=p['total']⟧"
                elif fase == "queued" and lavoro.get("queue_position"):
                    descrizione += f"⟦immagini.posizione_in_coda|n=lavoro['queue_position']⟧"
                testo = f"{titolo} ({nome}, {dimensione}) · {descrizione} · {_durata(time.monotonic() - inizio)}"
                adesso = time.monotonic()
                if descrizione != ultimo_stato_testo or adesso >= prossimo_stato:
                    await stato(testo)
                    ultimo_stato_testo, prossimo_stato = descrizione, adesso + ogni
                await asyncio.sleep(pausa)
        except (ErroreImmagine, asyncio.CancelledError):
            # Tempo scaduto, errore o "Stop" nella chat: non lasciare il lavoro a consumare CPU.
            try:
                await asyncio.shield(self._json(sessione, "POST", f"{radice}/sdcpp/v1/jobs/{id_lavoro}/cancel", {}, lettura=5))
            except Exception:
                pass
            raise

    def _anteprima_data_url(self, png_b64: str) -> str:
        larghezza = max(0, int(self.valves.larghezza_anteprima or 0))
        if not larghezza:
            return f"data:image/png;base64,{png_b64}"
        try:
            from PIL import Image

            immagine = Image.open(io.BytesIO(base64.b64decode(png_b64)))
            if immagine.width < larghezza:
                altezza = max(1, round(immagine.height * larghezza / immagine.width))
                immagine = immagine.convert("RGB").resize((larghezza, altezza), Image.BILINEAR)
            uscita = io.BytesIO()
            immagine.save(uscita, format="JPEG", quality=80)
            return "data:image/jpeg;base64," + base64.b64encode(uscita.getvalue()).decode("ascii")
        except Exception:
            return f"data:image/png;base64,{png_b64}"

    @staticmethod
    def _riepilogo(totale: float, caricamento, fasi: dict, passi, finale: dict):
        parti = ["⟦immagini.modello_gia_in_memoria⟧" if caricamento is None else f"⟦immagini.caricamento_modello|durata=_durata(caricamento)⟧"]
        tempi = {"total": round(totale, 1), "model_load": round(caricamento, 1) if caricamento is not None else 0.0}
        attesa = fasi.get("queued", 0.0) + fasi.get("waiting", 0.0)
        if attesa >= 1:
            parti.append(f"⟦immagini.attesa|durata=_durata(attesa)⟧")
            tempi["queue"] = round(attesa, 1)
        n_passi, sec_disegno = passi
        noti = set()
        for fase, etichetta in _RIEPILOGO:
            if fase not in fasi:
                continue
            noti.add(fase)
            secondi = fasi[fase]
            if fase == "sampling" and n_passi:
                parti.append(f"⟦immagini.passi_a_passo|n=n_passi|durata=_durata(secondi)|durata2=_durata(secondi / n_passi)⟧")
                tempi["steps"] = n_passi
            elif secondi >= 0.5:
                parti.append(f"{etichetta} {_durata(secondi)}")
            tempi[fase] = round(secondi, 1)
        altro = sum(s for f, s in fasi.items() if f not in noti and f not in ("queued", "waiting"))
        if altro >= 1:
            parti.append(f"⟦immagini.altro|durata=_durata(altro)⟧")
        return " · ".join(parti), tempi
