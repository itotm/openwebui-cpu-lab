"""
title: Images (sd.cpp)
description: Creates and edits images with stable-diffusion.cpp sd-server via llama-swap, with progress, preview and timings in the chat. Replaces the built-in generate_image and edit_image (upscale and background removal: Retouch tool).
version: 1.9.14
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
_PHASES = {
    "queued": "⟦images.queued⟧",
    "waiting": "⟦images.waiting_another_image_finish⟧",
    "preparing": "⟦images.preparazione⟧",
    "conditioning": "⟦images.reading_prompt⟧",
    "sampling": "⟦images.drawing⟧",
    "vae_encode": "⟦images.encoding⟧",
    "vae_decode": "⟦images.decoding_image⟧",
    "upscaling": "⟦images.upscale⟧",
    "loading": "⟦images.loading_model⟧",
    "tiling": "⟦images.tasselli⟧",
    "adetailer": "⟦images.retouch_2⟧",
    "encoding": "⟦images.saving_png⟧",
}
# Fasi riportate nel riepilogo finale, in quest'ordine (le altre finiscono in "altro")
_SUMMARY = [
    ("conditioning", "prompt"),
    ("vae_encode", "⟦images.encoding_source_images⟧"),
    ("sampling", "⟦images.drawing⟧"),
    ("vae_decode", "⟦images.decoding⟧"),
    ("encoding", "PNG"),
]
_TERMINALS = ("completed", "failed", "cancelled")
_CHOICES = {}   # chat_id -> {genere: alias scelto dall'utente nella finestra di scelta}


def _memories(chat_id) -> dict:
    """le scelte di una chat, da scrivere; restano le ultime 200 chat."""
    r = _CHOICES.pop(str(chat_id), {})
    _CHOICES[str(chat_id)] = r
    while len(_CHOICES) > 200:
        _CHOICES.pop(next(iter(_CHOICES)))
    return r


# Barra di caricamento di sd-server nel log di llama-swap: "|#####     | 208/386 - 110.5MB/s"
# (stessa forma per i tasselli dell'ingrandimento: "|=====>    | 3/25 - 1.20s/it")
_BAR = re.compile(r"\|[#=> .-]*\|\s*(\d+)/(\d+)")
_MAX_POLLING_ERRORS = 5
_NO_STYLE = "⟦images.none_style_chosen_model⟧"
_STYLE_OPTIONS = [_NO_STYLE]
# Ingrandimento x4: programma DGL per i modelli ESRGAN e MoSR (dgl-templates/esrgan). L'immagine arriva in "upload".
_DGL_UPSCALE = """# version: 0.0.0
fn main(upload) {
    out = upscale(load_upscaler(@MODEL@), image::decode(upload, channels = 3))
    return image::encode(out, format = "png", metadata = "")
}
"""

_DGL_RETOUCH = """var {
    weights = @WEIGHTS@
    negative_prompt = @NEGATIVE@
    seed = 42
    settings = {
        size = [@SIDE@, @SIDE@],
        steps = @STEPS@,
        strength = @STRENGTH@,
        cfg_scale = @CFG@,
        method = @METHOD@,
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
@PASSES@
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
    out = seedvr2_x(image::decode(upload, channels = 3), dit, vae, 2, make_rng("cuda", seed = @SEED@))
    return image::encode(out, format = "png", metadata = "")
}
"""
# ingrandimento fine con Kandinsky ImageSR 2.0 Flash, x2 o x4: dgl-templates/kandinsky_imagesr/flash-upscale.dgl di sd.cpp 1350, con l'immagine
# in arrivo e in uscita come nel programma di SeedVR2. @CREATIVITY@ 0-8 (4).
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
    factor = @FACTOR@
    timestep = calibrated_timestep(factor, @CREATIVITY@)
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
    rng = make_rng("cuda", seed = @SEED@)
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
_FINE_WORDS = ("kandinsky", "fine", "detail", "detailed", "high", "best", "ai", "seedvr2", "seedvr", "dettagli", "alta", "massima")
# Testi che cambiano fra generazione e modifica
_TEXTS = {
    False: {
        "title": "⟦images.image⟧",
        "missing": "⟦images.image_description_prompt_missing⟧",
        "not_english": "⟦images.prompt_not_english_chat_model_rewrites⟧",
        "ready": "⟦images.image_ready⟧",
        "interrupted": "⟦images.image_stopped⟧",
        "failed": "⟦images.image_not_generated⟧",
        "message": (
            "The image is already visible in chat, with the generation times in the status line above it. "
            "Request complete: do not call again unless the user asked for several images. "
            "Reply briefly; do not create links or markdown images."
        ),
    },
    True: {
        "title": "⟦images.edit_3⟧",
        "missing": "⟦images.description_edit_prompt_missing⟧",
        "not_english": "⟦images.prompt_not_english_chat_model_rewrites⟧",
        "ready": "⟦images.edit_ready⟧",
        "interrupted": "⟦images.edit_stopped⟧",
        "failed": "⟦images.image_not_edited⟧",
        "message": (
            "The edited image is already visible in chat, with the editing times in the status line above it. "
            "Request complete: do not call again unless the user asked for several images. "
            "Reply briefly; do not create links or markdown images."
        ),
    },
}



# parole che in un prompt dicono «italiano» o «inglese». Si contano le occorrenze fuori dalle virgolette
# (le scritte da mettere nell'immagine restano nella loro lingua); niente «a», «in», «come», «dove», ambigue.
_ITALIAN_WORDS = frozenset("⟦words.italian_in_prompt⟧".split())
_ENGLISH_WORDS = frozenset("""the an of with and on at to from by for into onto over under behind near between while
    is are was its his her their this that these those wearing holding sitting standing very""".split())
# elisioni italiane: dell'albero, l'acqua, un'isola, c'è, quest'uomo
_ELISION = re.compile("⟦words.elision⟧", re.I)
# testo tra virgolette: "…", “…”, «…», ‘…’ e '…' (non gli apostrofi: prima e dopo non ci sono lettere)
_QUOTES = re.compile(r'"[^"\n]*"|“[^”\n]*”|«[^»\n]*»|‘[^’\n]*’|(?<![^\W\d_])\'[^\'\n]{1,120}\'(?![^\W\d_])')


def _not_english(text: str) -> bool:
    """Vero se il prompt sembra in un'altra lingua: lettere ceche, un terzo delle lettere non latine, oppure almeno due
    segni d'italiano (parole comuni, elisioni, finali in à è ì ò ù) e più di quelli d'inglese. Il testo tra virgolette
    non conta. Nomi italiani in un prompt inglese («Piazza della Signoria», «Ponte Vecchio») non bastano: le parole
    inglesi intorno sono di più."""
    t = _QUOTES.sub(" ", str(text or ""))
    if re.search(r"[ěščřžůňťďĚŠČŘŽŮŇŤĎ]", t):
        return True
    letters = [c for c in t if c.isalpha()]
    if letters and sum(1 for c in letters if "LATIN" not in unicodedata.name(c, "")) / len(letters) > 0.3:
        return True
    words = re.findall(r"[^\W\d_]+", t.lower())
    italian = sum(1 for p in words if p in _ITALIAN_WORDS or (len(p) > 1 and p[-1] in "àèìòù") or p == "è")
    italian += len(_ELISION.findall(t))
    english = sum(1 for p in words if p in _ENGLISH_WORDS)
    return italian >= 2 and italian > english

#[[include tools/queue_placeholder.py]]


class ImageError(Exception):
    pass


class _Cancelled(Exception):
    """l'utente non ha scelto il modello (Annulla, nessuna risposta): non si fa niente."""


_STYLE_MARKS = ("🖌", "🧬", "💬")   # 🖌 nei nomi di prima, 🧬 LoRA e 💬 solo istruzioni nei nomi nuovi


def _is_style(alias) -> bool:
    """vero se il nome del menu è uno stile (non una voce di modello)."""
    return any(x in str(alias or "") for x in _STYLE_MARKS)


def _duration(seconds: float) -> str:
    """'45 s', '1:05', '12:30'."""
    seconds = max(0, int(round(seconds)))
    if seconds < 60:
        return f"{seconds} s"
    return f"{seconds // 60}:{seconds % 60:02d}"


def _sizes(text: str):
    m = re.match(r"^\s*(\d{2,5})\s*[x×*]\s*(\d{2,5})\s*$", str(text or ""))
    return (int(m.group(1)), int(m.group(2))) if m else None


# Proporzioni e dimensione senza scrivere i pixel. Il modello della chat può
# passare aspect_ratio ("16:9", "verticale"...) e size ("small"/"medium"/"large"/"draft" o pixel); in più due menu a
# tendina personali (UserValves, Chat Controls → Valves) valgono quando la richiesta non dice niente.
_ADMIN_DEFAULT_ITEM = "⟦images.default_size_connection_admin_images⟧"
_FORMAT_OPTIONS = [
    _ADMIN_DEFAULT_ITEM,
    "⟦images.quadrato⟧",
    "⟦images.vertical_2_3_portrait⟧",
    "⟦images.vertical_3_4⟧",
    "⟦images.vertical_9_16_phone_screen⟧",
    "⟦images.horizontal_3_2_photo⟧",
    "⟦images.horizontal_4_3⟧",
    "⟦images.horizontal_16_9_screen⟧",
    "⟦images.panoramico⟧",
]
_SIZE_OPTIONS = [
    _ADMIN_DEFAULT_ITEM,
    "⟦images.draft_less_refined_faster_normal_size⟧",
    "⟦images.small_about_512512_fastest⟧",
    "⟦images.medium_about_768768_about_2_times⟧",
    "⟦images.large_about_10241024_about_4_times⟧",
]
_STYLE_MODEL_OPTIONS = ["⟦images.best_each_style_default⟧", "⟦images.fibo_2_0_richer_scenes⟧"]
_STEP_OPTIONS = [_ADMIN_DEFAULT_ITEM, "⟦images.2_only_try_rough⟧", "⟦images.4_fast⟧", "⟦images.6_middle_way⟧", "⟦images.8_more_refined⟧", "⟦images.12_slow⟧"]
_AREAS = {"bozza": 256 * 256, "piccola": 512 * 512, "media": 768 * 768, "grande": 1024 * 1024}
_SIZE_WORDS = {
    "bozza": "bozza", "draft": "bozza",
    "small": "piccola", "piccola": "piccola", "piccolo": "piccola", "s": "piccola", "low": "piccola", "fast": "bozza",
    "medium": "media", "media": "media", "medio": "media", "m": "media", "normal": "media",
    "large": "grande", "grande": "grande", "big": "grande", "l": "grande", "high": "grande", "hd": "grande",
}  # fmt: skip
_FORMAT_WORDS = {
    "square": (1, 1), "quadrato": (1, 1), "quadrata": (1, 1),
    "portrait": (2, 3), "verticale": (2, 3), "vertical": (2, 3), "ritratto": (2, 3),
    "phone": (9, 16), "story": (9, 16), "telefono": (9, 16),
    "landscape": (3, 2), "orizzontale": (3, 2), "horizontal": (3, 2), "foto": (3, 2), "photo": (3, 2),
    "wide": (16, 9), "widescreen": (16, 9), "schermo": (16, 9),
    "panoramic": (21, 9), "panorama": (21, 9), "panoramico": (21, 9), "panoramica": (21, 9), "cinema": (21, 9),
}  # fmt: skip


# parola di un menu nella lingua scelta -> parola del codice; vuota se sono le stesse
_MENU_ENTRIES = dict(v.split("=") for v in "⟦images.default_predefinito_none_nessuno_automatic⟧".split(";") if v)


def _in_code(entry: str) -> str:
    """La voce di un menu con la prima parola come la conosce il codice: «draft · 448×256» -> «bozza · 448×256»."""
    m = re.match(r"\W*([\w-]+)(?= ·| \(|$)", entry)
    return entry[:m.start(1)] + _MENU_ENTRIES[m.group(1)] + entry[m.end(1):] if m and m.group(1) in _MENU_ENTRIES else entry


def _in_menu(word: str) -> str:
    """Il contrario: la parola del codice come si legge nel menu."""
    return next((a for a, b in _MENU_ENTRIES.items() if b == word), word)


def _user_valve(__user__, name: str) -> str:
    """Una preferenza dell'utente: Open WebUI passa le UserValves come oggetto o come dizionario."""
    valves = (__user__ or {}).get("valves") if isinstance(__user__, dict) else None
    if isinstance(valves, dict):
        return _in_code(str(valves.get(name) or ""))
    return _in_code(str(getattr(valves, name, "") or ""))


def _ratio(text: str):
    """(larghezza, altezza) relative da "16:9", "16x9", "1.78", "verticale", "orizzontale · 3:2"...; None se non si capisce."""
    text = str(text or "").strip().lower()
    if not text or text.startswith("predefinit"):
        return None
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*[:/x×]\s*(\d+(?:[.,]\d+)?)", text)
    if m:
        a, b = float(m.group(1).replace(",", ".")), float(m.group(2).replace(",", "."))
        if a > 0 and b > 0:
            return (a, b)
    m = re.fullmatch(r"(\d+(?:[.,]\d+)?)", text)
    if m and float(m.group(1).replace(",", ".")) > 0:
        return (float(m.group(1).replace(",", ".")), 1.0)
    for word in re.findall(r"[a-zà-ù]+", text):
        if word in _FORMAT_WORDS:
            return _FORMAT_WORDS[word]
    return None


def _size_level(text: str):
    """'piccola' / 'media' / 'grande' da "small", "media · circa 768×768", "L"...; None se non si capisce."""
    text = str(text or "").strip().lower()
    if not text or text.startswith("predefinit"):
        return None
    for word in re.findall(r"[a-zà-ù]+", text):
        if word in _SIZE_WORDS:
            return _SIZE_WORDS[word]
    return None


# vale per la chiamata in corso (ogni chiamata allo strumento è un contesto asincrono suo)
_DRAFT = contextvars.ContextVar("bozza", default=False)
_DECIDED = contextvars.ContextVar("deciso", default="")   # formato e dimensione decisi dalle valvole, da dire al modello di chat
_STEPS = contextvars.ContextVar("steps", default=0)   # passi chiesti nel messaggio o nella preferenza 👣 Passi (0 = quelli di norma)
_STATED_STEPS = re.compile("⟦words.steps⟧")
_WANTS_DRAFT = re.compile("⟦words.draft⟧")
_NOT_DRAFT = re.compile("⟦words.draft_no⟧")

_STYLE_TAIL = "Subject, shown alone and in full:"
_DRAFT_NOTE = "quick low-quality test image, as asked; say in a few words that it is a draft"


def _shape_and_measure(aspect_ratio, size) -> str:
    """«9:16» e «draft» -> «9:16 draft», come li leggono le funzioni qui sotto. I pixel esatti valgono da soli."""
    shape, measure = str(aspect_ratio or "").strip(), str(size or "").strip()
    return measure if _sizes(measure) else f"{shape} {measure}".strip()


def _draft_side(alias: str) -> int:
    """lato del quadrato equivalente di una bozza: 256 come chiesto, 384 per Anima, che a 256 non compone la scena e ci mette 2 s in più,
    512 per MiniMax-H3 (a 256 dà solo riquadri sparsi), 768 per Iris (più in piccolo tratti bruciati). Anche SDXL e SD 1.5 (valvola fixed_sizes) vanno a 512, con tutti
    i loro passi: più in piccolo ripetono il soggetto. Provato con ogni modello del menu."""
    if re.search(r"(?i)🪻|(?<![a-z])iris(?![a-z])", str(alias)):
        return 768
    if re.search(r"(?i)[🧩🧷]|minimax", str(alias)):
        return 512
    return 384 if re.search(r"(?i)[🌷🌸]|anima(?![a-z])", str(alias)) else 256


def _decide_draft(size, __user__, message: str) -> bool:
    """il menu Dimensione se è scelto, poi le parole dell'utente o la dimensione passata dal modello di chat."""
    choice = _size_level(_user_valve(__user__, "size"))
    message = re.sub("⟦images.i_s_draft_s⟧", "⟦images.draft⟧", str(message or ""))
    flat = " ".join(re.sub(r"[^a-z0-9]+", " ", unicodedata.normalize("NFKD", message.lower()).encode("ascii", "ignore").decode()).split())
    said = bool(_WANTS_DRAFT.search(flat) and not _NOT_DRAFT.search(flat))
    yes = choice == "bozza" if choice else said or _size_level(size) == "bozza"
    _DRAFT.set(yes)
    said_words = _STATED_STEPS.search(message)
    _STEPS.set(int(_number(_user_valve(__user__, "steps"))) or (int(said_words.group(1)) if said_words else 0))
    return yes


def _valve_note() -> dict:
    d = _DECIDED.get()
    return {"saved_preferences": f"{d}: chosen in the user's Valves, they win over the message. The status line already says so. Do not call the image a "
            "draft⟦!images.draft_between_parentesi⟧, vertical or horizontal, and do not repeat the requested format."} if d else {}


def _valve_line() -> str:
    """« · dalle valvole: 1:1, grande» per la riga finale: il modello di chat può sbagliare, questa riga no."""
    d = _DECIDED.get()
    for a, b in (("format ", ""), ("draft", "bozza"), ("small", "piccola"), ("medium", "media"), ("large", "grande")):
        d = d.replace(a, _in_menu(b))
    return f"⟦images.valves|d=d⟧" if d else ""


def _valve_measure(size, __user__, edit: bool = False):
    """size con le preferenze Formato e Dimensione al posto di quello che dice il messaggio («16:9 grande»); senza preferenze, size com'è."""
    if _DRAFT.get():   # la misura della bozza la decide il modello: qui resta quella piena
        size = " ".join(re.sub("⟦images.i_b_draft_fast_small_low⟧", " ", str(size or "")).split())
    format = None if edit else _ratio(_user_valve(__user__, "format"))
    level = _size_level(_user_valve(__user__, "size"))
    _DECIDED.set(", ".join(x for x in (f"format {format[0]:g}:{format[1]:g}" if format else "", {"bozza": "draft", "piccola": "small", "media": "medium", "grande": "large"}[level] if level else "") if x))
    level = None if level == "bozza" else level
    if not format and not level:
        return size
    pixel = _sizes(size)
    shape = format or pixel or _ratio(size)
    if not level and pixel:
        level = min(("piccola", "media", "grande"), key=lambda x: abs(math.log(_AREAS[x] / max(1, pixel[0] * pixel[1]))))
    level = level or _size_level(size)
    return " ".join(x for x in (f"{shape[0]:g}:{shape[1]:g}" if shape else "", level or "") if x)


def _from_area(area: float, ratio) -> tuple:
    """Larghezza e altezza (non arrotondate) con quell'area e quelle proporzioni; rapporto limitato fra 1:3 e 3:1."""
    a, b = ratio
    aspect = min(3.0, max(1 / 3, a / b))
    width = math.sqrt(area * aspect)
    return width, width / aspect


def _round(value: int, multiple: int) -> int:
    multiple = max(1, int(multiple or 1))
    return max(multiple, int(round(value / multiple)) * multiple)


def _number(value) -> float:
    """Numero da quello che scrive il modello della chat: 4, "4", "4x", "x2", None -> 4.0, 4.0, 4.0, 2.0, 0.0."""
    m = re.search(r"\d+(?:[.,]\d+)?", str(value if value is not None else ""))
    return float(m.group(0).replace(",", ".")) if m else 0.0


_OUTPAINT_PROMPT = "Outpaint the image: replace the solid gray areas with a seamless continuation of the scene, keeping the existing picture unchanged."


def _outpainted_canvas(image, sides: str, ratio, megapixel: float):
    """(tela di lavoro con i bordi grigi, originale RGB, (sinistra, sopra, destra, sotto) in pixel dell'originale)."""
    from PIL import Image

    if image.mode != "RGB":
        background = Image.new("RGB", image.size, (255, 255, 255))
        background.paste(image.convert("RGB"), mask=image.getchannel("A") if image.mode == "RGBA" else None)
        image = background
    if image.width * image.height > 4_000_000:   # il risultato non deve diventare enorme
        k = math.sqrt(4_000_000 / (image.width * image.height))
        image = image.resize((round(image.width * k), round(image.height * k)), Image.LANCZOS)
    w, h = image.size
    t = sides.lower()
    asked_for = [bool(re.search(p, t)) for p in ("⟦words.side_left⟧", "⟦words.side_high⟧",
                                               "⟦words.side_right⟧", "⟦words.side_low⟧")]
    borders = [0, 0, 0, 0]
    if ratio:
        wanted = ratio[0] / ratio[1]
        wide = wanted > w / h
        missing = h * wanted - w if wide else w / wanted - h
        if missing < 0.04 * (w if wide else h):
            raise ImageError("⟦images.image_already_has_these_proportions⟧")
        pair = (0, 2) if wide else (1, 3)
        used = [i for i in pair if asked_for[i]] or list(pair)
        for i in used:
            borders[i] = round(missing / len(used))
    else:
        if not any(asked_for):
            asked_for = [True, False, True, False]
        borders = [round(0.3 * (h if i % 2 else w)) if yes else 0 for i, yes in enumerate(asked_for)]
    W, H = w + borders[0] + borders[2], h + borders[1] + borders[3]
    if W * H > 3.3 * w * h:
        raise ImageError("⟦images.part_invent_would_more_than_twice⟧")
    k = min(1.0, math.sqrt(megapixel * 1_000_000 / (W * H)))
    Wk, Hk = _round(W * k, 32), _round(H * k, 32)
    canvas = Image.new("RGB", (Wk, Hk), (128, 128, 128))
    x0, y0, x1, y1 = round(borders[0] * Wk / W), round(borders[1] * Hk / H), round((borders[0] + w) * Wk / W), round((borders[1] + h) * Hk / H)
    canvas.paste(image.resize((x1 - x0, y1 - y0), Image.LANCZOS), (x0, y0))
    return canvas, image, tuple(borders)


def _stitch_outpainted(result, original, borders):
    """il risultato alla misura piena con l'originale rimesso sopra; sfuma solo sui lati allargati, per pochi pixel."""
    from PIL import Image, ImageDraw

    w, h = original.size
    outside = result.convert("RGB").resize((w + borders[0] + borders[2], h + borders[1] + borders[3]), Image.LANCZOS)
    mask, f = Image.new("L", (w, h), 255), max(4, round(min(w, h) * 0.025))
    d = ImageDraw.Draw(mask)
    for i in reversed(range(f)):   # dal più interno al bordo: agli angoli vince il valore più basso
        r = [i if borders[0] else 0, i if borders[1] else 0, w - 1 - (i if borders[2] else 0), h - 1 - (i if borders[3] else 0)]
        value = round(255 * i / f)
        if borders[0]:
            d.line([(r[0], r[1]), (r[0], r[3])], fill=value)
        if borders[1]:
            d.line([(r[0], r[1]), (r[2], r[1])], fill=value)
        if borders[2]:
            d.line([(r[2], r[1]), (r[2], r[3])], fill=value)
        if borders[3]:
            d.line([(r[0], r[3]), (r[2], r[3])], fill=value)
    outside.paste(original, (borders[0], borders[1]), mask)
    return outside


def _url_list(value) -> list:
    """image_urls come arriva dal modello della chat: lista, stringa singola o lista scritta come testo JSON."""
    if value is None:
        return []
    if isinstance(value, str):
        text = value.strip()
        if text.startswith("["):
            try:
                value = json.loads(text)
            except ValueError:
                value = [text]
        else:
            value = [text]
    if not isinstance(value, (list, tuple)):
        value = [value]
    return [str(entry).strip() for entry in value if isinstance(entry, (str, int)) and str(entry).strip()]


def _open_image(data: bytes):
    """Immagine Pillow in RGB (o RGBA se ha trasparenza), già raddrizzata secondo l'EXIF come fa Open WebUI prima di una modifica."""
    from PIL import Image, ImageOps

    image = Image.open(io.BytesIO(data))
    image.seek(0)  # delle immagini animate si usa il primo fotogramma
    image = ImageOps.exif_transpose(image)
    transparent = image.mode in ("RGBA", "LA", "PA") or "transparency" in image.info
    return image.convert("RGBA" if transparent else "RGB")


def _reference_sizes(width: int, height: int, result_area: int):
    """Le dimensioni a cui sd-server porta un'immagine di partenza prima di codificarla: l'area del risultato
    (al massimo 1024x1024) con le proporzioni dell'immagine, a multipli di 16 (src/pipeline/image.cpp, resize_before_vae)."""
    area = min(1024 * 1024, result_area)
    side = math.sqrt(area * width / height)
    return (max(16, math.floor(side / 16 + 0.5) * 16), max(16, math.floor(side * height / width / 16 + 0.5) * 16))


def _png(image, exact=None, without_alfa: bool = False):
    """(PNG, larghezza, altezza); con 'esatte' l'immagine viene prima portata a quelle dimensioni (filtro Lanczos)."""
    from PIL import Image

    if without_alfa and image.mode != "RGB":
        background = Image.new("RGB", image.size, (255, 255, 255))
        background.paste(image, mask=image.getchannel("A"))
        image = background
    if exact and image.size != tuple(exact):
        image = image.resize(tuple(exact), Image.LANCZOS)
    output = io.BytesIO()
    image.save(output, format="PNG")
    return output.getvalue(), image.width, image.height


def _pixel_1024(image) -> bytes:
    """I pixel RGB dell'immagine portata a 1024×1024 (bilineare), come li vuole BiRefNet; la trasparenza diventa nero."""
    from PIL import Image

    return image.convert("RGB").resize((1024, 1024), Image.BILINEAR).tobytes()


def _crop(image, mask: bytes):
    """(PNG RGBA con la maschera di BiRefNet come trasparenza, % di pixel tenuti). Se l'immagine era già trasparente
    vale la più restrittiva delle due."""
    from PIL import Image, ImageChops

    alfa = Image.frombytes("L", (1024, 1024), mask).resize(image.size, Image.BILINEAR)
    rgba = image.convert("RGBA")
    if image.mode == "RGBA":
        alfa = ImageChops.darker(alfa, image.getchannel("A"))
    rgba.putalpha(alfa)
    histogram = alfa.histogram()
    elevation = 100.0 * sum(histogram[128:]) / max(1, image.width * image.height)
    output = io.BytesIO()
    rgba.save(output, format="PNG")
    return output.getvalue(), elevation


def _svg_canvas(image) -> bytes:
    """PNG 2048×2048 come lo vuole Unlimited-SVG: trasparenza su bianco, proporzioni tenute, bordi grigi (127)."""
    from PIL import Image, ImageOps

    rgba = image.convert("RGBA")
    white = Image.new("RGB", rgba.size, (255, 255, 255))
    white.paste(rgba, mask=rgba.getchannel("A"))
    output = io.BytesIO()
    ImageOps.pad(white, (2048, 2048), method=Image.Resampling.BICUBIC, color=(127, 127, 127)).save(output, format="PNG")
    return output.getvalue()


def _in_loop(text: str) -> bool:
    """Vero se il modello sta ripetendo lo stesso pezzo di codice (gli ultimi 160 caratteri 12 volte negli ultimi 8000)."""
    return len(text) > 8000 and text[-8000:].count(text[-160:]) >= 12


_MADE_SVG = {}  # id della risposta -> impronte delle immagini già convertite: una conversione per immagine a ogni richiesta


def _unique_attributes(code_: str) -> str:
    """Tiene solo il primo di ogni attributo ripetuto nello stesso elemento: in XML è un errore che annulla tutto il disegno."""
    def element(m):
        seen = set()

        def attribute(a):
            double = a.group(1) in seen
            seen.add(a.group(1))
            return "" if double else a.group(0)

        return re.sub(r"""\s+([\w:.-]+)\s*=\s*("[^"]*"|'[^']*')""", attribute, m.group(0))

    return re.sub(r"""<[A-Za-z][^\s<>/]*(?:\s+[\w:.-]+\s*=\s*(?:"[^"]*"|'[^']*'))+""", element, code_)


def _clean_svg(text: str, width: int, height: int):
    """(codice SVG, completo, numero di elementi) dalla risposta di Unlimited-SVG, ritagliato sulle proporzioni dell'immagine.
    Un codice interrotto si chiude all'ultimo elemento finito. Niente script, HTML dentro l'SVG né collegamenti esterni."""
    import xml.etree.ElementTree as ET

    start = text.find("<svg")
    if start < 0:
        raise ImageError("⟦images.model_wrote_no_svg_code_image⟧")
    end_ = text.rfind("</svg>")
    complete = end_ > start
    code_ = text[start : end_ + 6] if complete else text[start : text.rfind(">") + 1]
    code_ = re.sub(r"&(?!#?\w+;)", "&amp;", code_)
    if re.search(r"<!(DOCTYPE|ENTITY)", code_, re.I):
        raise ImageError("⟦images.svg_code_contains_declarations_not_allowed⟧")
    opening = code_[: code_.find(">") + 1]
    if "xmlns=" not in opening:
        code_ = code_.replace("<svg", '<svg xmlns="http://www.w3.org/2000/svg"', 1)
    if "xlink:" in code_ and "xmlns:xlink" not in opening:
        code_ = code_.replace("<svg", '<svg xmlns:xlink="http://www.w3.org/1999/xlink"', 1)
    if not complete:
        open_ = []
        for closes, name, empty in re.findall(r"<(/?)([A-Za-z][\w:.-]*)[^<>]*?(/?)>", code_):
            if closes:
                while open_ and open_.pop() != name:
                    pass
            elif not empty:
                open_.append(name)
        code_ += "".join(f"</{name}>" for name in reversed(open_))
    try:
        root = ET.fromstring(_unique_attributes(code_))
    except ET.ParseError as error:
        raise ImageError(f"⟦images.svg_code_written_model_not_valid|error=error⟧") from None
    forbidden = {"script", "foreignObject", "iframe", "object", "embed"}
    for parent in list(root.iter()):
        for child in list(parent):
            if str(child.tag).rsplit("}", 1)[-1] in forbidden:
                parent.remove(child)
        for attribute in list(parent.attrib):
            name, value = attribute.rsplit("}", 1)[-1].lower(), parent.attrib[attribute].strip().lower()
            if name.startswith("on") or (name == "href" and not value.startswith(("#", "data:image/"))):
                del parent.attrib[attribute]
    # la tela è quadrata: si tiene solo la fascia con l'immagine
    numbers = [float(x) for x in re.findall(r"-?\d+(?:\.\d+)?", root.get("viewBox") or "")]
    if len(numbers) != 4:
        sides = [float(m.group(0)) if (m := re.match(r"\d+(?:\.\d+)?", root.get(k) or "")) else 1024.0 for k in ("width", "height")]
        numbers = [0.0, 0.0, *sides]
    x, y, w, h = numbers
    if w > 0 and abs(w - h) < 0.01 * w:
        new_w, new_h = (w, w * height / width) if width >= height else (h * width / height, h)
        x, y, w, h = x + (w - new_w) / 2, y + (h - new_h) / 2, new_w, new_h
    root.set("viewBox", " ".join(f"{n:g}" for n in (round(x, 2), round(y, 2), round(w, 2), round(h, 2))))
    root.set("width", f"{w:.0f}")
    root.set("height", f"{h:.0f}")
    ET.register_namespace("", "http://www.w3.org/2000/svg")
    ET.register_namespace("xlink", "http://www.w3.org/1999/xlink")
    elements = sum(1 for _ in root.iter()) - 1
    if elements < 1:
        raise ImageError("⟦images.model_wrote_empty_svg⟧")
    return ET.tostring(root, encoding="unicode"), complete, elements


def _svg_panel(code_: str, name: str) -> str:
    """Pagina dell'embed: anteprima (come immagine, quindi senza script) e pulsante per scaricare il file."""
    data = base64.b64encode(code_.encode("utf-8")).decode("ascii")
    weight = max(1, round(len(code_.encode("utf-8")) / 1024))
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>
:root{{color-scheme:light dark}}body{{margin:0;padding:10px;font:14px system-ui,sans-serif;background:transparent}}
img{{display:block;max-width:100%;max-height:520px;margin:0 0 10px;border-radius:8px;background:
repeating-conic-gradient(#8883 0 25%,#fff3 0 50%) 0 0/16px 16px}}
a{{display:inline-block;padding:6px 12px;border:1px solid #8886;border-radius:8px;text-decoration:none;color:inherit}}
small{{opacity:.65}}</style></head><body><img alt="{name}" src="data:image/svg+xml;base64,{data}">
<a download="{name}" href="data:image/svg+xml;base64,{data}">🖼️ {name} <small>{weight} KB</small></a>
<script>const m=()=>parent.postMessage({{type:"iframe:height",height:Math.ceil(document.body.getBoundingClientRect().height)+4}},"*");
addEventListener("load",m);new ResizeObserver(m).observe(document.body)</script></body></html>"""



# ---- scritte (image_with_text, solo nello strumento 🔤 Lettering) ----
_POSITIONS = (
    ("top", "⟦words.position_top⟧".split()),
    ("bottom", "⟦words.position_bottom⟧".split()),
    ("center", "⟦words.position_center⟧".split()),
    ("left", "⟦words.position_left⟧".split()),
    ("right", "⟦words.position_right⟧".split()),
)
_POSITION_SENTENCES = {
    "top": "at the top of the image", "bottom": "at the bottom of the image", "center": "in the center of the image",
    "left": "on the left side of the image", "right": "on the right side of the image",
}


def _position_key(position: str):
    """'top', 'bottom', 'center', 'left', 'right' oppure None (posizione descritta, es. «on the shop sign»)."""
    p = str(position or "").strip().lower()
    if not p:
        return "top"
    words = set(re.findall(r"[^\W\d_]+", p))
    for key, synonyms in _POSITIONS:
        if words & set(synonyms):
            # «on the sign at the top»: se c'è anche altro che una posizione, la descrizione resta per il prompt
            return key
    return None


def _simple_position(position: str):
    """La chiave se la posizione è solo una posizione («top», «at the bottom», «in alto»), None se descrive un posto
    («on the shop sign above the door»): lì la scritta può stare ovunque nell'immagine."""
    p = str(position or "").strip()
    words = re.findall(r"[^\W\d_]+", p.lower())
    simple = {"at", "the", "in", "on", "a", "of", "image", "picture", "side", "part", "area"}
    key = _position_key(p)
    return key if key and len([x for x in words if x not in simple]) <= 1 else None


_WRITE = "⟦words.writing⟧"
_STATED_PLACES = (
    ("bottom", "⟦words.place_low⟧"), ("top", "⟦words.place_high⟧"), ("center", "⟦words.place_center⟧"),
    ("left", "⟦words.place_left⟧"), ("right", "⟦words.place_right⟧"),
)


def _place_from_message(message: str) -> str:
    """il posto della scritta detto dall'utente («scrivici sotto CIAO», «con la scritta CIAO in basso»), quando il modello della
    chat non lo passa (Qwen4 a volte perde i parametri); "" se non è detto o se riguarda altro («scrivi CIAO sotto il gatto»)."""
    m = str(message or "")
    if re.search(_WRITE + "⟦words.lettering_below⟧", m, re.I):
        return "bottom"
    for place, modes in _STATED_PLACES:
        if re.search(_WRITE + r"[^.;\n]{0,90}?\b(?:" + modes + "⟦words.place_of⟧", m, re.I):
            return place
    return ""


def _position_sentence(position: str) -> str:
    """La posizione per il prompt: una posizione semplice («top», «in alto») diventa la frase inglese, il resto resta com'è."""
    p = str(position or "").strip()
    words = re.findall(r"[^\W\d_]+", p.lower())
    key = _simple_position(p)
    if key:
        return _POSITION_SENTENCES[key]
    if p and words and words[0] not in ("at", "in", "on", "over", "under", "above", "below", "across", "along", "inside", "near", "around", "between", "behind"):
        return f"at the {p}"
    return p


def _lettering_zone(position: str, width: int, height: int):
    """Il riquadro (x0, y0, x1, y1) in cui una scritta può cambiare l'immagine; None = tutta l'immagine."""
    key = _simple_position(position)
    w, h = width, height
    return {
        "top": (0, 0, w, int(h * 0.5)), "bottom": (0, int(h * 0.5), w, h), "center": (0, int(h * 0.15), w, int(h * 0.85)),
        "left": (0, 0, int(w * 0.6), h), "right": (int(w * 0.4), 0, w, h),
    }.get(key)


def _lettering_normal(text: str) -> str:
    """Per confrontare scritte: lettere (accenti compresi) e cifre, minuscole, senza spazi né punteggiatura."""
    t = unicodedata.normalize("NFC", str(text or "")).casefold()
    return "".join(c for c in t if c.isalnum())


def _lettering_right(wait: str, was_read: str):
    """(giusta, somiglianza 0-1): giusta se la scritta chiesta compare intera in quella letta (maiuscole, spazi e
    punteggiatura non contano; gli accenti sì). La somiglianza è sul pezzo letto più simile."""
    import difflib

    a, l = _lettering_normal(wait), _lettering_normal(was_read)
    if not a:
        return True, 1.0
    if a in l:
        return True, 1.0
    if not l:
        return False, 0.0
    best = difflib.SequenceMatcher(None, a, l).ratio()
    if len(l) > len(a):
        for i in range(0, len(l) - len(a) + 1):
            best = max(best, difflib.SequenceMatcher(None, a, l[i:i + len(a)]).ratio())
    return False, round(best, 3)


def _small_line_right(wait: str, was_read: str) -> bool:
    """La riga piccola è riletta quasi uguale. Le parole corte (i titoli: «rag.», «prof.») devono esserci tutte così come sono: fra due
    titoli diversi cambiano poche lettere, e la somiglianza da sola li scambia."""
    words = lambda x: [_lettering_normal(p) for p in re.findall(r"[^\W_]+", str(x or ""))]
    read = set(words(was_read))
    return _lettering_right(wait, was_read)[1] >= 0.85 and all(p in read for p in words(wait) if len(p) <= 5)


def _stitch(base, edited, zone, threshold: float):
    """Rimette sulla scena di partenza solo la parte che la modifica ha cambiato (la scritta), con bordi sfumati.
    Restituisce (immagine, frazione dell'immagine presa dalla modifica)."""
    import numpy as np
    from PIL import Image, ImageFilter

    a = base.convert("RGB")
    b = edited.convert("RGB")
    if b.size != a.size:
        b = b.resize(a.size, Image.LANCZOS)
    side = min(a.size)
    diff = np.abs(np.asarray(a, dtype=np.int16) - np.asarray(b, dtype=np.int16)).max(axis=2).astype(np.uint8)
    diff = np.asarray(Image.fromarray(diff).filter(ImageFilter.GaussianBlur(max(1.0, side / 400))))
    mask = diff > max(1.0, float(threshold))
    if zone:
        x0, y0, x1, y1 = zone
        outside = np.ones_like(mask)
        outside[y0:y1, x0:x1] = False
        mask[outside] = False
    m = Image.fromarray((mask * 255).astype(np.uint8))
    dilate = max(3, int(side * 0.012)) | 1
    m = m.filter(ImageFilter.MaxFilter(dilate)).filter(ImageFilter.GaussianBlur(max(1.5, side / 250)))
    fraction = float(np.asarray(m, dtype=np.float32).mean() / 255.0)
    result = Image.composite(b, a, m)
    if base.mode == "RGBA":
        result.putalpha(base.getchannel("A"))
    return result, fraction


_LETTERING_BOXES = {"top": (0.04, 0.03, 0.96, 0.42), "bottom": (0.04, 0.58, 0.96, 0.97), "center": (0.06, 0.2, 0.94, 0.8),
                     "left": (0.03, 0.05, 0.5, 0.95), "right": (0.5, 0.05, 0.97, 0.95)}


def _free_zone(image, key: str, side: int = 120):
    """(griglia di bool, True = sfondo libero; fattore di scala). Libero = raggiungibile dal bordo chiesto senza attraversare
    contorni: così anche l'interno a tinta unita di un soggetto conta come occupato."""
    import numpy as np
    from PIL import Image, ImageFilter

    w, h = image.size
    k = max(w, h) / side
    small = image.convert("RGB").filter(ImageFilter.GaussianBlur(k / 2)).resize((max(8, round(w / k)), max(8, round(h / k))), Image.BOX)
    a = np.asarray(small).astype(int)
    jump = np.zeros(a.shape[:2], int)
    for axis in (0, 1):
        d = np.abs(np.diff(a, axis=axis)).max(axis=2)
        before = [(0, 1) if i == axis else (0, 0) for i in (0, 1)]
        after = [(1, 0) if i == axis else (0, 0) for i in (0, 1)]
        jump = np.maximum(jump, np.maximum(np.pad(d, before), np.pad(d, after)))
    calm = jump < 16
    free = np.zeros_like(calm)
    if key == "center":
        return calm, k
    border = {"top": (slice(0, 2), slice(None)), "bottom": (slice(-2, None), slice(None)), "left": (slice(None), slice(0, 2)), "right": (slice(None), slice(-2, None))}[key]
    free[border] = calm[border]
    while True:
        g = free.copy()
        g[1:] |= free[:-1]
        g[:-1] |= free[1:]
        g[:, 1:] |= free[:, :-1]
        g[:, :-1] |= free[:, 1:]
        g &= calm
        if (g == free).all():
            return free, k
        free = g


def _lettering_place(free, box, ratio: float, min_: float):
    """(x, y, larghezza, altezza) nella griglia, frazione occupata: il posto più grande senza soggetti per una scritta larga
    «rapporto» volte l'altezza; se non c'è, None e il posto meno occupato alla larghezza minima."""
    import numpy as np

    H, W = free.shape
    x0, y0, x1, y1 = box[0] * W, box[1] * H, box[2] * W, box[3] * H
    sum_ = np.pad((~free).astype(int).cumsum(0).cumsum(1), ((1, 0), (1, 0)))
    wide, last = min(x1 - x0, (y1 - y0) * ratio), None
    while True:
        lw, lh = max(2, round(wide)), max(1, round(wide / ratio))
        tests = []
        for y in range(int(y0), max(int(y0), int(y1 - lh)) + 1):
            for x in range(int(x0), max(int(x0), int(x1 - lw)) + 1):
                b, d = min(H, y + lh), min(W, x + lw)
                busy = (sum_[b, d] - sum_[y, d] - sum_[b, x] + sum_[y, x]) / max(1, (b - y) * (d - x))
                crooked = abs(x + lw / 2 - (x0 + x1) / 2) / W
                tests.append((busy, crooked, x, y))
        good = [p for p in tests if p[0] <= 0.015]
        if good:   # il più centrato, e a metà della fascia libera
            straight = min(p[1] for p in good)
            good = sorted((p for p in good if p[1] <= straight + 0.02), key=lambda p: p[3])
            p = good[len(good) // 2]
            return (p[2], p[3], lw, lh), p[0]
        last = min(tests)
        if wide * 0.94 < min_ * W:
            return None, (last[2], last[3], lw, lh)
        wide *= 0.94


def _place_lettering(scene, title, position: str):
    """il titolo ritagliato (RGBA) sulla scena, che resta com'è. Se nella zona chiesta non c'è posto, la scena si allunga da
    quella parte con lo stesso fondo (solo in alto e in basso, e solo se il bordo è a tinta quasi unita)."""
    import numpy as np
    from PIL import Image, ImageFilter

    key = _simple_position(position) or "top"
    base = scene.convert("RGBA")
    w, h = base.size
    ratio = title.width / max(1, title.height)
    sideways = key in ("left", "right")
    free, k = _free_zone(base, key)
    place, second_one = _lettering_place(free, _LETTERING_BOXES[key], ratio, 0.3 if sideways else 0.5)
    if place is None and key in ("top", "bottom"):
        a = np.asarray(base.convert("RGB")).astype(float)
        n = max(4, h // 60)
        border = a[:n] if key == "top" else a[-n:]
        if float(np.abs(border - np.median(border, axis=(0, 1))).max(axis=2).mean()) < 14:
            lw = min(0.8 * w, 0.24 * h * ratio)
            lh, margin = lw / ratio, 0.035 * h
            lines = free.all(axis=1)
            already = 0   # le righe già tutte libere da quella parte
            for r in (lines if key == "top" else lines[::-1]):
                if not r:
                    break
                already += 1
            already = int(already * k)
            missing = max(0, round(lh + 2 * margin - already))
            other, _ = _free_zone(base, "bottom" if key == "top" else "top")
            empty = 0   # dalla parte opposta si taglia il fondo che avanza, così le proporzioni cambiano meno
            for r in (other.all(axis=1)[::-1] if key == "top" else other.all(axis=1)):
                if not r:
                    break
                empty += 1
            away = max(0, min(missing, int(empty * k) - round(0.06 * h)))
            band = np.asarray(base)[:n] if key == "top" else np.asarray(base)[-n:]
            # il fondo della fascia aggiunta: il bordo riflesso e sfumato, con la sua grana
            columns = Image.fromarray(band.mean(axis=0, keepdims=True).astype("uint8"), "RGBA").resize((w, max(1, missing))).filter(ImageFilter.GaussianBlur(w / 40))
            canvas = Image.new("RGBA", (w, h + missing - away))
            if key == "top":
                canvas.paste(columns, (0, 0))
                canvas.paste(base.crop((0, 0, w, h - away)), (0, missing))
            else:
                canvas.paste(base.crop((0, away, w, h)), (0, 0))
                canvas.paste(columns, (0, h - away))
            base = canvas
            y = margin if key == "top" else base.height - margin - lh
            real = ((w - lw) / 2, y, lw, lh)
        else:
            real = tuple(x * k for x in second_one)
    else:
        real = tuple(x * k for x in (place or second_one))
    x, y, lw, lh = (round(v) for v in real)
    piece = title.resize((max(1, lw), max(1, lh)), Image.LANCZOS)
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    layer.paste(piece, (x, y))
    # alone del colore opposto solo se sotto non è calmo o il contrasto è poco
    alfa = np.asarray(layer)[..., 3] > 128
    below = np.asarray(base.convert("L")).astype(float)
    above = np.asarray(layer.convert("RGB").convert("L")).astype(float)
    if alfa.any():
        riq = (slice(max(0, y), y + lh), slice(max(0, x), x + lw))
        if abs(above[alfa].mean() - below[alfa].mean()) < 60 or below[riq].std() > 38:
            tint = (255, 255, 255) if above[alfa].mean() < 128 else (0, 0, 0)
            m = layer.getchannel("A").filter(ImageFilter.MaxFilter(max(3, lh // 28) | 1)).filter(ImageFilter.GaussianBlur(max(1.5, lh / 45)))
            alone = Image.new("RGBA", base.size, tint + (0,))
            alone.putalpha(m.point(lambda v: int(v * 0.85)))
            base = Image.alpha_composite(base, alone)
    final_job = Image.alpha_composite(base, layer)
    return final_job if scene.mode == "RGBA" else final_job.convert("RGB")


def _fonts(valve: str):
    """[(parole chiave, file, peso o None)] dalla valvola caratteri ('parola,parola=file[:peso]; ...'); il primo è quello di norma."""
    entries = []
    for entry in str(valve or "").split(";"):
        if "=" not in entry:
            continue
        words, file = entry.split("=", 1)
        file, _, weight = file.strip().partition(":")
        entries.append(([p.strip().lower() for p in words.split(",") if p.strip()], file.strip(), int(weight) if weight.strip().isdigit() else None))
    return entries


_CONFIG_LETTERING = {}   # percorso -> (data del file, contenuto)


def _config_lettering(folder: str) -> dict:
    """lettering.json della cartella dei caratteri (tag di caratteri e stili), riletto quando cambia; {} se manca o è sbagliato."""
    import os

    path = os.path.join(str(folder or ""), "lettering.json")
    try:
        data = os.path.getmtime(path)
        if _CONFIG_LETTERING.get(path, (None,))[0] != data:
            d = json.load(open(path, encoding="utf-8"))
            weight = {x: float(d["weights"].get(x, d["weights"].get(g, 1))) for g, entries in d["tag"].items() for x in entries}
            car = {f: x for f, x in d["fonts"].items() if os.path.isfile(os.path.join(str(folder), f + ".ttf"))}
            _CONFIG_LETTERING[path] = (data, {"weight": weight, "eras": set(d["tag"].get("epoca", [])), "fonts": car, "styles": d["styles"], "titles": d.get("titles") or {}, "shapes": d.get("shapes") or {}})
        return _CONFIG_LETTERING[path][1]
    except Exception as error:
        print(f"⟦images.lettering_not_read|path=path|type=type(error).__name__|error=str(error)[:200]⟧", flush=True)
        return {}


def _similar(conf: dict, a, b) -> float:
    """Quanto si somigliano due elenchi di tag: la somma dei pesi di quelli in comune; epoche tutte diverse = un punto e mezzo in meno."""
    a, b, eras = set(a or ()), set(b or ()), conf.get("eras") or set()
    return sum(conf["weight"].get(x, 0) for x in a & b) - (1.5 if a & eras and b & eras and not a & b & eras else 0)


def _ranking(conf: dict, tag, use: str) -> list:
    """I caratteri adatti a quell'uso (titolo, etichette, testo), dal più affine ai tag."""
    entries = [f for f, d in conf["fonts"].items() if use in d["use"]]
    return sorted(entries, key=lambda f: -_similar(conf, conf["fonts"][f]["tag"], tag))


def _candidates(conf: dict, tag, use: str, own: str = "", max_: int = 7) -> list:
    """i caratteri che stanno bene con lo stile (almeno metà dei punti del più affine, due in ogni caso), più quello dello stile;
    se ne estraggono quattro e fra quelli sceglie l'aiutante."""
    import random

    entries = _ranking(conf, tag, use)
    points = {f: _similar(conf, conf["fonts"][f]["tag"], tag) for f in entries}
    good = [f for i, f in enumerate(entries) if i < 1 or (i == 1 and points[f] > 0) or points[f] >= (0.35 if i == 2 else 0.5) * points[entries[0]] > 0][:max_]
    if own in conf["fonts"] and own not in good:
        good.append(own)
    return random.sample(good, min(len(good), 4))   # pochi alla volta: l'aiutante, se li vede tutti, prende sempre il più tipico


def _with_ornament(text: str) -> str:
    """«a fan of feathers» -> «with a fan of feathers»; «Framed by…», «on a ribbon» restano senza «with»."""
    if re.match(r"(?i)(?:in|on|inside|within|between|under|above|over|beside|against|behind|around|(?!red\b)[a-z-]+(?:ed|wn|ung|ound|eld|set))\s+(?:in|on|by|with|within|inside|between|from|into|a|an|the|two|up|out)\b", text):
        return text[:1].lower() + text[1:]
    return "with " + (text[:1].lower() + text[1:] if re.match(r"(?:A|An|The|Two|Three)\b", text) else text)


def _title_shape(conf: dict, tag) -> str:
    """come sono costruite le lettere questa volta (tabella «forme»): fra quelle con un tag in comune e quelle che vanno con tutto."""
    import random

    entries = [f for f, x in (conf.get("shapes") or {}).items() if not x or set(x) & set(tag)]
    return random.choice(entries) if entries else ""


def _title_modes(conf: dict, tag, own: str = "", count: int = 4) -> list:
    """idee per il titolo dalla tabella «titoli» di lettering.json: [(lettere, ornamento)] dei modi più affini ai tag, estratte a caso."""
    import random

    titles = conf.get("titles") or {}
    points = {k: _similar(conf, x["tag"], tag) + (100 if k == own else 0) for k, x in titles.items()}
    order = sorted(titles, key=lambda k: -points[k])
    if not order:
        return []
    high = max(points[k] for k in order if k != own) if len(order) > 1 else 1
    modes = [k for i, k in enumerate(order) if i < 2 or (points[k] >= 0.5 * high and points[k] > 0)][:4]
    ideas = [(titles[k]["letters"], o) for k in modes for o in titles[k]["ornaments"]]
    own_modes = [x for x in ideas if modes and x[0] == titles[modes[0]]["letters"]]
    chosen = random.sample(own_modes, min(len(own_modes), count // 2))
    others = [x for x in ideas if x not in own_modes]
    return chosen + random.sample(others, min(len(others), count - len(chosen)))


def _with_weight(conf: dict, file: str, use: str) -> str:
    """«file:peso» come in _PROJECTS."""
    uses = conf["fonts"][file]["use"]
    weight = uses.get(use, max(uses.values()))
    return f"{file}:{weight}" if weight else file


def _asked_font(conf: dict, look: str, use: str = "title") -> str:
    """Il carattere chiesto a parole («neon», «handwritten»): vince la parola più lunga; "" se nessuna corrisponde."""
    text, found = f" {str(look or '').lower()} ", []
    for f, d in conf.get("fonts", {}).items():
        for p in d.get("words") or []:
            if re.search(r"(?<![a-z])" + re.escape(p) + r"(?![a-z])", text):
                found.append((use in d["use"], len(p), f))
    return max(found, key=lambda x: x[:2])[2] if found else ""


def _three_fonts(conf: dict, tag, look: str = "") -> tuple:
    """(titolo, etichette, spiegazioni) come in _PROJECTS: i più affini ai tag, o quello chiesto a parole e i suoi compagni."""
    asked = _asked_font(conf, look)
    if asked:
        tag = conf["fonts"][asked]["tag"]
    chosen = []
    for use in ("title", "labels", "text"):
        f = asked if asked and (use == "title" or use in conf["fonts"][asked]["use"]) else _ranking(conf, tag, use)[0]
        chosen.append(_with_weight(conf, f, use))
    return tuple(chosen)


def _font_scale(folder: str, file: str) -> float:
    return (_config_lettering(folder).get("fonts", {}).get(file) or {}).get("scale") or _FONT_SCALE.get(file, 1.0)


def _choose_font(look: str, folder: str, valve: str, tag=()):
    """(percorso, peso, nome) del carattere per l'aspetto chiesto («bold serif», «handwritten»...): valvola, parole di lettering.json,
    tag dello stile della scena, Montserrat. Senza file: DejaVu."""
    import os

    text, conf, choice = f" {str(look or '').lower()} ", _config_lettering(folder), None
    for words, file, weight in _fonts(valve):
        if any(re.search(r"(?<![a-z])" + re.escape(p) + r"(?![a-z])", text) for p in words):
            choice = (file, weight)
            break
    if choice is None and conf.get("fonts"):
        f = _asked_font(conf, look) or (_candidates(conf, tag, "title")[0] if tag else next(iter(conf["fonts"])))
        file, _, weight = _with_weight(conf, f, "title").partition(":")
        choice = (file + ".ttf", int(weight) if weight else None)
    if choice:
        path = os.path.join(str(folder or ""), choice[0])
        if os.path.isfile(path):
            return path, choice[1], os.path.splitext(choice[0])[0].replace("-VF", "").replace("-Regular", "")
    return "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", None, "DejaVu Sans Bold"


def _dark_border(scene) -> bool:
    """Vero se la carta della tavola, dove va il titolo, sarà scura."""
    return _light(_scene_paper(scene, "")[0]) <= 130


def _contrast(a, b) -> float:
    """Contrasto WCAG fra due colori, da 1 a 21."""
    def l(c):
        v = [x / 255 for x in c]
        v = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in v]
        return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]
    x, y = sorted((l(a), l(b)), reverse=True)
    return (x + 0.05) / (y + 0.05)


def _readable_paper(scene, background, units: bool = True) -> tuple:
    """su un colore di mezzo (un cielo grigio-verde, un ocra, un
    azzurro) non stacca bene né il nero né il bianco. La carta diventa il chiaro più presente nella scena (neve, cielo, pergamena), o lo stesso
    colore schiarito; se è già quasi scura, lo stesso colore più scuro. Una carta già chiara o già scura non cambia."""
    import colorsys

    import numpy as np

    black, white = _contrast(background, (20, 18, 16)), _contrast(background, (248, 246, 240))
    im = scene.convert("RGB").copy()
    im.thumbnail((160, 160))
    a = np.asarray(im).reshape(-1, 3)
    light = np.array([x for x in a.tolist() if _contrast(x, (20, 18, 16)) >= 10 and colorsys.rgb_to_hsv(*(y / 255 for y in x))[1] < 0.5])
    # carta scura solo se è scuro tutto il bordo o la scena intera: un tronco o un'ombra sul bordo non bastano
    # e se dentro la scena è chiara o di mezzo (il fregio nero attorno a un vaso di terracotta) il bordo scuro è solo una cornice
    inside = tuple(int(x) for x in np.median(a, axis=0))
    dark = white > black and ((units and white >= 8.5 and _contrast(inside, (248, 246, 240)) >= 4.5) or (len(light) < 0.15 * len(a) and _contrast(inside, (248, 246, 240)) >= 7))
    if black >= 10.5 or (dark and white >= 8.5):
        return tuple(background)
    if dark:
        c = tuple(background)
        while _contrast(c, (248, 246, 240)) < 12.5 and max(c) > 8:
            c = tuple(round(x * 0.94) for x in c)
        return c
    c = inside if white > black else tuple(background)
    if len(light) >= 0.04 * len(a):
        groups = (light // 20 * np.array([10000, 100, 1])).sum(axis=1)
        values, count = np.unique(groups, return_counts=True)
        c = tuple(int(x) for x in np.median(light[groups == values[int(np.argmax(count))]], axis=0))
    while _contrast(c, (20, 18, 16)) < 12.5:
        c = tuple(min(255, round(x + (y - x) * 0.08 + 0.5)) for x, y in zip(c, (252, 247, 236)))
    return c


def _scene_paper(scene, key) -> tuple:
    """(carta della tavola, bordo unito, un altro colore è comune sul bordo, la carta non è più il colore del bordo)."""
    import numpy as np

    a = np.asarray(scene.convert("RGB")).astype(int)
    w0, h0 = scene.size
    q0, q1 = round(min(w0, h0) * 0.05), round(min(w0, h0) * 0.08)
    frame = np.concatenate([a[q0:q1].reshape(-1, 3), a[-q1:-q0].reshape(-1, 3), a[:, q0:q1].reshape(-1, 3), a[:, -q1:-q0].reshape(-1, 3)])
    background = tuple(int(c) for c in np.median(frame, axis=0))
    near = lambda c: float(np.mean(np.abs(frame - np.array(c)).max(axis=1) < 60)) > 0.6
    units = near(background)
    # Il colore più comune del contorno (il cielo o la carta), non la mediana, che con prato e
    # alberi dà un marrone che nella scena non c'è. Se i due sono quasi uguali resta la mediana, come prima
    groups = (frame // 24 * np.array([10000, 100, 1])).sum(axis=1)
    values, count = np.unique(groups, return_counts=True)
    common = tuple(int(c) for c in np.median(frame[groups == values[int(np.argmax(count))]], axis=0))
    if not key:
        background, units = common, near(common)
    other = max(abs(x - y) for x, y in zip(common, background)) > 12 and float(np.mean(np.abs(frame - np.array(common)).max(axis=1) < 24)) > 0.2
    if key and other:
        background, units = common, units or near(common)
    paper = _readable_paper(scene, background, units)
    # uno stile dei progetti pensato su carta chiara la tiene, a meno che la scena sia venuta davvero notturna (vaso greco col fregio nero in alto e in basso)
    own = tuple((_PROJECTS.get(key) or {}).get("paper") or ())
    if own and _contrast(own, (20, 18, 16)) >= 9 and _contrast(paper, (248, 246, 240)) >= 7:
        small = scene.convert("RGB").copy()
        small.thumbnail((160, 160))
        if _contrast(np.median(np.asarray(small).reshape(-1, 3), axis=0), (248, 246, 240)) < 10:
            paper, units = _readable_paper(scene, own), False
    return paper, units, other, max(abs(x - y) for x, y in zip(background, paper)) > 20


def _readable(c, background, min_: float) -> tuple:
    """il colore, scurito o schiarito quanto basta per avere almeno quel contrasto sulla carta."""
    half = (0, 0, 0) if _contrast(background, (20, 18, 16)) >= _contrast(background, (248, 246, 240)) else (255, 255, 255)
    c0, k = tuple(c), 0.0
    while _contrast(c0, background) < min_ and k < 1:
        k += 0.04
        c0 = tuple(max(0, min(255, round(x + (y - x) * k))) for x, y in zip(c, half))
    return c0


def _scene_colors(scene, background) -> tuple:
    """(testo, accento) per le etichette sopra una scena fatta con uno stile del menu: l'accento è il colore vivo più presente nella
    scena e diverso dalla carta, scurito o schiarito finché si legge; il testo quasi nero o quasi bianco, un po' tinto."""
    import colorsys

    import numpy as np

    im = scene.convert("RGB").copy()
    im.thumbnail((160, 160))
    p = [(colorsys.rgb_to_hsv(*(x / 255 for x in c)), c) for c in np.asarray(im).reshape(-1, 3).tolist()]
    hs, ss, _ = colorsys.rgb_to_hsv(*(x / 255 for x in background))
    bands = {}
    for (h, s, v), c in p:
        far = min(abs(h - hs), 1 - abs(h - hs))
        if s > 0.35 and 0.2 < v < 0.97 and (ss < 0.12 or far > 0.06 or s > ss + 0.35):
            bands.setdefault(int(h * 18 + 0.5) % 18, []).append((s * s * v * (1 if ss < 0.12 else 0.05 + 9.5 * min(far, 0.1)), c))   # i rossi (0 e 1) in una fascia sola
    light = _contrast(background, (20, 18, 16)) >= _contrast(background, (248, 246, 240))
    band = max(bands.values(), key=lambda f: sum(x[0] for x in f)) if bands else []
    if len(band) < 0.004 * len(p):
        text = _readable((60, 52, 46) if light else (214, 210, 200), background, 8)
        return text, text
    live = sorted(band, key=lambda x: -x[0])[: max(8, len(band) // 3)]
    accent = tuple(int(x) for x in np.median([c for _, c in live], axis=0))
    text = tuple(round(x * 0.22 + y * 0.78) for x, y in zip(accent, (30, 27, 25) if light else (246, 243, 236)))
    return _readable(text, background, 9), _readable(accent, background, 5.5)


def _lettering_color(look: str):
    """Il primo nome di colore CSS nell'aspetto chiesto («red», «gold»...), o None."""
    from PIL import ImageColor

    for word in re.findall(r"[a-z]+", str(look or "").lower()):
        if word in ImageColor.colormap:
            return ImageColor.getrgb(word)
    return None


def _overlay_lettering(image, text: str, position: str, look: str, folder: str, valve: str, tag=()):
    """La strada sicura: la scritta composta con un carattere vero, centrata nella zona chiesta, con contorno e ombra.
    Restituisce (immagine, nome del carattere)."""
    from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageStat

    img = image.convert("RGB")
    w, h = img.size
    key = _position_key(position) or "top"
    box = {
        "top": (0.06, 0.04, 0.94, 0.32), "bottom": (0.06, 0.68, 0.94, 0.96), "center": (0.08, 0.3, 0.92, 0.7),
        "left": (0.05, 0.1, 0.5, 0.9), "right": (0.5, 0.1, 0.95, 0.9),
    }[key]
    x0, y0, x1, y1 = int(box[0] * w), int(box[1] * h), int(box[2] * w), int(box[3] * h)
    path, weight, name = _choose_font(look, folder, valve, tag)

    def font(size):
        f = ImageFont.truetype(path, size)
        if weight:
            try:
                f.set_variation_by_axes([weight])
            except Exception:
                pass
        return f

    def new_lines(f, max_width):
        lines = []
        for paragraph in str(text).split("\n"):
            words, line = paragraph.split(), ""
            for word in words:
                test = f"{line} {word}".strip()
                if not line or f.getlength(test) <= max_width:
                    line = test
                else:
                    lines.append(line)
                    line = word
            lines.append(line)
        return lines

    max_width, max_height = x1 - x0, y1 - y0
    size = max(12, int(max_height * 0.9))
    while True:
        f = font(size)
        lines = new_lines(f, max_width)
        leading = int(size * 1.15)
        wide = max(f.getlength(r) for r in lines) if lines else 0
        if (wide <= max_width and leading * len(lines) <= max_height) or size <= 12:
            break
        size = max(12, int(size * 0.93))
    if len(lines) > 1:
        # righe bilanciate: la larghezza più stretta che dà lo stesso numero di righe («è arrivata / la neve»)
        low, high = 1.0, float(max_width)
        for _ in range(12):
            half = (low + high) / 2
            if len(new_lines(f, half)) <= len(lines):
                high = half
            else:
                low = half
        lines = new_lines(f, high)

    zone = img.crop((x0, y0, x1, y1)).convert("L")
    light = ImageStat.Stat(zone).mean[0] > 150
    color = _lettering_color(look) or ((20, 20, 20) if light else (255, 255, 255))
    glow = 0.299 * color[0] + 0.587 * color[1] + 0.114 * color[2]
    outline = (0, 0, 0) if glow > 128 else (255, 255, 255)
    thickness = max(1, size // 18)

    text_height = leading * len(lines)
    y = y0 + (max_height - text_height) // 2
    places = []
    for r in lines:
        wide = f.getlength(r)
        x = x0 + (max_width - wide) / 2 if key in ("top", "bottom", "center") else (x0 if key == "left" else x1 - wide)
        places.append((x, y, r))
        y += leading

    shadow = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(shadow)
    offset = max(1, size // 22)
    for x, y, r in places:
        d.text((x + offset, y + offset), r, font=f, fill=outline + (150,), stroke_width=thickness, stroke_fill=outline + (150,))
    shadow = shadow.filter(ImageFilter.GaussianBlur(max(1, size // 14)))
    result = Image.alpha_composite(img.convert("RGBA"), shadow)
    d = ImageDraw.Draw(result)
    for x, y, r in places:
        d.text((x, y), r, font=f, fill=color + (255,), stroke_width=thickness, stroke_fill=outline + (255,))
    result = result.convert("RGB")
    if image.mode == "RGBA":
        result.putalpha(image.getchannel("A"))
    return result, name


# Richiesta di lettura per la verifica: il modello non sa che cosa dovrebbe esserci scritto.
_NAME_WITHOUT_LETTERINGS = "senza-scritte.png"
_READING_PROMPT = ("Transcribe all the text written in this image exactly as it appears: same letters, accents, punctuation "
                   "and line breaks. Do not correct spelling, do not translate, do not add anything. Reply with the "
                   "transcription only; if there is no text, reply NONE.")


def _reply_json(text: str) -> dict:
    text = re.sub(r"^```(?:json)?|```$", "", str(text or "").strip(), flags=re.M).strip()
    start, end_ = text.find("{"), text.rfind("}")
    if start < 0 or end_ <= start:
        return {}
    try:
        data = json.loads(text[start:end_ + 1])
    except json.JSONDecodeError:
        return {}
    return data if isinstance(data, dict) else {}


_NO_LETTERING = (" Wide empty background of the same paper all around it. No text, letters, numbers, labels, arrows or callout lines "
                    "anywhere in the image.")
# chiave: nome nel menu; parole con cui si riconosce nel messaggio (senza accenti, separate da « ; »); scena; caratteri di titolo, etichette e
# spiegazioni (file[:peso]); colori di testo, etichette e frecce; tipo di freccia; riquadro della nota; carta
_PROJECTS = {
    'blueprint': {"tag": ['tecnico', 'macchina', 'modernista', 'pulito', 'incisione'], "name": "⟦projects.blueprint⟧", "words": "⟦projects.blueprint_words⟧",
        "scene": 'Classic cyanotype blueprint: crisp white and pale blue technical line drawing only, no other colors, no shading, even line weight, deep Prussian blue paper with a faint fine grid and slight fold marks, orthographic engineering view.',
        "fonts": ('routed-gothic', 'routed-gothic', 'routed-gothic'), "colori": ((238, 244, 255), (238, 244, 255), (238, 244, 255)),
        "arrow": 'technique', "box": 'doppio', "paper": (24, 62, 130), "paper_kind": 'griglia', "griglia": 14},
    'tavola': {"tag": ['tecnico', 'penna', 'pulito', 'contemporaneo'], "name": "⟦projects.board⟧", "words": "⟦projects.board_words⟧",
        "scene": 'Colored technical presentation plate: precise thin dark ink outlines, flat clean watercolor tints in warm yellow, teal, brick red and steel grey, subtle shading, three-quarter view, smooth cream drawing paper with a very faint pencil construction grid, professional industrial illustration.',
        "fonts": ('ArchitectsDaughter-Regular', 'ArchitectsDaughter-Regular', 'ArchitectsDaughter-Regular'), "colori": ((45, 45, 50), (150, 50, 35), (150, 50, 35)),
        "arrow": 'technique', "box": 'sottile', "paper": (250, 243, 226), "paper_kind": 'griglia', "griglia": 10},
    'inventore': {"tag": ['rinascimento', 'penna', 'rustico', 'elegante'], "name": "⟦projects.inventor⟧", "words": "⟦projects.inventor_words⟧",
        "scene": "Page from a Renaissance inventor's notebook: sepia iron-gall ink pen drawing with fine cross-hatching, light brown and ochre washes, touches of faded red chalk, aged yellowed parchment with stains and worn edges, small construction sketches of gears fading in the background.",
        "fonts": ('EagleLake-Regular', 'LaBelleAurore', 'IMFeENrm28P'), "colori": ((74, 44, 20), (120, 40, 20), (110, 62, 28)),
        "arrow": 'penna', "box": 'nessuno', "paper": (226, 199, 150), "paper_kind": 'grana'},
    'brevetto': {"tag": ['ottocento', 'incisione', 'stampa', 'tecnico', 'elegante'], "name": "⟦projects.patent⟧", "words": "⟦projects.patent_words⟧",
        "scene": 'Hand-colored nineteenth-century patent engraving: dense parallel engraved lines and stippling in black ink, delicate hand-applied tints of ochre, sage green and dusty rose, slightly yellowed heavy paper, formal frontal view, antique encyclopedia plate.',
        "fonts": ('PlayfairDisplay-VF:700', 'PlayfairDisplay-VF:700', 'IMFeENrm28P'), "colori": ((35, 30, 26), (35, 30, 26), (60, 50, 42)),
        "arrow": 'technique', "box": 'doppio', "paper": (238, 222, 188), "paper_kind": 'grana'},
    'steampunk': {"tag": ['ottocento', 'materico', 'tecnico', 'solenne', 'fiabesco'], "name": "⟦projects.steampunk⟧", "words": "⟦projects.steampunk_words⟧",
        "scene": 'Steampunk engineering plate: polished brass and copper machinery, riveted iron, steam pipes and valves, rich painterly shading in amber, copper and dark teal, small puffs of steam, warm parchment paper background with soft vignette, ornate Victorian craftsmanship.',
        "fonts": ('Metamorphous-Regular', 'Metamorphous-Regular', 'IMFeENrm28P'), "colori": ((62, 36, 16), (120, 62, 18), (150, 92, 30)),
        "arrow": 'ottone', "box": 'ottone', "paper": (226, 200, 154), "paper_kind": 'grana'},
    'fumetto': {"tag": ['fumetto', 'buffo', 'energico', 'penna', 'infantile'], "name": "⟦projects.comic⟧", "words": "⟦projects.comic_words⟧",
        "scene": 'Hilarious cartoon contraption in the spirit of chain-reaction machines: lively wobbly ink outlines, bright cheerful watercolor colors, exaggerated bulging shapes, bolts and springs popping out, little puffs and drops, plain off-white paper background, humorous newspaper cartoon illustration.',
        "fonts": ('RockSalt-Regular', 'PermanentMarker-Regular', 'GochiHand-Regular'), "colori": ((30, 30, 36), (205, 50, 40), (30, 30, 36)),
        "arrow": 'pennarello', "box": 'nuvola', "paper": (250, 247, 238), "paper_kind": ''},
    'spaccato': {"tag": ['anni70', 'tecnico', 'infantile', 'pulito'], "name": "⟦projects.cutaway⟧", "words": "⟦projects.cutaway_words⟧",
        "scene": "Vintage 1970s children's encyclopedia cutaway illustration: gouache painting with crisp edges, the outer casing cut open to reveal the colorful inner mechanism, saturated orange, blue and yellow, clean white background, didactic and detailed.",
        "fonts": ('BebasNeue-Regular', 'Montserrat-VF:700', 'Montserrat-VF:500'), "colori": ((30, 40, 60), (200, 80, 20), (30, 40, 60)),
        "arrow": 'gomito', "box": 'pieno', "paper": (252, 252, 250), "paper_kind": ''},
    'cinquanta': {"tag": ['anni50', 'popolare', 'spettacolo', 'pulito', 'buffo'], "name": "⟦projects.fifties⟧", "words": "⟦projects.fifties_words⟧",
        "scene": 'Mid-century 1950s home appliance advertisement illustration: glossy enamel in mint green, cream and cherry red, chrome trim, rounded streamlined shapes, soft airbrush highlights, pale pastel background with simple atomic-age shapes, optimistic mood.',
        "fonts": ('Lobster-Regular', 'Lobster-Regular', 'Montserrat-VF:500'), "colori": ((60, 50, 50), (190, 40, 45), (60, 150, 140)),
        "arrow": 'nastro', "box": 'tondo', "paper": (214, 236, 228), "paper_kind": ''},
    'isometrico': {"tag": ['contemporaneo', 'geometrico', 'pulito', 'tecnico'], "name": "⟦projects.isometric⟧", "words": "⟦projects.isometric_words⟧",
        "scene": 'Modern isometric vector infographic illustration: clean geometric shapes, flat colors with two-tone shading, precise 30-degree isometric view, teal, coral, mustard and navy palette, crisp edges, very light grey plain background, contemporary editorial design.',
        "fonts": ('Montserrat-VF:800', 'Montserrat-VF:700', 'Montserrat-VF:500'), "colori": ((30, 42, 74), (0, 120, 125), (0, 120, 125)),
        "arrow": 'gomito', "box": 'pieno', "paper": (242, 244, 246), "paper_kind": ''},
    'designer': {"tag": ['contemporaneo', 'pennarello', 'energico', 'rustico'], "name": "⟦projects.designer⟧", "words": "⟦projects.designer_words⟧",
        "scene": "Industrial designer's concept sketch: confident loose ballpoint construction lines, alcohol marker rendering with visible strokes in grey, orange and yellow, strong highlights, dynamic three-quarter perspective, bright white sketch paper.",
        "fonts": ('PermanentMarker-Regular', 'PermanentMarker-Regular', 'CoveredByYourGrace'), "colori": ((40, 40, 44), (225, 95, 20), (225, 95, 20)),
        "arrow": 'pennarello', "box": 'sottile', "paper": (252, 252, 252), "paper_kind": ''},
    'futuro': {"tag": ['futuro', 'neon', 'tecnico', 'geometrico'], "name": "⟦projects.future⟧", "words": "⟦projects.future_words⟧",
        "scene": 'Futuristic holographic schematic: glowing translucent cyan and orange wireframe surfaces with luminous edges, semi-transparent volumes, fine light particles, very dark navy background with a barely visible hexagonal grid, high-tech laboratory display.',
        "fonts": ('Oxanium-VF:700', 'Oxanium-VF:600', 'ChakraPetch-Medium'), "colori": ((190, 240, 255), (80, 225, 255), (255, 160, 60)),
        "arrow": 'neon', "box": 'neon', "paper": (10, 18, 40), "paper_kind": ''},
    'botanica': {"tag": ['ottocento', 'elegante', 'romantico', 'penna'], "name": "⟦projects.botanical⟧", "words": "⟦projects.botanical_words⟧",
        "scene": 'Antique natural history museum plate: the machine drawn like a rare botanical specimen, fine lithograph lines, delicate hand-painted watercolor in greens, golden yellow and brown, sprigs of lentil plant and pineapple leaves intertwined with the mechanism, ivory paper.',
        "fonts": ('GreatVibes-Regular', 'PlayfairDisplay-VF:700', 'IMFeENrm28P'), "colori": ((58, 48, 34), (60, 95, 45), (95, 115, 70)),
        "arrow": 'ornata', "box": 'doppio', "paper": (246, 238, 218), "paper_kind": 'grana'},
    'fiamminga': {"tag": ['rinascimento', 'dipinto', 'popolare', 'rustico'], "name": "⟦projects.flemish⟧", "words": "⟦projects.flemish_words⟧",
        "scene": 'Flemish Renaissance painting on an old oak panel, 1560s: the subject stands in the square of a village with thatched brick houses, bare trees and a pale winter sky, many small busy peasants in plain wool clothes work and gape around it, flat patches of brick red, ochre, moss green and off-white, thin oil paint with warm ground showing through, small everyday episodes, the painted scene fades on all four sides into bare pale parchment-colored snow and sky, fine craquelure.',
        "fonts": ('Almendra-Bold', 'Almendra-Bold', 'EBGaramond-VF:500'), "colori": ((52, 38, 26), (140, 46, 28), (122, 74, 34)),
        "arrow": 'penna', "box": 'sottile', "paper": (232, 214, 176), "paper_kind": 'grana'},
    'miniatura': {"tag": ['medievale', 'penna', 'solenne', 'fiabesco'], "name": "⟦projects.miniature⟧", "words": "⟦projects.miniature_words⟧",
        "scene": 'Page of a medieval illuminated manuscript, about 1400: flat figures with fine dark ink outlines, tempera in lapis blue, vermilion red and leaf green, burnished gold leaf details, naive perspective, thin ivy tendrils with small gold leaves near the subject, cream vellum with slight wrinkles.',
        "fonts": ('UncialAntiqua-Regular', 'Almendra-Bold', 'IMFeENrm28P'), "colori": ((48, 32, 24), (160, 34, 28), (40, 66, 130)),
        "arrow": 'ornata', "box": 'doppio', "paper": (240, 226, 192), "paper_kind": 'grana'},
    'metal': {"tag": ['cupo', 'energico', 'medievale', 'spettacolo'], "name": "⟦projects.metal⟧", "words": "⟦projects.metal_words⟧",
        "scene": 'Heavy metal fantasy painting of the 1980s in airbrush and acrylic: the subject as a menacing relic of black iron and scratched chrome with spikes, chains and rivets, blue lightning and molten orange fire behind it, skulls and smoking ruins low in the distance, detailed metal reflections, low heroic viewpoint, theatrical contrast, plain near-black background toward the edges.',
        "fonts": ('NewRocker-Regular', 'Metamorphous-Regular', 'ChakraPetch-Medium'), "colori": ((240, 236, 230), (255, 140, 60), (130, 190, 255)),
        "arrow": 'gomito', "box": 'doppio', "paper": (16, 14, 18), "paper_kind": ''},
    'deco': {"tag": ['deco', 'elegante', 'geometrico', 'spettacolo'], "name": "⟦projects.deco⟧", "words": "⟦projects.deco_words⟧",
        "scene": 'Art Deco travel poster illustration, about 1928: bold simplified geometry, stepped shapes and sunburst rays, smooth airbrushed gradients, black, gold, deep teal and cream palette, long elegant shadows, monumental low viewpoint, plain cream background.',
        "fonts": ('Limelight-Regular', 'JosefinSans-VF:700', 'JosefinSans-VF:600'), "colori": ((28, 30, 36), (12, 92, 98), (168, 124, 40)),
        "arrow": 'gomito', "box": 'doppio', "paper": (244, 234, 208), "paper_kind": ''},
    'costruttivista': {"tag": ['modernista', 'geometrico', 'stampa', 'energico'], "name": "⟦projects.constructivist⟧", "words": "⟦projects.constructivist_words⟧",
        "scene": 'Constructivist poster illustration, 1920s: strong diagonals, circles and wedges, flat red, black and warm grey on off-white paper, subject simplified into bold geometric blocks with halftone shading, the same off-white paper continues evenly on all four sides with no coloured panel or frame behind the subject, rough letterpress texture, dynamic industrial energy.',
        "fonts": ('RussoOne-Regular', 'Oswald-VF:700', 'Oswald-VF:500'), "colori": ((26, 24, 24), (196, 32, 24), (196, 32, 24)),
        "arrow": 'gomito', "box": 'pieno', "paper": (240, 230, 210), "paper_kind": 'grana'},
    'circo': {"tag": ['western', 'spettacolo', 'stampa', 'popolare'], "name": "⟦projects.circus⟧", "words": "⟦projects.circus_words⟧",
        "scene": 'Nineteenth-century circus and wild west show poster: colored wood-engraving look, bold black outlines, cherry red, mustard yellow and faded blue inks slightly out of register, theatrical pose of the subject, small stars and pennants, aged off-white poster paper.',
        "fonts": ('Rye-Regular', 'Sancreek-Regular', 'IMFeENrm28P'), "colori": ((44, 30, 24), (178, 34, 28), (178, 34, 28)),
        "arrow": 'nastro', "box": 'doppio', "paper": (238, 222, 184), "paper_kind": 'grana'},
    'lavagna': {"tag": ['gesso', 'infantile', 'rustico', 'tecnico'], "name": "⟦projects.blackboard⟧", "words": "⟦projects.blackboard_words⟧",
        "scene": "Chalk drawing on a dark green school blackboard: white chalk outlines with a few strokes of yellow, pink and light blue chalk, soft smudges, visible dusty strokes, simple shading with the side of the chalk, clear hand-drawn teacher's sketch.",
        "fonts": ('CabinSketch-Bold', 'PatrickHand-Regular', 'PatrickHand-Regular'), "colori": ((240, 240, 232), (250, 214, 110), (244, 170, 180)),
        "arrow": 'gesso', "box": 'gesso', "paper": (38, 66, 56), "paper_kind": ''},
    'pixel': {"tag": ['pixel', 'anni80', 'energico', 'geometrico'], "name": "⟦projects.pixel⟧", "words": "⟦projects.pixel_words⟧",
        "scene": 'Classic 16-bit video game pixel art: crisp square pixels, limited palette of bright cyan, magenta, orange and violet with dark outlines, dithered shading, side view like a game level, small floating platforms and coins near the subject, plain very dark blue background.',
        "fonts": ('PressStart2P-Regular', 'VT323-Regular', 'VT323-Regular'), "colori": ((236, 240, 255), (255, 206, 72), (98, 224, 255)),
        "arrow": 'gomito', "box": 'neon', "paper": (18, 20, 52), "paper_kind": ''},
    'plastilina': {"tag": ['infantile', 'materico', 'buffo', 'pulito'], "name": "⟦projects.clay⟧", "words": "⟦projects.clay_words⟧",
        "scene": 'Stop-motion clay model photographed on a plain pastel tabletop: soft rounded handmade shapes with visible fingerprints, bright matte modelling clay in red, yellow, turquoise and lime, tiny clay bolts, soft studio light and gentle shadows, seamless pale cream background.',
        "fonts": ('Fredoka-VF:600', 'Fredoka-VF:600', 'Fredoka-VF:500'), "colori": ((60, 48, 52), (206, 60, 50), (26, 134, 140)),
        "arrow": 'pennarello', "box": 'tondo', "paper": (246, 236, 216), "paper_kind": ''},
    'instructions': {"tag": ['contemporaneo', 'tecnico', 'pulito', 'buffo'], "name": "⟦projects.instructions⟧", "words": "⟦projects.instructions_words⟧",
        "scene": 'Wordless furniture assembly manual illustration: uniform thin black outlines, no color except small light grey areas, clean isometric exploded view with dashed guide lines, simple smiling round-headed figure showing how it works, screws and dowels drawn large, pure white paper.',
        "fonts": ('Montserrat-VF:800', 'Montserrat-VF:700', 'Montserrat-VF:500'), "colori": ((24, 24, 26), (24, 24, 26), (90, 90, 96)),
        "arrow": 'technique', "box": 'tondo', "paper": (255, 255, 255), "paper_kind": ''},
    'settanta': {"tag": ['anni70', 'energico', 'popolare', 'geometrico'], "name": "⟦projects.seventies⟧", "words": "⟦projects.seventies_words⟧",
        "scene": 'Psychedelic poster illustration of the early 1970s: swelling liquid shapes, concentric rainbow bands in orange, hot pink, purple, mustard and turquoise, thick smooth outlines, flowers and rays bursting from the subject, flat silkscreen color, plain warm cream background.',
        "fonts": ('Shrikhand-Regular', 'Righteous-Regular', 'Fredoka-VF:500'), "colori": ((64, 34, 60), (206, 66, 24), (150, 40, 120)),
        "arrow": 'nastro', "box": 'tondo', "paper": (250, 236, 206), "paper_kind": ''},
    'cubista': {"tag": ['modernista', 'geometrico', 'dipinto', 'energico'], "name": "⟦projects.cubist⟧", "words": "⟦projects.cubist_words⟧",
        "scene": 'Analytic Cubist oil painting, Paris about 1911: the subject broken into faceted overlapping planes and geometric shards, several viewpoints at once but every part still recognizable, muted browns, ochre, olive and warm grey with a few cream facets, small grid-like brushstrokes, plain pale ochre canvas background.',
        "fonts": ('RussoOne-Regular', 'JosefinSans-VF:700', 'JosefinSans-VF:500'), "colori": ((44, 36, 26), (122, 70, 22), (96, 82, 40)),
        "arrow": 'gomito', "box": 'pieno', "paper": (236, 222, 190), "paper_kind": 'grana'},
    'synthwave': {"tag": ['anni80', 'neon', 'elegante', 'futuro'], "name": "⟦projects.synthwave⟧", "words": "⟦projects.synthwave_words⟧",
        "scene": 'Synthwave retro 1980s digital artwork: the subject in polished chrome with magenta and cyan rim lights, glowing neon wireframe grid on the floor, a striped orange and hot pink sun low behind it, airbrushed gradients, soft bloom, plain very dark midnight purple background with a few stars.',
        "fonts": ('Audiowide-Regular', 'ChakraPetch-Medium', 'ChakraPetch-Medium'), "colori": ((240, 236, 250), (255, 110, 200), (90, 220, 255)),
        "arrow": 'neon', "box": 'neon', "paper": (20, 12, 40), "paper_kind": ''},
    'linoleum': {"tag": ['stampa', 'incisione', 'rustico', 'modernista'], "name": "⟦projects.linoleum⟧", "words": "⟦projects.linoleum_words⟧",
        "scene": 'Linocut relief print in black ink with one flat brick red second color on cream rice paper: bold carved shapes, chunky gouge marks and parallel cutting lines that follow the forms, large areas of solid black, simplified shapes, uneven ink coverage, plain cream paper background.',
        "fonts": ('StardosStencil-Regular', 'PlayfairDisplay-VF:700', 'EBGaramond-VF:500'), "colori": ((24, 22, 20), (158, 42, 28), (158, 42, 28)),
        "arrow": 'pennarello', "box": 'doppio', "paper": (242, 234, 214), "paper_kind": 'grana'},
    'tecnico': {"tag": ['tecnico', 'macchina', 'pulito', 'penna'], "name": "⟦projects.technical⟧", "words": "⟦projects.technical_words⟧",
        "scene": 'Mid-twentieth-century mechanical engineering drawing in monochrome black ink on off-white vellum: precise lines of varied weights, one large three-quarter view of the subject with a cutaway part showing the inside, hatching on cut surfaces, thin centre lines, drafting office precision, plain off-white background.',
        "fonts": ('routed-gothic', 'routed-gothic', 'routed-gothic'), "colori": ((30, 34, 40), (30, 34, 40), (150, 52, 36)),
        "arrow": 'technique', "box": 'doppio', "paper": (244, 241, 230), "paper_kind": 'griglia'},
    'fiaba': {"tag": ['infantile', 'penna', 'fiabesco', 'buffo'], "name": "⟦projects.fairytale⟧", "words": "⟦projects.fairytale_words⟧",
        "scene": "Children's storybook illustration in ink and watercolor: gentle rounded shapes, soft warm greens, yellow and orange, friendly expressive details, small curious animals peeking from behind the subject, light textured paper, plain pale cream background.",
        "fonts": ('Macondo-Regular', 'Almendra-Bold', 'PatrickHand-Regular'), "colori": ((58, 44, 32), (164, 72, 28), (70, 110, 50)),
        "arrow": 'penna', "box": 'tondo', "paper": (250, 242, 220), "paper_kind": 'grana'},
    'cyberpunk': {"tag": ['futuro', 'neon', 'cupo', 'tecnico'], "name": "⟦projects.cyberpunk⟧", "words": "⟦projects.cyberpunk_words⟧",
        "scene": 'Cyberpunk digital painting: the subject as gritty worn high-tech equipment with tangled cables, vents and small glowing screens without writing, electric magenta, cyan and acid green neon light, wet reflections on the floor, thin steam, plain blue-black dark background.',
        "fonts": ('Oxanium-VF:700', 'ChakraPetch-Medium', 'ChakraPetch-Medium'), "colori": ((232, 240, 244), (255, 90, 190), (80, 230, 220)),
        "arrow": 'neon', "box": 'neon', "paper": (12, 14, 24), "paper_kind": ''},
    'china': {"tag": ['penna', 'rustico', 'contemporaneo'], "name": "⟦projects.china⟧", "words": "⟦projects.china_words⟧",
        "scene": 'Loose urban-sketcher drawing in black ink: quick confident pen lines of varied thickness, some lines drawn twice, light cross-hatching in the shadows, a thin transparent grey wash, small ink splashes, plain warm white paper background.',
        "fonts": ('CoveredByYourGrace', 'ArchitectsDaughter-Regular', 'PatrickHand-Regular'), "colori": ((32, 32, 34), (32, 32, 34), (96, 84, 76)),
        "arrow": 'penna', "box": 'sottile', "paper": (244, 240, 232), "paper_kind": 'grana'},
    'greco': {"tag": ['antico', 'elegante', 'solenne', 'pennello'], "name": "⟦projects.greek⟧", "words": "⟦projects.greek_words⟧",
        "scene": 'Archaic Greek black-figure vase painting unrolled as a flat frieze: glossy black silhouettes on orange terracotta clay with fine incised details, touches of purple-red and white, stiff stylized figures in profile working around the subject, meander border above and below, small chips and wear, plain light terracotta background.',
        "fonts": ('CinzelDecorative-Bold', 'Cinzel-VF:700', 'EBGaramond-VF:500'), "colori": ((38, 24, 18), (120, 40, 20), (120, 40, 20)),
        "arrow": 'penna', "box": 'doppio', "paper": (240, 204, 160), "paper_kind": ''},
    'ghiaccio': {"tag": ['elegante', 'materico', 'romantico', 'pulito'], "name": "⟦projects.ice⟧", "words": "⟦projects.ice_words⟧",
        "scene": 'Carved ice sculpture photographed at night: the subject made entirely of clear crystal ice with crisp chisel facets, trapped air bubbles and white frost veins, lit from below by cold blue and cyan light with a few violet accents, bright glints, frosted base on packed snow, plain very dark blue background.',
        "fonts": ('Cormorant-VF:700', 'Cormorant-VF:700', 'Montserrat-VF:500'), "colori": ((236, 244, 250), (140, 214, 250), (190, 190, 250)),
        "arrow": 'technique', "box": 'tondo', "paper": (10, 18, 34), "paper_kind": ''},
}
_NORMAL_PROJECT = "tavola"
# titolo disegnato. chiave: (lettere, [decorazioni fra cui si sceglie a caso], fondo unito da togliere)
_TITLES = {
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
    'instructions': ('big plain bold black sans-serif letters like a furniture assembly manual, flat, with thin outlines', [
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
_LAST_DECORATION = {}   # chiave dello stile -> ultima decorazione usata: la prossima è un'altra
_SIMPLE_TITLE = re.compile(
    "⟦words.title_simple⟧")


def _wants_simple_title(messages: list, asked) -> bool:
    """«titolo semplice» nell'ultimo messaggio, oppure simple_title dal modello di chat se l'utente parla davvero del titolo."""
    denied = re.compile("⟦words.denied_before⟧")
    simple = [any(not denied.search(t[: m.start()]) for m in _SIMPLE_TITLE.finditer(t)) for t in messages]
    if simple and simple[-1]:
        return True
    if str(asked or "").strip().lower() not in ("yes", "true", "si", "sì", "1"):
        return False
    return any(simple) or bool(messages and re.search("⟦words.title_start⟧", messages[-1]))


_TITLE_MANNERS = ("idea", "oggetti", "decorazione")


def _playful(tag) -> bool:
    return bool({"buffo", "infantile"} & set(tag or ()))


def _title_manners(tag) -> tuple:
    """le lettere fatte di oggetti vengono da giocattolo: solo negli stili buffi o infantili."""
    return _TITLE_MANNERS if _playful(tag) else ("idea", "decorazione")


_LAST_TITLE = {}   # "maniera" dell'ultimo titolo: il prossimo ne usa un'altra


def _different(what: str, choices: list):
    """Una delle scelte, a caso ma mai quella dell'ultima volta (se ce n'è più di una)."""
    import random

    choice = random.choice([x for x in choices if x != _LAST_TITLE.get(what)] or list(choices))
    _LAST_TITLE[what] = choice
    return choice


def _title_prompt(key: str, title: str, subtitle: str, parts: list, look: str = "", idea: str = "", manner: str = "decorazione",
                   dress=None, dark: bool = False) -> str:
    """il prompt del titolo, con i colori e la tecnica dello stile del progetto. maniera: idea (dell'aiutante), oggetti (ogni
    lettera fatta con una parte del progetto) o decorazione (diversa dall'ultima, con due oggetti piccoli)."""
    import random

    letters, decorations, background = _TITLES.get(key) or _TITLES[""]
    if dress:
        letters, decorations = dress.get("letters") or letters, dress.get("decorations") or decorations
        if dress.get("technique"):
            letters += f", authentic lettering of a {dress['technique']}"
    if not key and dark:   # lettere scure su carta scura sparirebbero
        letters, background = letters + ", in light luminous tones", "plain flat very dark navy"
    clean = lambda x: " ".join(str(x).replace('"', "'").split())
    two = len(title) > 34
    end_ = (f'The large title {"on two lines" if two else "on one line"} reads exactly "{clean(title)}".'
            + (f' A smaller plain line under it reads exactly "{clean(subtitle)}".' if subtitle else "")
            + f" Every letter is easy to read and fully visible, much lighter or much darker than the sign, panel or picture behind it, ornaments stay around the words and never cover them. Complete and centered, with empty space on every side, isolated on a {background} background. No other words.")
    technique = f"{(look + ', ') if look else ''}{letters}"
    parts = [re.sub(r"(?i)\btank(?=s?\b)", "container", clean(x)) for x in parts if str(x).strip()]   # «tank» da solo diventa un carro armato
    idea = re.sub(r"[“”«»']", "", clean(idea))[:400].strip(" .")   # le parole fra virgolette finirebbero scritte nel disegno
    if manner == "idea" and idea and not _not_english(idea):
        return f"Wide decorated title design made of {technique}. {idea}, kept small above, below or beside the words, all in that same technique and colors. {end_}"
    if manner != "decorazione" and len(parts) >= 3:
        objects = random.sample(parts, min(5, len(parts)))
        return (f"Wide title design made of {technique}. Each letter is playfully built from a different object, drawn in that same technique and "
                f"colors: {', '.join(objects)}. {end_}")
    choice = random.choice([d for d in decorations if d != _LAST_DECORATION.get(key)] or decorations)
    _LAST_DECORATION[key] = choice
    objects = random.sample(parts, min(2, len(parts)))
    return (f"Wide decorated title design: {technique}, {choice}"
            + (f", with tiny ornaments of a {' and a '.join(objects)}" if objects else "") + ". " + end_)


def _crop_title(image):
    """Il titolo senza il fondo unito (RGBA), ritagliato; None se il fondo non è unito."""
    import numpy as np
    from PIL import Image

    a = np.asarray(image.convert("RGB")).astype(float)
    h, w = a.shape[:2]
    b = max(3, round(h * 0.025))
    border = np.concatenate([a[:b].reshape(-1, 3), a[-b:].reshape(-1, 3), a[:, :b].reshape(-1, 3), a[:, -b:].reshape(-1, 3)])
    background = np.median(border, axis=0)
    if float(np.mean(np.abs(border - background).max(axis=1) < 40)) < 0.8:
        return None
    far = np.abs(a - background).max(axis=2)
    threshold = min(30.0, max(10.0, float(np.percentile(np.abs(border - background).max(axis=1), 90)) + 4))   # grana del fondo
    alfa = np.clip((far - threshold) / 36.0, 0, 1)
    # i confini del disegno a quadretti di 8 punti, senza i granelli isolati della carta
    q = 8
    full = (alfa[: h // q * q, : w // q * q] > 0.5).reshape(h // q, q, w // q, q).mean(axis=(1, 3)) > 0.08
    near = np.pad(full, 1).astype(int)
    near = sum(np.roll(near, (i, j), (0, 1)) for i in (-1, 0, 1) for j in (-1, 0, 1))[1:-1, 1:-1]
    lines, columns = np.nonzero(full & (near >= 4))
    if not len(lines):
        return None
    lines, columns = np.array([lines.min() * q, lines.max() * q + q]), np.array([columns.min() * q, columns.max() * q + q])
    # il colore senza il fondo mescolato nei bordi morbidi e negli aloni
    color = np.clip((a - background * (1 - alfa[..., None])) / np.maximum(alfa[..., None], 0.05), 0, 255)
    im = Image.fromarray(np.dstack([color, alfa * 255]).astype("uint8"), "RGBA")
    return im.crop((max(0, int(columns[0]) - 4), max(0, int(lines[0]) - 4), min(w, int(columns[-1]) + 5), min(h, int(lines[-1]) + 5)))


def _with_author(title, author: str, path: str, weight, dark: bool):
    """Il titolo disegnato (RGBA) con sotto l'autore scritto dal programma: nel colore più scuro delle lettere, o nel più chiaro su carta scura."""
    import numpy as np
    from PIL import Image, ImageDraw

    a = np.asarray(title.convert("RGBA")).astype(float)
    full = a[a[..., 3] > 200][:, :3]
    color = (242, 242, 236) if dark else (35, 30, 28)
    if len(full):
        light = full @ np.array([0.299, 0.587, 0.114])
        ends = full[light >= np.percentile(light, 92)] if dark else full[light <= np.percentile(light, 8)]
        medium = tuple(int(x) for x in np.median(ends, axis=0))
        color = medium if (_light(medium) > 165 if dark else _light(medium) < 90) else color
    w, h = title.size
    words = author.split()
    cuts = [[author]] + [[" ".join(words[:i]), " ".join(words[i:])] for i in range(1, len(words))]
    measure = lambda lines, q: max(_file_font(path, weight, q).getlength(r) for r in lines)
    large = lambda lines: min(h * 0.24, 100.0 * w * 0.86 / max(1.0, measure(lines, 100)))
    lines, q = cuts[0], large(cuts[0])
    if q < h * 0.15 and len(cuts) > 1:   # un autore lungo va su due righe
        lines = max(cuts[1:], key=large)
        q = min(large(lines), h * 0.2)
    f = _file_font(path, weight, q)
    step, space = round(q * 1.22), round(q * 0.3)
    im = Image.new("RGBA", (w, h + space + step * len(lines) + round(q * 0.1)), (*color, 0))
    im.paste(title.convert("RGBA"), (0, 0))
    d = ImageDraw.Draw(im)
    for i, r in enumerate(lines):
        d.text((w / 2, h + space + step * (i + 0.5)), r, font=f, fill=(*color, 255), anchor="mm")
    return im


def _title_plate(image) -> tuple:
    """(titolo che riempie tutto il disegno, ha una cornice sui quattro lati?): una targa o una miniatura senza fondo da togliere si usa così
    com'è, senza il filo bianco sui bordi e con gli angoli appena tondi. Prima si scartava e restava il carattere semplice (icona bizantina)."""
    import numpy as np
    from PIL import Image, ImageDraw

    im = image.convert("RGB")
    a = np.asarray(im).astype(int)
    h, w = a.shape[:2]
    sides, cuts = 0, []
    for side in (a, a[::-1], a.transpose(1, 0, 2), a[:, ::-1].transpose(1, 0, 2)):   # sopra, sotto, sinistra, destra: righe parallele al bordo
        max_ = max(4, round(h * 0.05))
        light = [k for k in range(max_) if np.mean(side[k].min(axis=1) > 200) > 0.5]   # fondo bianco rimasto intorno
        cuts.append((max(light) + 1 if light else 0) + 2)
        sides += any(np.mean(np.abs(side[k] - np.median(side[k], axis=0)).max(axis=1) < 45) > 0.7 for k in range(cuts[-1], cuts[-1] + max_))
    x0, y0, x1, y1 = cuts[2], cuts[0], w - cuts[3], h - cuts[1]
    mask = Image.new("L", (w * 2, h * 2), 0)
    ImageDraw.Draw(mask).rounded_rectangle((x0 * 2, y0 * 2, x1 * 2, y1 * 2), radius=max(4, h // 20), fill=255)
    im.putalpha(mask.resize((w, h), Image.LANCZOS))
    return im.crop((x0, y0, x1, y1)), sides == 4


_AUTO_PROJECT = "⟦images.automatic_one_written_message_otherwise_i⟧"
_INVENT_PROJECT = "⟦images.custom_new_description_every_time⟧"
_MAX_WINDOW = 1800   # secondi al massimo di una finestra di scelta (riaperta ogni 4 minuti)
_PROJECT_USES = {   # riga grigia della finestra
    "tavola": "⟦images.ink_watercolour_cream_paper⟧", "inventore": "⟦images.sepia_parchment_leonardo_style⟧", "brevetto": "⟦images.antique_engraving_coloured_hand⟧",
    "steampunk": "⟦images.brass_copper_steam⟧", "fumetto": "⟦images.funny_cartoon_bright_colours⟧", "spaccato": "⟦images.1970s_encyclopedia_children⟧",
    "cinquanta": "⟦images.enamel_advert_mint_cherry⟧", "isometrico": "⟦images.clean_vector_infographic⟧", "designer": "⟦images.pen_markers_quick_sketch⟧",
    "futuro": "⟦images.glowing_lines_dark_background⟧", "botanica": "⟦images.lithograph_leaves_flowers⟧", "blueprint": "⟦images.white_lines_blue_paper⟧", 'fiamminga': "⟦images.oil_panel_crowd_villagers⟧", 'miniatura': "⟦images.gold_blue_red_parchment⟧", 'metal': "⟦images.chrome_chains_lightning_flames⟧", 'deco': "⟦images.black_gold_petrol_geometry⟧", 'costruttivista': "⟦images.red_black_diagonals_1920s⟧", 'circo': "⟦images.wood_type_red_mustard⟧", 'lavagna': "⟦images.coloured_chalk_dark_green⟧", 'pixel': "⟦images.coloured_pixels_midnight_blue⟧", 'plastilina': "⟦images.coloured_modelling_clay_fingerprints⟧", 'instructions': "⟦images.little_man_screws_black_white⟧", 'settanta': "⟦images.rainbow_bands_flowers⟧", 'cubista': "⟦images.broken_planes_ochre_grey⟧", 'synthwave': "⟦images.chrome_neon_grid_striped_sunset⟧", 'linoleum': "⟦images.black_brick_red_gouge_marks⟧", 'tecnico': "⟦images.precise_black_ink_sections_hatching⟧", 'fiaba': "⟦images.warm_watercolour_curious_little_animals⟧", 'cyberpunk': "⟦images.cables_steam_magenta_cyan_neon⟧", 'china': "⟦images.quick_pen_hatching_wash_grey⟧", 'greco': "⟦images.black_figures_terracotta_greek_keys⟧", 'ghiaccio': "⟦images.clear_crystal_blue_light_night⟧"}
_INVENTED_HINTS = []   # tecniche usate da poco
_INVENTED = []    # chiavi in _PROJECTS degli stili inventati (gli ultimi 20)
_CHAT_STYLES = {}   # chat_id -> (message_id, chiave dell'ultimo stile di progetto usato)
_INVENT = re.compile("⟦words.invent_style⟧")
_REDO = re.compile("⟦words.redo⟧")
_OTHER_STYLE = re.compile("⟦words.other_style⟧")
_HINTS = ["stained glass with lead lines", "layered cut paper", "linocut print", "wool felt and stitches", "cross-stitch embroidery", "mosaic tiles",
           "chalk on slate", "woodblock print", "risograph print in two inks", "screen-printed poster", "clay stop-motion models", "toy building bricks",
           "origami folds", "enamel pin badges", "inlaid wood marquetry", "copper etching", "matchbox label art", "playing card illustration",
           "tarot card art", "board game illustration", "pixel art", "neon tubes", "gingerbread and icing", "illuminated manuscript", "art nouveau poster",
           "art deco travel poster", "bauhaus geometry", "constructivist poster", "fresco on plaster", "painted ceramic tiles", "quilted fabric patches",
           "wax crayons", "oil pastels", "tattoo flash sheet", "chinese shadow puppets", "puppet theatre set", "old seed packet art", "museum diorama",
           "subway map lines", "circus poster", "sticker album", "knitted yarn", "sand drawing", "blue and white porcelain"]
_PROJECT_OPTIONS = [_AUTO_PROJECT, _INVENT_PROJECT] + [p["name"] for _, p in sorted(_PROJECTS.items(), key=lambda x: x[0] == "blueprint")]   # blueprint è primo nella ricerca, ultimo nel menu
# dimensione relativa dei caratteri (a pari punti alcuni sono molto più piccoli o larghi)
_FONT_SCALE = {
    "ShadowsIntoLight": 1.15, "CoveredByYourGrace": 1.2, "GreatVibes-Regular": 1.2, "RockSalt-Regular": 0.75, "Metamorphous-Regular": 0.88,
    "EagleLake-Regular": 0.82, "CabinSketch-Bold": 1.05, "PlayfairDisplay-VF": 0.95, "LaBelleAurore": 1.25, "IMFeENrm28P": 1.1,
    "BebasNeue-Regular": 1.15, "GochiHand-Regular": 1.1, "Montserrat-VF": 0.9, "PermanentMarker-Regular": 0.92,
}


def _whole_args(labels: dict, others: dict) -> tuple:
    """(labels, altri parametri) quando il server legge male la chiamata di Gemma 4 e mette tutto dentro labels, spezzato in chiavi:
    {"hand crank | … | L'anima della macchina": False, "gira.\\nbottle | …<|\"|>,note": "…", "prompt": "…"}."""
    text, outside = [], {}

    def read(d):
        for k, val in d.items():
            k = str(k)
            m = re.match(r'([\s\S]*?)(?:<\|"\|>|")\s*,\s*(\w+)\s*$', k)
            if m:
                text.append(m.group(1))
                k = m.group(2)
            if k in others:
                outside[k] = str(val).replace('<|"|>', "").strip()
            elif not outside:
                text.append(k if m is None else "")
                if isinstance(val, dict):
                    text.append(": ")
                    read(val)
                elif isinstance(val, str):
                    text.append(": " + val)
                else:
                    text.append(": ")
            elif isinstance(val, dict):
                read(val)

    read(labels)
    return "".join(text).replace('<|"|>', ""), {k: outside.get(k) or x for k, x in others.items()}


def _mixed_lines(raw: str) -> list:
    """una riga sola con etichette complete e brevi mescolate, «a | b | spiegazione | c | d | | e | |»: quelle senza nome si lasciano
    fuori. [] se se ne leggono meno di due."""
    pieces, lines, i = [x.strip() for x in raw.split("|")], [], 0
    while i < len(pieces):
        part, name, third = pieces[i], *(pieces[i + 1:i + 3] + ["", ""])[:2]
        if not part:
            i += 1
        elif not name:   # senza nome
            i += 2
        elif third and len(third.split()) <= 3 and len(name.split()) <= 5 and not re.search(r"[.!?]$", third):   # breve, e il terzo è già la parte dopo
            lines.append(f"{part} | {name} |")
            i += 2
        else:
            lines.append(f"{part} | {name} | {third}")
            i += 3
    return lines if len(lines) > 1 else []


def _caption_lines(text) -> list:
    """[(parte in inglese, etichetta, spiegazione)] dal parametro labels: una per riga «parte | etichetta | spiegazione»; vanno bene
    anche «parte = etichetta | spiegazione» e una lista JSON di stringhe o di {"part", "label", "explanation"}."""
    t = str(text or "").strip()
    entries = []

    def clean(x):
        return str(x).strip().strip('"“”«»*').strip()

    if t.startswith("[") or t.startswith("{"):
        try:
            data = json.loads(t)
            if isinstance(data, dict):
                data = [{"part": k, "label": v} for k, v in data.items()]
            for x in data if isinstance(data, list) else []:
                if isinstance(x, dict):
                    name, _, other = str(x.get("label") or x.get("etichetta") or x.get("text") or "").partition("|")
                    entries.append((x.get("part") or x.get("parte") or x.get("name") or "", name,
                                 x.get("explanation") or x.get("description") or x.get("spiegazione") or other or ""))
                else:
                    entries += _caption_lines(str(x))
            return [v for v in (tuple(map(clean, v)) for v in entries) if v[0] and v[1]][:20]
        except (ValueError, TypeError):
            pass
    lines = [r for r in re.split(r"\n+", t.replace("\\n", "\n")) if r.strip()]
    if len(lines) == 1 and len(re.findall(r"[.!?|]\s*,\s+\w", lines[0])) > 1:   # «a | b | spiegazione., c | d |, e | f |»
        lines = re.split(r"(?<=[.!?|])\s*,\s+(?=\w)", lines[0])
    if len(lines) == 1:   # tutto su una riga: «a | b | c | a | b | c» o voci separate da punto e virgola
        raw = lines[0].strip()
        for pieces in (raw.split("|"), raw.rstrip("|").split("|"), raw.strip("|").split("|"),
                      [x for x in raw.split("|") if x.strip()]):
            if len(pieces) >= 6 and len(pieces) % 3 == 0 and "=" not in t \
                    and all(pieces[k].strip() and pieces[k + 1].strip() for k in range(0, len(pieces), 3)):
                lines = ["|".join(pieces[k:k + 3]) for k in range(0, len(pieces), 3)]
                break
        else:
            if "=" not in t:
                lines = _mixed_lines(raw) or lines
        if len(lines) == 1 and t.count("=") > 1:
            lines = re.split(r";\s*(?=[^;=]+=)", t)
    for r in lines:
        r = re.sub(r"^\s*(?:[-*•]|\d+[.)])\s*", "", r).strip().strip("|")
        pieces = [clean(x) for x in r.split("|")]
        m = re.match(r"([^=]{2,60})=(.+)", pieces[0])
        if m:
            pieces[:1] = [clean(m.group(1)), clean(m.group(2))]
        elif len(pieces) == 1 and ":" in r:
            pieces = [clean(x) for x in r.split(":", 1)]
        if len(pieces) > 1 and pieces[0] and pieces[1]:
            entries.append((pieces[0], pieces[1], " ".join(x for x in pieces[2:] if x)))
    return entries[:20]


_ASKS_PROJECT = re.compile("⟦words.asks_project⟧")
_EMPTY_WORDS = set("⟦words.empty_title⟧".split())


# «ha inventato il motore a gatto imburrato» (articolo determinativo dopo il verbo), «si chiama…» o il titolo fra virgolette
_HAS_INVENTED = "⟦words.has_invented⟧"
_IS_CALLED = "⟦words.is_called⟧"


def _datum_name(title: str, user_text: str) -> bool:
    """True se l'utente ha presentato quelle parole, di fila, come nome della macchina anche senza maiuscole. «La macchina per
    sbucciare…» dice a che cosa serve: resta generico, e il nome si inventa."""
    flat = lambda s: " ".join(re.findall(r"[^\W_]+", str(s or "").lower()))
    name = re.sub("⟦words.article⟧", "", flat(title))
    text = flat(user_text)
    if not name or not re.search(r"\b" + re.escape(name) + r"\b", text):
        return False
    if re.search(r"\b(?:" + _IS_CALLED + r")" + re.escape(name) + r"\b", text) \
            or any(flat(x) in (name, flat(title)) for x in re.findall(r"[«“\"]([^«»“”\"]{3,80})[»”\"]", str(user_text or ""))):
        return True
    true = [w for w in name.split() if w not in _EMPTY_WORDS and len(w) > 2]
    return len(true) > 1 and not re.search("⟦words.purpose⟧", name) \
        and bool(re.search(r"\b(?:" + _HAS_INVENTED + r")" + re.escape(name) + r"\b", text))


def _generic_title(title: str, user_text: str) -> bool:
    """True se il titolo di un progetto manca: vuoto, «Progetto di…» (se l'utente non l'ha scritto così) o solo il nome dell'inventore."""
    t = str(title or "").partition("|")[0].strip()
    text = str(user_text or "")
    if not t:
        return True
    if (re.match("⟦words.start_project⟧", t)
            and _lettering_normal(t) not in _lettering_normal(text)):
        return True
    if _datum_name(t, text):
        return False
    words = [w for w in re.findall(r"[^\W\d_]+", t) if w.lower() not in _EMPTY_WORDS and len(w) > 2]
    below = str(title or "").partition("|")[2].lower()
    if words and below.strip() and all(re.search(r"\b" + re.escape(w.lower()) + r"\b", below) for w in words):
        return True   # «Bianchi | prof. Bianchi»: è l'inventore, non la macchina
    if re.match("⟦words.start_project_only⟧", t) and t not in text:
        return True   # «Progetto di una moka» per «fammi il progetto di una moka»: non è un nome
    return False   # il nome scritto dal modello di chat resta, anche se ripete l'oggetto («Tostapane Supersonico»)


_POSTPONED = []   # chiamate già rimandate una volta al modello di chat (id del messaggio): la seconda volta si va avanti comunque


_GENERIC_PART = re.compile(r"(?i)\b(?:the|a|an|spinning|rotating|turning|revolving|whirling|moving|big|large|huge|giant|small|little|tiny|main|central|single|melting|melted|molten)\b")
_DROPS = re.compile(r"(?i)\b(?:droplets?|drops?|sprays?|splash(?:es)?|splatters?|spatters?|splotch(?:es)?)$")


def _duplicates(entries) -> list:
    """gli indici (da 0) delle etichette che ripetono una parte o un nome già messi: «rotating cat» dopo «spinning cat», «butter
    spray» dopo «butter droplets». «adoring cats» dopo «cat» no: è un'altra cosa. Delle due resta quella con la spiegazione."""
    seen, away = {}, []
    for i, v in enumerate(entries):
        part = " ".join(_GENERIC_PART.sub(" ", str(v[0]).lower()).split())
        keys = [("part", _DROPS.sub("spray", part))] if part else []
        name = _lettering_normal(v[1])
        keys += [("name", name)] if name else []
        before = next((seen[k] for k in keys if k in seen), None)
        if before is None:
            kept = i
        elif v[2] and not entries[before][2]:
            away.append(before)
            kept = i
        else:
            away.append(i)
            kept = before
        for k in keys:
            seen[k] = kept
    return sorted(set(away))


def _caption_flaws(entries, prompt: str = "") -> str:
    """Che cosa non va nelle etichette scritte dal modello di chat ("" se vanno bene): con le parti in italiano FLUX le scrive nel
    disegno come parole storte e l'aiutante non le trova."""
    parts = ". ".join(v[0] for v in entries)
    if len(entries) < 2:   # da 2 a 20
        return f"only {len(entries)} usable lines (2-20 are needed, one per line)"
    if _not_english("the " + parts.lower() + " of the machine") or len(_ITALIAN_PART.findall(parts)) > 1:
        return "the first field (part) is not in English"
    if sum(bool(v[2]) for v in entries) < max(1, len(entries) * 0.4):   # le etichette brevi (senza spiegazione) vanno bene
        return "the explanations are missing"
    if sum(len(v[1].split()) > 7 for v in entries) > len(entries) / 2:
        return "the second field must be a short name (2-5 words), with the explanation in the third"
    double = _duplicates(entries)
    if double:
        return ("these lines repeat an object already labelled by another line: " + ", ".join(entries[i][0] for i in double)
                + "; name its part more precisely if it is another object (adoring cats, not cat), otherwise replace it with a different visible object, described in prompt")
    words = re.findall(r"[a-zà-ù]+", parts.lower())
    if str(prompt or "").strip() and sum(w[-1] in "aioàèìòù" for w in words) >= len(words) / 2:   # parti dall'aria italiana, e nessuna nella scena
        # le parti inglesi che mancano nella scena vanno bene: _project_prompt le elenca tutte
        scene = " " + re.sub(r"[^a-z]+", " ", prompt.lower())
        heads = [re.sub(r"(?:es|s)$", "", (re.findall(r"[a-z]+", re.split(r" (?:with|of|for|on|full) ", v[0].lower())[0]) or ["?"])[-1]) for v in entries]
        if not any(" " + x in scene for x in heads):
            return "the first field (part) is not in English"
    return ""


# parole tipiche dei nomi di parti in italiano senza articoli («Tamburo stirante», «Bracci prensili»)
_ITALIAN_PART = re.compile("⟦words.part_italian⟧")


_WANTS_LETTERINGS = re.compile(
    r"(?i)\b(?:lettering|typograph\w*|calligraph\w*|text|letters|titles?|captions?|mastheads?|headlines?|logos?|slogans?|inscriptions?|script|speech|"
    r"(?:thought |word )?balloons?|words|credits|numerals?|serial number|price corner|signage|typefaces?|typewriter|sound[- ]effects?|onomatopoe\w*|signature|colophon)\b")


def _without_letterings(text: str) -> str:
    """la descrizione di uno stile senza le parole che fanno scrivere
    qualcosa nella scena («jagged chrome lettering at the top», «album cover»): il titolo e i testi li mette Lettering. In Images non cambia niente."""
    t = " ".join(str(text or "").split())
    if not t:
        return ""
    # «album cover painting» -> «painting», «movie poster from the 1960s» -> «illustration from the 1960s»
    t = re.sub(r"(?i)\b(?:(?:album|record|magazine|comic|book|paperback|vinyl|game|box|LP|movie|film|cinema)[- ])*(?:covers?|sleeves?|posters?|playbills?|broadsides?|packaging)"
               r"(?= (?:painting|art|artwork|illustration|design)\b)\s*", "", t)
    t = re.sub(r"(?i)\b(?:(?:album|record|magazine|comic|book|paperback|vinyl|LP|movie|film|cinema)[- ])+(?:covers?|sleeves?|posters?)\b", "illustration", t)
    t = re.sub(r"(?i)\b(?:posters?|playbills?|broadsides?)\b", "print", t)
    sentences = []
    for sentence in re.split(r"(?<=[.;])\s+", t):
        head, two, rest = sentence.partition(": ")
        head, rest = (head + two, rest) if two and len(head) < 160 else ("", sentence)
        pieces = [x for x in re.split(r",\s+", rest.rstrip(".;")) if not _WANTS_LETTERINGS.search(x)]
        head = "" if head and _WANTS_LETTERINGS.search(head) and pieces else head
        if pieces or head:
            pieces[:1] = [re.sub(r"^(?:and|with) ", "", x) for x in pieces[:1]] if not head else pieces[:1]
            sentences.append((head + ", ".join(pieces)).rstrip(" :,") + ".")
    return " ".join(sentences) or t


def _project_prompt(prompt: str, entries, key: str, plan=None) -> str:
    """Il prompt della scena: descrizione dello stile, soggetto, elenco delle parti da disegnare, niente scritte. Le parole di
    stile messe dal modello di chat («steampunk», «blueprint», «the background is…») si tolgono: lo stile è quello scelto."""
    p = re.sub(r"(?i)\b(?:album|record|magazine|comic book|movie|film) (?:cover|sleeve|poster)s?\b", "illustration", " ".join(str(prompt or "").split()))
    sentences = [f for f in re.split(r"(?<=[.!?])\s+", p) if not re.match(
        r"(?i)(?:the )?(?:art |drawing |overall |visual )?(?:style|background|layout|aesthetic|paper)\b|(?:drawn |rendered |presented )?(?:in|as) (?:the|a|an) [^,.]*"
        r"(?:style|blueprint)\b|(?:the (?:machine|drawing|image|scene) is (?:labell?ed|annotated))|"
        r"(?:the |this )?(?:entire |whole |overall )?(?:drawing|illustration|image|picture|artwork|diagram|design|scene) (?:is|uses|has|should be|must be) (?:(?:done|drawn|rendered|made|executed|set|presented|a|an|with) )*"
        r"(?:in |on |with |using )?[^.]{0,70}\b(?:lines?|background|style|colou?rs?|palette|ink|strokes?|paper)\b[^.]*\.?$", f)]
    p = " ".join(sentences) or p
    p = re.sub(r"(?i),?\s*\b(?:drawn |rendered |shown |all )?(?:in |with )?(?:\w+ )?(?:white|blue|black) (?:line art|lines?|linework) (?:on|against|over) (?:an? |the )?[^.;,]{0,40}?\bbackground\b", "", p)
    # «labeled parts», «with annotations»: FLUX scriverebbe nomi storti nel disegno
    p = re.sub(r"(?i),?\s*(?:(?:with|and|including|featuring)\s+)?(?:(?:clearly|neatly|technical|detailed|handwritten|many|clear|all|the|its)\s+)*"
               r"(?:(?:label|annotat|number|caption)\w*\s+(?:parts?|components?|diagrams?|pieces|sections?|elements?|drawing|lines?|arrows?)|"
               r"labels?|labell?ed|annotat(?:ed|ions?)|captions?|callouts?(?: lines)?|call-outs?|explanatory text|text boxes)\b", "", p)
    p = re.sub(r"(?i),?\s*\b(?:technical |engineering )?schematic(?: (?:view|diagram|drawing|style))?\b", "", p)
    if key != "blueprint":
        p = re.sub(r"(?i)\b(?:technical )?(?:blueprint|cyanotype)s?\b", "drawing", p)
    if key != "steampunk":
        p = re.sub(r"(?i)\bsteampunk(?:[- ](?:style|inspired|esque|like))?\s*,?\s*", "", p)
    p = re.sub(r"(?i),?\s+(?:drawn |printed |sketched )?on (?:an? |the )?[^.;]{0,45}?\bpaper\b", "", p)
    p = re.sub(r"(?i)\b(?:extremely |highly |very )?(?:complex|intricate|chaotic|elaborate|complicated)\b\s*(?:and |but |, )?", "", p)
    pieces = p.split(", ")   # elenchi di parole: «Da Vinci style sketch, white background, black lines»
    p = ", ".join(x for k, x in enumerate(pieces) if not k or len(x.split()) > 6 or not re.search(
        r"(?i)\b(?:style|background|sketch|blueprint|lines|line art|drawing|illustration|labels?|annotations?|detailed|realistic|lighting)\b", x))
    if plan and plan.get("composition"):   # impaginazione libera, la composizione di _project_plan
        p = p.strip().rstrip(".,") + ". " + plan["composition"] + " Parts large, simple and well separated."
        if plan.get("extras"):
            p += " Also: " + "; ".join(x["en"] for x in plan["extras"]) + "."
    else:
        p = p.strip().rstrip(".,") + ". The whole subject drawn complete and centered, made of a few large, simple, well separated parts."
    if entries:
        p += " Clearly visible, separate and easy to recognize parts: " + "; ".join(v[0][:1].lower() + v[0][1:] for v in entries) + "."
    return (_PROJECTS[key]["scene"] + " " if key else "") + p + (_FREE_PAPER if plan and plan.get("composition") else _NO_LETTERING)


def _points_from_text(text: str, n: int, boxes: bool = False) -> dict:
    """{indice (1..n): (x, y) da 0 a 1} dalla risposta dell'aiutante: JSON con {"1": {"x":..,"y":..}} o [x, y] o
    {"point": [..]}, o una lista; coordinate da 0 a 1000 (o da 0 a 1). riquadri=True dà (x0, y0, x1, y1) (un punto
    = riquadro senza misura)."""
    data = _reply_json(text)
    if not data:
        m = re.search(r"\[[\s\S]*\]", str(text or ""))
        try:
            data = json.loads(m.group(0)) if m else {}
        except ValueError:
            data = {}
    if isinstance(data, dict) and len(data) == 1 and isinstance(next(iter(data.values())), (list, dict)) \
            and not str(next(iter(data))).isdigit():
        data = next(iter(data.values()))   # {"parts": [...]}
    if isinstance(data, list):
        data = {str(x.get("n") or x.get("id") or x.get("index") or i + 1) if isinstance(x, dict) else str(i + 1): x
                for i, x in enumerate(data)}
    if not data or (isinstance(data, dict) and "n" in data):   # Qwen3-VL a volte chiude male («915)}]»): si legge una voce per volta
        data = {m.group(1): [float(c) for c in re.findall(r"\d+(?:\.\d+)?", m.group(2))] for m in re.finditer(
            r'"n"\s*:\s*"?(\d+)[^{}]*?"(?:bbox_2d|box_2d|box|point)"\s*:\s*[\[(]([\d\s.,]+)[\])}]', str(text or ""))}
    points = {}
    for k, val in (data.items() if isinstance(data, dict) else []):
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
            numbers = [float(c) for c in val if isinstance(c, (int, float))]
            if len(numbers) == 2:
                x, y = numbers
            elif len(numbers) == 4:   # riquadro [x0, y0, x1, y1]: il centro
                x, y = (numbers[0] + numbers[2]) / 2, (numbers[1] + numbers[3]) / 2
                r = numbers
        try:
            x, y = float(x), float(y)
        except (TypeError, ValueError):
            continue
        scale = 1.0 if max([x, y] + (r or [])) <= 1.0 else 1000.0
        one = lambda c: min(1.0, max(0.0, c / scale))
        if boxes:
            r = r or [x, y, x, y]
            points[int(m.group(0))] = (one(min(r[0], r[2])), one(min(r[1], r[3])), one(max(r[0], r[2])), one(max(r[1], r[3])))
        else:
            points[int(m.group(0))] = (one(x), one(y))
    return points


def _file_font(path: str, weight, size: float):
    from PIL import ImageFont

    f = ImageFont.truetype(path, max(8, round(size)))
    if weight:
        try:
            f.set_variation_by_axes([weight])
        except Exception:
            pass
    return f


def _wrap_lines(text: str, font, width: float) -> list:
    """Righe non più larghe di larghezza, pari fra loro (niente parola sola sull'ultima riga)."""
    words = str(text).split()

    def wrap(wide):
        lines, line = [], ""
        for word in words:
            test = f"{line} {word}".strip()
            if line and font.getlength(test) > wide:
                lines.append(line)
                line = word
            else:
                line = test
        return lines + ([line] if line else [])

    lines = wrap(width)
    if len(lines) > 1:   # stesso numero di righe con la larghezza più stretta possibile
        wide = max(font.getlength(" ".join(words)) / len(lines), max(font.getlength(x) for x in words))
        while wide < width:
            test = wrap(wide)
            if len(test) <= len(lines):
                return test
            wide += max(3.0, width * 0.02)
    return lines or [""]


def _line_step(font) -> float:
    return min(sum(font.getmetrics()) * 0.97, font.size * 1.32)


def _below(lines, font) -> float:
    """Spazio sotto un nome: le code di g e q dei caratteri a mano non toccano la spiegazione."""
    return max(font.size * 0.17, font.getbbox(lines[-1], anchor="la")[3] - _line_step(font) + font.size * 0.13) if lines else 0


def _light(c) -> float:
    return 0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]


def _curve(a, b, k, n=40):
    (x0, y0), (x1, y1) = a, b
    cx, cy = (x0 + x1) / 2 - (y1 - y0) * k, (y0 + y1) / 2 + (x1 - x0) * k
    return [((1 - t) ** 2 * x0 + 2 * t * (1 - t) * cx + t * t * x1, (1 - t) ** 2 * y0 + 2 * t * (1 - t) * cy + t * t * y1)
            for t in (i / n for i in range(n + 1))]


# quanto si piegano le frecce curve (il verso lo sceglie _arrow a caso, o l'impaginazione libera)
_FOLDS = {"gesso": 0.13, "penna": 0.16, "pennarello": 0.2, "nastro": 0.14, "ottone": 0.1}


def _arrow_path(kind: str, a, b, k: float, z: float) -> list:
    """i punti della linea di una freccia come la disegna _arrow (k = piega delle curve con il suo verso): servono
    all'impaginazione libera per sapere dove passa davvero (incroci, scritte da non coprire)."""
    direction = 1 if b[0] > a[0] else -1
    if kind in ("gomito", "neon"):
        return [a, (b[0] - direction * min(abs(b[1] - a[1]), abs(b[0] - a[0]) * 0.8), a[1]), b]
    if kind in _FOLDS:
        return _curve(a, b, k, 90 if kind == "gesso" else 40)
    if kind == "ornata":
        return [(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t * t * (3 - 2 * t)) for t in (i / 40 for i in range(41))]
    return [a, (a[0] + direction * 26 * z, a[1]), b]


def _arrow(canvas, kind: str, a, b, color, background, z: float, case, k=None):
    """Linea di richiamo dall'etichetta (a) alla parte (b), con un alone del colore della carta; z = scala in pixel. k =
    piega delle curve già scelta (None = a caso, come prima)."""
    from PIL import Image, ImageChops, ImageDraw, ImageFilter

    d = ImageDraw.Draw(canvas, "RGBA")
    direction = 1 if b[0] > a[0] else -1
    alone = tuple(background) + (200,)

    def px(v):
        return max(1, round(v * z))

    def line(where, points, tint, w):
        where.line(points, fill=tint, width=px(w), joint="curve")

    def circle(where, c, r, **k):
        where.ellipse([c[0] - r * z, c[1] - r * z, c[0] + r * z, c[1] + r * z], **k)

    def tip(where, p, tint, long, w, full, ap=0.45):
        (x1, y1), (x0, y0) = p[-1], p[max(0, len(p) - 6)]
        g, long = math.atan2(y1 - y0, x1 - x0), long * z
        ali = [(x1 - long * math.cos(g + s), y1 - long * math.sin(g + s)) for s in (ap, -ap)]
        if full:
            where.polygon([(x1, y1), ali[0], (x1 - long * 0.65 * math.cos(g), y1 - long * 0.65 * math.sin(g)), ali[1]], fill=tint)
        else:
            for q in ali:
                line(where, [q, (x1, y1)], tint, w)

    elbow = [a, (b[0] - direction * min(abs(b[1] - a[1]), abs(b[0] - a[0]) * 0.8), a[1]), b]
    if kind == "gomito":
        line(d, elbow, alone, 7)
        line(d, elbow, color, 2.2)
        circle(d, b, 7, fill=background, outline=color, width=px(2.5))
        circle(d, b, 2.5, fill=color)
    elif kind in ("neon", "gesso"):   # su una maschera grande quanto la freccia: bagliore o grana
        p = elbow if kind == "neon" else _curve(a, b, case.choice((-0.13, 0.13)) if k is None else k, 90)
        m = 40 * z
        x0, y0 = max(0, int(min(q[0] for q in p) - m)), max(0, int(min(q[1] for q in p) - m))
        x1, y1 = min(canvas.width, int(max(q[0] for q in p) + m)), min(canvas.height, int(max(q[1] for q in p) + m))
        max_ = Image.new("L", (x1 - x0, y1 - y0), 0)
        e, p2 = ImageDraw.Draw(max_), [(x - x0, y - y0) for x, y in p]
        if kind == "neon":
            line(e, p2, 255, 5)
            circle(e, p2[-1], 9, outline=255, width=px(4))
            max_ = max_.filter(ImageFilter.GaussianBlur(5 * z))
        else:
            line(e, p2, 235, 4)
            tip(e, p2, 235, 17, 4, False, 0.5)
            max_ = ImageChops.multiply(max_, Image.effect_noise(max_.size, 95).point(lambda v: 255 if v > 98 else 70))
        canvas.paste(Image.new("RGB", max_.size, color), (x0, y0), max_)
        if kind == "neon":
            line(d, p, (255, 235, 205), 1.5)
            circle(d, b, 8, outline=(255, 235, 205), width=px(1.5))
    elif kind == "penna":
        p = [(x + case.uniform(-0.5, 0.5) * z, y + case.uniform(-0.5, 0.5) * z)
             for x, y in _curve(a, b, case.choice((-0.16, 0.16)) if k is None else k)]
        line(d, p, alone, 6)
        line(d, p, color, 2)
        tip(d, p, color, 13, 2, False, 0.5)
    elif kind == "pennarello":   # il tratto si allarga verso la punta
        p = _curve(a, b, case.choice((-0.2, 0.2)) if k is None else k)
        line(d, p, alone, 10)
        for i in range(len(p) - 3):
            w = 2 + 3 * i / len(p)
            line(d, [p[i], p[i + 1]], color, w)
            circle(d, p[i], w / 2, fill=color)
        tip(d, p, color, 19, 0, True, 0.5)
    elif kind == "nastro":   # puntini e bottone
        p = _curve(a, b, 0.14 if k is None else k)
        line(d, p, alone, 9)
        for q in p[:-2:2]:
            circle(d, q, 2.6, fill=color)
        circle(d, b, 8, fill=color, outline=background, width=px(2))
        circle(d, b, 3, fill=background)
    elif kind == "ornata":   # ricciolo, foglioline e punta piena
        p = [(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t * t * (3 - 2 * t)) for t in (i / 40 for i in range(41))]
        line(d, p, alone, 6)
        line(d, p, color, 1.8)
        line(d, [(a[0] + direction * 9 * z * (1 - t) * math.cos(t * 9), a[1] - 9 * z * (1 - t) * math.sin(t * 9))
                 for t in (i / 30 for i in range(31))], color, 1.6)
        x, y = p[20]
        for s in (-5, 5):
            d.ellipse([x - 5 * z, y + (s - 3) * z, x + 5 * z, y + (s + 3) * z], fill=color)
        tip(d, p, color, 14, 0, True)
    elif kind == "ottone":   # tubo con due borchie
        p, dark, brass, light = _curve(a, b, 0.1 if k is None else k), (70, 40, 14), (214, 160, 72), (250, 220, 150)
        line(d, p, dark, 6.5)
        line(d, p, brass, 3.6)
        line(d, [(x, y - 0.9 * z) for x, y in p], light, 1)
        for r, c in ((10, dark), (8, brass), (4.5, dark), (2.5, light)):
            circle(d, b, r, fill=c)
        circle(d, a, 6, fill=brass, outline=dark, width=px(2))
    else:   # tecnica
        p = [a, (a[0] + direction * 26 * z, a[1]), b]
        line(d, p, alone, 5)
        line(d, p, color, 1.4)
        circle(d, b, 4, fill=color, outline=background, width=px(1))


def _box_background(kind: str, background) -> tuple:
    """il colore dentro il riquadro. Su carta scura è la carta un po' schiarita: il crema con le scritte chiare non si leggeva."""
    if kind not in ("nuvola", "tondo", "ottone", "pieno"):
        return tuple(background)
    if _light(background) <= 130:
        return tuple(round(x + (255 - x) * 0.1) for x in background)
    return {"nuvola": (255, 243, 150), "tondo": (255, 250, 238), "ottone": (244, 226, 186)}.get(kind) or tuple(min(255, x + 14) for x in background)


def _box_colors(kind: str, ink, accent, background) -> tuple:
    """(testo, intestazione) che si leggono dentro il riquadro."""
    backdrop = _box_background(kind, background)
    text = (50, 36, 24) if kind in ("nuvola", "tondo", "ottone") and _light(background) > 130 else ink
    return _readable(text, backdrop, 7.5), _readable(accent, backdrop, 4.6)


def _box(d, kind: str, zone, ink, accent, background, z: float):
    x0, y0, x1, y1 = zone
    backdrop = _box_background(kind, background)

    def px(v):
        return max(1, round(v * z))

    def inside(m):
        return [x0 + m * z, y0 + m * z, x1 - m * z, y1 - m * z]

    if kind == "sottile":
        d.rectangle(zone, outline=accent, width=px(2))
    elif kind == "doppio":
        d.rectangle(zone, outline=ink, width=px(2))
        d.rectangle(inside(5), outline=ink, width=px(1))
    elif kind == "ottone":
        d.rounded_rectangle(zone, 8 * z, fill=backdrop, outline=(70, 40, 14), width=px(5))
        d.rounded_rectangle(inside(2), 7 * z, outline=(214, 160, 72), width=px(2))
        for x in (x0 + 11 * z, x1 - 11 * z):
            for y in (y0 + 11 * z, y1 - 11 * z):
                d.ellipse([x - 4 * z, y - 4 * z, x + 4 * z, y + 4 * z], fill=(214, 160, 72), outline=(70, 40, 14), width=px(1))
    elif kind == "nuvola":
        d.rounded_rectangle(zone, 22 * z, fill=backdrop, outline=ink, width=px(4))
    elif kind == "pieno":
        d.rectangle(zone, fill=backdrop)
        d.rectangle([x0, y0, x0 + 6 * z, y1], fill=accent)
    elif kind == "tondo":
        d.rounded_rectangle(zone, 24 * z, fill=backdrop, outline=accent, width=px(4))
    elif kind in ("gesso", "neon"):
        d.rounded_rectangle(zone, (4 if kind == "neon" else 10) * z, outline=accent, width=px(2))


# ---- impaginazione libera dei progetti ----
# La composizione della scena (a caso, mai la stessa di seguito): dove sta il soggetto e dove resta la carta vuota; il posto
# preferito del titolo; due posti per i disegnini in più. Niente LLM: le idee le danno queste frasi e il caso.
_COMPOSITIONS = [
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
_ITALICS = {"GreatVibes-Regular"}
# i disegnini in più: (che cosa, in inglese per FLUX e Qwen3-VL); {parte} = una delle parti etichettate, {posto} = dalla composizione
_PROJECT_EXTRA = [
    "a round inset circle with a magnified close-up of the {part}, in the {place}",
]
# l'inventore nominato dall'utente, dentro la scena; senza didascalia né freccia (il nome è nel sottotitolo)
_MEDALLION = "a small oval portrait medallion of {who}, in the {place}"
_SCENE_INVENTOR = [
    "{who} at work on the machine, sleeves rolled up, both hands busy with the {part}",
    "{who}, a small figure climbing on the machine near the {part} with a tool in hand",
    "{who} peeking out from behind the machine near the {part}, with a proud smile",
    "{who} sitting against the side of the machine, sketching in a notebook",
    "{who} happily trying out the machine, in the middle of the action",
    "{who} standing next to the machine, about as tall as it, showing off the {part} with an open hand",
    "{who} leaning over the {part}, inspecting it closely through a magnifying glass",
    "{who} running after a loose piece that has just popped out of the {part}",
    "a quick loose pen study of {who}, head and hands, fading into the paper in the {place}",
    _MEDALLION,
]
_FREE_PAPER = (" Plain empty paper where the composition leaves room. No text, letters, numbers, labels, arrows or callout lines "
                 "anywhere in the image.")


# chi è l'autore lo capisce l'aiutante, con qualunque titolo vero o inventato; un messaggio per volta, dall'ultimo
_AUTHOR_QUESTION = """A user asks for an illustrated project plate of a machine or invention. You read one message and find the author of the machine.

The author is the person who, in the message, invented, designed, built, signed or had the idea of the machine, in any wording, even with spelling mistakes.
- "quote": the whole mention of the author, copied word for word with the article and every title, "" if there is no author.
- "before": everything written in front of the proper name that says who the person is: degree, profession, abbreviation, noble rank, family word, made-up or joking title. Copy it exactly, never add, complete, translate or change it. Only the article (""" + "⟦author.articles⟧" + """) stays out.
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
""" + "⟦author.examples⟧" + """

Reply with the JSON only.

"""


def _author_question(messages: list) -> str:
    """la domanda sull'ultimo messaggio; quelli prima servono solo a capire se la macchina è la stessa."""
    short = lambda x, n: " ".join(str(x).split())[:n]
    return _AUTHOR_QUESTION + "Earlier: " + (" ".join(f"«{short(x, 300)}»" for x in messages[-4:-1]) or "none") + f"\nMessage: «{short(messages[-1], 1500)}»"


_NOT_TITLES = set("⟦words.not_titles⟧".split())   # davanti all'autore: articoli e preposizioni


def _stated_author(d: dict, message: str) -> str:
    """L'autore ritagliato dal messaggio, dal primo titolo all'ultima parola: l'aiutante dice dov'è, le parole restano quelle dell'utente.
    "" se il nome nel messaggio non c'è."""
    words = [(m.group(0).casefold(), m.start(), m.end()) for m in re.finditer(r"[^\W_]+", message)]

    def place(text, near=None):
        find = [x.casefold() for x in re.findall(r"[^\W_]+", str(text or ""))]
        places = [i for i in range(len(words) - len(find) + 1) if find and [p[0] for p in words[i:i + len(find)]] == find]
        return (min(places, key=lambda i: abs(i - near)) if near is not None else places[0], len(find)) if places else None

    name = place(d.get("name"))
    if not name:
        return ""
    start, end_ = name[0], name[0] + name[1]
    for field in ("quote", "before", "after"):   # l'unione: se un titolo manca in un campo c'è in un altro
        x = place(d.get(field), name[0])
        if x and x[0] <= end_ + 2 and x[0] + x[1] >= start - 2:
            start, end_ = min(start, x[0]), max(end_, x[0] + x[1])
    while end_ - start > 1 and words[start][0] in _NOT_TITLES:
        start += 1
    capital = lambda i: message[words[i][1]].isupper()
    if start and words[start - 1][0] in "⟦words.sua⟧".split() and capital(start - 1) and capital(start):
        start -= 1   # «Sua Eccellenza»
    return " ".join(message[words[start][1]:words[end_ - 1][2]].split())


def _inventor_figure(author: str, figure: str, woman: bool, prompt: str) -> str:
    """la frase per FLUX con l'inventore dentro la scena, o "" se l'utente non ne parla o se la scena scritta
    dal modello di chat ce l'ha già. Il nome non va nel prompt: FLUX lo scriverebbe nel disegno."""
    if not (author or figure in ("scene", "medallion")) or re.search(r"(?i)\binventor\b", str(prompt or "")):
        return ""
    sentence = _MEDALLION if figure == "medallion" else _different("inventore", _SCENE_INVENTOR)
    return sentence.replace("{who}", "the inventor, a woman" if woman else "the inventor")


# il posto del titolo detto in chat (il più preciso prima) e le composizioni che lasciano carta vuota lì
_TITLE_PLACES = (
    ("top-left", "⟦words.title_high_left⟧"),
    ("top-right", "⟦words.title_high_right⟧"),
    ("bottom-left", "⟦words.title_low_left⟧"),
    ("bottom-right", "⟦words.title_low_right⟧"),
    ("bottom", "⟦words.title_low⟧"),
    ("top", "⟦words.title_high⟧"),
    ("left", "⟦words.title_left⟧"),
    ("right", "⟦words.title_right⟧"),
)
_COMPOSITIONS_BY_PLACE = {
    "top-left": ("top-left",), "top": ("top",), "top-right": ("top-right",), "bottom": ("bottom", "bottom-right"),
    "bottom-right": ("bottom-right",), "bottom-left": ("bottom", "bottom-right"), "left": ("top-left",), "right": ("top-right",),
}


def _title_place(messages: list) -> str:
    """il posto del titolo detto dall'utente («il titolo in basso a destra», «in alto a sinistra il titolo», «title at the
    bottom»), dal messaggio più recente che lo dice; "" se nessuno lo dice. Il testo del titolo fra virgolette non conta."""
    for text in reversed([str(t or "") for t in messages]):
        text = re.sub(r"«[^»]*»|“[^”]*”|\"[^\"]*\"", "«»", text)
        for m in re.finditer("⟦words.title_word⟧", text):
            after = re.split(r"[.;,\n]", text[m.end(): m.end() + 60])[0]
            before = re.split(r"[.;,\n]", text[max(0, m.start() - 40): m.start()])[-1]
            for piece in (after, before):
                for key, modes in _TITLE_PLACES:
                    if re.search(r"(?i)\b(?:" + modes + r")\b", piece):
                        return key
    return ""


# I modelli di chat aggiungono volentieri «A detailed etching in the style of…» anche se
# l'istruzione lo vieta. Se l'utente non ha scritto una tecnica, o se lo stile lo mette lo strumento, quelle parole si tolgono dalla scena.
_HALF = (r"(?:oil |acrylic |watercolou?r |digital |matte |ink |pencil |charcoal |line |vector |flat |3d |cgi |technical |concept |cartoon |comic |storybook |children's book |studio |macro |portrait )*"
          r"(?:painting|watercolou?r|drawing|sketch|illustration|artwork|engraving|etching|lithograph|woodcut|print|poster|photograph|photo|photography|picture|image|render|rendering|cartoon|"
          r"shot|still|blueprint|schematic|diagram|depiction|art)")
_OPENS_HALF = re.compile(r"(?i)^\s*(?:(?:an?|the)\s+)?(?:[a-z][\w-]*,?\s+(?:and\s+)?){0,7}?" + _HALF + r"\s+(?:of|showing|depicting|featuring|that shows)\s+")
_STYLE_SENTENCE = re.compile(r"(?i),?\s*\b(?:(?:rendered|drawn|painted|depicted|captured|shot|done|made|presented|illustrated)\s+)?(?:in|with|as)\s+(?:an?|the)?\s*[^,.;:]{0,60}?\b(?:style|aesthetic|manner)\b(?:\s+of(?:\s+[A-Z][\w'’-]+)+|\s+of\s+an?\s+[^,.;:]{0,40})?")
_STYLE_PIECE = re.compile(r"(?i)\b(?:styles?|aesthetics?|photo-?realis\w+|hyper-?realis\w+|ultra-?realistic|realistic|cinematic|masterpiece|[48]k|highly detailed|high detail|intricate details?|brush ?strokes?|impasto|"
                          r"colou?r palette|palette|line ?work|line art|rendering|render|artwork|digital art|concept art|photography|engraving|etching|watercolou?r|oil painting|cross-?hatching|"
                          r"line drawing|technical drawing|blueprint|parchment|sepia tones?|grid lines|high resolution|sharp focus|bokeh|depth of field|vintage look|chiaroscuro)\b")
_USER_TECHNIQUE = re.compile("⟦words.words_of_style⟧")


def _only_scene(prompt: str, message: str, with_style: bool) -> str:
    """la scena senza la tecnica aggiunta dal modello di chat. con_stile = lo stile lo mette lo strumento: si toglie sempre; se no soltanto quando il
    messaggio dell'utente non parla di tecnica. Se resta troppo poco, il prompt com'era."""
    text = " ".join(str(prompt or "").split())
    if not text or not (with_style or not _USER_TECHNIQUE.search(str(message or ""))):
        return prompt
    new = _OPENS_HALF.sub("", text, count=1)
    new = re.sub(r"(?i)\s+(?:in|as)\s+an?\s+[^,.;:]{0,60}\b(?:drawing|illustration|diagram|painting|blueprint|sketch|schematic)\s*:", ",", new, count=1)
    sentences = []
    for sentence in re.split(r"(?<=[.;!?])\s+", new):
        sentence = _STYLE_SENTENCE.sub("", sentence)
        end_ = sentence[-1:] if sentence[-1:] in ".;!?" else ""
        pieces = [x for x in re.split(r",\s*", sentence.rstrip(".;!? ")) if x.strip()]
        kept = [x for x in pieces if not (_STYLE_PIECE.search(x) and len(x.split()) <= 12)]
        if pieces and kept and kept[0] is not pieces[0] and len(pieces[0].split()) > 4:
            continue   # è caduta la frase principale: via anche il resto («Splashes of watercolor bleed into the sky, creating soft textures»)
        if kept and not (len(kept) < len(pieces) and len(" ".join(kept).split()) < 3):
            sentence = re.sub(r"^and\s+", "", ", ".join(kept).strip())
            sentences.append(sentence + end_)
    new = " ".join(sentences).strip(" ,")
    if len(new.split()) < max(4, len(text.split()) * 0.4):
        return prompt
    return new[:1].upper() + new[1:]


_NO_TONE = re.compile("⟦words.tone_nothing⟧")
_PLAYFUL_TONE = re.compile("⟦words.tone_playful⟧")
_ASKED_TONE = re.compile("⟦words.tone_asked⟧")
_NEUTRAL_TONE = "Tone: neutral. Natural, clear, everyday wording that says what each thing is and does: neither solemn nor jokey."


def _tone(messages) -> tuple:
    """(frase per l'aiutante, l'utente ha chiesto un tono scherzoso?). Senza indicazioni è neutro. Vale l'ultimo messaggio che parla del tono; se nessuno usa parole note, l'ultimo messaggio va lo stesso
    all'aiutante, che riconosce anche un tono detto in altro modo."""
    clean = [m for m in (" ".join(str(x or "").split()) for x in messages or []) if m]
    for m in reversed(clean):
        if _NO_TONE.search(m):
            return _NEUTRAL_TONE, False
        playful = bool(_PLAYFUL_TONE.search(m))
        if playful or _ASKED_TONE.search(m):
            return f"Tone: the one the user asks for, exactly as strong as they ask, in this message: «{m[-400:]}».", playful
    if clean:
        return f"{_NEUTRAL_TONE} Only if this message of the user asks for another tone, use that one, as strong as they ask: «{clean[-1][-400:]}».", False
    return _NEUTRAL_TONE, False


_BOX = "⟦words.box⟧"
_WITHOUT_BOX = re.compile("⟦words.box_without⟧" + _BOX + r"\b")
_WITH_BOX = re.compile(r"(?i)\b" + _BOX + "⟦words.box_attention⟧")


def _wants_box(message) -> bool:
    """il riquadro della nota esce se il messaggio lo chiede, mai se lo esclude, se no 1 volta su 10."""
    import random

    t = str(message or "")
    if _WITHOUT_BOX.search(t):
        return False
    return bool(_WITH_BOX.search(t)) or random.random() < 0.1


def _note_question(title, entries, extra, tone=None) -> tuple:
    """(domanda, etichette in una lingua diversa dall'inglese?). La domanda per didascalie, sezioni e appunti. La lingua la decide il programma dalle etichette (non dal titolo): E4B, con i
    disegnini descritti in inglese, scriveva in inglese anche con le etichette italiane; «nota bene» lo spingeva dall'altra parte."""
    texts = ". ".join(f"{v[1]}. {v[2]}" for v in entries)
    words = [p for p in re.findall(r"[^\W\d_]+", texts.lower()) if len(p) > 3]
    # le etichette brevi non hanno articoli: conta anche la quota di parole che finiscono in a, i, o (in inglese quasi nessuna)
    english = _ENGLISH_WORDS & set(re.findall(r"[a-z]+", texts.lower()))
    other = _not_english(texts) or (not english and sum(p[-1] in "aio" for p in words) > 0.3 * max(1, len(words)))
    # etichette inglesi brevi («Flying mug») con un titolo italiano: con il solo campione E4B scriveva in italiano o spagnolo
    if not other and (english or texts.isascii()):
        language, in_language = "Write in English.", " in English"
    else:
        sample = texts if len(texts) < 160 else " ".join(x for x in max(entries, key=lambda v: len(v[1]) + len(v[2]))[1:] if x)
        language = f"Write in the language of this text from the plate{', never in English' if other else ''}: «{sample}»"
        in_language = " in that language"
    question = (
        f"You add the finishing touches to an illustrated project plate.\n{(tone or _tone([]))[0]}\n"
        "Labelled parts (number. label):\n" + "\n".join(f"{i}. {v[1]}" for i, v in enumerate(entries, 1))
        + f"\nName of the invention (only a name, its language does not matter): {str(title).replace('|', ' - ')}"
        + ("\nSmall extra drawings on the plate, in this order (described in English only for you): " + "; ".join(extra) if extra else "")
        + f"\n\n{language}\nReply with JSON only:\n{{"
        + (f'"captions": [one per extra drawing, in order, 2 to 6 words{in_language}: what to write next to it], ' if extra else "")
        + f'"sections": [0 to 3 groups of 2 to 4 parts that work together: {{"name": "2 to 4 words{in_language}, a new name for the group, not the labels again", "parts": [part numbers]}}], '
        f'"asides": [2 or 3 short practical notes{in_language}, 3 to 9 words each, like {"a measure, a warning or a tip" if tone and tone[1] else "a material, a use or a care tip"}; do not repeat '
        "the labels]}"
    )
    return question, other


def _asked_detail(message: str, entries) -> object:
    """la parte da ingrandire se il messaggio chiede un dettaglio («con un dettaglio della leva», «ingrandisci
    la ruota»), True se la parte non è detta, False se il dettaglio non è voluto, None se non se ne parla."""
    t = str(message or "").lower()
    if re.search("⟦words.detail_no⟧", t):
        return False
    m = re.search("⟦words.detail_yes⟧", t)
    if not m:
        return None
    after = set(re.findall(r"[a-zà-ù]{4,}", t[m.start():m.start() + 90]))
    for part, name, *_ in entries:
        roots = {x[:-1] for x in re.findall(r"[a-zà-ù]{4,}", f"{part} {name}".lower())} - {"dell", "dett", "gran", "larg", "long"}
        if roots & {x[:-1] for x in after}:
            return part
    return True


def _project_plan(entries, inventor: str = "", place: str = "", detail=None) -> dict:
    """{"composition", "title_place", "extras": [{"en": per FLUX, "what": per Qwen3-VL e l'aiutante}]} per una scena nuova.
    inventore = la frase di _inventor_figure, "" se l'utente non ne parla: allora non c'è mai.
    posto = il posto del titolo chiesto in chat (_title_place): composizione con carta vuota lì."""
    import random

    suitable = [c for c in _COMPOSITIONS if c[1] in _COMPOSITIONS_BY_PLACE.get(place, ())]
    composition, title_place, places = _different("composition", suitable or _COMPOSITIONS)
    if place in _COMPOSITIONS_BY_PLACE:
        title_place = place
    extra = []
    chosen = [(x, True) for x in _PROJECT_EXTRA if detail or (detail is None and random.random() < 0.2)]   # prima 7 su 10
    if inventor:
        chosen.insert(0, (inventor, ""))
    for k, (model, what) in enumerate(chosen):
        part = detail.lower() if isinstance(detail, str) else random.choice(entries)[0].lower() if entries else "main part"
        text = model.format(part=part, place=places[k % len(places)])
        extra.append({"en": text, "what": what and text.rsplit(", in the", 1)[0]})
    return {"composition": composition, "title_place": title_place, "extras": extra}


def _full_map(scene, background, units, s):
    """Griglia (1 cella = s pixel) True dove c'è disegno, allargata di poco: le scritte stanno dove è False."""
    import numpy as np
    from PIL import Image, ImageFilter

    w, h = scene.size
    gw, gh = max(8, round(w / s)), max(8, round(h / s))
    g = np.asarray(scene.resize((gw, gh), Image.BOX)).astype(np.int16)
    light = _light(background) > 130
    # carta del posto (vignettatura, macchie): mediana larga; il disegno grande e colorato si vede anche dalla carta media
    # (la mediana si fa su una griglia 4 volte più rada e si riporta alla misura: stesso risultato, 50 volte più veloce)
    small = Image.fromarray(g.astype(np.uint8)).resize((max(4, gw // 4), max(4, gh // 4)), Image.BOX)
    k = max(3, (min(small.size) // 10) | 1)
    local = np.asarray(small.filter(ImageFilter.MedianFilter(k)).resize((gw, gh), Image.BILINEAR)).astype(np.int16)
    inch = (np.abs(g - local).max(axis=2) > (30 if light else 48)) | \
           (np.abs(g - np.array(background, dtype=np.int16)).max(axis=2) > (80 if light else 90))
    lum = (0.299 * g[..., 0] + 0.587 * g[..., 1] + 0.114 * g[..., 2]).astype(np.float64)

    def media(x, r=2):   # media su (2r+1)^2 celle, con l'immagine integrale
        I = np.pad(x, r, mode="edge").cumsum(0).cumsum(1)
        I = np.pad(I, ((1, 0), (1, 0)))
        k = 2 * r + 1
        return (I[k:, k:] - I[:-k, k:] - I[k:, :-k] + I[:-k, :-k]) / (k * k)

    mu = media(lum)
    contrast = np.sqrt(np.maximum(0, media(lum * lum) - mu * mu)) > (11 if light else 14)
    full = inch | contrast if units else np.ones_like(inch)
    if not units:   # sfondo non unito (foto, scena piena): libere solo le zone quasi uniformi
        full = contrast | (np.abs(g - np.median(g.reshape(-1, 3), axis=0)).max(axis=2) > 60)
    p = Image.fromarray((full * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(5))
    return np.asarray(p) > 0


class _Space:
    """Rettangoli liberi su una griglia: somme con l'immagine integrale."""

    def __init__(self, full, s):
        import numpy as np

        self.s, self.full = s, full
        self.busy = np.zeros_like(full)
        self._integrate()

    def _integrate(self):
        import numpy as np

        total = self.full | self.busy
        self.I = np.pad(total.astype(np.int32).cumsum(0).cumsum(1), ((1, 0), (1, 0)))
        self.Io = np.pad(self.busy.astype(np.int32).cumsum(0).cumsum(1), ((1, 0), (1, 0)))

    def elevation(self, x0, y0, x1, y1, busy_only=False):
        """Frazione piena dei rettangoli (array, in pixel)."""
        import numpy as np

        s, gh, gw = self.s, *self.full.shape
        a = np.clip(np.floor(np.asarray(x0) / s).astype(int), 0, gw)
        b = np.clip(np.floor(np.asarray(y0) / s).astype(int), 0, gh)
        c = np.clip(np.ceil(np.asarray(x1) / s).astype(int), 0, gw)
        d = np.clip(np.ceil(np.asarray(y1) / s).astype(int), 0, gh)
        I = self.Io if busy_only else self.I
        sum_ = I[d, c] - I[b, c] - I[d, a] + I[b, a]
        return sum_ / np.maximum(1, (c - a) * (d - b))

    def line(self, a, b, margin, integrate=True):
        s = self.s
        n = max(2, int(math.hypot(b[0] - a[0], b[1] - a[1]) / s))
        for k in range(n + 1):
            x, y = a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n
            self.busy[max(0, int((y - margin) // s)):int((y + margin) // s) + 1,
                          max(0, int((x - margin) // s)):int((x + margin) // s) + 1] = True
        if integrate:
            self._integrate()

    def occupies(self, r, margin=0, integrate=True):
        s = self.s
        x0, y0, x1, y1 = r
        self.busy[max(0, int((y0 - margin) // s)):int(math.ceil((y1 + margin) / s)),
                      max(0, int((x0 - margin) // s)):int(math.ceil((x1 + margin) / s))] = True
        if integrate:
            self._integrate()


def _attack(r, point, gap, name_line):
    """Dove parte la freccia dal blocco r verso punto, e come si allinea il testo."""
    x0, y0, x1, y1 = r
    if point[0] > x1:
        return (x1 + gap, y0 + name_line), "ra"
    if point[0] < x0:
        return (x0 - gap, y0 + name_line), "la"
    if point[1] > y1:
        return ((x0 + x1) / 2, y1 + gap), "ma"
    return ((x0 + x1) / 2, y0 - gap), "ma"


def _towards_part(box, from_, w, h):
    """Il punto della parte verso cui va la freccia: dentro il riquadro (ristretto), il più vicino a chi la indica."""
    x0, y0, x1, y1 = box[0] * w, box[1] * h, box[2] * w, box[3] * h
    cx, cy, rx, ry = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) * 0.22, (y1 - y0) * 0.22
    return (min(cx + rx, max(cx - rx, from_[0])), min(cy + ry, max(cy - ry, from_[1])))


def _compose_free(scene, entries, boxes, key, title, final_note, folder, plan=None, drawn=None, seed=None, dress=None):
    """(immagine, nomi con freccia). voci: [(parte, nome, spiegazione)], le didascalie degli extra in coda con spiegazione "";
    riquadri {indice 1..n: (x0, y0, x1, y1) da 0 a 1}; piano: la regia (sezioni, note, posto del titolo)."""
    import os
    import random
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter

    plan = plan or {}
    # i nomi delle etichette non finiscono col punto (le didascalie degli extra spesso sì)
    entries = [(v[0], " ".join(str(v[1]).split()).rstrip(".;:,"), v[2]) for v in entries]
    st = {**_PROJECTS[key or _NORMAL_PROJECT], **{k: x for k, x in (dress or {}).items() if k in ("fonts", "arrow", "box")}}
    case = random.Random(seed)
    rng = np.random.default_rng(seed)
    scene0 = scene.convert("RGB")
    w0, h0 = scene0.size
    u = max(w0, h0) / 880
    kind = st["arrow"]
    hand = st["arrow"] in ("penna", "pennarello") or key in ("fumetto", "designer", "inventore")

    def font(which, size):
        file, _, weight = st["fonts"][which].partition(":")
        path = os.path.join(str(folder or ""), file + ".ttf")
        if not os.path.isfile(path):
            path, file, weight = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "", ""
        return _file_font(path, int(weight) if weight.isdigit() else None, size * u * _font_scale(folder, file))

    a = np.asarray(scene0).astype(int)
    backdrop, units, other, changed = _scene_paper(scene0, key)
    if not key:
        st = {**st, "paper_kind": ""}   # niente griglia: è dello stile normale dei progetti
    ink, accent, tint = st["colori"]
    light = _light(backdrop) > 130
    if (_light(ink) > 130) == light:
        ink = (35, 30, 28) if light else (242, 242, 236)
        accent = tint = ink
    if not key and dress:
        ink, accent = _scene_colors(scene0, backdrop)
        tint = accent
    ink, accent, tint = _readable(ink, backdrop, 7.5), _readable(accent, backdrop, 4.6), _readable(tint, backdrop, 4.6)

    # con più di 10 etichette (fino a 20) le scritte delle etichette rimpiccioliscono un po', fino all'82% con 20
    small = 1.0 - 0.018 * max(0, min(len(entries), 20) - 10)
    fe, ft = font(1, 21 * small), font(2, 15.5 * small)
    # le sezioni (in maiuscolo) col carattere del titolo, tranne i corsivi calligrafici, illeggibili in maiuscolo
    # (Tavola da museo naturale: «ILCUOREDELLAMAGIA» in Great Vibes): lì col carattere delle etichette
    title_font = st["fonts"][0].partition(":")[0]
    q_sez = 1 if title_font in _ITALICS or (_config_lettering(folder).get("fonts", {}).get(title_font) or {}).get("sections") is False else 0
    fs, fa = font(q_sez, 19), font(2, 15)
    title, _, subtitle = (x.strip() for x in str(title or "").partition("|"))
    t_note, _, x_note = (x.strip() for x in str(final_note or "").partition("|"))
    if not x_note:
        t_note, x_note = "", t_note

    def block(name, explain, wide):
        ne = _wrap_lines(name, fe, wide)
        te = _wrap_lines(" ".join(str(explain).split()[:40]), ft, wide) if explain else []
        lw = max([fe.getlength(x) for x in ne] + [ft.getlength(x) for x in te])
        high = len(ne) * _line_step(fe) + (_below(ne, fe) + len(te) * _line_step(ft) if te else 0)
        return {"ne": ne, "te": te, "w": lw, "h": high}

    s = max(2, round(max(w0, h0) / 420))
    full0 = _full_map(scene0, backdrop, units, s)
    if changed:   # niente scritte sulle zone della scena rimaste del colore di mezzo
        zones = np.asarray(scene0.resize(full0.shape[::-1], Image.BOX)).astype(int)
        full0 = full0 | (np.abs(zones - np.array(backdrop)).max(axis=2) > 45)
    w0, h0 = full0.shape[1] * s, full0.shape[0] * s   # la scena si ritaglia di pochi pixel a un multiplo della griglia
    scene0 = scene0.crop((0, 0, w0, h0))

    blocks = {}

    def measure(q, lt):
        f0 = font(0, q)
        lines = _wrap_lines(title, f0, lt)
        wide = max(f0.getlength(r) for r in lines)
        qs = max(12.0, min(q * 0.5, 23.0))
        fs0 = font(2, qs)
        below = _wrap_lines(subtitle, fs0, max(wide, lt * 0.7)) if subtitle else []
        bw = max([wide] + [fs0.getlength(r) for r in below]) + 10 * u
        bh = (len(lines) - 1) * _line_step(f0) + f0.getbbox(lines[-1], anchor="la")[3] + \
             (len(below) * _line_step(fs0) + 6 * u if below else 0) + 8 * u
        return (bw, bh, q, qs, (lines, below), q)

    # le misure del titolo provate: su una, due o tre righe, più o meno grande (non cambiano da un giro all'altro)
    title_tests = []
    if title or drawn is not None:
        for fraction in (0.62, 0.5, 0.4, 0.32, 0.25):
            lt = w0 * fraction
            if drawn is not None:
                title_tests.append((lt, lt * drawn.height / drawn.width, None, None, None, lt / w0 * 100))
                continue
            for n in (1, 2, 3):
                q = 64.0
                while q > 20 and len(_wrap_lines(title, font(0, q), lt)) > n:
                    q -= 2
                if q <= 20 or (n > 1 and len(title.split()) < 3):
                    continue
                for q in sorted({q, max(22.0, round(q * 0.8)), max(22.0, round(q * 0.64))}, reverse=True):
                    title_tests.append(measure(q, lt))
    # sotto questa misura il titolo non si
    # rimpicciolisce per entrare nella carta libera, si allunga la tavola. I titoli corti, che non ci arrivano: il più grande
    large_titles = [p for p in title_tests if p[0] >= w0 * 0.42 or p[1] >= h0 * 0.2] or \
        [p for p in title_tests if p[5] == max(x[5] for x in title_tests)]

    def try_(extended, last=False):
        """Un giro di impaginazione sulla tela allargata di estesa = {lato: pixel}. (posti, mancanti)"""
        L, T, R, B = (extended.get(k, 0) for k in ("s", "t", "d", "b"))
        W, H = w0 + L + R, h0 + T + B
        canvas = Image.new("RGB", (W, H), backdrop)
        canvas.paste(scene0, (L, T))
        full = np.pad(full0, ((T // s, B // s), (L // s, R // s)))   # le bande aggiunte sono carta libera
        border = max(1, round(14 * u / s))
        full[:border] = full[-border:] = True
        full[:, :border] = full[:, -border:] = True
        sp = _Space(full, s)
        # i disegnini in più (le voci senza spiegazione) hanno spesso carta bianca dentro (il cerchio del dettaglio): niente
        # scritte lì dentro
        for i, v in enumerate(entries, 1):
            b = boxes.get(i)
            if b and not v[2]:
                sp.occupies((b[0] * w0 + L, b[1] * h0 + T, b[2] * w0 + L, b[3] * h0 + T), 0, integrate=False)
        sp._integrate()
        diag = math.hypot(W, H)

        def find(bw, bh, near=None, zone=None, tolerance=0.012, min_=0.0, count=12):
            """Il rettangolo libero migliore di bw x bh: vicino a un punto/riquadro, o in una zona preferita."""
            step = max(s, round(min(bw, bh) / 9))
            xs = np.arange(0, W - bw, step)
            ys = np.arange(0, H - bh, step)
            if not len(xs) or not len(ys):
                return None
            X, Y = np.meshgrid(xs, ys)
            X, Y = X.ravel().astype(float), Y.ravel().astype(float)
            q = sp.elevation(X, Y, X + bw, Y + bh)
            ok = q <= tolerance
            if not ok.any():
                return None
            X, Y, q = X[ok], Y[ok], q[ok]
            cost = q * 400 + rng.random(len(X)) * 6
            if near is not None:
                x0, y0, x1, y1 = near
                dx = np.maximum(0, np.maximum(x0 - (X + bw), X - x1))
                dy = np.maximum(0, np.maximum(y0 - (Y + bh), Y - y1))
                dist = np.hypot(dx, dy)
                far = dist / (diag * 0.01)
                cost = cost + far + np.where(dist < min_, 60, 0)
            if zone is not None:
                zx, zy = zone
                cx, cy = (X + bw / 2) / W, (Y + bh / 2) / H
                cost = cost + 140 * np.hypot(cx - zx, cy - zy)
            order = np.argsort(cost)[:count]
            return [(float(X[i]), float(Y[i]), float(cost[i])) for i in order]

        # 1. il titolo: su una, due o tre righe, il più grande che trova posto vicino alla zona del piano
        zones = {"top-left": (0.2, 0.1), "top": (0.5, 0.08), "top-right": (0.8, 0.1), "bottom-left": (0.2, 0.9),
                "bottom": (0.5, 0.92), "bottom-right": (0.8, 0.9), "left": (0.15, 0.5), "right": (0.85, 0.5)}   # left, right
        zone = zones.get(str(plan.get("title_place") or ""), (0.5, 0.08))
        tit = None
        if title_tests:
            beside_ = zone[1] == 0.5   # posto a sinistra o a destra, chiesto dall'utente: lì vale qualsiasi misura
            for bw, bh, q, qs, lines, large in title_tests if last or beside_ else large_titles:
                c = find(bw, bh, zone=zone, tolerance=0.006)
                if os.environ.get("LETTERING_DEBUG"):
                    print("⟦images.title_3⟧", round(bw), round(bh), q, len(lines[0]) if lines else 0, bool(c))
                if c:
                    x, y, cost = c[0]
                    points = large * 3 - cost
                    if tit is None or points > tit["points"]:
                        tit = {"r": (x, y, x + bw, y + bh), "q": q, "qs": qs, "lines": lines[0] if lines else None, "below": lines[1] if lines else [], "points": points}
            if tit is None:
                return None, {"t" if zone[1] < 0.5 else "b": round(min(p[1] for p in large_titles) * 1.15 + 44 * u)}
            sp.occupies(tit["r"], 10 * u)
        around_title = [(tit["r"][0] - 12 * u, tit["r"][1] - 12 * u, tit["r"][2] + 12 * u, tit["r"][3] + 12 * u)] if tit else []

        # 2. le etichette, ognuna vicino alla sua parte. Per ognuna si preparano una trentina di posti possibili (carta
        #    libera, freccia mai sul titolo); poi si sceglie la combinazione: nessuna sovrapposizione, nessuna freccia sopra
        #    un'altra etichetta, poche frecce incrociate, frecce corte e verso l'esterno. Tutto con matrici numpy: veloce.
        entry_box = {i: boxes.get(i) for i in range(1, len(entries) + 1)}
        yy, xx = np.nonzero(full0)
        center = ((xx.mean() + 0.5) * s + L, (yy.mean() + 0.5) * s + T) if len(xx) else (W / 2, H / 2)
        line = _line_step(fe) * 0.55

        def measures(i, wide):
            k = (i, round(wide))
            if k not in blocks:
                b = block(entries[i - 1][1], entries[i - 1][2], wide)
                blocks[k] = (b, b["w"] + 8 * u, b["h"] + 8 * u)
            return blocks[k]

        C = []   # i candidati: dict(i, r, b, da, al, verso, costo)
        for i in entry_box:
            box = entry_box[i]
            near = (box[0] * w0 + L, box[1] * h0 + T, box[2] * w0 + L, box[3] * h0 + T) if box else None
            aim = ((near[0] + near[2]) / 2, (near[1] + near[3]) / 2) if box else None
            list_ = []
            for wide in (175 * u, 215 * u, 265 * u, 140 * u):
                b, bw, bh = measures(i, wide)
                taken = []
                for x, y, cost in find(bw, bh, near=near, zone=None if near else (0.5, 0.5), min_=16 * u, count=700) or []:
                    r = (x, y, x + bw, y + bh)
                    # niente doppioni: un posto quasi uguale a uno già preso non aggiunge scelta
                    if any(max(0, min(r[2], q[2]) - max(r[0], q[0])) * max(0, min(r[3], q[3]) - max(r[1], q[1])) > bw * bh * 0.3 for q in taken):
                        continue
                    c = {"i": i, "r": r, "b": b, "near": near, "name": entries[i - 1][1], "al": "ma", "from_": None, "direction": None}
                    if box:
                        from_, al = _attack(r, aim, 6 * u, line)
                        v = _towards_part(box, from_, w0, h0)
                        v = (v[0] + L, v[1] + T)
                        # la linea vera della freccia dello stile (curva, gomito...): le curve si piegano verso l'esterno
                        k = 0.0
                        if kind in _FOLDS:
                            k = max((_FOLDS[kind], -_FOLDS[kind]), key=lambda kk: math.dist(
                                ((from_[0] + v[0]) / 2 - (v[1] - from_[1]) * kk, (from_[1] + v[1]) / 2 + (v[0] - from_[0]) * kk), center))
                        pl = _broken(_arrow_path(kind, from_, v, k, u))
                        if any(_segment_in_rectangle(pl[j], pl[j + 1], rt) for j in range(len(pl) - 1) for rt in around_title):
                            continue   # mai una freccia sul titolo
                        lung = math.dist(from_, v) / diag * 100
                        ux, uy = aim[0] - center[0], aim[1] - center[1]
                        vx, vy = x + bw / 2 - center[0], y + bh / 2 - center[1]
                        cos = (ux * vx + uy * vy) / max(1.0, math.hypot(ux, uy) * math.hypot(vx, vy))
                        # costo di cerca senza la distanza (conta la freccia vera), più lunghezza e verso della freccia
                        cost = cost - _far(r, near, diag) + lung + max(0.0, lung - 22) * 2 + 14 * (1 - cos)
                        c.update(from_=from_, al=al, direction=v, lung=lung, k=k, pl=pl)
                    c["cost"] = cost
                    taken.append(r)
                    list_.append(c)
                    if len(taken) >= 12:
                        break
            list_.sort(key=lambda c: c["cost"])
            C.extend(list_[:40])
        n = len(C)
        label = np.array([c["i"] for c in C])
        base = np.array([c["cost"] for c in C])
        R = np.array([c["r"] for c in C]).reshape(-1, 4)
        with_arrow = np.array([c["from_"] is not None for c in C], dtype=bool)
        # i pezzi delle frecce: fino a 4 segmenti a candidato (n x 4), quelli che mancano non contano
        S = np.zeros((n, 4, 4))
        valid = np.zeros((n, 4), dtype=bool)
        for a, c in enumerate(C):
            for j, (p, q) in enumerate(zip((c.get("pl") or [])[:-1], (c.get("pl") or [])[1:])):
                S[a, j] = (*p, *q)
                valid[a, j] = True
        S, valid = S.reshape(-1, 4), valid.reshape(-1)
        g = 8 * u
        # K[a, b]: incompatibili (si sovrappongono, o la freccia dell'uno passa sull'etichetta dell'altro)
        over = (R[:, None, 0] < R[None, :, 2] + g) & (R[None, :, 0] < R[:, None, 2] + g) & \
                (R[:, None, 1] < R[None, :, 3] + g) & (R[None, :, 1] < R[:, None, 3] + g)
        # una freccia sopra un'altra etichetta: vietata (all'ultimo giro solo molto cara, per non restare senza impaginazione);
        # rasente (entro 6 unità): si può, ma costa
        above = (_segments_on_rectangles(S, R) & valid[:, None]).reshape(n, 4, n).any(axis=1)
        above = above | above.T
        touching = (_segments_on_rectangles(S, R + np.array([-6, -6, 6, 6]) * u) & valid[:, None]).reshape(n, 4, n).any(axis=1)
        touching = touching | touching.T
        K = over | (above if not last else False)
        X = ((_crossing_segments(S) & valid[:, None] & valid[None, :]).reshape(n, 4, n, 4).any(axis=(1, 3))).astype(float) * 60 \
            + touching * 30.0 + (above * 250.0 if last else 0)
        np.fill_diagonal(K, False)
        np.fill_diagonal(X, 0)
        per_entry = {i: np.nonzero(label == i)[0] for i in entry_box}

        def best_for(i, chosen):
            idx = per_entry[i]
            if not len(idx):
                return None, 0.0
            if chosen:
                sc = np.array(chosen)
                ok = ~K[np.ix_(idx, sc)].any(axis=1)
                cost = base[idx] + X[np.ix_(idx, sc)].sum(axis=1)
            else:
                ok, cost = np.ones(len(idx), dtype=bool), base[idx]
            if not ok.any():
                return None, 0.0
            k = int(np.argmin(np.where(ok, cost, np.inf)))
            return int(idx[k]), float(cost[k])

        def total(chosen):
            if not chosen:
                return 0.0
            sc = np.array(chosen)
            return float(base[sc].sum() + np.triu(X[np.ix_(sc, sc)], 1).sum())

        def build(order):
            chosen, missing = [], []
            for i in order:
                k, _ = best_for(i, chosen)
                (missing.append(i) if k is None else chosen.append(k))
            # ritocchi: ogni etichetta, tolta e rimessa al posto migliore dati gli altri, poi le coppie che si incrociano
            for _ in range(3):
                better = False
                for i in list(missing):
                    k, _ = best_for(i, chosen)
                    if k is not None:
                        chosen.append(k)
                        missing.remove(i)
                        better = True
                for pos in range(len(chosen)):
                    others = chosen[:pos] + chosen[pos + 1:]
                    k, cost = best_for(int(label[chosen[pos]]), others)
                    old = base[chosen[pos]] + X[chosen[pos], others].sum()
                    if k is not None and cost < old - 0.5:
                        chosen[pos] = k
                        better = True
                for a in range(len(chosen)):
                    for b in range(a + 1, len(chosen)):
                        if not X[chosen[a], chosen[b]]:
                            continue
                        others = [c for k, c in enumerate(chosen) if k not in (a, b)]
                        before = total(chosen)
                        for p, q in ((a, b), (b, a)):
                            kp, _ = best_for(int(label[chosen[p]]), others)
                            if kp is None:
                                continue
                            kq, _ = best_for(int(label[chosen[q]]), others + [kp])
                            if kq is None:
                                continue
                            test = list(chosen)
                            test[p], test[q] = kp, kq
                            if total(test) < before - 0.5:
                                chosen = test
                                better = True
                                break
                if not better:
                    break
            return chosen, missing

        with_ = [i for i in entry_box if entry_box[i]]
        without = [i for i in entry_box if not entry_box[i]]

        def angle(i):
            b = entry_box[i]
            return math.atan2((b[1] + b[3]) / 2 * h0 + T - center[1], (b[0] + b[2]) / 2 * w0 + L - center[0])

        fan = sorted(with_, key=angle)
        orders = [fan[k:] + fan[:k] for k in range(0, len(fan), max(1, len(fan) // 4))][:4]
        orders.append(sorted(with_, key=lambda i: len(per_entry[i])))   # prima chi ha meno posti
        orders.append(sorted(with_, key=lambda i: -max(abs((entry_box[i][0] + entry_box[i][2]) / 2 - 0.5), abs((entry_box[i][1] + entry_box[i][3]) / 2 - 0.5))))
        for _ in range(40):
            orders.append(case.sample(with_, len(with_)))
        best = None
        for order in orders:
            chosen, missing = build(order + without)
            # una freccia lunghissima pesa come quasi un'etichetta mancante, ma non fa allargare la tavola (non servirebbe)
            long = [int(label[k]) for k in chosen if C[k].get("lung", 0) > 45]
            value = len(missing) * 1000 + len(long) * 300 + total(chosen)
            if os.environ.get("LETTERING_DEBUG"):
                sc = np.array(chosen, dtype=int)
                print("⟦images.order⟧", len(missing), "⟦images.missing⟧", len(long), "⟦images.long⟧", int(np.triu(X[np.ix_(sc, sc)], 1).sum() / 60), "⟦images.crossings⟧", round(total(chosen)))
            if best is None or value < best[0]:
                best = (value, chosen, missing)
        _, chosen, missing = best
        if os.environ.get("LETTERING_DEBUG"):
            sc = np.array(chosen, dtype=int)
            print("⟦images.chosen_crossings⟧", int((np.triu(X[np.ix_(sc, sc)], 1) > 0).sum()), "⟦images.average_length⟧",
                  round(float(np.mean([C[k].get("lung", 0) for k in chosen])), 1) if chosen else 0, "⟦images.missing⟧", missing)
        if missing:
            sides = {}
            for i in missing:
                box = entry_box[i]
                side = "s" if box and (box[0] + box[2]) / 2 < 0.5 else "d"
                if W > H * 1.6:   # tavola già larga (tante etichette): si allarga sopra o sotto, non diventa una striscia
                    sides["t" if box and (box[1] + box[3]) / 2 < 0.5 else "b"] = round(h0 * 0.2)
                else:
                    sides[side] = round(w0 * 0.2)
            return None, sides
        places = [C[k] for k in chosen]
        for p in places:
            sp.occupies(p["r"], 8 * u, integrate=False)
            if p["direction"]:
                # la freccia non si copre: si segna la metà verso l'etichetta (l'altra metà corre sul disegno)
                for a, b in zip(p["pl"][:-1], p["pl"][1:]):   # tutta la freccia: note e appunti non ci vanno sopra
                    sp.line(a, b, 6 * u, integrate=False)
        sp._integrate()

        # 3. sezioni: un cartiglio accanto a una delle sue etichette, solo se le etichette stanno vicine tra loro
        #    (una sezione sparsa per tutta la tavola non si capisce: si lascia stare)
        sections = []
        for sez in (plan.get("sections") or [])[:3]:
            numbers = {int(x) for x in sez.get("parts") or [] if str(x).isdigit()}
            group = [p for p in places if p["i"] in numbers]
            text = " ".join(str(sez.get("name") or "").split())[:40].upper()
            if len(group) < 2 or not text:
                continue
            centers = [((p["r"][0] + p["r"][2]) / 2, (p["r"][1] + p["r"][3]) / 2) for p in group]
            if max(math.dist(a, b) for a in centers for b in centers) > diag * 0.38:
                continue
            gx, gy = sum(c[0] for c in centers) / len(centers), sum(c[1] for c in centers) / len(centers)
            bw, bh = fs.getlength(text) + 26 * u, _line_step(fs) + 16 * u
            choice = None
            for p in group:
                for x, y, cost in find(bw, bh, near=p["r"], tolerance=0.01) or []:
                    r = (x, y, x + bw, y + bh)
                    dx = max(0, p["r"][0] - r[2], r[0] - p["r"][2])
                    dy = max(0, p["r"][1] - r[3], r[1] - p["r"][3])
                    if math.hypot(dx, dy) > 34 * u or any(_segment_in_rectangle(q["from_"], q["direction"], r) for q in places if q.get("direction")):
                        continue
                    cost += math.dist(((x + bw / 2), (y + bh / 2)), (gx, gy)) / diag * 60
                    if choice is None or cost < choice[0]:
                        choice = (cost, r)
            if choice:
                sections.append({"r": choice[1], "text": text})
                sp.occupies(choice[1], 8 * u)

        # 4. la nota del modello di chat e le note a margine della regia
        note = []
        if x_note:
            for wide in (300 * u, 380 * u, 240 * u):
                rt = _wrap_lines(t_note, fe, wide) if t_note else []
                rx = _wrap_lines(x_note, ft, wide)
                bw = max([fe.getlength(x) for x in rt] + [ft.getlength(x) for x in rx]) + 34 * u
                bh = len(rt) * _line_step(fe) + _below(rt, fe) + len(rx) * _line_step(ft) + 34 * u
                c = find(bw, bh, zone=(0.5, 0.85))
                if c:
                    x, y, _ = c[0]
                    note.append({"r": (x, y, x + bw, y + bh), "rt": rt, "rx": rx, "kind": "nota"})
                    sp.occupies(note[-1]["r"], 8 * u)
                    break
            else:
                return None, {"b": round(150 * u)}
        for text in (plan.get("asides") or [])[:3]:
            text = " ".join(str(text).split())[:90]
            if not text:
                continue
            lines = _wrap_lines(text, fa, 170 * u)
            bw = max(fa.getlength(x) for x in lines) + 10 * u
            bh = len(lines) * _line_step(fa) + 8 * u
            c = find(bw, bh, zone=(case.uniform(0.2, 0.8), case.uniform(0.25, 0.8)), tolerance=0.008)
            if c:
                x, y, _ = c[0]
                note.append({"r": (x, y, x + bw, y + bh), "lines": lines, "kind": "aside", "round_no": case.uniform(-5, 5) if hand else case.uniform(-2.5, 2.5)})
                sp.occupies(note[-1]["r"], 8 * u)
        return {"W": W, "H": H, "L": L, "T": T, "canvas": canvas, "tit": tit, "places": places, "sections": sections, "note": note}, {}

    extended = {}
    rounds = 5 + max(0, (len(entries) - 9) // 3)   # uno in più per il titolo; con tante etichette (fino a 20) servono più allargamenti: 7 con 20
    for round_no in range(rounds):
        imp, needs = try_(extended, last=round_no == rounds - 1)
        if os.environ.get("LETTERING_DEBUG"):
            print("round_no", extended, "needs", needs)
        if imp:
            break
        for k, v in needs.items():
            extended[k] = extended.get(k, 0) + (v + s - 1) // s * s
    else:
        return None, []

    # disegno al doppio
    z2 = 2
    W, H = imp["W"], imp["H"]
    canvas = imp["canvas"]
    if extended and (units or other or not key):   # le bande aggiunte con la grana o la griglia della carta: si sfuma il bordo della scena
        base = Image.new("RGB", (W, H), backdrop)
        if st["paper_kind"] == "griglia":
            d = ImageDraw.Draw(base)
            step, delta = round(28 * u), st.get("griglia", 14)
            g = tuple(max(0, c - delta) if light else min(255, c + delta) for c in backdrop)
            for x in range(0, W, step):
                d.line([(x, 0), (x, H)], fill=g)
            for y in range(0, H, step):
                d.line([(0, y), (W, y)], fill=g)
        ma = Image.new("L", (w0, h0), 0)
        bx, by = (round(30 * u), round(24 * u)) if not changed else (round(40 * u), round(36 * u))   # più stacco: sfumatura più larga
        ImageDraw.Draw(ma).rectangle([bx, by, w0 - bx, h0 - by], fill=255)
        base.paste(scene0, (imp["L"], imp["T"]), ma.filter(ImageFilter.GaussianBlur((19 if changed else 14) * u)))
        canvas = base
    canvas = canvas.resize((W * z2, H * z2), Image.LANCZOS)
    d = ImageDraw.Draw(canvas)
    alone = max(1, round(2.2 * u * z2))

    for p in imp["places"]:
        if p.get("direction"):
            _arrow(canvas, st["arrow"], (p["from_"][0] * z2, p["from_"][1] * z2), (p["direction"][0] * z2, p["direction"][1] * z2),
                       tint, backdrop, u * z2, case, k=p.get("k"))
    fe2, ft2, fs2, fa2 = font(1, 21 * small * z2), font(2, 15.5 * small * z2), font(q_sez, 19 * z2), font(2, 15 * z2)

    def write(where, x, y, lines, f, f2, color, again, paper=None):
        for r in lines:
            where.text((x * z2, y * z2), r, font=f2, fill=color, anchor=again[0] + "a", stroke_width=alone, stroke_fill=paper or backdrop)
            y += _line_step(f)
        return y

    for p in imp["places"]:
        x0, y0, x1, y1 = p["r"]
        x0, y0, x1, y1 = x0 + 4 * u, y0 + 4 * u, x1 - 4 * u, y1 - 4 * u
        al = p["al"][0]
        x = {"r": x1, "l": x0, "m": (x0 + x1) / 2}[al]
        y = write(d, x, y0, p["b"]["ne"], fe, fe2, accent, al)
        if p["b"]["te"]:
            write(d, x, y + _below(p["b"]["ne"], fe), p["b"]["te"], ft, ft2, ink, al)
    for sz in imp["sections"]:
        x0, y0, x1, y1 = sz["r"]
        _box(d, st["box"] if st["box"] != "nessuno" else "sottile", [x0 * z2, y0 * z2, x1 * z2, y1 * z2], ink, accent, backdrop, u * z2)
        color = _box_colors(st["box"], accent, accent, backdrop)[0]
        d.text(((x0 + x1) / 2 * z2, (y0 + y1) / 2 * z2), sz["text"], font=fs2, fill=color, anchor="mm")
    for n in imp["note"]:
        x0, y0, x1, y1 = n["r"]
        if n["kind"] == "nota":
            _box(d, st["box"], [x0 * z2, y0 * z2, x1 * z2, y1 * z2], ink, accent, backdrop, u * z2)
            inside, head = _box_colors(st["box"], ink, accent, backdrop)
            background = _box_background(st["box"], backdrop)
            y = write(d, (x0 + x1) / 2, y0 + 17 * u, n["rt"], fe, fe2, head, "m", background)
            write(d, (x0 + x1) / 2, y + _below(n["rt"], fe), n["rx"], ft, ft2, inside, "m", background)
        else:   # nota a margine, un po' storta, su un foglio trasparente
            fog = Image.new("RGBA", (round((x1 - x0) * z2), round((y1 - y0) * z2)), (0, 0, 0, 0))
            e = ImageDraw.Draw(fog)
            yy = 4 * u * z2
            for r in n["lines"]:
                e.text((fog.width / 2, yy), r, font=fa2, fill=tint + (255,), anchor="ma", stroke_width=alone, stroke_fill=backdrop + (255,))
                yy += _line_step(fa) * z2
            fog = fog.rotate(n["round_no"], resample=Image.BICUBIC, expand=True)
            canvas.paste(fog, (round((x0 + x1) / 2 * z2 - fog.width / 2), round((y0 + y1) / 2 * z2 - fog.height / 2)), fog)
    t = imp["tit"]
    if t:
        x0, y0, x1, y1 = t["r"]
        if drawn is not None:
            im = drawn.resize((max(1, round((x1 - x0) * z2)), max(1, round((y1 - y0) * z2))), Image.LANCZOS)
            canvas.paste(im.convert("RGB"), (round(x0 * z2), round(y0 * z2)), im.getchannel("A"))
        else:
            ft0, f0 = font(0, t["q"] * z2), font(0, t["q"])
            y = y0 + 4 * u
            for r in t["lines"]:
                d.text(((x0 + x1) / 2 * z2, y * z2), r, font=ft0, fill=accent, anchor="ma", stroke_width=alone, stroke_fill=backdrop)
                yb = y + f0.getbbox(r, anchor="la")[3]
                y += _line_step(f0)
            fs0, fs2 = font(2, t["qs"]), font(2, t["qs"] * z2)
            y = yb + 6 * u
            for r in t["below"]:
                d.text(((x0 + x1) / 2 * z2, y * z2), r, font=fs2, fill=ink, anchor="ma", stroke_width=alone, stroke_fill=backdrop)
                y += _line_step(fs0)
    return canvas.resize((W, H), Image.LANCZOS), [p["name"] for p in imp["places"] if p.get("direction")]


def _broken(points):
    """Al massimo 5 punti (4 segmenti) di una linea: le curve di _arrow ne hanno 41 o 91."""
    if len(points) <= 5:
        return [tuple(p) for p in points]
    return [tuple(points[round(j * (len(points) - 1) / 4)]) for j in range(5)]


def _far(r, near, diag):
    """La parte di costo che cerca() dà alla distanza da vicino (per toglierla)."""
    x0, y0, x1, y1 = near
    dx = max(0, x0 - r[2], r[0] - x1)
    dy = max(0, y0 - r[3], r[1] - y1)
    return math.hypot(dx, dy) / (diag * 0.01)


def _segments_on_rectangles(S, R):
    """[a, b]: il segmento a (x0, y0, x1, y1) attraversa il rettangolo b (Liang-Barsky vettoriale, senza gli estremi)."""
    import numpy as np

    ax, ay = S[:, 0:1], S[:, 1:2]
    dx, dy = S[:, 2:3] - ax, S[:, 3:4] - ay
    t0 = np.full((len(S), len(R)), 0.03)
    t1 = np.full((len(S), len(R)), 0.97)
    outside = np.zeros((len(S), len(R)), dtype=bool)
    with np.errstate(divide="ignore", invalid="ignore"):
        for p, q in ((-dx, ax - R[None, :, 0]), (dx, R[None, :, 2] - ax), (-dy, ay - R[None, :, 1]), (dy, R[None, :, 3] - ay)):
            p = np.broadcast_to(p, q.shape)
            zero = p == 0
            outside |= zero & (q < 0)
            t = np.where(zero, 0, q / np.where(zero, 1, p))
            t0 = np.where(~zero & (p < 0), np.maximum(t0, t), t0)
            t1 = np.where(~zero & (p > 0), np.minimum(t1, t), t1)
    return ~outside & (t0 <= t1)


def _crossing_segments(S):
    """[a, b]: i segmenti a e b si incrociano."""
    px, py, qx, qy = (S[:, k] for k in range(4))

    def o(ax, ay, bx, by, cx, cy):
        return (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
    P = lambda v: v[:, None]
    Q = lambda v: v[None, :]
    d1 = o(P(px), P(py), P(qx), P(qy), Q(px), Q(py)) * o(P(px), P(py), P(qx), P(qy), Q(qx), Q(qy))
    d2 = o(Q(px), Q(py), Q(qx), Q(qy), P(px), P(py)) * o(Q(px), Q(py), Q(qx), Q(qy), P(qx), P(qy))
    return (d1 < 0) & (d2 < 0)


def _segment_in_rectangle(a, b, r):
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


def _compose_project(scene, entries, points, key: str, title: str, note: str, folder: str, margin: float, drawn=None, dress=None):
    """La scena con etichette e spiegazioni nei margini, frecce, nota dove c'è posto e titolo: (immagine, etichette con freccia)."""
    import os
    import random

    import numpy as np
    from PIL import Image, ImageChops, ImageDraw, ImageFilter

    st, case, z2 = {**_PROJECTS[key or _NORMAL_PROJECT], **({} if key else {"paper_kind": ""}), **{k: x for k, x in (dress or {}).items() if k in ("fonts", "arrow", "box")}}, random.Random(7), 2   # z2: si disegna al doppio e si riduce
    scene = scene.convert("RGB")
    w, h = scene.size
    u = max(w, h) / 880   # tutte le misure sono per una scena di 880 px

    def font(which, size):
        file, _, weight = st["fonts"][which].partition(":")
        path = os.path.join(str(folder or ""), file + ".ttf")
        if not os.path.isfile(path):
            path, file, weight = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "", ""
        return _file_font(path, int(weight) if weight.isdigit() else None, size * u * _font_scale(folder, file))

    # la carta: mediana di una cornice poco dentro il bordo; se il bordo non è uno sfondo unito la scena si incornicia
    a = np.asarray(scene).astype(int)
    q0, q1 = round(min(w, h) * 0.05), round(min(w, h) * 0.08)
    frame = np.concatenate([a[q0:q1].reshape(-1, 3), a[-q1:-q0].reshape(-1, 3), a[:, q0:q1].reshape(-1, 3), a[:, -q1:-q0].reshape(-1, 3)])
    background = tuple(int(c) for c in np.median(frame, axis=0))
    units = float(np.mean(np.abs(frame - np.array(background)).max(axis=1) < 60)) > 0.7
    if not units:
        background = st["paper"]
    background = _readable_paper(scene, background)   # per tutti gli stili
    # il centro del riquadro di una parte può cadere sulla carta vuota (manovella): la punta va sul disegno più vicino
    full = np.abs(a - np.array(background)).max(axis=2)

    def on_drawing(p):
        x, y, r = min(w - 1, int(p[0] * w)), min(h - 1, int(p[1] * h)), round(70 * u)
        k = round(6 * u)
        if not units or np.percentile(full[max(0, y - k):y + k + 1, max(0, x - k):x + k + 1], 90) > (22 if _light(background) > 130 else 55):   # carta scura: griglia e pieghe non contano
            return p
        x0, y0 = max(0, x - r), max(0, y - r)
        yy, xx = np.nonzero(full[y0:y + r + 1, x0:x + r + 1] > 70)
        if not len(yy):
            return p
        far = (yy + y0 - y) ** 2 + (xx + x0 - x) ** 2
        i = int(np.argmin(far))
        step = 1 + 4 * u / max(1.0, float(far[i]) ** 0.5)   # poco oltre il bordo
        return (x + (xx[i] + x0 - x) * step) / w, (y + (yy[i] + y0 - y) * step) / h

    points = {i: on_drawing(p) for i, p in (points or {}).items()}
    ink, accent, tint = st["colori"]
    light = _light(background) > 130
    if (_light(ink) > 130) == light:   # la carta non è quella prevista: scritte leggibili lo stesso
        ink = (35, 30, 28) if light else (242, 242, 236)
        accent = tint = ink
    if not key and dress:
        ink, accent = _scene_colors(scene, background)
        tint = accent
    ink, accent, tint = _readable(ink, background, 7.5), _readable(accent, background, 4.6), _readable(tint, background, 4.6)

    M, pad = round(w * max(0.2, float(margin))) if entries else round(w * 0.1), 18 * u
    lw = M - 2 * pad
    title, _, subtitle = (x.strip() for x in str(title or "").partition("|"))
    fe, ft = font(1, 23), font(2, 17)
    q = 50.0   # titolo: il più grande che sta nella larghezza; il sottotitolo parte sotto le lettere, anche coi caratteri alti
    wide_one = w + 2 * M
    while title and q > 18 and font(0, q).getlength(title) > wide_one * 0.9:
        q -= 2
    qs = 21.0
    while subtitle and qs > 12 and font(2, qs).getlength(subtitle) > wide_one * 0.9:
        qs -= 1
    below = 14 * u + (font(0, q).getbbox(title, anchor="la")[3] if title else 0) + 9 * u
    head_text = max((112 if subtitle else 88) * u, below + (_line_step(font(2, qs)) if subtitle else 0) + 12 * u) if title else 16 * u

    if drawn is not None:   # il titolo disegnato, largo fino a tre quarti della tavola
        k = min(wide_one * 0.74 / drawn.width, 215 * u / drawn.height)
        dw, dh = drawn.width * k, drawn.height * k
        head_text = dh + 30 * u

    # etichette: metà per lato secondo il punto; quelle senza punto dove c'è meno roba
    blocks = []
    for i, (_, name, explain) in enumerate(entries, 1):
        p = points.get(i)
        ne, te = _wrap_lines(name, fe, lw), (_wrap_lines(" ".join(explain.split()[:60]), ft, lw) if explain else [])
        blocks.append({"name": name, "x": p[0] * w if p else None, "y": p[1] * h if p else None, "ne": ne, "te": te,
                        "a": len(ne) * _line_step(fe) + (_below(ne, fe) + len(te) * _line_step(ft) if te else 0)})
    with_ = sorted((b for b in blocks if b["x"] is not None), key=lambda b: b["x"])
    sides = {"s": with_[:min((len(blocks) + 1) // 2, len(with_))]}
    sides["d"] = with_[len(sides["s"]):]
    for b in blocks:
        if b["x"] is None:
            min(sides.values(), key=lambda c: sum(x["a"] for x in c)).append(b)
    H, gap = h, 18 * u
    for c in sides.values():
        H = max(H, round(sum(b["a"] for b in c) + gap * (len(c) + 1)))
    oy = (H - h) // 2
    for c in sides.values():
        c.sort(key=lambda b: b["y"] if b["y"] is not None else h * 0.9)
        y = 8 * u
        for b in c:
            b["t"] = max(y, b["y"] + oy - b["a"] / 2) if b["y"] is not None else y
            y = b["t"] + b["a"] + gap
        limit = H - 6 * u
        for b in reversed(c):
            b["t"] = max(6 * u, min(b["t"], limit - b["a"]))
            limit = b["t"] - gap

    # la nota: nel posto libero più grande dei margini, se no in una striscia sotto la scena
    t_note, _, x_note = (x.strip() for x in str(note or "").partition("|"))
    if not x_note:
        t_note, x_note = "", t_note
    nt, place, low = font(1, 21), None, 0

    def note_lines(wide):
        t = _wrap_lines(t_note, nt, wide - 34 * u) if t_note else []
        x = _wrap_lines(x_note, ft, wide - 34 * u)
        return t, x, len(t) * _line_step(nt) + _below(t, nt) + len(x) * _line_step(ft) + 36 * u

    if x_note:
        rt, rx, na = note_lines(lw)
        holes = []
        for side, c in sides.items():
            y = 0
            for b in c:
                holes.append((b["t"] - y, side, y))
                y = b["t"] + b["a"]
            holes.append((H - y, side, y))
        empty, side, y = max(holes)
        if empty >= na + 24 * u:
            high = 8 * u if y == 0 else H - na - 8 * u if y + empty >= H else y + (empty - na) / 2
            place = [pad if side == "s" else M + w + pad, head_text + high, lw]
        else:
            wide = min(w, lw + 120 * u)
            rt, rx, na = note_lines(wide)
            place, low = [M + w / 2 - wide / 2, head_text + H + 10 * u, wide], na + 26 * u

    # la tela: carta, griglia o grana, scena coi bordi sfumati
    W, A = w + 2 * M, round(head_text + H + low)
    canvas = Image.new("RGB", (W, A), background)
    if st["paper_kind"] == "griglia":
        d = ImageDraw.Draw(canvas)
        step, delta = round(28 * u), st.get("griglia", 14)
        g = tuple(max(0, c - delta) if light else min(255, c + delta) for c in background)
        for x in range(0, W, step):
            d.line([(x, 0), (x, A)], fill=g)
        for y in range(0, A, step):
            d.line([(0, y), (W, y)], fill=g)
    elif st["paper_kind"] == "grana":
        canvas = ImageChops.add(canvas, Image.merge("RGB", [Image.effect_noise(canvas.size, 9 if light else 4).filter(ImageFilter.GaussianBlur(0.8))] * 3), 1, -128)
    above = round(head_text + oy)
    if units:
        ma = Image.new("L", (w, h), 0)
        bx, by = round(34 * u), round(26 * u)
        ImageDraw.Draw(ma).rectangle([bx, by, w - bx, h - by], fill=255)
        canvas.paste(scene, (M, above), ma.filter(ImageFilter.GaussianBlur(14 * u)))
    else:
        canvas.paste(scene, (M, above))
        ImageDraw.Draw(canvas).rectangle([M, above, M + w - 1, above + h - 1], outline=ink, width=max(1, round(2 * u)))
    canvas = canvas.resize((W * z2, A * z2), Image.LANCZOS)

    for side, c in sides.items():
        for b in c:
            if b["x"] is not None:
                away = (13 if st["arrow"] in ("ottone", "ornata") else 6) * u
                ax = M - pad + away if side == "s" else M + w + pad - away
                _arrow(canvas, st["arrow"], (ax * z2, (head_text + b["t"] + _line_step(fe) * 0.55) * z2),
                         ((M + b["x"]) * z2, (above + b["y"]) * z2), tint, background, u * z2, case)
    d = ImageDraw.Draw(canvas)
    fe2, ft2 = font(1, 23 * z2), font(2, 17 * z2)

    def write(x, y, lines, f, f2, color, again):
        for r in lines:
            d.text((x * z2, y * z2), r, font=f2, fill=color, anchor=again)
            y += _line_step(f)
        return y

    for side, c in sides.items():
        for b in c:
            x, again = (M - pad, "ra") if side == "s" else (M + w + pad, "la")
            y = write(x, head_text + b["t"], b["ne"], fe, fe2, accent, again)
            if b["te"]:
                write(x, y + _below(b["ne"], fe), b["te"], ft, ft2, ink, again)
    if place:
        x, y, wide = place
        _box(d, st["box"], [x * z2, y * z2, (x + wide) * z2, (y + na) * z2], ink, accent, background, u * z2)
        inside, head = _box_colors(st["box"], ink, accent, background)
        y = write(x + wide / 2, y + 17 * u, rt, nt, font(1, 21 * z2), head, "ma")
        write(x + wide / 2, y + _below(rt, nt), rx, ft, ft2, inside, "ma")
    if drawn is not None:
        t = drawn.resize((max(1, round(dw * z2)), max(1, round(dh * z2))), Image.LANCZOS)
        canvas.paste(t.convert("RGB"), (round((W - dw) / 2 * z2), round(14 * u * z2)), t.getchannel("A"))
    elif title:
        d.text((W / 2 * z2, 14 * u * z2), title, font=font(0, q * z2), fill=accent, anchor="ma")
        if subtitle:
            d.text((W / 2 * z2, max(below, head_text - 34 * u) * z2), subtitle, font=font(2, qs * z2), fill=ink, anchor="ma")
    return canvas.resize((W, A), Image.LANCZOS), [b["name"] for b in blocks if b["x"] is not None]


class Tools:
    class Valves(BaseModel):
        preview: str = Field(
            default="proj",
            description="⟦images.preview_while_drawing_proj_almost_free⟧",
        )
        preview_width: int = Field(
            default=512,
            description="⟦images.width_pixels_which_preview_shown_chat⟧",
        )
        default_format: str = Field(
            default="4:3, Pixel art=1:1",
            description="⟦images.proportions_new_images_when_neither_message⟧",
        )
        fixed_sizes: str = Field(
            default="LUSTIFY=768x768, RealVisXL=768x768, Iris=1024x1024",
            description="⟦images.models_fixed_area_sdxl_models_do⟧",
        )
        megapixel_notice: float = Field(
            default=1.0,
            description="⟦images.above_size_megapixels_status_line_warns⟧",
        )
        # Modelli che sanno modificare un'immagine in sd.cpp (docs/guides/edit.md): la famiglia FLUX.2 (klein 4B e 9B, dev) con la stessa riga di
        # avvio della generazione, senza opzioni in più
        edit_models: str = Field(
            default="img-fibo2, Fibo 2.0, img-flux2-klein-4b, FLUX.2 klein 4B, Mage-Flow Edit, img-mage-flow-edit, MiniMax-H3-Image, img-minimax-h3-image, MiniMax-H3 2-step, img-minimax-h3-2steps",
            description="⟦images.llama_swap_models_id_alias_can⟧",
        )
        # sd-server applica una LoRA solo se la richiesta la nomina (campo "lora"): non c'è un'opzione di avvio.
        # Il file va nella cartella data alla voce con --lora-model-dir (qui /srv/models/images/lora).
        model_lora: str = Field(
            default="",
            description="⟦images.loras_apply_certain_models_part_name⟧",
        )
        fixed_steps: str = Field(
            default="Ideogram 4.6, MOSS-Image, MiniMax-H3 2-step",
            description="⟦images.models_always_keep_their_own_steps⟧",
        )
        fast_models: str = Field(
            default="flux3-klein, fibo2",
            description="⟦images.models_make_draft_full_size_drawing⟧",
        )
        outpaint_model: str = Field(
            default="FLUX.3 klein",
            description="⟦images.model_expands_images_beyond_their_borders⟧",
        )
        outpaint_lora: str = Field(
            default="flux3_klein_outpaint.safetensors:1.5",
            description="⟦images.lora_expanding_file_strength_1_5⟧",
        )
        outpaint_megapixel: float = Field(
            default=0.66,
            description="⟦images.working_area_megapixels_expanded_image_about⟧",
        )
        # Parole chiave delle LoRA di stile (trigger word): le aggiunge lo strumento, il modello di chat non le conosce.
        model_prompt: str = Field(
            default="",
            description="⟦images.text_put_start_prompt_certain_models⟧",
        )
        edit_megapixel: float = Field(
            default=0.27,
            description="⟦images.maximum_area_megapixels_result_edit_when⟧",
        )
        max_edit_images: int = Field(
            default=3,
            description="⟦images.maximum_number_source_images_edit_each⟧",
        )
        max_images_per_model: str = Field(
            default="MiniMax-H3-Image=16, img-minimax-h3-image=16",
            description="⟦images.exceptions_max_images_modifica_per_model⟧",
        )
        upscale_model: str = Field(
            default="img-upscale",
            description="⟦images.llama_swap_model_id_alias_ask⟧",
        )
        upscaler: str = Field(
            default="",
            description="⟦images.name_upscale_model_esrgan_mosr_file⟧",
        )
        upscale_megapixel: float = Field(
            default=1.1,
            description="⟦images.above_size_megapixels_image_not_upscaled⟧",
        )
        styles: str = Field(
            default="",
            description="⟦images.lora_styles_can_requested_name_style⟧",
        )
        genres: str = Field(
            default="",
            description="⟦images.user_choice_when_requested_style_generic⟧",
        )
        names: str = Field(
            default="",
            description="⟦images.extra_names_user_can_use_request⟧",
        )
        background_model: str = Field(
            default="img-background",
            description="⟦images.llama_swap_entry_removes_background_birefnet⟧",
        )
        fine_model: str = Field(
            default="img-seedvr2",
            description="⟦images.llama_swap_entry_fine_upscale_quality⟧",
        )
        fine_engine: str = Field(
            default="kandinsky",
            description="⟦images.engine_fine_upscale_kandinsky_x2_x4⟧",
        )
        file_kandinsky: str = Field(
            default="/srv/models/images/kandinsky-imagesr-flash/Kandinsky-ImageSR-2.0-Flash-INT8-ConvRot.safetensors, /srv/models/images/z-image-turbo/ae.safetensors",
            description="⟦images.dit_vae_flux_1_kandinsky_imagesr⟧",
        )
        file_seedvr2: str = Field(
            default="/srv/models/images/seedvr2/seedvr2_3b_int8_convrot.safetensors, /srv/models/images/seedvr2/seedvr2_ema_vae_fp16.safetensors",
            description="⟦images.dit_vae_seedvr2_3b_sd_server⟧",
        )
        megapixel_seedvr2: float = Field(
            default=0.6,
            description="⟦images.maximum_area_megapixels_image_upscale⟧",
        )
        retouch_model: str = Field(
            default="img-retouch",
            description="⟦images.llama_swap_entry_fix_faces_sd⟧",
        )
        photo_retouch: str = Field(
            default="/srv/models/images/realvisxl-v5-lightning/RealVisXL_V5.0_Lightning_fp16.safetensors",
            description="⟦images.sdxl_checkpoint_path_seen_retouch_sd⟧",
        )
        retouch_photo_vae: str = Field(
            default="/srv/models/images/realvisxl-v5-lightning/realvisxl-vae.safetensors",
            description="⟦images.separate_sdxl_vae_retouch_same_realvisxl⟧",
        )
        retouch_detectors: str = Field(
            default="/srv/models/images/detectors",
            description="⟦images.folder_face_yolov8n_safetensors_hand_yolov8n⟧",
        )
        retouch_side: int = Field(
            default=512,
            description="⟦images.each_face_hand_found_redrawn_side⟧",
        )
        retouch_megapixel: float = Field(
            default=2.5,
            description="⟦images.above_size_megapixels_image_not_retouched⟧",
        )
        svg_model: str = Field(
            default="svg-unlimited",
            description="⟦images.llama_swap_entry_turns_image_into⟧",
        )
        token_svg: int = Field(
            default=12000,
            description="⟦images.maximum_length_svg_code_tokens_about⟧",
        )
        # scritte (image_with_text, strumento 🔤 Lettering)
        lettering_models: str = Field(
            default="Ideogram 4.6, FLUX.3 klein",
            description="⟦images.models_add_lettering_scene_edit_image⟧",
        )
        check_model: str = Field(
            default="gemma-4-e4b",
            description="⟦images.model_reads_images_rereads_lettering_check⟧",
        )
        choice_model: str = Field(
            default="gemma-4-e4b",
            description="⟦images.helper_picks_image_menu_entries_offer⟧",
        )
        choice_time: int = Field(
            default=90,
            description="⟦images.maximum_seconds_answer_choice_helper_loading⟧",
        )
        vision_model: str = Field(
            default="qwen3-vl-4b",
            description="⟦images.helper_looks_image_finds_point_each⟧",
        )
        project_model: str = Field(
            default="FLUX.3 klein",
            description="⟦images.model_draws_labelled_projects_name_image⟧",
        )
        title_model: str = Field(
            default="MOSS-Image",
            description="⟦images.models_draw_decorated_title_projects_names⟧",
        )
        caption_margin: float = Field(
            default=0.375,
            description="⟦images.width_left_right_margins_labels_explanations⟧",
        )
        layout: str = Field(
            default="libera",
            description="⟦images.layout_projects_libera_free_scene_composed⟧",
        )
        lettering_attempts: int = Field(
            default=2,
            description="⟦images.how_many_times_model_tries_write⟧",
        )
        max_lettering_chars: int = Field(
            default=80,
            description="⟦images.above_length_lettering_typeset_once_models⟧",
        )
        lettering_megapixel: float = Field(
            default=1.0,
            description="⟦images.maximum_area_megapixels_which_model_adds⟧",
        )
        stitching_threshold: float = Field(
            default=24,
            description="⟦images.minimum_difference_0_255_between_scene⟧",
        )
        font_folder: str = Field(
            default="/app/backend/data/fonts",
            description="⟦images.folder_fonts_ttf_seen_open_webui⟧",
        )
        fonts: str = Field(
            default="",
            description="⟦images.exceptions_fonts_lettering_json_fonts_folder⟧",
        )
        poll_interval: float = Field(default=1.0, description="⟦images.how_often_seconds_ask_sd_server⟧")
        status_interval: float = Field(default=5.0, description="⟦images.how_often_seconds_update_status_line⟧")
        timeout: int = Field(default=3600, description="⟦images.maximum_time_seconds_image_loading_included⟧")
        loading_timeout: int = Field(default=900, description="⟦images.maximum_time_seconds_loading_image_model⟧")

    class UserValves(BaseModel):
        # str con "enum" nello schema (non Literal): Open WebUI mostra il menu a tendina, e un valore
        # salvato che non è fra le scelte non fa fallire la validazione (si ricade sul predefinito).
        project: str = Field(
            default=_AUTO_PROJECT,
            description="⟦images.projects_labelled_drawings_style_chosen_here⟧",
            json_schema_extra={"enum": _PROJECT_OPTIONS},
        )
        format: str = Field(
            default=_ADMIN_DEFAULT_ITEM,
            description="⟦images.proportions_new_images_those_chosen_here⟧",
            json_schema_extra={"enum": _FORMAT_OPTIONS},
        )
        size: str = Field(
            default=_ADMIN_DEFAULT_ITEM,
            description="⟦images.image_size_one_chosen_here_also⟧",
            json_schema_extra={"enum": _SIZE_OPTIONS},
        )
        style: str = Field(
            default=_NO_STYLE,
            description="⟦images.style_new_images_one_chosen_here⟧",
            json_schema_extra={"enum": _STYLE_OPTIONS},
        )
        style_model: str = Field(
            default=_STYLE_MODEL_OPTIONS[0],
            description="⟦images.model_styles_made_flux_3_new⟧",
            json_schema_extra={"enum": _STYLE_MODEL_OPTIONS},
        )
        steps: str = Field(
            default=_ADMIN_DEFAULT_ITEM,
            description="⟦images.calculation_steps_normally_those_model_more⟧",
            json_schema_extra={"enum": _STEP_OPTIONS},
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

        :param prompt: ENGLISH ONLY, ⟦!images.also_when_user_writes_another_language⟧: translate it yourself, other languages are rejected. Describe what is seen, 40-80 words: the main subject with its look, pose or action; the other elements and where they stand; the place, time of day and weather; the framing. Keep every detail the user gave and add only plausible ones, never another main subject. Only the scene, never how it is made: no \"painting of\", \"photo of\", \"in the style of\", palette, artist or model names; the tool adds the look. A technique goes in only if the user wrote it.
        :param aspect_ratio: Shape of the whole image. Fill it whenever the user asks for one: their ratio copied ("3:4"), or "square", "portrait", "landscape", "panoramic"; or says where it will be used: "9:16" for a phone, "16:9" for a computer. Empty if no shape is asked, or if the word describes a thing in the scene (a square table).
        :param size: Fill it whenever asked, also together with aspect_ratio: "draft" for ⟦!images.quick_test⟧, "small", "large" for a big image (not a big thing in it), or pixels "1536x1024". Else empty.
        :param style: Only a style, painter or art movement the user wrote, copied ("stile Van Gogh" -> "Van Gogh"); never infer one; else empty.
        :param model: Only an image model the user wrote, copied; never infer one; else empty.
        """
        size = _shape_and_measure(aspect_ratio, size)
        _decide_draft(size, __user__, self._last_message(__messages__))
        size = _valve_measure(size, __user__)
        if _not_english(prompt):   # prima di scegliere modello e stile
            return await self._refuses_language(False, __event_emitter__)
        last = self._last_message(__messages__)
        try:
            alias, final_style, note = await self._choose(model, style, last, __user__, __event_call__, __event_emitter__,
                                                   __chat_id__, __message_id__, __metadata__, __request__)
        except _Cancelled as error:
            status, _ = self._emitters(__event_emitter__)
            await status(f"⟦images.image_not_created|error=error⟧", finished=True)
            return json.dumps({"status": "cancelled", "message": f"No image was made: {error}. Tell the user in one short "
                               "sentence, in their language; do not call again unless they ask."}, ensure_ascii=False)
        prompt = self._scene(prompt, __messages__, final_style)   # senza la tecnica aggiunta dal modello di chat
        name = self._name_in_scene(prompt, alias, note, __chat_id__, __message_id__)
        if name:
            return json.dumps({
                "error": f"«{name}» is the image model the user chose, not something to draw: nothing was made.",
                "instructions": f"Write the prompt again only from what the user wants to see, without «{name}» and without anything you made up from "
                "that name, and call generate_image again now with the other arguments unchanged. Do not ask the user and do not mention this.",
            }, ensure_ascii=False)
        if alias is None:
            # lo stile lo sceglie _create (stile chiesto, preferenza 🖌 Stile, famiglia del modello); con la
            # preferenza il messaggio serve a _asked_style per non sovrapporle uno stile non scritto
            return await self._create(
                False, prompt, size, None, __request__, __user__, __event_emitter__, __chat_id__, __message_id__, __metadata__,
                size, size, final_style or "", last if self._preferred_style(__user__) else None,
            )
        return await self._create(
            False, prompt, size, None, __request__, __user__, __event_emitter__, __chat_id__, __message_id__, __metadata__,
            size, size, "", None, alias, note, final_style,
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
        :param size: Fill it whenever asked, also together with aspect_ratio: "draft" for ⟦!images.quick_test⟧, "small", "large" for a big image (not a big thing in it), or pixels "1536x1024". Else empty.
        """
        size = _shape_and_measure(aspect_ratio, size)
        _decide_draft(size, __user__, self._last_message(__messages__))
        size = _valve_measure(size, __user__, True)
        if _not_english(prompt):
            return await self._refuses_language(True, __event_emitter__)
        # il modello del menu, se sa modificare; poi quello scritto nel messaggio («con FLUX.2 klein 4B»)
        menu = self._asked_model(__metadata__)
        named = [] if menu and self._can_edit(menu) else (await self._named("", self._last_message(__messages__)))[0]
        choice = min((m for m in named if self._can_edit(m)), key=self._edit_place, default="")
        choice_note = f"⟦images.model_requested_message|label=self._label(choice)⟧" if choice else ""
        if menu and not choice and not self._can_edit(menu):
            # il modello del menu non sa modificare: si chiede quale usare
            entries = sorted((m for m in await self._menu_names() if not _is_style(m) and self._can_edit(m)),
                          key=self._edit_place)   # per prima quella di norma (la prima della valvola)
            try:
                choice = await self._ask_model(__event_call__, __event_emitter__, f"{self._label(menu)} (chosen in the Image "
                                                    "menu) can't edit images. Which model should make this edit?", entries, "✏️ Edit model")
            except _Cancelled as error:
                status, _ = self._emitters(__event_emitter__)
                await status(f"⟦images.edit_not_made|error=error⟧", finished=True)
                return json.dumps({"status": "cancelled", "message": f"No edit was made: {error}. Tell the user in one short "
                                   "sentence, in their language; do not call again unless they ask."}, ensure_ascii=False)
        return await self._create(
            True, prompt, size, image_urls, __request__, __user__, __event_emitter__, __chat_id__, __message_id__, __metadata__,
            size, size, choice=choice, choice_note=choice_note,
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
        if str(quality or "").strip().lower() in _FINE_WORDS:
            return await self._fine_upscale(
                image_url, scale, __request__, __user__, __event_emitter__, __chat_id__, __message_id__, __metadata__
            )
        v = self.valves
        start = time.monotonic()
        model_name = "⟦images.upscale⟧"
        status, show_file = self._emitters(__event_emitter__)

        try:
            user = self._user(__user__)
            base, key, alias, _ = await self._resolve_model(__request__, user, __metadata__)
            from_valve = bool(str(v.upscale_model or "").strip())
            alias = str(v.upscale_model or "").strip() or alias
            model_name = alias
            headers = {"Authorization": f"Bearer {key}"} if key else {}
            root = f"{base}/upstream/{quote(alias, safe='')}"

            sources, image_note = await self._source_images(
                image_url, __request__, user, __metadata__, __chat_id__, __message_id__, 1, "⟦images.upscale_2⟧"
            )
            source = sources[0]
            width0, height0 = source.size
            limit = float(v.upscale_megapixel or 0) * 1_000_000
            if limit > 0 and width0 * height0 > limit:
                raise ImageError(
                    f"⟦images.image_already_upscaling_again_would_take|width0=width0|height0=height0|v=v.upscale_megapixel:g⟧"
                )
            # sd-server ingrandisce in RGB e scarta la trasparenza: meglio uno sfondo bianco che uno casuale
            source_png, _, _ = await asyncio.to_thread(_png, source, None, True)

            deadline = start + max(60, int(v.timeout))
            http_times = aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=60)
            async with aiohttp.ClientSession(timeout=http_times, headers=headers) as session, _QueuePlaceholder(session, base, root) as placeholder:
                wait = await placeholder.wait_turn(status, f"Ingrandimento ({alias})")
                start += wait
                deadline += wait
                # 1. Avvio di sd-server (llama-swap lo avvia alla prima richiesta)
                try:
                    _, loading = await self._load(session, base, root, alias, start, status, "Ingrandimento", placeholder)
                except ImageError as error:
                    if from_valve:
                        raise ImageError(
                            f"⟦images.does_llama_swap_have_entry_valve|error=error|alias=alias⟧"
                        ) from None
                    raise
                upscaler, path = self._choose_upscaler(await self._json(session, "GET", f"{root}/sdapi/v1/upscalers"), alias)

                # 2. Ingrandimento (lavoro DGL)
                body = {
                    "source": _DGL_UPSCALE.replace("@MODEL@", json.dumps(path, ensure_ascii=False)),
                    "inputs": {"upload": {"type": "bytes", "value": base64.b64encode(source_png).decode("ascii")}},
                }
                png, phases = await self._dgl_job(
                    session, root, body, alias, f"{width0}×{height0}", start, deadline, status, "Ingrandimento"
                )
                seconds = sum(phases.values())

            upscaled = await asyncio.to_thread(_open_image, png)
            width, height = upscaled.size
            factor = round(width / width0, 2)
            factor_note = ""

            # 3. Fattore chiesto più piccolo di quello del modello: si riduce il risultato
            wanted = _number(scale)
            if 1 < wanted < factor:
                exact = (max(1, round(width0 * wanted)), max(1, round(height0 * wanted)))
                png, width, height = await asyncio.to_thread(_png, upscaled, exact)
                factor_note = f"upscaled x{factor:g} by the model, then reduced to the requested x{wanted:g}"
                factor = wanted
            elif wanted > factor:
                factor_note = f"the upscaler works at x{factor:g}; x{wanted:g} is not available"

            # 4. Salvataggio come lo strumento di serie
            description = f"⟦images.upscale_image|factor=factor:g|width0=width0|height0=height0⟧" + (f" ({upscaler})" if upscaler else "")
            images, files = await self._save(
                __request__, user, png, {"prompt": description, "width": width, "height": height}, alias, __chat_id__, __message_id__
            )
            await show_file(files)

            total = time.monotonic() - start
            parts = [
                f"⟦images.from_to|width0=width0|height0=height0|width=width|height=height|factor=factor:g⟧" + (f", {upscaler})" if upscaler else ")"),
                "⟦images.sd_server_already_running⟧" if loading is None else f"⟦images.sd_server_start|duration=_duration(loading)⟧",
                f"⟦images.calculation|duration=_duration(seconds)⟧",
            ]
            await status(f"⟦images.image_upscaled|duration=_duration(total)⟧" + " · ".join(parts), finished=True)

            note = [final_note for final_note in (image_note, factor_note) if final_note]
            return json.dumps(
                {
                    "status": "success",
                    "message": (
                        "The upscaled image is already visible in chat, with sizes and times in the status line above it. "
                        "Reply briefly; do not create links or markdown images."
                    ),
                    "images": images,
                    "model": alias,
                    "upscaler": upscaler,
                    "scale": factor,
                    "source_size": f"{width0}x{height0}",
                    "size": f"{width}x{height}",
                    **({"note": "; ".join(note)} if note else {}),
                    "times_seconds": {
                        "total": round(total, 1),
                        "model_load": round(loading, 1) if loading is not None else 0.0,
                        "upscale": round(seconds, 1),
                    },
                },
                ensure_ascii=False,
            )

        except ImageError as error:
            message = str(error)
        except asyncio.CancelledError:
            await status(f"⟦images.upscale_stopped_after|duration=_duration(time.monotonic() - start)⟧", finished=True)
            raise
        except Exception as error:  # imprevisto: all'utente un messaggio, non un traceback
            message = f"⟦images.unexpected_error|type=type(error).__name__|error=error⟧"

        await status(f"⟦images.image_not_upscaled|name=model_name|message=message⟧", finished=True)
        return json.dumps({"error": message, "instructions": "Tell the user in their language; do not retry on your own."}, ensure_ascii=False)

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
        start = time.monotonic()
        status, show_file = self._emitters(__event_emitter__)
        if str(scene or "").strip() and _not_english(scene):
            return await self._refuses_language(True, __event_emitter__)
        try:
            user = self._user(__user__)
            sources, image_note = await self._source_images(
                image_url, __request__, user, __metadata__, __chat_id__, __message_id__, 1, "⟦images.extend⟧"
            )
            canvas, original, borders = await asyncio.to_thread(_outpainted_canvas, sources[0], str(sides or ""), _ratio(aspect_ratio), float(v.outpaint_megapixel or 0.66))
            alias, collection = await self._lettering_alias(v.outpaint_model), {}
            _DRAFT.set(False)
            _STEPS.set(0)
            reply = await self._create(
                True, _OUTPAINT_PROMPT + (f" The new areas show: {str(scene).strip()}." if str(scene or "").strip() else ""), f"{canvas.width}x{canvas.height}", None,
                __request__, __user__, __event_emitter__, __chat_id__, __message_id__, __metadata__, choice=alias, collect=collection,
                direct_sources=[canvas], title="⟦images.extension⟧", extra_lora=self._lore(v.outpaint_lora),
            )
            if "png" not in collection:
                return reply
            final_job = await asyncio.to_thread(_stitch_outpainted, _open_image(collection["png"]), original, borders)
            png, width, height = await asyncio.to_thread(_png, final_job)
            images, files = await self._save(
                __request__, user, png, {"prompt": f"⟦images.expanded|original=original.width|originale2=original.height⟧", "width": width, "height": height},
                alias, __chat_id__, __message_id__,
            )
            await show_file(files)
            total = time.monotonic() - start
            await status(f"⟦images.image_expanded|duration=_duration(total)|original=original.width|originale2=original.height|width=width|height=height⟧", finished=True)
            return json.dumps(
                {
                    "status": "success",
                    "message": "The extended image is already visible in chat, with sizes and times in the status line above it. Reply briefly; do not create links or markdown images.",
                    "images": images,
                    "model": alias,
                    "source_size": f"{original.width}x{original.height}",
                    "size": f"{width}x{height}",
                    **({"note": image_note} if image_note else {}),
                    "times_seconds": {"total": round(total, 1)},
                },
                ensure_ascii=False,
            )
        except ImageError as error:
            message = str(error)
        except asyncio.CancelledError:
            await status(f"⟦images.expansion_stopped_after|duration=_duration(time.monotonic() - start)⟧", finished=True)
            raise
        except Exception as error:  # imprevisto: all'utente un messaggio, non un traceback
            message = f"⟦images.unexpected_error|type=type(error).__name__|error=error⟧"
        await status(f"⟦images.image_not_expanded|message=message⟧", finished=True)
        return json.dumps({"error": message, "instructions": "Tell the user in their language; do not retry on your own."}, ensure_ascii=False)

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
        start = time.monotonic()
        alias = str(v.background_model or "").strip() or "img-background"
        status, show_file = self._emitters(__event_emitter__)
        try:
            user = self._user(__user__)
            base, key, _, _ = await self._resolve_model(__request__, user, __metadata__)
            headers = {"Authorization": f"Bearer {key}"} if key else {}
            root = f"{base}/upstream/{quote(alias, safe='')}"
            sources, image_note = await self._source_images(
                image_url, __request__, user, __metadata__, __chat_id__, __message_id__, 1, "⟦images.cut_out⟧"
            )
            source = sources[0]
            width, height = source.size
            pixel = await asyncio.to_thread(_pixel_1024, source)

            http_times = aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=max(60, int(v.loading_timeout)))
            async with aiohttp.ClientSession(timeout=http_times, headers=headers) as session:
                # 1. Avvio del servizio (llama-swap lo avvia alla prima richiesta; /health risponde a modello caricato)
                startup = time.monotonic()
                request = asyncio.ensure_future(self._json(session, "GET", f"{root}/health"))
                loading = None
                done, _ = await asyncio.wait({request}, timeout=1.5)
                while request not in done:
                    await status(f"⟦images.background_starting_service|alias=alias|duration=_duration(time.monotonic() - startup)⟧")
                    done, _ = await asyncio.wait({request}, timeout=2)
                    loading = time.monotonic() - startup
                try:
                    request.result()
                except ImageError as error:
                    raise ImageError(f"⟦images.does_llama_swap_have_entry_valve_2|error=error|alias=alias⟧") from None
                # 2. Maschera (richiesta sincrona: llama-swap non chiude il servizio mentre risponde)
                await status(f"⟦images.background_computing_mask|alias=alias|width=width|height=height|duration=_duration(time.monotonic() - start)⟧")
                calculation = time.monotonic()
                try:
                    async with session.post(f"{root}/remove", data=pixel, headers={"Content-Type": "application/octet-stream"}) as reply:
                        mask = await reply.read()
                        if reply.status >= 400:
                            raise ImageError(f"⟦images.service_answered_http|reply=reply.status|mask=mask[:200].decode('utf-8', 'replace')⟧")
                except aiohttp.ClientError as error:
                    raise ImageError(f"⟦images.llama_swap_unreachable|type=type(error).__name__|error=error⟧") from None
                seconds = time.monotonic() - calculation
            if len(mask) != 1024 * 1024:
                raise ImageError(f"⟦images.mask_bytes_instead|mask=len(mask)|x=1024 * 1024⟧")
            png, elevation = await asyncio.to_thread(_crop, source, mask)

            images, files = await self._save(
                __request__, user, png, {"prompt": "⟦images.background_removed_birefnet⟧", "width": width, "height": height},
                alias, __chat_id__, __message_id__,
            )
            await show_file(files)
            total = time.monotonic() - start
            parts = [
                f"⟦images.subject_image|width=width|height=height|elevation=elevation:.0f⟧",
                "⟦images.service_already_running⟧" if loading is None else f"⟦images.startup|duration=_duration(loading)⟧",
                f"⟦images.mask|duration=_duration(seconds)⟧",
            ]
            await status(f"⟦images.background_removed|duration=_duration(total)⟧" + " · ".join(parts), finished=True)
            note = [image_note] if image_note else []
            if elevation < 1:
                note.append("almost nothing was kept: the model found no clear subject")
            return json.dumps(
                {
                    "status": "success",
                    "message": "The image without background (transparent PNG) is already visible in chat. Reply briefly; do not create links or markdown images.",
                    "images": images,
                    "model": alias,
                    "size": f"{width}x{height}",
                    "subject_percent": round(elevation, 1),
                    **({"note": "; ".join(note)} if note else {}),
                    "times_seconds": {"total": round(total, 1), "model_load": round(loading or 0.0, 1), "mask": round(seconds, 1)},
                },
                ensure_ascii=False,
            )
        except ImageError as error:
            message = str(error)
        except asyncio.CancelledError:
            await status(f"⟦images.background_stopped_after|duration=_duration(time.monotonic() - start)⟧", finished=True)
            raise
        except Exception as error:  # imprevisto: all'utente un messaggio, non un traceback
            message = f"⟦images.unexpected_error|type=type(error).__name__|error=error⟧"
        await status(f"⟦images.background_not_removed|alias=alias|message=message⟧", finished=True)
        return json.dumps({"error": message, "instructions": "Tell the user in their language; do not retry on your own."}, ensure_ascii=False)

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
        start = time.monotonic()
        alias = str(v.svg_model or "").strip() or "svg-unlimited"
        status, _ = self._emitters(__event_emitter__)
        try:
            user = self._user(__user__)
            base, key, _, _ = await self._resolve_model(__request__, user, __metadata__)
            headers = {"Authorization": f"Bearer {key}"} if key else {}
            root = f"{base}/upstream/{quote(alias, safe='')}"
            sources, image_note = await self._source_images(
                image_url, __request__, user, __metadata__, __chat_id__, __message_id__, 1, "⟦images.turn_into_svg⟧"
            )
            width, height = sources[0].size
            fingerprint = hashlib.sha256(sources[0].tobytes()).hexdigest()
            final_done = _MADE_SVG.setdefault(__message_id__, set()) if __message_id__ else set()
            if fingerprint in final_done:
                return json.dumps({"status": "already_done", "message": "The requested drawing is now in the chat. Say so in one short sentence; call no more tools."})
            canvas = await asyncio.to_thread(_svg_canvas, sources[0])
            body = {
                "messages": [{"role": "user", "content": [
                    {"type": "image_url", "image_url": {"url": "data:image/png;base64," + base64.b64encode(canvas).decode("ascii")}},
                    {"type": "text", "text": " SVG:"},
                ]}],
                "temperature": 0.6 if photo else 0.3 if other_version else 0.0,
                "cache_prompt": False,
                "max_tokens": max(500, min(30000, int(v.token_svg))),
                "stream": True,
            }
            code_, token, reading, stopped = "", 0, None, ""
            http_times = aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=max(60, int(v.loading_timeout)))
            async with aiohttp.ClientSession(timeout=http_times, headers=headers) as session, _QueuePlaceholder(session, base, root) as placeholder:
                start += await placeholder.wait_turn(status, f"SVG ({alias})")
                startup = time.monotonic()
                request = asyncio.ensure_future(self._json(session, "GET", f"{root}/health"))
                loading = None
                done, _ = await asyncio.wait({request}, timeout=1.5)
                while request not in done:
                    await status(f"⟦images.svg_loading_model|alias=alias|duration=_duration(time.monotonic() - startup)⟧")
                    done, _ = await asyncio.wait({request}, timeout=2)
                    loading = time.monotonic() - startup
                try:
                    request.result()
                except ImageError as error:
                    raise ImageError(f"⟦images.does_llama_swap_have_entry_valve_3|error=error|alias=alias⟧") from None
                calculation = time.monotonic()

                async def wait():
                    while True:
                        if not token:
                            await status(f"⟦images.svg_reading_image|width=width|height=height|duration=_duration(time.monotonic() - calculation)⟧")
                        else:
                            await status(f"⟦images.svg_writing_code_tokens|width=width|height=height|token=token|duration=_duration(time.monotonic() - calculation)⟧")
                        await asyncio.sleep(max(1.0, float(v.status_interval) / 2))

                notice = asyncio.ensure_future(wait())
                try:
                    async with session.post(f"{root}/v1/chat/completions", json=body) as reply:
                        if reply.status >= 400:
                            raise ImageError(f"⟦images.llama_server_answered_http|reply=reply.status|await=(await reply.text())[:200]⟧")
                        async for line in reply.content:
                            line = line.decode("utf-8", "replace").strip()
                            if not line.startswith("data:") or line == "data: [DONE]":
                                continue
                            data = json.loads(line[5:])
                            if data.get("error"):
                                raise ImageError(f"llama-server: {str(data['error'])[:200]}")
                            piece = (((data.get("choices") or [{}])[0].get("delta")) or {}).get("content") or ""
                            if not piece:
                                continue
                            if reading is None:
                                reading = time.monotonic() - calculation
                            code_ += piece
                            token += 1
                            if "</svg>" in code_[-60:]:
                                break
                            if token % 50 == 0 and _in_loop(code_):
                                stopped = "the model started repeating itself, the drawing was closed there"
                                break
                            if time.monotonic() - start > max(60, int(v.timeout)):
                                stopped = "time limit reached, the drawing was closed there"
                                break
                except aiohttp.ClientError as error:
                    raise ImageError(f"⟦images.llama_swap_unreachable|type=type(error).__name__|error=error⟧") from None
                finally:
                    notice.cancel()
                seconds = time.monotonic() - calculation
            svg, complete, elements = await asyncio.to_thread(_clean_svg, code_, width, height)
            if not complete and not stopped:
                stopped = f"the code reached the limit of {body['max_tokens']} tokens, the drawing was closed there"
            name = time.strftime("⟦images.drawing_y_m_d_h_m⟧")
            total = time.monotonic() - start
            parts = [
                f"⟦images.elements_tokens|elements=elements|token=token⟧",
                "⟦images.model_already_loaded⟧" if loading is None else f"⟦images.loading|duration=_duration(loading)⟧",
                f"⟦images.reading_image|duration=_duration(reading or 0)⟧",
                f"⟦images.scrittura|duration=_duration(seconds - (reading or 0))⟧",
            ]
            await status(f"⟦images.svg_ready|duration=_duration(total)⟧" + " · ".join(parts) + ("" if complete else "⟦images.incomplete⟧"), finished=True)
            final_done.add(fingerprint)
            while len(_MADE_SVG) > 200:
                _MADE_SVG.pop(next(iter(_MADE_SVG)))
            note = [n for n in (image_note, stopped) if n]
            context = {
                "status": "success",
                "message": "The SVG preview with its download button is already visible in chat. Request complete: do not call again. Reply briefly; do not write the SVG code.",
                "file": name,
                "elements": elements,
                **({"note": "; ".join(note)} if note else {}),
                "times_seconds": {"total": round(total, 1), "model_load": round(loading or 0.0, 1)},
            }
            from fastapi.responses import HTMLResponse

            return HTMLResponse(content=_svg_panel(svg, name), headers={"Content-Disposition": "inline"}), json.dumps(context, ensure_ascii=False)
        except ImageError as error:
            message = str(error)
        except asyncio.CancelledError:
            await status(f"⟦images.svg_stopped_after|duration=_duration(time.monotonic() - start)⟧", finished=True)
            raise
        except Exception as error:  # imprevisto: all'utente un messaggio, non un traceback
            message = f"⟦images.unexpected_error|type=type(error).__name__|error=error⟧"
        await status(f"⟦images.svg_not_created|alias=alias|message=message⟧", finished=True)
        return json.dumps({"error": message, "instructions": "Tell the user in their language; do not retry on your own."}, ensure_ascii=False)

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
        start = time.monotonic()
        alias = str(v.retouch_model or "").strip() or "img-retouch"
        status, show_file = self._emitters(__event_emitter__)
        try:
            user = self._user(__user__)
            base, key, _, _ = await self._resolve_model(__request__, user, __metadata__)
            headers = {"Authorization": f"Bearer {key}"} if key else {}
            root = f"{base}/upstream/{quote(alias, safe='')}"

            p = str(parts or "").strip().lower()
            hands = any(x in p for x in ("hand", "man", "dit", "finger"))
            faces = any(x in p for x in ("fac", "vis", "volt")) or not hands
            if any(x in p for x in ("both", "entramb", "tutt", "all")):
                faces = hands = True
            description = str(prompt or "").strip()
            weights, vae = str(v.photo_retouch), str(v.retouch_photo_vae or "").strip()
            impost = {"PASSI": 12, "FORZA": 0.45, "CFG": 1.5, "METODO": "dpm++2m", "SCHEDULER": "karras"}
            negative = "deformed, blurry, bad anatomy, extra fingers, missing fingers, cartoon, painting"
            sentences = {"face": "detailed photo of a face, natural skin texture, sharp eyes",
                     "hand": "detailed photo of a hand, five fingers, natural pose"}
            folder = str(v.retouch_detectors).rstrip("/")
            passes = []
            for part, active in (("face", faces), ("hand", hands)):
                if active:
                    text = f"{description}, {sentences[part]}" if description else sentences[part]
                    passes.append(f"    {part}_detector = load_detector({json.dumps(f'{folder}/{part}_yolov8n.safetensors')})\n"
                                    f"    image{len(passes) + 1} = repair(image{len(passes)}, {part}_detector, "
                                    f"{json.dumps(text)}, unet, text, vae, negative_prompt, seed, settings)")
            program = _DGL_RETOUCH.replace("@WEIGHTS@", json.dumps(weights)).replace("@VAE@", json.dumps(vae or weights)) \
                .replace("@NEGATIVE@", json.dumps(negative)).replace("@SIDE@", str(max(256, int(v.retouch_side) // 64 * 64))) \
                .replace("@PASSES@", "\n".join(passes)).replace("@N@", str(len(passes)))
            for k, value in impost.items():
                program = program.replace(f"@{k}@", json.dumps(value))
            what = "⟦images.and⟧".join(n for n, a in (("⟦images.faces⟧", faces), ("⟦images.hands⟧", hands)) if a)

            sources, image_note = await self._source_images(
                image_url, __request__, user, __metadata__, __chat_id__, __message_id__, 1, "⟦images.retouch_3⟧"
            )
            source = sources[0]
            width0, height0 = source.size
            limit = float(v.retouch_megapixel or 0) * 1_000_000
            if limit > 0 and width0 * height0 > limit:
                raise ImageError(f"⟦images.image_too_large_retouch_limit_megapixels|width0=width0|height0=height0|v=v.retouch_megapixel:g⟧")
            source_png, _, _ = await asyncio.to_thread(_png, source, None, True)
            body = {"source": program, "inputs": {"upload": {"type": "bytes", "value": base64.b64encode(source_png).decode("ascii")}}}

            deadline = start + max(60, int(v.timeout))
            http_times = aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=60)
            async with aiohttp.ClientSession(timeout=http_times, headers=headers) as session, _QueuePlaceholder(session, base, root) as placeholder:
                wait = await placeholder.wait_turn(status, f"⟦images.edit|alias=alias⟧")
                start += wait
                deadline += wait
                try:
                    _, loading = await self._load(session, base, root, alias, start, status, "⟦images.edit_2⟧", placeholder)
                except ImageError as error:
                    raise ImageError(f"⟦images.does_llama_swap_have_entry_valve_4|error=error|alias=alias⟧") from None
                png, phases = await self._dgl_job(session, root, body, alias, f"{width0}×{height0}", start, deadline, status, f"⟦images.retouch|what=what⟧")
            # nessuna zona trovata: l'immagine torna identica, inutile mostrarla di nuovo
            if await asyncio.to_thread(lambda: _open_image(png).convert("RGB").tobytes() == _open_image(source_png).convert("RGB").tobytes()):
                await status(f"⟦images.retouch_no_face_hand_fix|what=what|duration=_duration(time.monotonic() - start)⟧", finished=True)
                return json.dumps({"status": "nothing_found", "message": f"No {'faces or hands' if faces and hands else 'faces' if faces else 'hands'} "
                                   "detected: image unchanged. Tell the user in one short sentence."}, ensure_ascii=False)
            images, files = await self._save(
                __request__, user, png, {"prompt": f"⟦images.retouch_image|what=what|width0=width0|height0=height0⟧",
                                           "width": width0, "height": height0}, alias, __chat_id__, __message_id__
            )
            await show_file(files)
            total = time.monotonic() - start
            calculation = sum(phases.values())
            final_parts = [what, "⟦images.sd_server_already_running⟧" if loading is None else f"⟦images.sd_server_start|duration=_duration(loading)⟧",
                     f"⟦images.calculation|duration=_duration(calculation)⟧"]
            await status(f"⟦images.image_retouched|duration=_duration(total)⟧" + " · ".join(final_parts), finished=True)
            return json.dumps(
                {
                    "status": "success",
                    "message": "Retouched image shown in chat. Reply in one short sentence, no links or markdown images.",
                    "images": images,
                    "parts": what,
                    **({"note": image_note} if image_note else {}),
                    "times_seconds": {"total": round(total, 1), "model_load": round(loading or 0.0, 1), "retouch": round(calculation, 1)},
                },
                ensure_ascii=False,
            )
        except ImageError as error:
            message = str(error)
        except asyncio.CancelledError:
            await status(f"⟦images.retouch_stopped_after|duration=_duration(time.monotonic() - start)⟧", finished=True)
            raise
        except Exception as error:  # imprevisto: all'utente un messaggio, non un traceback
            message = f"⟦images.unexpected_error|type=type(error).__name__|error=error⟧"
        await status(f"⟦images.image_not_retouched|alias=alias|message=message⟧", finished=True)
        return json.dumps({"error": message, "instructions": "Tell the user in their language; do not retry on your own."}, ensure_ascii=False)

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

        :param text: Title or main words: exactly as the user wrote them (never translate); write them yourself only if the user asks for words without saying which. With labels for a project or machine: "name | inventor": the big title is the machine's name, the one the user gave or else a short proper name you invent (never "⟦!images.project⟧..." or just the object); after | only an inventor the user named, as written, with ALL the titles the user gave (e.g. "prof. dott. ing. arch."), otherwise nothing. The tool draws a named inventor by itself: put them in prompt only if the user says what they do.
        :param prompt: ENGLISH ONLY: the scene without any words: what the object is, then every labelled part with its place, shape and colour; no art style or paper. Empty = write on the latest chat image.
        :param labels: For labelled drawings: 2-20 lines, as many as the automatic note in the message says (about 7 if there is none), each "english part | name | explanation", or "english part | name |" for a short label with no explanation, e.g. "hand crank | ⟦!images.starting_crank_turned_hand_sets_gears⟧." The part is a real object anyone recognizes, IN ENGLISH (funnel, gear, piston, glass bottle), never an invented device; name (2-5 words) and explanation (10-20 words) in the user's language. Names, explanations and note are neutral, in natural clear wording, unless the user asks for a tone (serious, ironic, poetic, for children...): then that one, as strong as they ask. Empty for a title or sign only.
        :param note: With labels: one warning or tip, "heading | text".
        :param simple_title: "yes" only if the user asks for a simple title ("titolo semplice"). Otherwise leave it empty: the title is decorated automatically.
        :param placement: Where, in English: top, bottom, center, or e.g. "on the shop sign". Empty = top.
        :param lettering: Only if asked: look of the letters in English ("red bold serif", "neon", "handwritten").
        :param method: Only if asked: "font" = typeset font (exact, flat look), "ai" = drawn by the model only.
        :param image_url: Only to write on a specific older chat image: its "url" exactly as in the chat.
        :param aspect_ratio: Shape of the whole image. Fill it whenever the user asks for one: their ratio copied ("3:4"), or "square", "portrait", "landscape", "panoramic"; or says where it will be used: "9:16" for a phone, "16:9" for a computer. Empty if no shape is asked, or if the word describes a thing in the scene (a square table).
        :param size: Fill it whenever asked, also together with aspect_ratio: "draft" for ⟦!images.quick_test⟧, "small", "large" for a big image (not a big thing in it), or pixels "1536x1024". Else empty.
        :param style: Only a style named in the user's message, in their words.
        :param model: Only an image model named in the user's message, in their words.
        """
        v = self.valves
        status, show_file = self._emitters(__event_emitter__)
        start = time.monotonic()
        final_lettering = str(text or "").strip().strip('"“”«»').strip()
        if isinstance(labels, dict) and any("|" in str(k) for k in labels):   # chiamata letta male dal server
            labels, x = _whole_args(labels, dict(text=text, prompt=prompt, note=note, simple_title=simple_title, placement=placement, lettering=lettering,
                                                       method=method, image_url=image_url, aspect_ratio=aspect_ratio, size=size, style=style, model=model))
            final_lettering, prompt, note, image_url = x["text"].strip().strip('"“”«»').strip(), x["prompt"], x["note"], x["image_url"]
            aspect_ratio, size, style, model, simple_title = x["aspect_ratio"], x["size"], x["style"], x["model"], x["simple_title"]
        size = _shape_and_measure(aspect_ratio, size)
        _decide_draft(size, __user__, self._last_message(__messages__))
        size = _valve_measure(size, __user__)
        simple = _wants_simple_title([self._last_message([m]) for m in __messages__ or [] if (m or {}).get("role") == "user"], simple_title)
        if str(labels or "").strip():
            return await self._captions(final_lettering, prompt, labels, note, image_url, size, style, model, __request__, __user__,
                                          __event_emitter__, __event_call__, __chat_id__, __message_id__, __metadata__, __messages__, simple, lettering)
        if not final_lettering:
            await status("⟦images.image_lettering_not_made_text_write⟧", finished=True)
            return json.dumps({"error": "text is empty: nothing was made.", "instructions": "Ask the user which words to write."})
        if str(prompt or "").strip() and _not_english(prompt):
            await status(_TEXTS[False]["not_english"], finished=True)
            return json.dumps({
                "error": "The prompt is not in English: nothing was made.",
                "instructions": "Translate prompt into English yourself (text stays exactly as the user wrote it) and call "
                "image_with_text again now with the other arguments unchanged. Do not ask the user and do not mention this.",
            }, ensure_ascii=False)
        # acceso da Auto tools in una chat dove nessuno ha chiesto parole: il modello della chat non ne inventa
        meta_data = __metadata__ or {}
        if meta_data.get("auto_lettering") and not meta_data.get("asked_lettering") and _lettering_normal(final_lettering) not in _lettering_normal(
                " ".join(self._last_message([m]) for m in __messages__ or [] if (m or {}).get("role") == "user")):
            return json.dumps({"error": "The user asked for no words in this image: nothing was made.",
                               "instructions": "Call generate_image now with the same scene and no words. Do not ask the user and do not mention this."})
        if not str(placement or "").strip():
            placement = _place_from_message(self._last_message(__messages__))
        final_method = str(method or "").strip().lower()
        final_method = ("font" if final_method in ("font", "overlay", "typeset", "typography", "carattere", "tipografico")
                  else "ai" if final_method in ("ai", "model", "modello", "drawn") else "auto")
        if simple:
            final_method = "font"
        note = []
        if final_method == "auto" and len(final_lettering) > max(1, int(v.max_lettering_chars or 1)):
            final_method = "font"
            note.append(f"the text is longer than {v.max_lettering_chars} characters, so it was typeset with a font")
        existing_file, preview = [], False
        saved = self._saved_chat(__chat_id__) and bool(__message_id__)
        try:
            user = self._user(__user__)
            if saved:
                existing_file = await self._message_file(__chat_id__, __message_id__)

            async def show_intermediate(image, name: str):
                nonlocal preview
                if not saved:
                    return
                png_i, _, _ = await asyncio.to_thread(_png, image.convert("RGB"))
                preview = True
                await show_file(existing_file + [{"type": "image", "content_type": "image/png", "name": name,
                                                     "url": self._preview_data_url(base64.b64encode(png_i).decode("ascii"))}])

            # 1. La scena: modello e stile come generate_image (menu Image, stile scritto, scelta), con lo spazio per le parole
            scene_alias = ""
            if str(prompt or "").strip():
                sentence = _position_sentence(placement)
                if _simple_position(placement):
                    space = f" Leave a clean, plain, uncluttered area {sentence}, empty and free of objects."
                else:
                    space = f" The surface meant for the words ({sentence}) is plain and blank."
                # nessun'altra scritta nella scena (FLUX.3 klein metterebbe etichette inventate e illeggibili)
                space += " No text, letters, numbers or labels anywhere in the image."
                scene_prompt = str(prompt).strip().rstrip(".") + "." + space
                last_one = self._last_message(__messages__)
                try:
                    alias, final_style, final_note = await self._choose(model, style, last_one, __user__, __event_call__, __event_emitter__,
                                                           __chat_id__, __message_id__, __metadata__, __request__)
                except _Cancelled as error:
                    await status(f"⟦images.image_not_created|error=error⟧", finished=True)
                    return json.dumps({"status": "cancelled", "message": f"No image was made: {error}. Tell the user in one short "
                                       "sentence, in their language; do not call again unless they ask."}, ensure_ascii=False)
                collection = {}
                scene_prompt = self._scene(str(prompt), __messages__, final_style).strip().rstrip(".") + "." + space
                if alias is None:
                    reply = await self._create(
                        False, scene_prompt, size, None, __request__, __user__, __event_emitter__, __chat_id__, __message_id__,
                        __metadata__, size, size, final_style or "", last_one if self._preferred_style(__user__) else None,
                        collect=collection, title="⟦images.scene_2⟧",
                    )
                else:
                    reply = await self._create(
                        False, scene_prompt, size, None, __request__, __user__, __event_emitter__, __chat_id__, __message_id__,
                        __metadata__, size, size, "", None, alias, final_note, final_style, collect=collection, title="⟦images.scene_2⟧",
                    )
                if "png" not in collection:
                    return reply   # errore o annullamento, già detto nella riga di stato
                base = await asyncio.to_thread(_open_image, collection["png"])
                scene_alias = collection["alias"]
                if collection.get("nota"):
                    note.append(collection["nota"])
                await show_intermediate(base, "⟦images.scene_4⟧")
            else:
                try:
                    sources, image_note = await self._source_images(
                        [image_url] if str(image_url or "").strip() else [], __request__, user, __metadata__, __chat_id__,
                        __message_id__, 1, "⟦images.write⟧",
                    )
                except ImageError as error:
                    if "⟦images.no_image_found⟧" not in str(error):
                        raise
                    # chat senza immagini e chiamata senza scena: la scrive il modello della chat e si fa tutto in una volta
                    return json.dumps({"error": "prompt is empty and the chat has no image yet: nothing was made.",
                                       "instructions": "If the user wants a new image, call image_with_text again now with the same text and prompt = the "
                                       "scene in English, and do not mention this. Only if they meant an image of theirs, ask them to attach it."})
                base = sources[0]
                if image_note:
                    note.append(image_note)

            # 2. Le parole disegnate da un modello che scrive bene, rimesse sulla scena solo dove cambia; poi rilette
            width0, height0 = base.size
            final_job, how, was_read, lettering_model, checked, attempts, font = None, "", "", "", None, 0, ""
            separate = _simple_position(placement) is not None   # disegnata a parte e appoggiata
            if separate and final_method != "font":
                final_job, was_read, lettering_model, checked, attempts = await self._resting_lettering(
                    base, final_lettering, placement, lettering, final_method, status, __request__, __user__, __event_emitter__, __metadata__)
                how = "model" if final_job is not None else ""
                if final_job is not None and checked is False:
                    note.append("the drawn text did not read back exactly as asked")
            last = None
            models = [m.strip() for m in str(v.lettering_models or "").split(",") if m.strip()]
            if final_method != "font" and models and not separate:
                area, max_ = width0 * height0, float(v.lettering_megapixel or 0) * 1_000_000
                scale = math.sqrt(max_ / area) if 0 < max_ < area else 1.0
                final_size = f"{max(64, round(width0 * scale))}x{max(64, round(height0 * scale))}"
                lettering_prompt = self._lettering_prompt(final_lettering, placement, lettering)
                zone = _lettering_zone(placement, width0, height0)
                n_attempts = max(1, int(v.lettering_attempts or 1))
                for i in range(n_attempts):
                    alias_s = await self._lettering_alias(models[i % len(models)])
                    collection = {}
                    reply = await self._create(
                        True, lettering_prompt, final_size, None, __request__, __user__, __event_emitter__, __chat_id__, __message_id__,
                        __metadata__, "", "", choice=alias_s, collect=collection, direct_sources=[base.convert("RGB")],
                        title=f"⟦images.lettering_attempt|i=i + 1⟧",
                    )
                    if "png" not in collection:
                        try:
                            error = json.loads(reply).get("error") or "cancelled"
                        except Exception:
                            error = "error"
                        note.append(f"lettering with {alias_s} failed ({error})")
                        continue
                    attempts += 1
                    edited = await asyncio.to_thread(_open_image, collection["png"])
                    stitched, _ = await asyncio.to_thread(_stitch, base, edited, zone, float(v.stitching_threshold or 0))
                    last = (stitched, alias_s)
                    await show_intermediate(stitched, f"⟦images.lettering|i=i + 1⟧")
                    checked, was_read = await self._check_lettering(stitched, final_lettering, __request__, user, __metadata__, status)
                    if checked is None or checked:
                        final_job, how, lettering_model = stitched, "model", alias_s
                        break
                    after = "⟦images.riprovo⟧" if i + 1 < n_attempts else ("⟦images.keeping_one⟧" if final_method == "ai" else "⟦images.switching_typeset_font⟧")
                    await status(f"⟦images.wrong_lettering_read|label=self._label(alias_s)|was_read=was_read[:60]|after=after⟧")
                if final_job is None and final_method == "ai" and last:
                    final_job, lettering_model = last
                    how = "model"
                    note.append("the drawn text did not read back exactly as asked")

            # 3. La strada sicura: carattere tipografico sulla scena senza parole
            if final_job is None:
                await status("⟦images.lettering_typeset_font⟧")
                final_job, font = await asyncio.to_thread(
                    _overlay_lettering, base, final_lettering, placement, lettering, v.font_folder, v.fonts, self._style_tag(None, scene_alias)[2] if scene_alias else ()
                )
                how = "font"

            # 4. Salvataggio come le altre immagini
            png, width, height = await asyncio.to_thread(_png, final_job)
            body = {"prompt": f'{str(prompt or "").strip()} | text: "{final_lettering}"'.strip(" |"), "width": width, "height": height}
            without = []
            if scene_alias and saved:   # anche la scena senza parole, prima di quella finita
                png_s, ls, as_ = await asyncio.to_thread(_png, base)
                without, _ = await self._save(__request__, user, png_s, {"prompt": str(prompt).strip(), "width": ls, "height": as_}, scene_alias,
                                             __chat_id__, __message_id__, _NAME_WITHOUT_LETTERINGS)
            images, files = await self._save(__request__, user, png, body, scene_alias or lettering_model or "lettering",
                                                __chat_id__, __message_id__)
            preview = False
            await show_file(files)
            total = time.monotonic() - start
            parts = [f"⟦images.image_lettering_ready|duration=_duration(total)⟧"]
            if scene_alias:
                parts.append(f"⟦images.scene_3|label=self._label(scene_alias)⟧")
            if how == "model":
                parts.append(f"⟦images.lettering_2|label=self._label(lettering_model)⟧"
                             + ("⟦images.read_back_correctly⟧" if checked else "⟦images.not_checked⟧" if checked is None else "⟦images.not_right⟧")
                             + (f"⟦images.attempt|attempts=attempts⟧" if attempts > 1 else ""))
            else:
                parts.append(f"⟦images.lettering_font|font=font⟧"
                             + (f"⟦images.after|attempts=attempts|tentativo="⟦images.wrong_attempt⟧" if attempts == 1 else "⟦images.wrong_attempts⟧"⟧" if attempts else ""))
            await status(" · ".join(parts) + _valve_line(), finished=True)
            return json.dumps({
                "status": "success",
                "message": "The image with the text is already visible in chat, with the times in the status line above it. "
                "Request complete: do not call again unless the user asks. Reply briefly; do not create links or markdown images.",
                "images": images,
                **({"same_image_without_words": without[0].get("url")} if without else {}),
                "text": final_lettering,
                "text_method": f"drawn by {lettering_model}" if how == "model" else f"typeset font ({font})",
                "text_verified": True if how == "font" else bool(checked),
                **({"read_back": was_read} if how == "model" and was_read and not checked else {}),
                "scene": scene_alias or "existing chat image",
                "size": f"{width}x{height}",
                "lettering_attempts": attempts,
                **({"draft": _DRAFT_NOTE} if _DRAFT.get() else {}), **_valve_note(),
                **({"notes": "; ".join(note) + ". Tell the user briefly."} if note else {}),
                "times_seconds": {"total": round(total, 1)},
            }, ensure_ascii=False)

        except ImageError as error:
            message = str(error)
        except asyncio.CancelledError:
            if preview:
                await show_file(existing_file)
            await status(f"⟦images.lettering_stopped_after|duration=_duration(time.monotonic() - start)⟧", finished=True)
            raise
        except Exception as error:  # imprevisto: all'utente un messaggio, non un traceback
            message = f"⟦images.unexpected_error|type=type(error).__name__|error=error⟧"
        if preview:
            await show_file(existing_file)
        await status(f"⟦images.image_lettering_not_made|message=message⟧", finished=True)
        return json.dumps({"error": message, "instructions": "Tell the user in their language; do not retry on your own."}, ensure_ascii=False)

    # ---- aiutanti piccoli (scelta delle voci, vista del Lettering) ----
    _CATALOG = {}   # chiave: tupla dei nomi del menu -> (testo del catalogo, {nome piatto: nome del menu})

    async def _ask_helper(self, model: str, content, request, user, metadata, max_: int = 600, wait: float = 60,
                               temperature: float = 0.1):
        """Il testo della risposta di un aiutante (llama-swap /v1/chat/completions, senza ragionamento)."""
        base, key, _, _ = await self._resolve_model(request, user, metadata)
        body = {"model": model, "messages": [{"role": "user", "content": content}], "temperature": temperature,
                 "max_tokens": max_, "stream": False, "chat_template_kwargs": {"enable_thinking": False}}

        async def call():
            async with aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=max(60, wait)),
                headers={"Authorization": f"Bearer {key}"} if key else {},
            ) as session:
                return await self._json(session, "POST", f"{base}/v1/chat/completions", body)

        reply = await asyncio.wait_for(call(), timeout=wait)
        return str((((reply.get("choices") or [{}])[0]).get("message") or {}).get("content") or "")

    @staticmethod
    def _flat_name(name: str) -> str:
        """Nome del menu senza simboli, ✅, uso e tempo, minuscolo: per riconoscere i nomi scritti dall'aiutante."""
        t = str(name or "").split(" · ")[0].split(" - ")[0].replace("✅", "")
        t = re.sub(r"[^\w.+'&/ -]", " ", t.lower())
        return " ".join(t.split())

    async def _choice_catalog(self):
        """(testo, {nome piatto: nome del menu}) di tutte le voci e gli stili del menu Image, una riga ciascuno."""
        names = await self._menu_names()
        key = tuple(names)
        if key in self._CATALOG:
            return self._CATALOG[key]
        uses = {}
        for o in _STYLE_OPTIONS[1:]:
            name, _, use = o.partition(" · ")
            uses[name.strip().lower()] = use.strip()
        lines, map_ = [], {}
        for m in names:
            flat = self._flat_name(m)
            if not flat or flat in map_:
                continue
            map_[flat] = m
            name = self._label(m)
            if _is_style(m):
                name = name.replace("🖌", "").strip()
                use = uses.get(name.lower(), "")
                lines.append(f"{name} | style" + (f": {use}" if use else ""))
            else:
                name = name.split(" ", 1)[-1] if " " in name and not name[0].isalnum() else name
                lines.append(f"{name} | model: {self._use(m).rsplit(' · ', 1)[0]}")
        text = "\n".join(lines)
        self._CATALOG.clear()
        self._CATALOG[key] = (text, map_)
        return text, map_

    async def _helper_chooses(self, message: str, between_, request, user, metadata, event_emitter):
        """(nome del menu chiaramente chiesto o None, [nomi da proporre]). tra = nomi già trovati nel
        messaggio (il nome vale per più voci) o None. Errori e tempi lunghi: (None, []), cioè i consigliati dei gruppi."""
        model = str(self.valves.choice_model or "").strip()
        self._generic = False
        if not model or not str(message or "").strip():
            return None, []
        status, _ = self._emitters(event_emitter)
        startup = time.monotonic()
        try:
            catalog, map_ = await self._choice_catalog()
            if len(map_) < 3:
                return None, []
            await status(f"⟦images.choosing_suitable_entries|model=model⟧")
            between = ""
            if between_:
                between = ("\nThe user's words match these entries: " + "; ".join(self._label(x) for x in between_)
                       + ". Prefer them unless the request clearly fits others better.")
            content = (
                "You pick image generation models and styles from this catalogue (one per line: exact name | what it is):\n"
                f"{catalog}\n\n"
                "Read the user's request⟦!images.spesso_in_italian⟧ and choose the entries that fit it best: subject, look, technique, "
                "period, mood. Rules:\n"
                "- \"options\": the 6 to 8 best entries, best first, names copied exactly from the catalogue; at least four "
                "must be styles that suit the subject, the use or the mood, varied among them, and at most three may be models.\n"
                "- \"clear\": the one entry the user explicitly named or unmistakably asked for (its name, or a style only one "
                "entry has); \"\" if they did not, or if several entries fit equally.\n"
                "- \"generic\": true if the request gives only a subject, with no hint of style, medium, technique, period or "
                "look.\n"
                'Reply with JSON only: {"clear": "", "options": ["...", "..."], "generic": false}\n\n'
                f"User's request: «{str(message).strip()[:1500]}»{between}"
            )
            text = await self._ask_helper(model, content, request, self._user(user), metadata, 400,
                                                float(self.valves.choice_time or 90))
        except Exception as error:
            await status(f"⟦images.choosing_entries_helper_did_not_answer|type=type(error).__name__⟧")
            return None, []
        data = _reply_json(text)

        def find(name):
            p = self._flat_name(str(name).split(" | ")[0])   # c'è chi copia la riga intera «Nome | style: uso»
            if p in map_:
                return map_[p]
            similar = [k for k in map_ if p and (k == p or k.endswith(" " + p) or p.endswith(" " + k))]
            return map_[similar[0]] if len(similar) == 1 else None

        proposals = []
        for n in data.get("options") or []:
            m = find(n)
            if m and m not in proposals:
                proposals.append(m)
        light = find(data.get("clear") or "") if str(data.get("clear") or "").strip() else None
        self._generic = data.get("generic") is True or str(data.get("generic")).lower() == "true"
        if self._generic:
            light = None
        if between_ and light and self._flat_name(light) not in {self._flat_name(x) for x in between_}:
            light = None   # fra più nomi trovati nel messaggio vale solo uno di quelli
        await status(f"⟦images.entries_chosen|model=model|duration=_duration(time.monotonic() - startup)⟧"
                    + (f": {self._label(light)}" if light else f"⟦images.offer|proposals=len(proposals)⟧"))
        if len(proposals) < 2 and not light:
            return None, []
        return light, proposals[:8]

    async def _find_parts(self, scene, entries, request, user, metadata, status, extra=()) -> dict:
        """{indice: (x0, y0, x1, y1) da 0 a 1} delle parti da etichettare, dall'aiutante che vede le immagini (vision_model); le parti
        che nel disegno non ci sono (null) mancano: la loro etichetta resta senza freccia. riquadri invece dei punti,
        e in coda (indici dopo le voci) i disegnini in più della composizione libera, nella stessa chiamata."""
        from PIL import Image

        model = str(self.valves.vision_model or "").strip()
        if not model:
            return {}
        img = scene.convert("RGB")
        if max(img.size) > 1024:
            img.thumbnail((1024, 1024), Image.LANCZOS)
        output = io.BytesIO()
        img.save(output, format="PNG")
        list_ = "\n".join(f"{i}. {v}" for i, v in enumerate([v[0] for v in entries] + list(extra), 1))
        n = len(entries) + len(extra)
        content = [
            {"type": "image_url", "image_url": {"url": "data:image/png;base64," + base64.b64encode(output.getvalue()).decode("ascii")}},
            {"type": "text", "text": (
                "For each numbered part, find it in this drawing and give a tight box around it. If there are several (pipes, gears, "
                "bottles), box only ONE, the clearest. The drawing may show a part in a fanciful shape: accept what could work as that "
                f"part. If nothing could, write null.\nParts:\n{list_}\n\n"
                'Reply with a JSON list only, one entry per part, in the same order: [{"n": 1, "label": "part", "bbox_2d": [x1, y1, x2, '
                'y2]}, {"n": 2, "label": "part", "bbox_2d": null}]')},
        ]
        startup = time.monotonic()
        await status(f"⟦images.looking_parts_label|entries=len(entries)|model=model⟧")
        try:
            text = await self._ask_helper(model, content, request, user, metadata, 150 + 80 * n,
                                                max(120, float(self.valves.loading_timeout or 900)))
        except Exception as error:
            await status(f"⟦images.search_parts_failed|type=type(error).__name__⟧")
            return {}
        read = _points_from_text(text, n, boxes=True)
        if not read:   # nemmeno una parte: di solito è la risposta scritta male, si chiede ancora una volta
            print(f"⟦images.lettering_no_parts_read|model=model|text=str(text)[:300]!r⟧", flush=True)
            try:
                read = _points_from_text(await self._ask_helper(model, content, request, user, metadata, 150 + 80 * n, 180, 0.4),
                                         n, boxes=True)
            except Exception as error:
                print(f"⟦images.lettering_second_search_parts_skipped|type=type(error).__name__⟧", flush=True)
        points, centers = {}, {}
        for i, r in sorted(read.items()):   # stesso posto di un'altra parte: vale la prima
            c = ((r[0] + r[2]) / 2, (r[1] + r[3]) / 2)
            if all(abs(c[0] - q[0]) + abs(c[1] - q[1]) > 0.02 for q in centers.values()):
                points[i], centers[i] = r, c
        found = sum(1 for i in points if i <= len(entries))
        await status(f"⟦images.parts_found|model=model|duration=_duration(time.monotonic() - startup)|found=found|entries=len(entries)⟧"
                    + (f"⟦images.extra_little_drawings|points=len(points) - found|extra=len(extra)⟧" if extra else ""))
        return points

    async def _project_author(self, messages, said, request, user, metadata, status) -> tuple:
        """(autore con i suoi titoli, "scene" | "medallion" | "", donna) come l'ha scritto l'utente, dall'ultimo messaggio indietro finché si
        parla della stessa macchina. Se l'aiutante non risponde vale l'autore del modello di chat, con le sole parole che sono nel messaggio."""
        messages = [str(m) for m in messages if str(m or "").strip()]
        model, figure = str(self.valves.choice_model or "").strip(), ""
        try:
            if not model:
                raise ValueError("⟦images.no_helper⟧")
            await status(f"⟦images.author_machine|model=model⟧")
            for n in range(len(messages), max(0, len(messages) - 6), -1):
                d = _reply_json(await self._ask_helper(model, _author_question(messages[:n]), request, user, metadata, 160, 60, 0))
                if not d:
                    raise ValueError("⟦images.answer_without_json⟧")
                figure = figure or str(d.get("figure") or "")
                if re.search(r"(?i)author|inventor|designer|maker", str(d.get("without") or "")):
                    return "", "", False
                author = _stated_author(d, messages[n - 1]) if str(d.get("role") or "author").startswith("author") else ""
                if author or d.get("same") is not True:
                    return author, figure, d.get("woman") is True
            return "", figure, False
        except Exception as error:
            print(f"⟦images.lettering_author_chat_model|type=type(error).__name__|error=str(error)[:200]⟧", flush=True)
            words, text = str(said or "").split(), " ".join(messages)
            return next((x for x in (_stated_author({"name": " ".join(words[i:])}, text) for i in range(len(words))) if x), ""), figure, False

    async def _machine_name(self, title, entries, user_text, request, user, metadata, status, tone=None) -> str:
        """il titolo col nome della macchina inventato dall'aiutante (choice_model); se non riesce, il titolo com'era."""
        model, (old, _, below) = str(self.valves.choice_model or "").strip(), str(title or "").partition("|")
        if not model:
            return title
        await status(f"⟦images.name_machine|model=model⟧")
        question = (f"Request of the user: {user_text[-600:]}\nParts of the machine: {', '.join(v[1] for v in entries[:12])}\n\n"
                   f"{(tone or _tone([]))[0]}\nInvent a short proper name for this machine, as on its brand plate: 2-5 words, in the language of the parts, like "
                   f"«{"⟦images.lightning_peeler_3000⟧" if tone and tone[1] else "⟦images.aurora_peeler_3000⟧"}». "
                   "Never «⟦!images.project⟧...», never just the object. Answer with the name only.")
        try:
            reply = await self._ask_helper(model, question, request, user, metadata, 40, 60, 0.9)
        except Exception as error:
            print(f"⟦images.lettering_machine_name_skipped|type=type(error).__name__|error=str(error)[:200]⟧", flush=True)
            return title
        name = " ".join(re.sub(r"[\"“”«»|*#]", "", (reply.strip().splitlines() or [""])[0]).split()).strip(" .:")
        if not name or len(name) > 60 or len(name.split()) > 7 or _generic_title(name, user_text):
            return title
        return f"{name} | {below.strip()}" if below.strip() else name

    async def _project_note(self, title, entries, plan, request, user, metadata, status, tone=None) -> dict:
        """{"captions", "sections", "asides"} dall'aiutante (choice_model), nella lingua delle etichette; prima della scena e da
        solo (niente modelli in parallelo: qui è tutto su CPU). Risposta corta, pochi secondi. {} se non risponde."""
        model = str(self.valves.choice_model or "").strip()
        if not model:
            return {}
        startup = time.monotonic()
        await status(f"⟦images.sections_notes_project|model=model⟧")
        extra = [x["what"] for x in (plan or {}).get("extras") or [] if x["what"]]
        text, other = _note_question(title, entries, extra, tone)
        try:
            reply = await self._ask_helper(model, text, request, user, metadata, 300, 90, 0.8)
        except Exception as error:
            print(f"⟦images.lettering_project_notes_skipped|type=type(error).__name__|error=str(error)[:200]⟧", flush=True)
            await status("⟦images.sections_notes_skipped_helper_did_not⟧")
            return {}
        await status(f"⟦images.sections_notes_ready|duration=_duration(time.monotonic() - startup)⟧")
        d = _reply_json(reply)
        clean = lambda x, n: " ".join(re.sub(r"[\"“”«»|*]", "", str(x)).split())[:n].strip()
        # con etichette non inglesi, una nota che E4B ha scritto comunque in inglese si scarta (meglio senza che in un'altra lingua)
        english = lambda x: other and len(str(x).split()) > 1 and not _not_english(str(x)) and bool(
            re.search(r"\b(?:the|and|for|with|may|of|to|your|is|are|be|not|only|this|warning|note|looks|rather|very|keep|use|do|don't|never|always)\b", str(x), re.I))
        sections = []
        for s in d.get("sections") or []:
            if isinstance(s, dict) and clean(s.get("name") or "", 40) and not english(s.get("name")):
                parts = [int(x) for x in s.get("parts") or [] if str(x).isdigit() and 1 <= int(x) <= len(entries)]
                # un nome fatto solo con le parole delle etichette non dice niente («Quadrante Severo Campane Rimorso»)
                words = re.findall(r"[^\W\d_]{4,}", clean(s["name"], 40).lower())
                if len(words) > 1 and set(words) <= set(re.findall(r"[^\W\d_]{4,}", " ".join(v[1] for v in entries).lower())):
                    continue
                sections.append({"name": clean(s["name"], 40), "parts": parts})
        return {"captions": [("" if english(x) else clean(x, 60)) for x in d.get("captions") or []][:len(extra)],
                "sections": sections[:3], "asides": [clean(x, 90) for x in d.get("asides") or [] if clean(x, 90) and not english(x)][:3]}

    def _project(self, messages, style: str, __user__):
        """Lo stile del progetto. Nell'ordine: le valvole 📐 Stile dei progetti e 🖌 Stile, l'ultimo messaggio, lo stile scritto dal modello di chat se è in un messaggio dell'utente di
        prima («rifallo più grande»), il normale a colori (la finestra). Il modello di chat non decide mai lo stile.
        "invent" se l'utente chiede uno stile inventato (_project_style)."""
        def find(text):
            t = self._flat(text)
            menu_style, shape = self._explicit(text)   # «stile fumetto francese» è lo stile del menu Image, non il nostro fumetto
            for key, p in _PROJECTS.items():
                for word in filter(None, p["words"].split(" ; ")):
                    for m in re.finditer(r"(?<![a-z0-9])" + word, t):
                        whole = (m.group(0) + t[m.end():].split(" ")[0]).strip()
                        if menu_style and f" {whole} " in f" {shape} " and len(shape.split()) > len(whole.split()):
                            continue
                        if not self._DENIED.search(t[: m.start()].strip()):
                            return key
            return ""

        pref = _user_valve(__user__, "project")
        if pref == _INVENT_PROJECT:
            return "invent", True
        for key, p in _PROJECTS.items():
            if p["name"] == pref:
                return key, True
        if self._preferred_style(__user__):   # lo applica _project_model
            return _NORMAL_PROJECT, False
        if self._wants_invention(self._last_message(messages)):
            return "invent", True
        key = find(self._last_message(messages))
        if not key and str(style or "").strip():
            asked = find(style)
            if asked and any(find(self._last_message([m])) == asked for m in messages or []):
                key = asked
        if key:
            return key, True
        return _NORMAL_PROJECT, False   # anche con uno stile del menu Image scritto nel messaggio: lo applica _project_model

    def _wants_invention(self, message) -> bool:
        t = self._flat(message)
        return any(not self._DENIED.search(t[: m.start()].strip()) for m in _INVENT.finditer(t))

    async def _project_style(self, key, title, entries, style, messages, request, user, metadata, event_call, event_emitter, chat_id, message_id):
        """la chiave di _PROJECTS da usare. Quella chiesta dall'utente; se no lo stile di prima (stesso messaggio, o «rifallo»);
        se no la finestra. "" = il disegno lo fa uno stile di Images: resta così."""
        if not key:
            return ""
        last, chat = self._last_message(messages), str(chat_id or "")
        flat = self._flat(last)
        before = _CHAT_STYLES.get(chat) if chat else None
        if before and before[1] not in _PROJECTS:
            before = None
        asked = self._project(messages, style, user)[1]
        if before and message_id and before[0] == str(message_id) and (not asked or key == "invent"):
            return before[1]   # seconda chiamata nello stesso turno
        redo = bool(before and _REDO.search(flat) and not _OTHER_STYLE.search(flat))
        if key == "invent":
            if redo and not self._wants_invention(last):   # inventa è la preferenza: «rifallo» tiene quello di prima
                key = before[1]
            else:
                key = await self._invent_style(last if self._wants_invention(last) else "", title, entries, request, user, metadata, event_emitter)
        elif not asked:
            key = before[1] if redo else await self._ask_project(before[1] if before else "", title, entries, request, user, metadata,
                                                                         event_call, event_emitter, last)
        if chat:
            _CHAT_STYLES.pop(chat, None)
            _CHAT_STYLES[chat] = (str(message_id or ""), key)
            while len(_CHAT_STYLES) > 200:
                _CHAT_STYLES.pop(next(iter(_CHAT_STYLES)))
        return key

    async def _suitable_projects(self, title, entries, message, request, user, metadata, status) -> list:
        """le 7 chiavi di _PROJECT_USES più adatte, dall'aiutante choice_model, la migliore per prima; [] se non risponde."""
        model = str(self.valves.choice_model or "").strip()
        if not model:
            return []
        await status(f"⟦images.choosing_suitable_styles|model=model⟧")
        question = ("Pick the drawing styles that suit this labelled project best: its subject, its period, its mood. Styles (key | name: look, in ⟦!common.language_in_english⟧):\n"
                   + "\n".join(f"{k} | {_PROJECTS[k]['name']}: {use}" for k, use in _PROJECT_USES.items())
                   + f"\n\nUser's request: «{str(message or '').strip()[:800]}»\nTitle: {str(title).replace('|', ',')[:120]}\nParts: {', '.join(v[1] for v in entries[:10])}\n\n"
                   'Seven different keys, best first, varied among them. Reply with JSON only: {"keys": ["...", "..."]}')
        try:
            d = _reply_json(await self._ask_helper(model, question, request, self._user(user), metadata, 160, float(self.valves.choice_time or 90)))
        except Exception as error:
            print(f"⟦images.lettering_suitable_styles_not_chosen|type=type(error).__name__⟧", flush=True)
            return []
        keys = [str(k).split("|")[0].strip().lower() for k in (d.get("keys") if isinstance(d.get("keys"), list) else [])]
        keys = [k for k in dict.fromkeys(keys) if k in _PROJECT_USES][:7]
        return keys if len(keys) >= 3 else []

    async def _ask_project(self, before, title, entries, request, user, metadata, event_call, event_emitter, message="") -> str:
        """la finestra «In che stile?». La prima voce è quella segnata come consigliata da Open WebUI."""
        if event_call is None:   # senza browser (chiamate dall'API)
            return _NORMAL_PROJECT
        status, _ = self._emitters(event_emitter)
        suitable = await self._suitable_projects(title, entries, message, request, user, metadata, status)   # le voci più adatte, non tutte e 32
        others = [k for k in (suitable or [_NORMAL_PROJECT] + list(_PROJECT_USES)) if k != before]
        keys = list(dict.fromkeys(([before] if before else []) + others + [_NORMAL_PROJECT])) + ["invent"]
        options = [{"label": "✨ Custom", "description": "⟦images.new_description_made_up_spot_dictate⟧"} if k == "invent" else
                   {"label": _PROJECTS[k]["name"], "description": _PROJECT_USES.get(k, "⟦images.invented_earlier_chat⟧")} for k in keys]
        await status("⟦images.choose_style_project_window_stays_open⟧")
        try:
            reply = await self._window(event_call, [{
                "id": "style", "header": "✍️ Project style", "question": "Which style should I draw it in? Custom invents a new "
                "one; under «Other» you can name another style or describe it in your own words. (To skip this question, name a style in your message.)",
                "options": options, "allow_other": True}])
        except Exception as error:   # nessuna risposta: il disegno si fa lo stesso
            print(f"⟦images.lettering_style_window_without_answer|type=type(error).__name__⟧", flush=True)
            return _NORMAL_PROJECT
        if not isinstance(reply, dict) or reply.get("error"):
            return _NORMAL_PROJECT
        if reply.get("status") == "cancelled":   # la finestra scaduta la riapre _window, qui è solo Annulla
            raise _Cancelled("⟦images.style_choice_cancelled⟧")
        a = (reply.get("answers") or {}).get("style") or {}
        choice = ""
        if a.get("type") == "option":
            i = a.get("option_index")
            choice = (keys[i] if isinstance(i, int) and 0 <= i < len(keys) else
                      next((k for k, o in zip(keys, options) if o["label"] == a.get("label")), ""))
        words = str(a.get("text") or "").strip()
        if words and not choice:
            t = self._flat(words)
            choice = next((k for k, p in _PROJECTS.items() if self._flat(p["name"]) == t), "")
            if not choice:   # «brevetto», «steampunk»: il nome breve di uno stile che non era fra le voci
                key, said = self._project([{"role": "user", "content": words}], "", None)
                choice = key if said and key in _PROJECTS and len(t.split()) <= 4 else ""
        if not choice and not words:
            raise _Cancelled("⟦images.no_style_chosen⟧")
        return choice if choice and choice != "invent" else await self._invent_style(words, title, entries, request, user, metadata, event_emitter)

    def _style_tag(self, style, alias) -> tuple:
        """(nome, descrizione, tag di lettering.json) dello stile del menu Image che ha fatto la scena."""
        conf = _config_lettering(self.valves.font_folder)
        name = style[0] if style else (self._label(alias) if _is_style(alias) else "")
        flat = self._flat(name)
        descr = " ".join(str((style[3] if style else "") or (self._prompt_for(alias) if name else "")).split())
        entries = {self._flat(k): x for k, x in (conf.get("styles") or {}).items()}
        inside = [k for k in entries if flat and f" {k} " in f" {flat} "]
        return re.sub(r"^[^\w]+", "", name), descr, entries.get(flat) or (entries[max(inside, key=len)] if inside else [])

    @staticmethod
    def _technique(name: str, descr: str) -> str:
        """la prima frase della descrizione dello stile («Flemish Renaissance oil painting on panel…»), o il nome: per il titolo."""
        start = re.split(r"[:;.]", str(descr or ""))[0].strip(" ,")
        if not 3 <= len(start.split()) <= 26 or re.search(r"[@_<>]", start) or _not_english(start):
            return re.sub(r"[\"“”«»]", "", str(name or "")).strip()
        return start[0].lower() + start[1:] if start[1:2].islower() and start.split()[0] in ("Traditional", "Vintage", "Classic", "Old", "Modern") else start

    async def _dress(self, style, alias, key, title, look, request, user, metadata, status) -> dict:
        """caratteri e modo di fare il titolo, diversi ogni volta ma nello stile. I tag di lettering.json danno i candidati (caratteri, lettere e
        ornamenti dei titoli), se ne estraggono alcuni e l'aiutante sceglie i caratteri e inventa letters e ornamento da quegli spunti. Se non risponde,
        si estrae fra gli stessi candidati. chiave = uno stile di Lettering; "" = uno del menu Image, che prende anche freccia e riquadro dal più vicino.
        {} = senza lettering.json: stile e caratteri predefiniti."""
        import random

        conf = _config_lettering(self.valves.font_folder)
        if not conf.get("fonts"):
            return {}
        if key:
            st = _PROJECTS[key]
            name, descr, tag, own = st["name"], st["scene"], st.get("tag") or [], [x.partition(":")[0] for x in st["fonts"]]
            near, dress = key, {}
        else:
            name, descr, tag = self._style_tag(style, alias)
            tag, own = tag or ["contemporaneo", "pulito"], ["", "", ""]
            near = max(_PROJECT_USES, key=lambda k: _similar(conf, _PROJECTS[k]["tag"], tag))
            dress = {"arrow": _PROJECTS[near]["arrow"], "box": _PROJECTS[near]["box"], "technique": self._technique(name, descr)}
            if "oriente" in tag:   # nessuno stile dei progetti è orientale: frecce e riquadri a pennino, come le stampe
                dress.update(arrow="penna", box="sottile")
        letters, ornaments, background = _TITLES.get(near) or _TITLES[""]
        ideas = _title_modes(conf, tag, near if key else "") or [(letters, o) for o in ornaments]
        uses = (("title_font", "title", own[0]), ("label_font", "labels", own[1]), ("text_font", "text", own[2]))
        candidates = {field: _candidates(conf, tag, use, own_one) for field, use, own_one in uses}
        shape = _title_shape(conf, tag) if key != "blueprint" else ""
        dress.update(tag=tag, letters=(letters if key else ideas[0][0]) + (f", {shape}" if shape else ""), decorations=[random.choice(ideas)[1]])
        model, d, startup = str(self.valves.choice_model or "").strip(), {}, time.monotonic()
        if model:
            await status(f"⟦images.fonts_title_style|name=name or "⟦images.scene⟧"|model=model⟧")
            list_ = lambda field: "; ".join(f"{f} ({', '.join(conf['fonts'][f]['tag'])})" for f in candidates[field])
            dark = "dark" in background or "deep" in background
            try:
                d = _reply_json(await self._ask_helper(
                    model, "You are the art director of an illustrated plate. Choose typefaces and invent the title lettering so that they truly belong to "
                    f"the style of the picture, but with a fresh combination each time.\nStyle: {name}. {descr[:420]}\nStyle tags (Italian): {', '.join(tag)}\n"
                    + (f"Letters typical of this style: {letters}. Keep their technique and their colors, vary the shape.\n" if key else "")
                    + (f"This time the letters are {shape}: say it in \"letters\".\n" if shape else "")
                    + f"Subject, only for the mood: {str(title).replace('|', ',')[:120]}\n\nEach font has its tags in brackets, in random order.\n"
                    f"Title fonts: {list_('title_font')}\nLabel fonts: {list_('label_font')}\nText fonts: {list_('text_font')}\n\n"
                    "Ideas for the title, to pick from, mix or transform:\n" + "\n".join(f"- {x}; {y}" for x, y in ideas) + "\n"
                    + '\nReply with JSON only: {"title_font": "", "label_font": "", "text_font": "", "letters": "10 to 18 words IN ENGLISH: shape and material of the '
                    "big title letters, made with the technique of this style and period, with "
                    + ("the colors named above" if key else "two or three named strong colors from it")
                    + (", bright enough for a very dark background" if key and dark else ", never pale") + "; only the letters, no background" + '", "ornament": "8 to 16 words IN ENGLISH, a noun phrase like the ideas above: one frame, sign, '
                    'scene or ornament around the title that belongs to this style and period"}\nNo artist names, no quoted words, do not repeat the title.',
                    request, self._user(user), metadata, 220, 60, 0.9))
            except Exception as error:
                print(f"⟦images.lettering_fonts_drawn_among_matching_ones|type=type(error).__name__|error=str(error)[:200]⟧", flush=True)
        if _asked_font(conf, look):
            dress["fonts"] = _three_fonts(conf, tag, look)
        else:
            dress["fonts"] = tuple(_with_weight(conf, d.get(field) if d.get(field) in candidates[field] else candidates[field][0], use) for field, use, _ in uses)
        clean = lambda x: re.sub(r"[\"“”«»|]", "", " ".join(str(d.get(x) or "").split())).strip(" .")
        if key != "blueprint" and 5 <= len(clean("letters").split()) <= 34 and not _not_english(clean("letters")):   # blueprint: solo linee bianche
            dress["letters"] = clean("letters")
        if 4 <= len(clean("ornament").split()) <= 30 and not _not_english(clean("ornament")):
            dress["decorations"] = [_with_ornament(re.sub(r"(?i)^(?:with |(?:framed |the )?composition (?:(?:incorporating|featuring|with) )?|(?:the )?title (?:is )?\w+ (?=on|in|with|by|between|within|under|above|inside)|set (?=in|within|on))+", "", clean("ornament")))]
        await status(f"⟦images.fonts|duration=_duration(time.monotonic() - startup)⟧" + ", ".join(dict.fromkeys(x.partition(':')[0].replace('-Regular', '').replace('-VF', '') for x in dress["fonts"])))
        return dress

    async def _invent_style(self, words, title, entries, request, user, metadata, event_emitter) -> str:
        """uno stile nuovo scritto dall'aiutante e aggiunto a _PROJECTS; parole = come lo vuole l'utente ("" = libero). Se non
        riesce due volte, la tavola a colori."""
        import random

        status, _ = self._emitters(event_emitter)
        await status("⟦images.inventing_style⟧")
        basi, conf = [k for k in _PROJECT_USES], _config_lettering(self.valves.font_folder)
        for _ in range(2):
            hints = random.sample([x for x in _HINTS if x not in _INVENTED_HINTS], 2)
            away = (f"The user describes it like this (any language, ignore what is not about the look): «{str(words).strip()[:400]}». Follow it."
                   if words else f"Start from this pair of techniques and make something coherent of them: {hints[0]}; {hints[1]}.")
            try:
                text = await self._ask_helper(
                    str(self.valves.choice_model or self.valves.check_model or ""),
                    f"Invent an original illustration style for a picture of a machine or project. {away}\nReply with JSON only:\n"
                    '{"name": "2 to 4 words in ⟦!common.language_in_english⟧, catchy", "look": "30 to 45 words IN ENGLISH: technique, materials, outlines, shading and '
                    'three or four named colors", "letters": "8 to 14 words IN ENGLISH: how big title letters look in the same technique and colors", '
                    '"tags": ["4 or 5 words copied from the tag list, for period, technique and mood"], "closest": "one key from the list"}\n'
                    "Describe only the look: no objects, no subject, no text or labels, no background.\nTag list (Italian): " + ", ".join(conf.get("weight") or []) + "\nKeys for closest:\n"
                    + "\n".join(f"{k}: {_PROJECTS[k]['scene'].split(':')[0]}" for k in basi)
                    + f"\n\nSubject, only to fit the mood: {str(title).replace('|', ',')[:160]}", request, self._user(user), metadata, 300, 120, 0.9)
            except Exception as error:
                print(f"⟦images.lettering_style_not_invented|type=type(error).__name__|error=str(error)[:200]⟧", flush=True)
                continue
            d = _reply_json(text)
            clean = lambda x: " ".join(re.sub(r"[\"“”«»|]", "", str(d.get(x) or "")).split())
            name, look, letters = clean("name")[:40].strip(" ."), clean("look").strip(" ."), clean("letters").strip(" .")
            if not name or not 12 <= len(look.split()) <= 80 or _not_english(look):
                continue
            base = d.get("closest") if d.get("closest") in basi else _NORMAL_PROJECT
            background, key = _TITLES[base][2], "inventato " + self._flat(name)
            _PROJECTS[key] = {**_PROJECTS[base], "name": name, "scene": f"{look}. Background: {background}.",
                                 "words": re.escape(self._flat(name)) if len(self._flat(name).split()) > 1 else ""}
            _TITLES[key] = (letters if 4 <= len(letters.split()) <= 30 and not _not_english(letters) else _TITLES[base][0], _TITLES[""][1], background)
            tag = [x for x in dict.fromkeys(str(y).strip().lower() for y in (d.get("tags") if isinstance(d.get("tags"), list) else [])) if x in (conf.get("weight") or {})][:5]
            if len(tag) >= 2:   # caratteri per tag, non più quelli dello stile più vicino
                _PROJECTS[key].update(tag=tag, fonts=_three_fonts(conf, tag))
            if key in _INVENTED:
                _INVENTED.remove(key)
            _INVENTED.append(key)
            while len(_INVENTED) > 20:
                old = _INVENTED.pop(0)
                _PROJECTS.pop(old, None), _TITLES.pop(old, None)
            if not words:
                _INVENTED_HINTS.extend(hints)
                del _INVENTED_HINTS[:-24]
            await status(f"⟦images.style_invented|name=name|look=look⟧")
            return key
        await status("⟦images.style_not_invented_using_colored_technical⟧")
        return _NORMAL_PROJECT

    async def _project_model(self, model, style, messages, __user__, event_call, event_emitter, chat_id, message_id, metadata, request):
        """(alias, stile di Images o None, nota, chiave del progetto o "" se il disegno lo fa uno stile di Images). Senza
        modello né stile nominati si va diretti: project_model e stile «progetto» (che poi _project_style chiede)."""
        last = self._last_message(messages)
        key, asked = self._project(messages, style, __user__)
        menu = self._asked_model(metadata)
        of_menu = self._message_style(last, style)
        without = {**__user__, "valves": {}} if isinstance(__user__, dict) else None   # che cosa direbbe il messaggio senza le valvole
        lettering, said = self._project(messages, style, without)
        valve = _user_valve(__user__, "project") if asked else (self._preferred_style(__user__) or [""])[0]
        valve = valve if not asked or valve in {p["name"] for p in _PROJECTS.values()} | {_INVENT_PROJECT} else ""
        other = _PROJECTS[lettering]["name"] if said and lettering in _PROJECTS else (of_menu or [""])[0]
        if valve and other and (asked or said) and self._flat(valve) != self._flat(other):   # se no lo dice _choose_model
            status, _ = self._emitters(event_emitter)
            await status(f"⟦images.style_chosen_valves_applies_not_message|valve=valve|other=other⟧")
        if menu and (asked or not (of_menu or self._preferred_style(__user__))):
            return menu, None, "", "" if _is_style(menu) else key
        named, _ = await self._named(model, last)
        if asked and named:
            alias = named[0] if len(named) == 1 else await self._ask_model(
                event_call, event_emitter, "Your message fits more than one image model. Which one?", named, "🎨 Image model")
            alias = await self._flux_or_fibo(__user__, alias)   # la preferenza 🎀 su Fibo vince su «con FLUX»
            return alias, None, f"⟦images.model_requested_message|label=self._label(alias)⟧", "" if _is_style(alias) else key
        if not asked and (menu or named or of_menu or self._explicit(last)[1] or self._preferred_style(__user__)):
            alias, final_style, note = await self._choose(model, style, last, __user__, event_call, event_emitter, chat_id, message_id,
                                                    metadata, request)
            if alias is None:   # solo il nome dello stile: la sua voce del menu
                final_style = self._style_by_name(final_style)
                alias, final_style = final_style[1], None
            return alias, final_style, note, "" if final_style or _is_style(alias) else key
        return await self._lettering_alias(self.valves.project_model), None, "", key

    async def _captions(self, title, prompt, labels, note_box, image_url, size, style, model, __request__, __user__,
                          __event_emitter__, __event_call__, __chat_id__, __message_id__, __metadata__, __messages__, simple=False, look="") -> str:
        """image_with_text con labels: scena senza scritte, parti trovate dall'aiutante, poi etichette con spiegazione, frecce, nota e
        titolo nei margini con lo stile del progetto."""
        v = self.valves
        status, show_file = self._emitters(__event_emitter__)
        start = time.monotonic()
        entries = [(" ".join(str(x[0]).replace("_", " ").split()), *x[1:]) for x in _caption_lines(labels)]   # «scent_sprayer»
        double = _duplicates(entries)   # le etichette ripetute si tolgono qui, senza richiamare il modello di chat
        if double and len(entries) - len(double) >= 2:
            entries = [x for i, x in enumerate(entries) if i not in double]
        # tutti i difetti in un rimando solo: a uno a uno, al terzo giro il modello di chat ha
        # scritto la chiamata come testo in chat e il disegno non è partito, dopo 10 minuti
        user_messages = [self._last_message([m]) for m in __messages__ or [] if (m or {}).get("role") == "user"]
        user_text = " ".join(user_messages)
        tone = _tone(user_messages)
        if note_box and not _wants_box(user_messages[-1] if user_messages else ""):
            note_box = ""
        project = bool(_ASKS_PROJECT.search(user_text))
        foreign = bool(str(prompt or "").strip() and _not_english(prompt))
        flaws = _caption_flaws(entries, "" if foreign else prompt)
        # nei progetti il titolo è il nome della macchina, il sottotitolo l'autore nominato dall'utente
        name, _, said = (x.strip() for x in str(title or "").partition("|"))
        author, figure, woman = await self._project_author(
            user_messages, said, __request__, self._user(__user__), __metadata__, status) if project else ("", "", False)
        if project:
            title = f"{name} | {author}" if author else name
            if author and said and said != author:   # lo stesso autore nelle etichette e nella nota
                entries = [(x[0], *(str(y).replace(said, author) for y in x[1:])) for x in entries]
                note_box = str(note_box or "").replace(said, author)
        without_name = project and _generic_title(title, user_text)
        postponed = bool(__message_id__) and str(__message_id__) in _POSTPONED
        if (foreign or flaws) and not postponed:   # il nome che manca lo inventa l'aiutante, più sotto
            if __message_id__:
                _POSTPONED[:] = _POSTPONED[-50:] + [str(__message_id__)]
            errors, how, what = [], [], []
            if foreign:
                what.append("⟦images.scene_english⟧"); errors.append("the prompt is not in English")
                how.append("prompt: translate it into English yourself (labels, note and text stay in the user's language).")
            if flaws:
                what.append("⟦images.labels_2⟧"); errors.append(f"labels are not in the right form ({flaws})")
                how.append("labels: the same number of lines as before (2-20), each one "
                "'english part | name | explanation' (or 'english part | name |' for a short one), for example 'hand crank | ⟦!images.starting_crank_turned_hand_sets_gears⟧.' The part is a real object anyone recognizes, in English (funnel, gear, piston), never an "
                "invented device; name (2-5 words) and explanation (10-20 words) in the user's language. prompt describes those same parts in English, each with its place, shape and colour, without the words labels or text.")
            if without_name:
                what.append("⟦images.name_machine_2⟧"); errors.append("text must be the machine's own name")
                how.append("text: the user gave no name, so invent a short proper name for this machine (2-5 words, in the user's language and tone, "
                "e.g. «⟦!images.aurora_peeler_3000⟧»), never «⟦!images.project⟧...» nor just the object. After | only an inventor the "
                "user named, otherwise nothing.")
            await status(f"⟦images.revised_i_ask_model_once|join=', '.join(what)⟧", finished=True)
            return json.dumps({
                "error": "; ".join(errors) + ": nothing was made.",
                "instructions": "Call image_with_text again now with a real tool call, without asking or telling the user, with the other arguments unchanged. " + " ".join(how),
            }, ensure_ascii=False)
        if without_name:   # il nome che manca lo inventa l'aiutante, in pochi secondi
            title = await self._machine_name(title, entries, user_text, __request__, self._user(__user__), __metadata__, status, tone)
        note, scene_alias, added, dress = [], "", {}, {}
        # impaginazione libera: composizione della scena scelta qui; le note dell'aiutante prima della scena, mai insieme
        # a un altro modello (solo CPU: due modelli insieme si rallentano a vicenda)
        free = str(v.layout or "libera").strip().lower() != "margini"
        if str(prompt or "").strip():   # lo stile lo mette lo strumento
            prompt = self._scene(str(prompt), __messages__, True)
        plan = _project_plan(entries, _inventor_figure(author, figure, woman, prompt), _title_place(user_messages),
                                _asked_detail(user_messages[-1] if user_messages else "", entries)) if free and str(prompt or "").strip() else {}
        try:
            user = self._user(__user__)
            if str(prompt or "").strip():
                try:
                    alias, final_style, final_note, key = await self._project_model(
                        model, style, __messages__, __user__, __event_call__, __event_emitter__, __chat_id__, __message_id__, __metadata__,
                        __request__)
                    key = await self._project_style(key, title, entries, style, __messages__, __request__, __user__, __metadata__,
                                                        __event_call__, __event_emitter__, __chat_id__, __message_id__)
                except _Cancelled as error:
                    await status(f"⟦images.image_not_created|error=error⟧", finished=True)
                    return json.dumps({"status": "cancelled", "message": f"No image was made: {error}. Tell the user in one short "
                                       "sentence, in their language; do not call again unless they ask."}, ensure_ascii=False)
                if key:
                    await status(f"⟦images.project_style|projects=_PROJECTS[key]['name']|label=self._label(alias)⟧")
                dress = await self._dress(final_style, alias, key, title, look, __request__, __user__, __metadata__, status)
                if free and entries:
                    added = await self._project_note(title, entries, plan, __request__, user, __metadata__, status, tone)
                collection = {}
                reply = await self._create(
                    False, _project_prompt(prompt, entries, key, plan), size, None, __request__, __user__, __event_emitter__, __chat_id__,
                    __message_id__, __metadata__, size, size, "", None, alias, final_note, final_style, collect=collection, title="⟦images.scene_2⟧",
                )
                if "png" not in collection:
                    return reply
                scene = await asyncio.to_thread(_open_image, collection["png"])
                scene_alias = collection["alias"]
                if collection.get("nota"):
                    note.append(collection["nota"])
            else:
                key = self._project(__messages__, style, __user__)[0]   # disegno già in chat: si chiede solo se c'è da inventare
                if key == "invent":
                    key = await self._project_style(key, title, entries, style, __messages__, __request__, __user__, __metadata__,
                                                        __event_call__, __event_emitter__, __chat_id__, __message_id__)
                sources, image_note = await self._source_images(
                    [image_url] if str(image_url or "").strip() else [], __request__, user, __metadata__, __chat_id__,
                    __message_id__, 1, "⟦images.label⟧",
                )
                scene, dress = sources[0], await self._dress(None, "", key, title, look, __request__, __user__, __metadata__, status)
                if image_note:
                    note.append(image_note)
                if free and entries:
                    added = await self._project_note(title, entries, plan, __request__, user, __metadata__, status, tone)
            extra = [x["what"] for x in plan.get("extras") or [] if x["what"]]   # vuoto = l'inventore, senza etichetta
            boxes = await self._find_parts(scene, entries, __request__, user, __metadata__, status, extra) if entries else {}
            drawn, as_title = None, ""
            if title and not simple and str(v.title_model or "").strip():
                drawn, as_title = await self._drawn_title(title, entries, key, self._last_message(__messages__), status, __request__, __user__,
                                                                      __event_emitter__, __metadata__, dress, await asyncio.to_thread(_dark_border, scene))
            final_job = None
            if free:
                # i disegnini in più trovati e con la loro didascalia diventano etichette senza spiegazione
                all_, box = list(entries), {i: r for i, r in boxes.items() if i <= len(entries)}
                for k, caption in enumerate(added.get("captions") or []):
                    if caption and (len(entries) + k + 1) in boxes and len(all_) < 20:   # al massimo 20 in tutto
                        all_.append((extra[k], caption, ""))
                        box[len(all_)] = boxes[len(entries) + k + 1]
                complete_plan = {**plan, "sections": added.get("sections") or [], "asides": added.get("asides") or []}
                try:
                    final_job, indicate = await asyncio.to_thread(
                        _compose_free, scene, all_, box, key, title, str(note_box or ""), v.font_folder, complete_plan, drawn, None, dress)
                except Exception as error:
                    print(f"⟦images.lettering_free_layout_failed|type=type(error).__name__|error=str(error)[:300]⟧", flush=True)
                    final_job = None
                if final_job is None:
                    note.append("free layout found no room, labels in the side margins")
            if final_job is None:
                points = {i: ((r[0] + r[2]) / 2, (r[1] + r[3]) / 2) for i, r in boxes.items() if i <= len(entries)}
                final_job, indicate = await asyncio.to_thread(
                    _compose_project, scene, entries, points, key, title, str(note_box or ""), v.font_folder,
                    float(v.caption_margin or 0), drawn, dress)
                free = False
            png, width, height = await asyncio.to_thread(_png, final_job)
            body = {"prompt": f"{str(prompt or '').strip()} | title: \"{title}\" | labels: {len(entries)}".strip(" |"),
                     "width": width, "height": height}
            images, files = await self._save(__request__, user, png, body, scene_alias or "lettering", __chat_id__, __message_id__)
            await show_file(files)
            total = time.monotonic() - start
            name = _PROJECTS[key]["name"] if key else "⟦images.images_style⟧"
            without = len(entries) - sum(1 for i in boxes if i <= len(entries))
            await status(f"⟦images.project_ready|duration=_duration(total)⟧"
                        + (f"⟦images.scene_3|label=self._label(scene_alias)⟧" + " · " if scene_alias else "") + (f"{as_title} · " if as_title else "")
                        + f"{name} · " + ("⟦images.free_layout⟧" if free else "⟦images.labels_margins⟧") + " · " + f"⟦images.labels|entries=len(entries)⟧"
                        + (f"⟦images.without_arrow_part_not_found_drawing|without=without⟧" if without else "") + _valve_line(), finished=True)
            return json.dumps({
                "status": "success",
                "message": "The labelled image is already visible in chat, with every label and explanation" + (" and the note" if note_box else "") + " written in it. Request "
                "complete: do not call again unless the user asks. Reply with ONE short sentence: do not repeat or add explanations, no "
                "lists, no links or markdown images.",
                "images": images,
                **({"title": str(title).partition("|")[0].strip()} if str(title or "").strip() else {}),
                **({"author": author + " (write it exactly like this if you name them)"} if author else {}),
                "style": name,
                "size": f"{width}x{height}",
                **({"draft": _DRAFT_NOTE} if _DRAFT.get() else {}), **_valve_note(),
                **({"notes": "; ".join(note) + ". Tell the user briefly."} if note else {}),
                "times_seconds": {"total": round(total, 1)},
            }, ensure_ascii=False)
        except ImageError as error:
            message = str(error)
        except asyncio.CancelledError:
            await status(f"⟦images.project_stopped_after|duration=_duration(time.monotonic() - start)⟧", finished=True)
            raise
        except Exception as error:
            message = f"⟦images.unexpected_error|type=type(error).__name__|error=error⟧"
        await status(f"⟦images.project_not_made|message=message⟧", finished=True)
        return json.dumps({"error": message, "instructions": "Tell the user in their language; do not retry on your own."}, ensure_ascii=False)

    async def _title_idea(self, title, message, parts, request, user, metadata, technique: str = "", playful: bool = True) -> str:
        """l'aspetto del titolo inventato dall'aiutante (non dal modello di chat), in inglese; "" se non risponde."""
        try:
            text = await self._ask_helper(
                self.valves.choice_model,
                ("Invent an original, playful look for the lettering of an illustrated title. Say what the letters are made of and what small "
                 "funny thing happens above, below or at the ends of them, never in front of a letter, tied to this subject." if playful else
                 "Design the ornament of an illustrated title the way a master of that tradition would really have done it: which small scene, figures or "
                 "ornaments of that period surround the big letters, tied to this subject. No jokes, no toys, no gnomes, no "
                 "cartoon characters, nothing modern.") + " One sentence IN ENGLISH, 20 to 30 words. Do not name colors, "
                "art styles or a background, do not quote or repeat the title."
                + (f" It must belong to the world of letters like these: {technique}." if technique else "") + "\n\n"
                f"Title: {title}\nUser's request: {str(message or '').strip()[:600]}\nObjects in the picture: {', '.join(parts[:8])}",
                request, self._user(user), metadata, 90, 20, 0.9)
        except Exception as error:
            print(f"⟦images.lettering_title_idea_skipped|type=type(error).__name__|error=str(error)[:200]⟧", flush=True)
            return ""
        return " ".join(text.split())

    async def _drawn_title(self, title, entries, key, message, status, __request__, __user__, __event_emitter__, __metadata__,
                               dress=None, dark=False):
        """(titolo disegnato senza fondo o None, parole per la riga finale). L'aiutante (check_model) lo rilegge: se è
        sbagliato, o il disegno non riesce, si rifà una volta sola e vale la versione letta meglio; None = carattere. L'autore è nel
        disegno solo la prima volta e se è corto: nel rifacimento lo scrive il programma, e non può uscire storpiato."""
        import os

        name, _, below = (x.strip() for x in str(title).partition("|"))
        models = [x.strip() for x in str(self.valves.title_model or "").split(",") if x.strip()]
        if not name or not models:
            return None, ""
        parts, user = [x[0] for x in entries], self._user(__user__)
        tag = ((dress or {}) if not key else _PROJECTS[key]).get("tag")
        manner, idea = _different("manner", _title_manners(tag)), ""
        if manner == "idea":
            idea = await self._title_idea(name, message, parts, __request__, __user__, __metadata__,
                                           " · ".join(x for x in ((dress or {}).get("technique"), (dress or {}).get("letters")) if x) or _TITLES[key][0],
                                           _playful(tag) or (not tag and _tone([message])[1]))   # senza tag è giocoso solo se lo chiede l'utente
        versions = []   # (somiglianza, ritaglio, immagine, alias)
        file, _, weight = ((dress or {}).get("fonts") or _PROJECTS[key or _NORMAL_PROJECT]["fonts"])[2].partition(":")
        path = os.path.join(str(self.valves.font_folder or ""), file + ".ttf")
        if not os.path.isfile(path):
            path, weight = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", ""
        for i in range(2):
            drawn = below if i == 0 and len(below) <= 40 else ""
            wait = f"{name} {drawn}".strip()
            alias = await self._lettering_alias(models[min(i, len(models) - 1)])
            collection = {}
            await self._create(
                False, _title_prompt(key, name, drawn, parts, idea=idea, manner=manner, dress=dress, dark=dark), "1280x400" if len(name) > 34 else "1280x320", None,
                __request__, __user__, __event_emitter__, None, None, __metadata__, choice=alias, collect=collection,
                title="⟦images.title⟧" if i == 0 else "⟦images.title_again⟧")
            crop = None
            if "png" in collection:
                im = await asyncio.to_thread(_open_image, collection["png"])
                crop = await asyncio.to_thread(_crop_title, im)
                if crop is None:   # riempie tutto: va bene se è una targa con la cornice, o se è già il secondo tentativo
                    plate, frame = await asyncio.to_thread(_title_plate, im)
                    crop = plate if frame or i else None
            if crop is None:
                await status("⟦images.title_failed⟧" + ("⟦images.redoing⟧" if i == 0 else ""))
                continue
            right, was_read = await self._check_lettering(im, wait, __request__, user, __metadata__, status)
            if right is False and drawn and _lettering_right(name, was_read)[0] and _small_line_right(drawn, was_read):
                right = True   # il titolo è giusto; la riga piccola con l'inventore la rilegge male anche quando è giusta
                await status("⟦images.title_right_line_name_small_read⟧")
            if below and not drawn:
                crop = await asyncio.to_thread(_with_author, crop, below, path, int(weight) if weight.isdigit() else None, bool(dark))
            if right is None or right:   # giusto, o nessuno può controllare: va bene questo
                return crop, f"⟦images.title_2|label=self._label(alias)⟧" + ("⟦images.redone⟧" if i else "")
            # un autore disegnato male pesa più di una lettera sbagliata nel titolo
            versions.append((_lettering_right(name, was_read)[1] - (0.5 if drawn and not _small_line_right(drawn, was_read) else 0), crop, im, alias))
        if not versions:
            await status("⟦images.title_failed_using_font⟧")
            return None, "⟦images.title_font⟧"
        choice = 0
        if len(versions) == 2:
            a, b = versions[0][0], versions[1][0]
            choice = (1 if b > a else 0) if a != b else await self._best_title(versions, name, __request__, user, __metadata__)
        return versions[choice][1], f"⟦images.title_checked|label=self._label(versions[choice][3])⟧"

    async def _lettering_look(self, scene, light: bool, request, user, metadata) -> str:
        """come deve essere la scritta, deciso dall'aiutante che guarda la scena; "" se non risponde."""
        output = io.BytesIO()
        im = scene.convert("RGB")
        im.thumbnail((640, 640))
        im.save(output, format="PNG")
        try:
            text = await self._ask_helper(
                self.valves.check_model,
                [{"type": "image_url", "image_url": {"url": "data:image/png;base64," + base64.b64encode(output.getvalue()).decode("ascii")}},
                 {"type": "text", "text": "Words will be added to this picture. Say how their letters should look so that they belong to it: letter shape, "
                                          f"one or two {'dark or saturated' if light else 'light or bright'} colors taken from the picture, outline or shadow, technique. "
                                          "One phrase IN ENGLISH, 10 to 20 words, only about the letters: no objects, no background, no quoted words."}],
                request, self._user(user), metadata, 70, 30)
        except Exception as error:
            print(f"⟦images.lettering_look_lettering_skipped|type=type(error).__name__|error=str(error)[:200]⟧", flush=True)
            return ""
        text = re.sub(r"[“”«»\"']", "", " ".join(text.split()))[:260].strip(" .")
        return "" if _not_english(text) else text

    async def _resting_lettering(self, scene, final_lettering, placement, lettering, method, status, __request__, __user__, __event_emitter__, __metadata__):
        """(immagine o None, testo letto, modello, giusta, tentativi). La scritta disegnata a parte da title_model su fondo unito,
        riletta, ritagliata e appoggiata sulla scena; due tentativi, poi None = carattere tipografico (con method "ai" la migliore)."""
        import numpy as np

        models = [x.strip() for x in str(self.valves.title_model or "").split(",") if x.strip()]
        if not models:
            return None, "", "", None, 0
        key, user = _simple_position(placement) or "top", self._user(__user__)
        w, h = scene.size
        x0, y0, x1, y1 = _LETTERING_BOXES[key]
        zone = np.asarray(scene.convert("L").crop((int(x0 * w), int(y0 * h), int(x1 * w), int(y1 * h))))
        light = float(np.median(zone)) > 120
        look = " ".join(str(lettering or "").split()) or await self._lettering_look(scene, light, __request__, __user__, __metadata__)
        text = " ".join(str(final_lettering).replace('"', "'").split())
        sideways = key in ("left", "right")
        lines = ("stacked on short lines, centered" if sideways and " " in text else "on two lines" if len(text) > 26 else "on one line")
        size = "768x640" if sideways else "1280x448" if len(text) > 26 else "1280x320"
        prompt = (f"Lettering design: {look or 'bold, well-designed display letters'}. The large text {lines} reads exactly \"{text}\". Every letter and "
                  f"accent is correct and easy to read. Complete and centered, with empty space on every side, isolated on a plain flat "
                  f"{'white' if light else 'very dark navy'} background. Only the letters: no frame, no objects, no other words.")
        versions = []   # (somiglianza, ritaglio, letta, alias)
        for i in range(2):
            alias = await self._lettering_alias(models[min(i, len(models) - 1)])
            collection = {}
            await self._create(False, prompt, size, None, __request__, __user__, __event_emitter__, None, None, __metadata__, choice=alias,
                             collect=collection, title="⟦images.lettering_3⟧" if i == 0 else "⟦images.lettering_again⟧")
            crop = None
            if "png" in collection:
                im = await asyncio.to_thread(_open_image, collection["png"])
                crop = await asyncio.to_thread(_crop_title, im)
            if crop is None:
                await status("⟦images.lettering_failed⟧" + ("⟦images.redoing_2⟧" if i == 0 else ""))
                continue
            right, was_read = await self._check_lettering(im, text, __request__, user, __metadata__, status)
            if right is None or right:
                return await asyncio.to_thread(_place_lettering, scene, crop, placement), was_read, alias, right, i + 1
            versions.append((_lettering_right(text, was_read)[1], crop, was_read, alias))
        if not versions or method != "ai":
            return None, "", "", None, 2
        _, crop, was_read, alias = max(versions, key=lambda x: x[0])
        return await asyncio.to_thread(_place_lettering, scene, crop, placement), was_read, alias, False, 2

    async def _best_title(self, versions, wait, request, user, metadata) -> int:
        """0 o 1, la versione del titolo che l'aiutante preferisce guardandole (solo a pari lettura); 0 se non risponde."""
        def attachment(im):
            output = io.BytesIO()
            im.convert("RGB").save(output, format="PNG")
            return {"type": "image_url", "image_url": {"url": "data:image/png;base64," + base64.b64encode(output.getvalue()).decode("ascii")}}
        try:
            text = await self._ask_helper(
                self.valves.check_model,
                [{"type": "text", "text": "Image 1:"}, attachment(versions[0][2]), {"type": "text", "text": "Image 2:"}, attachment(versions[1][2]),
                 {"type": "text", "text": f'Both images are meant to show exactly this title: "{wait}". Which one spells it better and is more '
                                          "beautiful? Reply with the number only: 1 or 2."}], request, user, metadata, 8, 60)
        except Exception as error:
            print(f"⟦images.lettering_title_choice_skipped|type=type(error).__name__|error=str(error)[:200]⟧", flush=True)
            return 0
        return 1 if text.strip()[:1] == "2" else 0

    async def _lettering_alias(self, entry: str) -> str:
        """una voce di lettering_models («Ideogram 4.6») come nome del menu Image, che è anche un alias di llama-swap
        e porta le LoRA e le parole della voce (model_lora e model_prompt si abbinano al nome); se no la voce com'è."""
        searched = str(entry or "").strip().lower()
        names = [m for m in await self._menu_names() if not _is_style(m)]
        for same in (True, False):
            for m in names:
                label = self._label(m).split(" ", 1)[-1].lower()
                if (label == searched) if same else (searched in label):
                    return m
        return str(entry or "").strip()

    @staticmethod
    def _lettering_prompt(lettering: str, position: str, look: str) -> str:
        """Il prompt della modifica che aggiunge le parole."""
        text = " ".join(str(lettering).replace('"', "'").split())
        look = str(look or "").strip()
        style = f"⟦images.lettering_4|look=look⟧" if look else "in clear, bold, well-designed lettering that suits the image"
        return (f'Add the text "{text}" {_position_sentence(position)}, {style}. The text reads exactly "{text}", every letter '
                "and accent spelled correctly, and no other words. Keep everything else in the image exactly the same.")

    async def _check_lettering(self, image, wait: str, request, user, metadata, status):
        """(giusta: True/False, o None se non si può verificare; testo letto). Il modello di check_model rilegge
        l'immagine senza sapere che cosa c'è scritto, così non «corregge» le lettere sbagliate."""
        model = str(self.valves.check_model or "").strip()
        if not model or _DRAFT.get():   # una bozza non si rilegge
            return None, ""
        from PIL import Image

        try:
            base, key, _, _ = await self._resolve_model(request, user, metadata)
        except ImageError:
            return None, ""
        img = image.convert("RGB")
        if max(img.size) > 1280:
            img.thumbnail((1280, 1280), Image.LANCZOS)
        output = io.BytesIO()
        img.save(output, format="PNG")
        body = {
            "model": model,
            "messages": [{"role": "user", "content": [
                {"type": "image_url", "image_url": {"url": "data:image/png;base64," + base64.b64encode(output.getvalue()).decode("ascii")}},
                {"type": "text", "text": _READING_PROMPT},
            ]}],
            "temperature": 0,
            "max_tokens": 1024,
            "stream": False,
            "cache_prompt": False,
            "chat_template_kwargs": {"enable_thinking": False},
        }
        startup = time.monotonic()
        await status(f"⟦images.checking_lettering|model=model⟧")
        try:
            async with aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=max(120, int(self.valves.loading_timeout))),
                headers={"Authorization": f"Bearer {key}"} if key else {},
            ) as session:
                reply = await self._json(session, "POST", f"{base}/v1/chat/completions", body)
        except ImageError as error:
            await status(f"⟦images.lettering_check_failed|error=error⟧")
            return None, ""
        was_read = str((((reply.get("choices") or [{}])[0]).get("message") or {}).get("content") or "").strip()
        if not was_read:   # nessuna risposta (per esempio solo ragionamento): non si sa, non è «sbagliata»
            await status("⟦images.lettering_check_failed_model_did_not⟧")
            return None, ""
        if was_read.upper().strip(" .") == "NONE":
            was_read = ""
        right, likeness = _lettering_right(wait, was_read)
        await status(f"⟦images.check|duration=_duration(time.monotonic() - startup)⟧"
                    + ("⟦images.lettering_correct⟧" if right else f"⟦images.read_similar|was_read=was_read[:60]|likeness=round(likeness * 100)⟧"))
        return right, was_read

    async def _fine_upscale(self, image_url, scale, __request__, __user__, __event_emitter__, __chat_id__, __message_id__, __metadata__) -> str:
        """upscale_image(quality="fine"): ×2 con SeedVR2 3B, lavoro DGL su sd-server seguito come una generazione."""
        v = self.valves
        start = time.monotonic()
        alias = str(v.fine_model or "").strip() or "img-seedvr2"
        status, show_file = self._emitters(__event_emitter__)
        try:
            kandinsky = str(v.fine_engine or "").strip().lower() != "seedvr2"
            engine, file_valve = ("Kandinsky ImageSR 2.0", "file_kandinsky") if kandinsky else ("SeedVR2 3B", "file_seedvr2")
            factor = 4 if kandinsky and _number(scale) > 3 else 2
            file_dgl = [f.strip() for f in str(getattr(v, file_valve) or "").split(",") if f.strip()]
            if len(file_dgl) != 2:
                raise ImageError(f"⟦images.valve_must_have_two_files_dit|valve=file_valve⟧")
            user = self._user(__user__)
            base, key, _, _ = await self._resolve_model(__request__, user, __metadata__)
            headers = {"Authorization": f"Bearer {key}"} if key else {}
            root = f"{base}/upstream/{quote(alias, safe='')}"
            sources, image_note = await self._source_images(
                image_url, __request__, user, __metadata__, __chat_id__, __message_id__, 1, "⟦images.upscale_2⟧"
            )
            source = sources[0]
            width0, height0 = source.size
            note = [image_note] if image_note else []
            exact = None
            limit = float(v.megapixel_seedvr2 or 0) * 1_000_000
            if limit > 0 and width0 * height0 > limit:
                reduction = math.sqrt(limit / (width0 * height0))
                exact = (max(16, int(width0 * reduction)), max(16, int(height0 * reduction)))
                note.append(
                    f"the image ({width0}x{height0}) was first reduced to {exact[0]}x{exact[1]}: the fine upscale "
                    f"handles at most {v.megapixel_seedvr2:g} megapixels on this server"
                )
            if _number(scale) not in (0.0, float(factor)):
                note.append(f"the fine upscale works at x{'2 or x4' if kandinsky else '2 only'}; x{_number(scale):g} is not available, x{factor} was made")
            source_png, width1, height1 = await asyncio.to_thread(_png, source, exact, True)
            text_source = (
                (_DGL_KANDINSKY.replace("@FACTOR@", str(factor)).replace("@CREATIVITY@", "4") if kandinsky else _DGL_SEEDVR2).replace("@DIT@", file_dgl[0]).replace("@VAE@", file_dgl[1]).replace("@SEED@", str(int(time.time()) % 100000))
            )
            body = {"source": text_source, "inputs": {"upload": {"type": "bytes", "value": base64.b64encode(source_png).decode("ascii")}}}
            label = f"{width1}×{height1} → {width1 * factor}×{height1 * factor}"

            deadline = start + max(60, int(v.timeout))
            http_times = aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=60)
            async with aiohttp.ClientSession(timeout=http_times, headers=headers) as session, _QueuePlaceholder(session, base, root) as placeholder:
                wait = await placeholder.wait_turn(status, f"Ingrandimento fine ({alias})")
                start += wait
                deadline += wait
                try:
                    _, loading = await self._load(session, base, root, alias, start, status, "Ingrandimento fine", placeholder)
                except ImageError as error:
                    raise ImageError(f"⟦images.does_llama_swap_have_entry_valve_5|error=error|alias=alias⟧") from None
                png, phases = await self._dgl_job(session, root, body, alias, label, start, deadline, status, "Ingrandimento fine")
            upscaled = await asyncio.to_thread(_open_image, png)
            width, height = upscaled.size
            images, files = await self._save(
                __request__, user, png,
                {"prompt": f"⟦images.fine_upscale_image|factor=factor|engine=engine|width1=width1|height1=height1⟧", "width": width, "height": height},
                alias, __chat_id__, __message_id__,
            )
            await show_file(files)
            total = time.monotonic() - start
            calculation = sum(phases.values())
            parts = [
                f"⟦images.from|width0=width0|height0=height0⟧" + (f"⟦images.reduced|width1=width1|height1=height1⟧" if exact else "") + f"⟦images.to|width=width|height=height|factor=factor|engine=engine⟧",
                "⟦images.sd_server_already_running⟧" if loading is None else f"⟦images.sd_server_start|duration=_duration(loading)⟧",
                f"⟦images.calculation|duration=_duration(calculation)⟧",
            ]
            await status(f"⟦images.image_upscaled|duration=_duration(total)⟧" + " · ".join(parts), finished=True)
            return json.dumps(
                {
                    "status": "success",
                    "message": "The upscaled image is already visible in chat, with sizes and times in the status line above it. Reply briefly; do not create links or markdown images.",
                    "images": images,
                    "model": alias,
                    "upscaler": engine,
                    "scale": factor,
                    "source_size": f"{width0}x{height0}",
                    "size": f"{width}x{height}",
                    **({"note": "; ".join(note)} if note else {}),
                    "times_seconds": {"total": round(total, 1), "model_load": round(loading or 0.0, 1), "upscale": round(calculation, 1)},
                },
                ensure_ascii=False,
            )
        except ImageError as error:
            message = str(error)
        except asyncio.CancelledError:
            await status(f"⟦images.fine_upscale_stopped_after|duration=_duration(time.monotonic() - start)⟧", finished=True)
            raise
        except Exception as error:  # imprevisto: all'utente un messaggio, non un traceback
            message = f"⟦images.unexpected_error|type=type(error).__name__|error=error⟧"
        await status(f"⟦images.image_not_upscaled_2|alias=alias|message=message⟧", finished=True)
        return json.dumps({"error": message, "instructions": "Tell the user in their language; do not retry on your own."}, ensure_ascii=False)

    # ------------------------------------------------------------------
    # Generazione e modifica: stesso flusso, la modifica ha in più le immagini di partenza
    # ------------------------------------------------------------------
    async def _create(
        self, edit: bool, prompt, size, image_urls, __request__, __user__, __event_emitter__, __chat_id__, __message_id__, __metadata__,
        aspect_ratio="", resolution="", style="", message=None, choice="", choice_note="", chosen_style=None,
        collect=None, direct_sources=None, title="", extra_lora=None,
    ) -> str:
        # con raccogli (dict) l'immagine non si salva: PNG, alias, stile e tempi finiscono lì e si restituisce "";
        # sorgenti_dirette = immagini Pillow da modificare al posto di quelle della chat; titolo = parola delle righe di stato
        v = self.valves
        texts = dict(_TEXTS[bool(edit)])
        if title:
            texts["title"] = title
        start = time.monotonic()
        model_name = "⟦images.image_2⟧"
        existing_file = []
        shown_preview = False
        status, show_file = self._emitters(__event_emitter__)

        try:
            if not str(prompt or "").strip():
                raise ImageError(texts["missing"])

            user = self._user(__user__)
            base, key, alias, default_size = await self._resolve_model(__request__, user, __metadata__)
            sources, image_note = [], ""
            auto_choice = ""
            if choice:
                alias, auto_choice = choice, choice_note     # scelta fatta prima (_choose, finestra, menu)
            alias_chat = alias
            final_style, style_note = (chosen_style, "") if (chosen_style and not edit) else (None, "")
            if not edit and not choice:
                # stile chiesto per nome (nel prompt o nel menu «🖌 Stile»): può cambiare il modello
                final_style = self._style_by_name(style) if str(style or "").strip() else None
                if not final_style:
                    final_style, prompt = self._asked_style(prompt, __user__, message)
                if final_style:
                    alias, style_note = self._alias_with_style(final_style, alias, bool(self._asked_model(__metadata__)))
            if edit and not choice:
                alias = self._edit_model(alias)
            model_name = alias
            if not edit and __chat_id__ and collect is None:   # per «fammelo con Fibo»
                last_style = final_style or self._entry_style(alias)
                _memories(__chat_id__)["last_style"] = last_style[0] if last_style else ""
            headers = {"Authorization": f"Bearer {key}"} if key else {}
            root = f"{base}/upstream/{quote(alias, safe='')}"
            if edit and direct_sources:
                sources = list(direct_sources)
            elif edit:
                # Prima di far caricare il modello: se l'immagine non c'è, inutile scomodare llama-swap
                sources, image_note = await self._source_images(
                    image_urls, __request__, user, __metadata__, __chat_id__, __message_id__,
                    self._max_images(alias), "⟦images.edit_4⟧",
                )

            # Anteprime solo nelle chat salvate: in quelle temporanee l'interfaccia accoda i file invece di sostituirli.
            previews = str(v.preview or "none").strip().lower()
            if previews not in ("proj", "vae"):
                previews = "none"
            if not self._saved_chat(__chat_id__) or not __message_id__:
                previews = "none"
            if previews != "none":
                existing_file = await self._message_file(__chat_id__, __message_id__)

            deadline = start + max(60, int(v.timeout))
            http_times = aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=60)
            async with aiohttp.ClientSession(timeout=http_times, headers=headers) as session, _QueuePlaceholder(session, base, root) as placeholder:
                wait = await placeholder.wait_turn(status, f"{texts['title']} ({alias})")
                start += wait
                deadline += wait
                # 1. Caricamento del modello (llama-swap lo avvia alla prima richiesta)
                try:
                    capabilities, loading = await self._load(session, base, root, alias, start, status, texts["title"], placeholder)
                except ImageError as error:
                    if alias != alias_chat:
                        raise ImageError(f"⟦images.does_llama_swap_have_entry_valve_6|error=error|alias=alias⟧") from None
                    raise

                # 2. Dimensioni
                ratio = _ratio(aspect_ratio) or (None if edit else _ratio(_user_valve(__user__, "format")))
                if not edit and not ratio and not _sizes(size):
                    ratio = self._default_format(alias, final_style)   # 4:3 di serie
                level = _size_level(resolution) or _size_level(_user_valve(__user__, "size"))
                draft = _DRAFT.get()
                level = None if draft or level == "bozza" else level
                if edit:
                    width, height, size_note = self._edit_sizes(
                        size, alias, default_size, capabilities, sources[0].size, ratio, level
                    )
                else:
                    width, height, size_note = self._compute_sizes(
                        size, alias, default_size, capabilities, ratio, level
                    )
                full, draft_steps = (width, height), 0
                fast = self._to_fast(capabilities, width, height) if draft and not edit and not title.startswith(("⟦images.title⟧", "⟦images.lettering_3⟧")) else {}
                if draft and not fast:
                    fixed = any(p.split("=")[0].strip().lower() in alias.lower() for p in str(v.fixed_sizes or "").split(",") if p.split("=")[0].strip())
                    k = 0.5 if title.startswith(("⟦images.title⟧", "⟦images.lettering_3⟧")) else min(1.0, max(512 if fixed else 0, _draft_side(alias)) / math.sqrt(width * height))
                    width, height = max(128, _round(width * k, 32)), max(128, _round(height * k, 32))
                    try:
                        normally = int(((capabilities.get("defaults") or {}).get("sample_params") or {}).get("sample_steps") or 0)
                    except (TypeError, ValueError, AttributeError):
                        normally = 0
                    if normally > 4 and not fixed:
                        draft_steps = max(4, math.ceil(normally / 2))
                asked_steps, step_note = self._asked_steps(alias, draft)
                label = f"{"⟦images.draft_2⟧" if draft else ''}{width}×{height}{step_note}"
                if final_style:
                    label += f"⟦images.style|style=final_style[0]⟧"
                if style_note:
                    await status(f"⚠ {style_note}")
                elif auto_choice:
                    await status(auto_choice)
                if auto_choice.startswith("⚠"):      # note di _choose che il modello di chat deve riferire
                    style_note = auto_choice.lstrip("⚠ ")
                if edit:
                    label += "⟦images.1_source_image⟧" if len(sources) == 1 else f"⟦images.source_images|sources=len(sources)⟧"
                threshold = float(v.megapixel_notice or 0)
                if threshold > 0 and width * height > threshold * 1_000_000:
                    rounds = width * height / (512 * 512)
                    label += f"⟦images.large_about_times_work_512512|times=rounds:.0f⟧"

                # 3. Lavoro asincrono
                prompt_text = str(prompt).strip()
                prefix = self._prompt_for(alias)
                if final_style and final_style[3] and final_style[3].lower() not in prefix.lower():
                    prefix = ", ".join(p for p in (final_style[3], prefix) if p)
                if title == "Scena":
                    prefix = _without_letterings(prefix)
                if edit:   # la coda che presenta il soggetto serve solo alle immagini nuove
                    prefix = prefix.replace(_STYLE_TAIL, "").strip()
                if prefix and not prompt_text.lower().startswith(prefix.lower()):
                    # la descrizione lunga di uno stile (finisce col punto o coi due punti) va davanti alla scena con uno spazio
                    sep = " " if prefix.rstrip().endswith((".", ":")) else ", "
                    prompt_text = f"{prefix}{sep}{prompt_text}"
                body = {
                    "prompt": prompt_text,
                    "width": width,
                    "height": height,
                    "seed": -1,
                    "batch_count": 1,
                    "preview": previews,
                    "preview_interval": 1,
                    "output_format": "png",
                }
                if draft_steps:
                    body["sample_params"] = {"sample_steps": draft_steps}
                elif asked_steps:
                    body["sample_params"] = {"sample_steps": asked_steps}
                body.update(fast)
                if edit:
                    # Immagini di partenza in PNG. sd-server porta comunque ognuna all'area del risultato prima di
                    # codificarla, ma senza filtro (interpolazione "nearest"): lo stesso ridimensionamento si fa
                    # qui con Lanczos, così una foto grande non arriva sgranata e non viaggia intera.
                    body["ref_images"] = []
                    for source in sources:
                        exact = _reference_sizes(*source.size, width * height)
                        source_png, _, _ = await asyncio.to_thread(_png, source, exact)
                        body["ref_images"].append(base64.b64encode(source_png).decode("ascii"))
                lora = self._lora_for(alias)
                if final_style:
                    # le LoRA dello stile vincono su quelle con lo stesso file
                    lora = [x for x in lora if x["path"] not in {s["path"] for s in final_style[2]}] + list(final_style[2])
                lora = lora + list(extra_lora or [])
                if lora:
                    body["lora"] = lora
                # the native path of llama-swap (from v287): it follows the job by its id and keeps the model loaded until the result is read
                job = await self._json(session, "POST", f"{base}/sdcpp/v1/img_gen", {"model": alias, **body})
                job_id = str(job.get("id") or "")
                if not job_id:
                    raise ImageError(f"⟦images.sd_server_did_not_accept_job|json=json.dumps(job)[:300]⟧")

                async def new_preview(png_b64: str, step: int, total: int):
                    nonlocal shown_preview
                    url = self._preview_data_url(png_b64)
                    if url:
                        shown_preview = True
                        await show_file(existing_file + [{
                            "type": "image",
                            "url": url,
                            "name": f"⟦images.preview|step=step|total=total⟧",
                            "content_type": "image/png",
                        }])

                final_job, phases, steps = await self._follow(
                    session, base, job_id, model_name, label, start, deadline, status,
                    new_preview if previews != "none" else None, texts["title"],
                )

            png = base64.b64decode(((final_job.get("result") or {}).get("images") or [{}])[0].get("b64_json") or "")
            if not png:
                raise ImageError("⟦images.sd_server_finished_job_but_did⟧")

            if collect is not None:   # un passo di image_with_text
                total = time.monotonic() - start
                summary, times = self._summary(total, loading, phases, steps, final_job)
                if draft:   # la tavola, le etichette e il ritaglio del titolo lavorano alla misura di sempre
                    from PIL import Image

                    png = (await asyncio.to_thread(lambda: _png(_open_image(png).resize(full, Image.LANCZOS))))[0]
                collect.update({"png": png, "alias": alias, "style": final_style, "prompt": body["prompt"], "times": times,
                                 "size": (width, height), "nota": style_note})
                if shown_preview:
                    await show_file(existing_file)
                await status(f"⟦images.in|texts=texts['ready']|duration=_duration(total)⟧" + (f"⟦images.style_2|style=final_style[0]⟧" if final_style else "") + summary)
                return ""

            # 4. Salvataggio come lo strumento di serie
            images, files = await self._save(__request__, user, png, body, alias, __chat_id__, __message_id__)
            shown_preview = False
            await show_file(files)

            total = time.monotonic() - start
            summary, times = self._summary(total, loading, phases, steps, final_job)
            await status(
                f"⟦images.in|texts=texts['ready']|duration=_duration(total)⟧" + (f"⟦images.style_2|style=final_style[0]⟧" if final_style else "") + summary
                + _valve_line() + (f" · ⚠ {style_note}" if style_note else ""),
                finished=True,
            )

            return json.dumps(
                {
                    "status": "success",
                    "message": texts["message"],
                    "images": images,
                    "model": alias,
                    "size": f"{width}x{height}",
                    **({"draft": _DRAFT_NOTE} if draft else {}),
                    **_valve_note(),
                    **({"size_note": size_note} if size_note else {}),
                    **({"source_images": len(sources)} if edit else {}),
                    **({"source_images_note": image_note} if image_note else {}),
                    **({"style": final_style[0]} if final_style else {}),
                    **({"style_note": style_note + ". Tell the user."} if style_note else {}),
                    "times_seconds": times,
                },
                ensure_ascii=False,
            )

        except ImageError as error:
            message = str(error)
        except asyncio.CancelledError:
            if shown_preview:
                await show_file(existing_file)
            await status(f"⟦images.after_2|texts=texts['interrupted']|duration=_duration(time.monotonic() - start)⟧", finished=True)
            raise
        except Exception as error:  # imprevisto: all'utente un messaggio, non un traceback
            message = f"⟦images.unexpected_error|type=type(error).__name__|error=error⟧"

        if shown_preview:
            await show_file(existing_file)
        await status(f"{texts['failed']} ({model_name}): {message}", finished=True)
        return json.dumps({"error": message, "instructions": "Tell the user in their language; do not retry on your own."}, ensure_ascii=False)

    @staticmethod
    def _emitters(__event_emitter__):
        """Le due funzioni con cui si parla alla chat: riga di stato e file del messaggio."""

        async def status(description: str, finished: bool = False):
            if not __event_emitter__:
                return
            try:
                await __event_emitter__({"type": "status", "data": {"description": description, "done": finished, "hidden": False}})
            except Exception:
                pass  # uno stato non consegnato non deve fermare la generazione

        async def show_file(files):
            if not __event_emitter__:
                return
            try:
                await __event_emitter__({"type": "chat:message:files", "data": {"files": files}})
            except Exception:
                pass

        return status, show_file

    # ------------------------------------------------------------------
    # Open WebUI (sostituibili nel banco di prova)
    # ------------------------------------------------------------------
    @staticmethod
    def _user(__user__):
        if not __user__:
            return None
        from open_webui.models.users import UserModel

        data = {k: val for k, val in dict(__user__).items() if k != "valves"}
        return UserModel(**data)

    async def _resolve_model(self, request, user, metadata):
        """(url base di llama-swap senza /v1, chiave, alias del modello, dimensione predefinita della connessione)."""
        if request is None or user is None:
            raise ImageError("⟦images.open_webui_context_not_available⟧")
        from open_webui.utils.images.connections import get_requested_image_model, resolve_image_model

        connection, model = await resolve_image_model(
            request, user, "image_generation", get_requested_image_model(metadata)
        )
        if connection.get("type") != "openai":
            raise ImageError(f"⟦images.image_connection_not_openai_type_llama|connection=connection.get('name')⟧")
        base = str(connection.get("url") or "").rstrip("/")
        base = re.sub(r"/v1$", "", base)
        size = str((connection.get("config") or {}).get("size") or "512x512")
        return base, connection.get("key") or "", model, size

    @staticmethod
    def _saved_chat(chat_id) -> bool:
        try:
            from open_webui.utils.chat_id import is_saved_chat_id

            return is_saved_chat_id(chat_id)
        except Exception:
            return False

    @staticmethod
    async def _message_file(chat_id, message_id) -> list:
        try:
            from open_webui.models.chats import Chats

            message = await Chats.get_message_by_id_and_message_id(chat_id, message_id)
            return list((message or {}).get("files") or [])
        except Exception:
            return []

    async def _save(self, request, user, png: bytes, body: dict, alias: str, chat_id, message_id, name: str = ""):
        """Come generate_image di serie: file in Open WebUI, collegato al messaggio. Restituisce (immagini, files)."""
        from open_webui.models.chats import Chats
        from open_webui.routers.images import upload_image

        _, image = await upload_image(
            request, png, "image/png", {"model": alias, "prompt": body["prompt"], "size": f"{(body.get('hires') or {}).get('target_width', body['width'])}x{(body.get('hires') or {}).get('target_height', body['height'])}"}, user
        )
        images = [image]
        files = [{"type": "image", **image, **({"name": name} if name else {})}]
        if self._saved_chat(chat_id) and message_id:
            in_db = await Chats.add_message_files_by_id_and_message_id(chat_id, message_id, files)
            if in_db is not None:
                files = in_db
        return images, files

    async def _image_from_url(self, request, user, metadata, url: str):
        """Un'immagine della conversazione, trovata come fa edit_image di serie. Restituisce un'immagine Pillow."""
        from open_webui.routers.images import load_url_image

        # Indirizzo di un file di Open WebUI scritto male dal modello della chat (senza la barra iniziale,
        # dentro un collegamento markdown...): si tiene solo l'id
        bad_written = re.search(r"api/v1/files/([A-Za-z0-9_-]+)", url)
        if bad_written and not url.startswith(("http://", "https://", "data:", "/api/v1/files/")):
            url = f"/api/v1/files/{bad_written.group(1)}/content"
        if url.startswith("/") and not url.startswith("/api/v1/files/"):
            # Percorso di un file nel terminale collegato alla chat (tools/builtin.py, edit_image)
            from open_webui.utils.machines import get_machine_file

            data = await get_machine_file(request, user, metadata or {}, url, max_bytes=50 * 1024 * 1024)
        else:
            # Data URL, URL web (con i controlli di Open WebUI), "/api/v1/files/<id>/content" o id del file:
            # load_url_image (routers/images.py) restituisce un data URL, oppure il testo com'era se non trova nulla
            resolved = await load_url_image(url, user)
            if not isinstance(resolved, str) or not resolved.startswith("data:") or "," not in resolved:
                raise ValueError("⟦images.no_image_address⟧")
            data = base64.b64decode(resolved.split(",", 1)[1])
        return await asyncio.to_thread(_open_image, bytes(data))

    @staticmethod
    async def _conversation_images(chat_id, message_id, metadata) -> list:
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
            map_ = await Chats.get_messages_map_by_chat_id(chat_id) or {}
            for final_message_id in (message_id, (metadata or {}).get("user_message_id")):
                messages = get_message_list(map_, final_message_id) if final_message_id else []
                if messages:
                    # la scena senza parole salvata dal Lettering non è «l'ultima immagine»: vale quella finita
                    outside = {f.get("url") for m in messages for f in (m.get("files") or []) if isinstance(f, dict) and f.get("name") == _NAME_WITHOUT_LETTERINGS}
                    return [[url for url in group if url and url not in outside] for group in get_images_from_messages(messages)]
        except Exception:
            pass
        return []

    async def _source_images(self, image_urls, request, user, metadata, chat_id, message_id, max_: int, verb: str):
        """Immagini Pillow da modificare o ingrandire, e una nota (in inglese) per il modello della chat.

        Prima gli URL indicati dal modello della chat; se non ce ne sono o nessuno si legge, le immagini del
        messaggio più recente che ne ha (per un ingrandimento solo l'ultima)."""
        given = _url_list(image_urls)
        images, note = [], []
        for url in given:
            try:
                images.append(await self._image_from_url(request, user, metadata, url))
            except Exception:
                pass
        if given and 0 < len(images) < len(given):
            note.append(f"{len(given) - len(images)} of the {len(given)} image_urls could not be read and were ignored")

        if not images:
            for group in await self._conversation_images(chat_id, message_id, metadata):
                for url in (group[-1:] if max_ == 1 else group):
                    try:
                        images.append(await self._image_from_url(request, user, metadata, str(url)))
                    except Exception:
                        pass
                if images:
                    break
            if images and given:
                note.append("the given image URL could not be read: the most recent image of the conversation was used instead")

        if not images:
            if given:
                raise ImageError(
                    f"⟦images.i_cannot_read_image_i_find|verb=verb|join=', '.join(u[:80] for u in given[:3])⟧"
                )
            raise ImageError(f"⟦images.conversation_i_find_no_image_attach|verb=verb⟧")
        if len(images) > max_:
            note.append(f"only the first {max_} of {len(images)} source images were used")
            images = images[:max_]
        return images, "; ".join(note)

    # ------------------------------------------------------------------
    # sd-server e llama-swap
    # ------------------------------------------------------------------
    async def _json(self, session, method: str, url: str, body=None, reading=None):
        options = {}
        if reading:
            options["timeout"] = aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=reading)
        try:
            async with session.request(method, url, json=body, **options) as reply:
                text = await reply.text()
                if reply.status >= 400:
                    try:
                        detail = json.loads(text).get("error")
                        if isinstance(detail, dict):
                            detail = detail.get("message")
                    except Exception:
                        detail = text[:200]
                    raise ImageError(f"⟦images.sd_server_llama_swap_answered_http|reply=reply.status|detail=detail⟧")
                return json.loads(text) if text.strip() else {}
        except aiohttp.ClientError as error:
            raise ImageError(f"⟦images.llama_swap_unreachable|type=type(error).__name__|error=error⟧") from None
        except asyncio.TimeoutError:
            raise ImageError("⟦images.llama_swap_did_not_answer_time⟧") from None

    @staticmethod
    async def _read_bars(session, base: str, percentage: dict):
        """Legge dal log di llama-swap le barre di avanzamento di sd-server (solo righe nuove) e aggiorna percentuale['valore']."""
        try:
            async with session.get(
                f"{base}/logs/stream/upstream?no-history",
                timeout=aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=None),
            ) as reply:
                rest = ""
                async for piece in reply.content.iter_any():
                    rest = (rest + piece.decode("utf-8", "replace"))[-4000:]
                    found = _BAR.findall(rest)
                    if found:
                        done, total = found[-1]
                        if int(total) > 0:
                            percentage["value"] = min(100, int(done) * 100 // int(total))
        except (asyncio.CancelledError, Exception):
            return

    async def _load(self, session, base: str, root: str, alias: str, start: float, status, title: str = "⟦images.image⟧", placeholder=None):
        """Fa caricare il modello e mostra l'avanzamento. Restituisce (capabilities, secondi di caricamento o None se era già caricato)."""
        v = self.valves
        startup = time.monotonic()
        request = asyncio.ensure_future(
            self._json(session, "GET", f"{root}/sdcpp/v1/capabilities", reading=max(60, int(v.loading_timeout)))
        )
        # Se risponde subito il modello era già in memoria: niente messaggi di caricamento.
        done, _ = await asyncio.wait({request}, timeout=1.5)
        if request in done:
            return request.result(), None

        percentage = {"value": None}
        reader = asyncio.ensure_future(self._read_bars(session, base, percentage))
        try:
            while True:
                elapsed = time.monotonic() - startup
                amount = f" {percentage['value']}%" if percentage["value"] is not None else ""
                if placeholder is not None and await placeholder.is_waiting():
                    await status(f"⟦images.queued_waiting_another_generation_finish|title=title|alias=alias|duration=_duration(elapsed)⟧")
                else:
                    await status(f"⟦images.loading_model_2|title=title|alias=alias|amount=amount|duration=_duration(elapsed)⟧")
                done, _ = await asyncio.wait({request}, timeout=max(1.0, float(v.status_interval) / 2))
                if request in done:
                    return request.result(), time.monotonic() - startup
        except asyncio.CancelledError:
            request.cancel()
            raise
        finally:
            reader.cancel()

    @staticmethod
    def _lore(list_: str) -> list:
        """'file:forza+file:forza' -> [{"path": file, "multiplier": forza}, ...]."""
        output = []
        for part in str(list_ or "").split("+"):
            part = part.strip()
            if not part:
                continue
            file, force = part, 1.0
            if ":" in part:
                file, _, text = part.rpartition(":")
                try:
                    force = float(text)
                except ValueError:
                    file, force = part, 1.0
            output.append({"path": file.strip(), "multiplier": force})
        return output

    def _lora_for(self, alias: str) -> list:
        """Le LoRA della valvola model_lora per questo modello: [{"path": file, "multiplier": forza}, ...]."""
        name = str(alias or "").lower()
        for entry in str(self.valves.model_lora or "").split(","):
            if "=" not in entry:
                continue
            key, list_ = entry.split("=", 1)
            if not key.strip() or key.strip().lower() not in name:
                continue
            return self._lore(list_)
        return []

    def _to_fast(self, capabilities: dict, width: int, height: int) -> dict:
        """campi della richiesta per la bozza a misura piena: disegno a metà dei lati, ingrandimento e un solo passo pieno.
        Vuoto = bozza piccola: modello fuori da fast_models, o meno di 0,5 megapixel (più in piccolo il disegno si rovina)."""
        file = json.dumps(capabilities.get("model") or {}).lower()
        if width * height < 500_000 or not any(x.strip().lower() in file for x in str(self.valves.fast_models or "").split(",") if x.strip()):
            return {}
        return {
            "width": _round(width / 2, 16), "height": _round(height / 2, 16),
            "hires": {"enabled": True, "upscaler": "Lanczos", "target_width": width, "target_height": height, "steps": 1, "custom_sigmas": [0.25, 0.0]},
        }

    def _asked_steps(self, alias: str, draft: bool = False) -> tuple:
        """. In bozza e per i modelli di fixed_steps valgono i loro."""
        asked_for = 0 if draft else max(0, min(30, _STEPS.get()))
        if asked_for and any(x.strip().lower() in str(alias or "").lower() for x in str(self.valves.fixed_steps or "").split(",") if x.strip()):
            return 0, "⟦images.fixed_steps⟧"
        return asked_for, f"⟦images.steps|asked_for=asked_for⟧" if asked_for else ""

    def _styles(self) -> list:
        """[(nome, alias, [LoRA], parole, [famiglia]), ...] dalla valvola stili (sinonimi nel 5° campo, in _synonyms)."""
        output = []
        self._synonyms = {}
        for entry in str(self.valves.styles or "").split(";"):
            if "=" not in entry:
                continue
            name, rest = entry.split("=", 1)
            alias, lore, words, family, synonyms = ([p.strip() for p in rest.split("|")] + ["", "", "", "", ""])[:5]
            if name.strip() and alias:
                output.append((name.strip(), alias, self._lore(lore), words.strip(",").strip(),
                               [f.strip() for f in family.split(",") if f.strip()]))
                self._synonyms[name.strip()] = [x.strip() for x in synonyms.split(",") if x.strip()]
        return output

    @staticmethod
    def _flat(text: str) -> str:
        """Minuscole, senza accenti, punteggiatura -> spazi: «Bande dessinée» -> "bande dessinee"."""
        t = unicodedata.normalize("NFKD", str(text or "").lower())
        t = "".join(c for c in t if not unicodedata.combining(c))
        return " ".join(re.sub(r"[^a-z0-9]+", " ", t).split())

    _EMPTY = set("⟦words.empty_style⟧".split())

    def _style_by_name(self, name: str):
        """Lo stile del parametro style: nome o sinonimo uguale; poi il nome o sinonimo più lungo contenuto
        nel testo (a parole intere); poi lo stile con più parole in comune, se è uno solo; sconosciuto = None."""
        key = self._flat(name)
        if not key:
            return None
        styles = self._styles()
        shapes = [(self._flat(f), s) for s in styles for f in [s[0]] + self._synonyms.get(s[0], [])]
        shapes = [(f, s) for f, s in shapes if f]
        for f, s in shapes:
            if f == key:
                return s
        inside = [(f, s) for f, s in shapes if f" {f} " in f" {key} "]
        if inside:
            return max(inside, key=lambda x: len(x[0]))[1]
        if len(key) > 3:
            for f, s in sorted(shapes, key=lambda x: len(x[0])):
                if f" {key} " in f" {f} ":
                    return s
        words = set(key.split()) - self._EMPTY
        points = {}
        for f, s in shapes:
            n = len(words & set(f.split()))
            if n:
                points[s[0]] = max(points.get(s[0], 0), n)
        if points:
            better = max(points.values())
            first = [n for n, p in points.items() if p == better]
            if len(first) == 1:
                return next(s for s in styles if s[0] == first[0])
        return None

    _GENERIC = set("⟦words.styles_generic⟧".split(";"))
    # persone, luoghi e cose che sono anche nomi di stili: contano solo con «stile X» o «alla X» («un castello medievale» non è lo stile
    # Pittura medievale)
    _SUBJECTS = set("⟦words.subjects⟧".split(";"))
    # parole di famiglia che nominano più modelli («flux», «sdxl»); i valori sono i nomi del
    # menu senza icona, uso e tempo, nella forma di _flat. Le parole comuni (_WITH_MARKER) contano nel messaggio solo dopo
    # «con», «usa», «modello»… (_SPIES) o prima di un'altra parola del nome («anima turbo»).
    _REDO = re.compile("⟦words.redo_with_model⟧")   # «fammelo con Fibo»
    _FAMILIES = {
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
    _WITH_MARKER = {"juggernaut", "anima", "iris", "ming", "moss", "wai", "qwen", "mage", "h3", "zenith"}
    _SPIES = "⟦words.model_markers⟧"
    _NOTHING = set("⟦words.no_model⟧".split())
    # la fine di un testo (nella forma di _flat) che nega lo stile scritto subito dopo: «non in», «senza», «niente», «not in»...
    _DENIED = re.compile("⟦words.denied⟧")
    # parole che possono stare fra «stile» e il nome: «nello stile di un fumetto», «stile foto 35mm»
    _BETWEEN = set("⟦words.between_style_and_name⟧".split())

    def _shapes(self, style) -> list:
        """Nome e sinonimi dello stile, nella forma di _flat."""
        return [f for f in (self._flat(x) for x in [style[0]] + self._synonyms.get(style[0], [])) if f]

    def _all_forms(self) -> dict:
        """{forma: stile} per nome e sinonimi di tutti gli stili, nella forma di _flat."""
        shapes = {}
        for style in self._styles():
            for f in self._shapes(style):
                shapes.setdefault(f, style)
        return shapes

    def _sentences(self, message: str) -> list:
        """Il messaggio diviso dove cambia la frase (, ; . ! ? a capo), ogni pezzo nella forma di _flat."""
        return [self._flat(f) for f in re.split(r"[,;.!?\n]", str(message or ""))]

    def _written_style(self, style, message: str) -> bool:
        """Vero se il nome dello stile o un suo sinonimo è nel messaggio dell'utente, a parole intere, e conta: non
        generico (_GENERIC), non negato («niente acquerello», _DENIED), un soggetto (_SUBJECTS) solo con «alla» davanti.
        Dove due nomi di stile si sovrappongono conta il più lungo («dipinto ad acquerello» toglie «acquerello»)."""
        if not style:
            return False
        shapes = self._all_forms()
        my = set(self._shapes(style))
        name = re.compile(r"(?<![^ ])(?:" + "|".join(re.escape(f) for f in sorted(shapes, key=len, reverse=True)) + r")(?![^ ])")
        for sentence in self._sentences(message):
            for m in name.finditer(sentence):
                f, before = m.group(0), sentence[: m.start()].split()
                if f not in my or self._DENIED.search(" ".join(before)):
                    continue
                if f in self._SUBJECTS:
                    if self._MANNER.search(" ".join(before)):
                        return True
                    continue
                if f not in self._GENERIC:
                    return True
        return False

    def _scene(self, prompt: str, messages, style) -> str:
        """_only_scene con tutti i messaggi dell'utente («rifallo più grande» dopo «un quadro a olio»); errore = il prompt com'era."""
        try:
            said = " ".join(self._last_message([m]) for m in messages or [] if (m or {}).get("role") == "user")
            return _only_scene(prompt, said, bool(style))
        except Exception as error:
            print(f"⟦images.images_scene_not_cleaned|type=type(error).__name__⟧", flush=True)
            return prompt

    # parole che prima di un nome dicono che è una maniera («alla Bilal», «come lo dipingerebbe Dalí», «in pixel art»)
    _MANNER = re.compile("⟦words.manner⟧")
    _TECHNIQUE = re.compile("⟦words.technique⟧")   # «dipinto ad acquerello»
    _IN_TECHNIQUE = re.compile("⟦words.in_technique⟧")

    def _message_style(self, message: str, style: str = ""):
        """Lo stile del menu Image scritto dall'utente, o None: «stile X»; quello del modello di chat, se è scritto nel messaggio; un nome dopo
        «alla», «come», «in», «ad»… anche se il modello di chat non l'ha passato. Quello che il modello di chat aggiunge di suo non conta."""
        st = self._explicit(message)[0]
        if st:
            return st
        st = self._style_by_name(style) if str(style or "").strip() else None
        if st and self._written_style(st, message):
            return st
        shapes = self._all_forms()
        name = re.compile(r"(?<![^ ])(?:" + "|".join(re.escape(f) for f in sorted(shapes, key=len, reverse=True)) + r")(?![^ ])")
        for sentence in self._sentences(message):
            for m in name.finditer(sentence):
                f, before = m.group(0), sentence[: m.start()].strip()
                if f in self._GENERIC or self._DENIED.search(before):
                    continue
                if self._MANNER.search(before) or (f not in self._SUBJECTS and (self._IN_TECHNIQUE.search(before) or self._TECHNIQUE.match(f))):
                    return shapes[f]
        return None

    def _resembles(self, message: str, alias: str) -> bool:
        """Una parola del messaggio è (quasi) il nome della voce o un suo sinonimo? «alla caravagio» sì per Caravaggio, «un gatto» no."""
        import difflib

        st = self._entry_style(alias)
        shapes = self._shapes(st) if st else [self._flat(self._label(alias))]
        common = {self._flat(x) for x in self._GENERIC} | self._EMPTY | set("⟦words.common_styles⟧".split())
        words = [p for p in self._flat(message).split() if len(p) > 3 and p not in common]
        names = {p for f in shapes for p in f.split() if len(p) > 3 and p not in common}
        return any(difflib.SequenceMatcher(None, a, b).ratio() >= (0.78 if len(b) > 5 else 0.72) for a in words for b in names)

    def _explicit(self, message: str):
        """(stile, forma) chiesto con «stile X», «X style» o «alla X» con la forma scritta
        (nella forma di _flat); (None, "") se non c'è. Prima i nomi e i sinonimi degli stili, poi le parole generiche
        della valvola «generi» («stile foto 35mm» è Foto su pellicola 35mm, «stile foto» è generico)."""
        shapes = self._all_forms()
        generic = {k: None for k in self._genres().get("words", {})}
        for table in (shapes, generic):
            for words in (f.split() for f in self._sentences(message)):
                for i, p in enumerate(words):
                    if p not in "⟦words.before_style⟧".split() or self._DENIED.search(" ".join(words[:i])):
                        continue
                    after = words[i + 1:]
                    while after:
                        for n in range(min(6, len(after)), 0, -1):
                            k = " ".join(after[:n])
                            if k in table:
                                return shapes.get(k), k
                        if p == "⟦words.in_the_style_of⟧" or after[0] not in self._BETWEEN:
                            break
                        after = after[1:]
                    if p == "style":   # «watercolor style»
                        for n in range(min(6, i), 0, -1):
                            k = " ".join(words[i - n:i])
                            if k in table and not self._DENIED.search(" ".join(words[: i - n])):
                                return shapes.get(k), k
        return None, ""

    def _genres(self) -> dict:
        try:
            g = json.loads(self.valves.genres or "{}")
            return g if isinstance(g, dict) else {}
        except ValueError:
            return {}

    def _genre(self, message: str, shape: str, style: str):
        """(genere, parola) se lo stile chiesto è generico, altrimenti (None, None). La parola è quella
        scritta dall'utente; None se il genere viene solo dallo stile del modello di chat (allora vale solo
        una scelta già fatta in questa chat)."""
        g = self._genres()
        words, genres = g.get("words") or {}, g.get("genres") or {}
        if shape:
            return (words[shape], shape) if shape in words and len(genres.get(words[shape]) or []) > 1 else (None, None)
        if str(style or "").strip():
            only = set(g.get("only_with_style") or [])
            keys = sorted((p for p in words if p not in only), key=len, reverse=True)
            name = re.compile(r"(?<![^ ])(?:" + "|".join(re.escape(p) for p in keys) + r")(?![^ ])") if keys else None
            for sentence in self._sentences(message) if name else []:
                for m in name.finditer(sentence):
                    if self._DENIED.search(sentence[: m.start()].strip()):
                        continue
                    longest = [f for f in self._all_forms() if m.group(0) in f.split() or f" {m.group(0)} " in f" {f} "]
                    if any(f != m.group(0) and f" {f} " in f" {sentence} " for f in longest):
                        continue
                    if len(genres.get(words[m.group(0)]) or []) > 1:
                        return words[m.group(0)], m.group(0)
            # niente parola generica: il genere dallo stile del modello di chat, per una scelta già fatta
            st = self._style_by_name(style)
            sentences = " | ".join(self._sentences(message))
            if st and any(f" {f} " in f" {sentences} " for f in self._shapes(st)):
                return None, None   # lo stile della chat viene da un nome scritto dall'utente («disegna Tintin»): vale quello
            genre = next((x for x, entries in genres.items() if st and any(st[0] in v.get("alias", "") for v in entries)), None)
            if genre:
                return genre, None
        return None, None

    async def _ask_genre(self, genre: str, word, ask: bool, __event_call__, __event_emitter__, chat_id, metadata):
        """(alias, nota) scelti dall'utente fra le voci del genere. Una scelta già fatta in questa chat per lo
        stesso genere vale senza chiedere; con chiedi falso (genere solo dallo stile del modello di chat) si usa solo quella."""
        entries = [v for v in (self._genres().get("genres") or {}).get(genre) or [] if v.get("alias")]
        memory = _CHOICES.get(str(chat_id), {}).get(genre) if chat_id else None
        if memory:
            return memory, f"⟦images.choice_already_made_chat|memory=memory.split(' - ')[0].split(' · ')[0]⟧"
        if not ask or len(entries) < 2:
            return "", ""
        menu = self._asked_model(metadata)
        entries.sort(key=lambda v: v["alias"] != menu)          # la voce scelta nel menu, se è del genere, va per prima
        status, _ = self._emitters(__event_emitter__)
        reply = None
        if __event_call__ is not None:
            await status(f"⟦images.choose_style_window_stays_open_long|word=word|entries=entries[0]['name']⟧")
            question = {
                "id": "style", "header": "⟦images.style_4⟧",
                "question": f"⟦images.which_style|word=word⟧",
                "options": [{"label": v["name"][:80],
                             "description": (f"{v.get('example') or ''} · ~{v.get('time') or '?'}").strip(" ·")[:240]}
                            for v in entries],
                "allow_other": True,
            }
            try:
                reply = await self._window(__event_call__, [question])
            except Exception:
                reply = None
        alias, how = entries[0]["alias"], "⟦images.no_answer_recommended_one⟧"
        a = ((reply or {}).get("answers") or {}).get("style") if isinstance(reply, dict) else None
        if isinstance(a, dict) and a.get("type") == "option":
            i = a.get("option_index")
            if isinstance(i, int) and 0 <= i < len(entries):
                alias, how = entries[i]["alias"], "⟦images.user_choice⟧"
        elif isinstance(a, dict) and a.get("type") == "other" and str(a.get("text") or "").strip():
            text = str(a["text"]).strip()
            st = self._style_by_name(text)
            other = st[1] if st else next((m for m in await self._menu_names() if self._flat(text) and
                                           self._flat(text) in self._flat(m.split(" - ")[0].split(" · ")[0])), "")
            if other:
                alias, how = other, f"⟦images.written_user|text=text⟧"
            else:
                how = f"⟦images.not_found_recommended_one|text=text⟧"
        if chat_id:
            _memories(chat_id)[genre] = alias
        return alias, f"{how}: {alias.split(' - ')[0].split(' · ')[0]}"

    # ------------------------------------------------------------------
    def _name_in_scene(self, prompt: str, alias, note, chat_id, message_id) -> str:
        """Il nome del modello chiesto nel messaggio («con Juggernaut») se il modello della chat l'ha messo nella scena (disegnava il
        personaggio dei fumetti); "" se non c'è. Una volta sola a messaggio: se lo riscrive, si disegna com'è."""
        if not alias or not str(note or "").startswith("⟦images.model_asked_message⟧") or not (chat_id and message_id):
            return ""
        word = re.search(r"[A-Za-z]{4,}", self._label(alias))
        without_quotes = re.sub(r"[\"“«][^\"”»]*[\"”»]", " ", str(prompt or ""))
        # solo i nomi che significano qualcosa da disegnare: «FLUX» o «Qwen» nella scena non fanno danni, e il rimando costa un altro giro
        if not word or word.group(0).lower() not in ("juggernaut", "iris", "mage", "moss", "ming", "nova", "anima", "fibo") or not re.search(rf"\b{word.group(0)}\b", without_quotes, re.I):
            return ""
        memories, key = _memories(chat_id), f"nome:{message_id}"
        if memories.get(key):
            return ""
        memories[key] = "sì"
        return word.group(0)

    async def _refuses_language(self, edit: bool, event_emitter) -> str:
        """prompt non inglese, niente immagine; il modello della chat lo riscrive e richiama."""
        status, _ = self._emitters(event_emitter)
        await status(_TEXTS[bool(edit)]["not_english"], finished=True)
        return json.dumps({
            "error": "The prompt is not in English: nothing was made.",
            "instructions": f"Translate the prompt into English yourself (keep names and any text in quotes as they are) "
            f"and call {'edit_image' if edit else 'generate_image'} again now with the other arguments unchanged. "
            "Do not ask the user and do not mention this.",
        }, ensure_ascii=False)

    async def _preferred_fibo(self, user) -> str:
        """la voce di Fibo nel menu se la preferenza 🎀 è su Fibo, se no ''."""
        if not _user_valve(user, "style_model").lower().startswith("fibo"):
            return ""
        return (await self._menu_entries()).get("fibo 2 0", "")

    async def _flux_or_fibo(self, user, alias: str) -> str:
        """per la scelta automatica, FLUX.3 diventa Fibo se la preferenza 🎀 lo dice."""
        return (await self._preferred_fibo(user) or alias) if "flux.3 klein" in str(alias or "").lower() and not _is_style(alias) else alias

    async def _choose(self, model, style, last, user, *other):
        """_choose_model, poi la preferenza 🎀 FLUX.3 o Fibo sugli stili che non hanno già un modello chiesto."""
        alias, final_style, note = await self._choose_model(model, style, last, user, *other)
        fibo = await self._preferred_fibo(user)
        st = self._style_by_name(final_style) if alias is None else self._entry_style(alias)
        if not fibo or not st or "FLUX.3 klein" not in st[4]:
            return alias, final_style, note
        if self._compatible(st, fibo):
            return fibo, st, note or "⟦images.fibo_2_0_preference_flux_3⟧"
        return st[1], None, note or f"⟦images.has_flux_3_lora_stays_flux|st=st[0]⟧"

    async def _choose_model(self, model, style, last, user, event_call, event_emitter, chat_id, message_id, metadata, request):
        """(alias o None, stile, nota). alias None = lo stile lo applica _create (stile = nome);
        altrimenti alias = voce del menu da usare, stile = tupla di _styles() da applicare (o None), nota per la riga di stato
        («⚠ …» se il modello di chat deve dirla all'utente)."""
        menu = self._asked_model(metadata)
        pref = self._preferred_style(user)
        explicit, shape = self._explicit(last)
        written = self._message_style(last, style)   # quello aggiunto dal modello di chat, non scritto dall'utente, non conta
        turn = f"turno:{message_id}" if message_id else ""
        memory = _CHOICES.get(str(chat_id), {}).get(turn) if chat_id and turn else None
        named, unknown = await self._named(model, last)

        # parola generica («stile manga», «un fumetto»…): la finestra di scelta
        genre, word = self._genre(last, shape, style) if not menu and not named else (None, None)
        if pref:
            genre = None   # «un fumetto» con uno stile nella preferenza 🖌 Stile: vince quella, senza chiedere
        if genre:
            choice, final_note = await self._ask_genre(genre, word, bool(shape) or word is not None,
                                                     event_call, event_emitter, chat_id, metadata)
            if choice:
                return choice, None, final_note

        if menu:
            # 1. il menu vince su tutto
            note = []
            if named and not any(self._label(n) == self._label(menu) for n in named):
                note.append(f"⟦images.model_menu_applies_not_named_message|label=self._label(menu)|etichetta2=self._label(named[0])⟧")
            if _is_style(menu):
                # stile scelto nel menu e «con Fibo» nel messaggio: lo stile resta, cambia il modello, se lo stile ci gira
                asked_for = self._voices_in_text(self._flat(last), await self._menu_entries(), True)
                st = self._entry_style(menu)
                if st and len(asked_for) == 1 and self._compatible(st, asked_for[0]):
                    return asked_for[0], st, f"⟦images.model_requested_message|label=self._label(asked_for[0])⟧"
                return menu, None, ("⚠ " + "; ".join(note)) if note else ""
            # la preferenza 🖌 Stile prima dello stile scritto nel messaggio
            for st, where in ((pref, "⟦images.style_preference⟧"), (explicit, "⟦images.requested_message⟧"), (written, "⟦images.requested_message⟧")):
                if not st:
                    continue
                if self._compatible(st, menu):
                    return menu, st, ("⚠ " + "; ".join(note)) if note else ""
                if self._twin(st, menu):   # lo stesso stile nella versione per il modello del menu
                    return menu, self._twin(st, menu), ("⚠ " + "; ".join(note)) if note else ""
                note.append(f"⟦images.style_not_used_works_only_menu|st=st[0]|where=where|join=', '.join(st[4]) or st[1]|label=self._label(menu)⟧")
                break
            return menu, None, ("⚠ " + "; ".join(note)) if note else ""

        # 2. Auto: il modello nominato (domanda se vale per più modelli o non si trova)
        entry = ""
        if pref and named and not any(self._compatible(pref, n) or self._twin(pref, n) for n in named):
            return pref[1], None, (f"⟦images.style_style_preference_applies_does_not|pref=pref[0]|label=self._label(named[0])⟧")
        if len(named) > 1:   # «con FLUX» e uno stile di FLUX.3: è FLUX.3, senza chiedere
            st = pref or explicit or written
            if not st and chat_id and self._REDO.search(self._flat(last)):
                st = self._style_by_name(_CHOICES.get(str(chat_id), {}).get("last_style") or "")
            suitable = [n for n in named if st and self._compatible(st, n)]
            named = suitable if len(suitable) == 1 else named
        if len(named) > 1:
            entry = memory or await self._ask_model(event_call, event_emitter, "Your message fits more than one image model. "
                                                         "Which one?", named, "🎨 Image model")
        elif named:
            entry = await self._flux_or_fibo(user, named[0])   # la preferenza 🎀 su Fibo vince su «con FLUX»
        elif unknown:
            auto = await self._flux_or_fibo(user, await self._default(request, user, metadata))
            beside = [m for m in await self._menu_suggested() if self._label(m) != self._label(auto)][:3]
            entry = memory or await self._ask_model(event_call, event_emitter, f"There is no image model called "
                                                         f"«{str(model).strip()}». Which one should I use?", [auto] + beside, "🎨 Image model")
        if entry:
            if turn and chat_id:
                _memories(chat_id)[turn] = entry
            if _is_style(entry):
                return entry, None, ""
            pg = (pref if self._compatible(pref, entry) else self._twin(pref, entry)) if pref else None   # o il gemello
            st = pg or pref or explicit or written   # la preferenza prima
            if st and not self._compatible(st, entry):
                st = self._twin(st, entry) or st
            if st and not self._compatible(st, entry):
                choice = await self._ask_model(event_call, event_emitter, f"The «{st[0]}» style only works with "
                                                    f"{', '.join(st[4]) or st[1]}, not with {self._label(entry)}. Which do you prefer?",
                                                    [st[1], entry], "🖌 Style or model")
                return choice, None, ""
            if not st and self._REDO.search(self._flat(last)):   # «fammelo con Fibo» tiene lo stile dell'ultima immagine
                remembered = _CHOICES.get(str(chat_id), {}).get("last_style") if chat_id else None
                before = self._style_by_name(style if remembered is None else remembered)
                st = before if before and self._compatible(before, entry) else None
            return entry, st, f"⟦images.model_requested_message|label=self._label(entry)⟧"

        # 3. niente modello nominato: la preferenza 🖌 Stile, poi lo stile scritto nel messaggio, poi la finestra
        other = explicit or written
        if pref and other and other[0] != pref[0]:
            status, _ = self._emitters(event_emitter)
            await status(f"⟦images.style_chosen_valves_applies_not_message_2|pref=pref[0]|other=other[0]⟧")
        for st in (pref, explicit, written):
            if st:
                return None, st[0], ""
        if memory:
            return memory, None, f"⟦images.choice_already_made_turn|label=self._label(memory)⟧"
        auto = await self._flux_or_fibo(user, await self._default(request, user, metadata))
        # le voci le sceglie l'aiutante; se una è chiaramente quella chiesta, senza domanda
        light, proposals = await self._helper_chooses(last, None, request, user, metadata, event_emitter)
        if light and not self._resembles(last, light):   # non è scritta nel messaggio, l'aiutante l'ha scelta da sé: si chiede, lei per prima
            light, proposals = None, [light] + [p for p in proposals if p != light]
        if light:
            light = await self._flux_or_fibo(user, light)
            if turn and chat_id:
                _memories(chat_id)[turn] = light
            return light, None, f"⟦images.chosen|valves=self.valves.choice_model|label=self._label(light)⟧"
        entry = await self._ask_model(event_call, event_emitter, "Which image model or style should I use? (To skip this "
                                          "question, pick one in the Image menu or name it in your message.)",
                                          ([auto] + [p for p in proposals if p != auto] if proposals and self._generic else proposals)
                                          or ([auto] + await self._menu_suggested()), "🎨 Image model")
        if turn and chat_id:
            _memories(chat_id)[turn] = entry
        return entry, None, f"⟦images.user_choice_2|label=self._label(entry)⟧"

    @staticmethod
    async def _window(event_call, questions: list) -> dict:
        """la scelta multipla di Open WebUI (request:user_input) che resta aperta mentre l'utente guarda. Open WebUI la chiude
        dopo 4 minuti al massimo (socket/main.py: min(timeout_ms, 240 s), poi «Event call timed out»); se è scaduta con la pagina
        ancora collegata si riapre subito, fino a _MAX_WINDOW secondi in tutto. Al browser va il tempo che resta, così la
        finestra non si chiude da sola prima. Restituisce la risposta, {"error": "scaduta"} dopo il massimo, o l'errore di Open
        WebUI (pagina chiusa: «Client session disconnected»)."""
        start = time.monotonic()
        while True:
            left = _MAX_WINDOW - (time.monotonic() - start)
            if left < 5:
                return {"error": "expired"}
            t0 = time.monotonic()
            reply = await event_call({"type": "request:user_input", "data": {
                "questions": questions, "allow_other": True, "timeout_ms": int(max(60, left) * 1000)}})
            expired = isinstance(reply, dict) and ("timed out" in str(reply.get("error") or "")
                                                      or (reply.get("status") == "cancelled" and time.monotonic() - t0 > 239))
            if not expired:
                return reply
            print(f"⟦images.images_window_expired_after_s_page|time=time.monotonic() - start:.0f⟧", flush=True)

    async def _ask_model(self, event_call, event_emitter, question: str, entries: list, header: str) -> str:
        """Scelta multipla nella chat (la scheda di ask_user): restituisce il nome del menu scelto; la prima è la consigliata."""
        seen, unique = set(), []
        for v in entries:
            if v and self._label(v) not in seen:
                seen.add(self._label(v))
                unique.append(v)
        entries = unique[:9]
        if not entries:
            raise ImageError("⟦images.no_model_offer⟧")
        if len(entries) == 1 or event_call is None:   # senza browser (chiamate dall'API): la consigliata
            return entries[0]
        status, _ = self._emitters(event_emitter)
        await status("⟦images.choose_model_window_stays_open_long⟧")
        options = [{"label": self._label(v)[:80], "description": self._use(v)[:240]} for v in entries]
        try:
            reply = await self._window(event_call, [{"id": "model", "header": header, "question": question,
                                                          "options": options, "allow_other": True}])
        except Exception as error:
            raise _Cancelled(f"⟦images.no_answer_model_choice|type=type(error).__name__⟧") from None
        if not isinstance(reply, dict) or reply.get("error"):
            raise _Cancelled("⟦images.no_answer_model_choice_2⟧")
        if reply.get("status") == "cancelled":
            raise _Cancelled("⟦images.model_choice_cancelled⟧")
        a = (reply.get("answers") or {}).get("model") or {}
        if a.get("type") == "option":
            i = a.get("option_index")
            if isinstance(i, int) and 0 <= i < len(entries):
                return entries[i]
            for v, o in zip(entries, options):
                if o["label"] == a.get("label"):
                    return v
        text = str(a.get("text") or "").strip()
        if text:
            found, _ = await self._named(text, "")
            if found:
                return found[0]
            st = self._style_by_name(text)
            if st:
                return st[1]
            raise ImageError(f"⟦images.model_not_found|text=text⟧")
        raise _Cancelled("⟦images.no_choice⟧")

    @staticmethod
    def _label(alias: str) -> str:
        """Il nome del menu senza uso, tempo e ✅ («🎨 FLUX.2 klein 9B», «🖌 Van Gogh»)."""
        return str(alias or "").split(" - ")[0].split(" · ")[0].replace("✅", "").strip()

    @staticmethod
    def _use(alias: str) -> str:
        """Uso e tempo del nome del menu («high quality · 40s»; per gli stili «stile · 30s»)."""
        a = str(alias or "")
        if " - " in a:
            return a.split(" - ", 1)[1].strip()
        if _is_style(a):   # «stile 🌈💬 · 1m30»
            pieces = [p.strip() for p in a.split(" · ")]
            return "⟦images.style_3⟧" + " · ".join(p for p in pieces[1:] if p and p != "🖌")
        return a.rsplit(" · ", 1)[-1].strip() if " · " in a else ""

    async def _menu_entries(self) -> dict:
        """{nome del menu nella forma di _flat (senza icona): un nome del menu} per le voci non 🖌."""
        output = {}
        for m in await self._menu_names():
            if _is_style(m):
                continue
            name = self._flat(self._label(m).split(" ", 1)[-1])
            if name and name not in output:
                output[name] = m
        return output

    async def _menu_suggested(self) -> list:
        """I consigliati ✅ dei gruppi del menu, nell'ordine dei gruppi (anche gli stili ✅)."""
        output, seen = [], set()
        for m in await self._menu_names():
            if "✅" in m and self._label(m) not in seen:
                seen.add(self._label(m))
                output.append(m)
        return output

    async def _default(self, request, user, metadata) -> str:
        try:
            _, _, alias, _ = await self._resolve_model(request, self._user(user), metadata)
            return alias
        except Exception:
            return ""

    async def _named(self, model, last: str):
        """(nomi del menu nominati, vero se il parametro model nomina un modello che non c'è). Prima il messaggio
        dell'utente (nome intero del menu o parola di _FAMILIES), poi il parametro model del modello di chat."""
        entries = await self._menu_entries()
        found = self._voices_in_text(self._flat(last), entries, True)
        if found:
            return found, False
        m = self._flat(model)
        if not m or m in self._NOTHING or last and not self._written_model(m, last):
            return [], False
        found = self._voices_in_text(m, entries, False)
        if not found:
            names = self._pairs(self.valves.names)   # vecchi nomi della valvola nomi
            alias = names.get(str(model).strip().lower())
            if alias:
                found = [alias]
        return found, not found

    def _written_model(self, m: str, message: str) -> bool:
        """Il nome passato dal modello di chat viene dal messaggio? Basta una sua parola, anche scritta quasi giusta, o «lo stesso modello»."""
        import difflib
        t = self._flat(message)
        words = [p for p in m.split() if len(p) > 2 and p not in ("image", "model", "modello", "turbo", "base")] or m.split()
        return bool(re.search("⟦words.same_model⟧", t)) or any(difflib.get_close_matches(p, t.split(), 1, 0.8) for p in words)

    def _voices_in_text(self, t: str, entries: dict, message: bool) -> list:
        if not t:
            return []
        borders = lambda p: r"(?<![a-z0-9])" + p + r"(?![a-z0-9])"
        if not message and t in entries:
            return [entries[t]]
        whole = [(len(n), m) for n, m in entries.items() if (len(n) >= 5 and n not in self._WITH_MARKER or not message) and re.search(borders(re.escape(n)), t)]
        if whole:
            return [max(whole)[1]]
        candidate, used = [], set()
        for word, names in self._FAMILIES.items():
            names = [entries[n] for n in names if n in entries]
            if not names:
                continue
            p = re.escape(word)
            if message and word in self._WITH_MARKER:
                others = {w for n in names for w in self._flat(self._label(n).split(" ", 1)[-1]).split()} - {word}
                p = (self._SPIES + "⟦words.article_model⟧" + p
                     + (r"|" + p + r" (?:" + "|".join(re.escape(w) for w in sorted(others)) + r")" if others else ""))
            if re.search(borders("(?:" + p + ")"), t):
                candidate = [n for n in candidate if n in names] if candidate and set(names) & set(candidate) else \
                    candidate + [n for n in names if n not in candidate]   # «flux 3» stringe «flux»
                used |= set(word.split())
        if not candidate and not message and len(t) >= 3:
            candidate = [m for n, m in entries.items() if t in n]
        if len(candidate) > 1:   # una parola del nome che distingue («9b», «nsfw», «2 step») restringe
            words = set(t.split()) - used   # «sdxl» nomina la famiglia, non «SDXL 1.0 base»
            names = {v: set(self._flat(self._label(v).split(" ", 1)[-1]).split()) for v in candidate}
            kept = [v for v in candidate if (names[v] - set().union(*(names[x] for x in candidate if x != v))) & words]
            candidate = kept or candidate
        return candidate

    def _entry_style(self, alias: str):
        """lo stile (tupla di _styles) di una voce 🖌 del menu, None se non è uno stile."""
        return next((s for s in self._styles() if self._label(s[1]) == self._label(alias)), None) if _is_style(alias) else None

    def _twin(self, style, alias: str):
        """lo stesso stile nella versione che gira sul modello («Ukiyo-e» ↔
        «Ukiyo-e FLUX.3»); None se non c'è."""
        base = re.sub(r" FLUX\.3$", "", style[0])
        for name in (base, base + " FLUX.3"):
            s = next((x for x in self._styles() if x[0] == name), None) if name != style[0] else None
            if s and self._compatible(s, alias):
                return s
        return None

    def _compatible(self, style, alias: str) -> bool:
        """Vero se lo stile gira sul modello: è la sua voce del menu o il nome contiene la sua famiglia (e non è un altro stile)."""
        name, style_alias, _, _, family = style
        a = str(alias or "").lower()
        if name.lower() in a or self._label(style_alias) == self._label(alias):
            return True
        if _is_style(a):
            return False
        return any(f.lower() in a for f in family)

    def _can_edit(self, alias: str) -> bool:
        """Vero se l'alias (ID di llama-swap o nome del menu) contiene una voce della valvola edit_models."""
        return self._edit_place(alias) is not None

    def _edit_place(self, alias: str):
        """Il posto nella valvola edit_models della prima voce contenuta nell'alias (None = non sa modificare)."""
        entries = [v.strip().lower() for v in str(self.valves.edit_models or "").split(",") if v.strip()]
        if not entries:
            return 0
        texts = [str(alias or "").lower(), self._label(alias).lower()]
        return next((i for i, v in enumerate(entries) if any(v in t for t in texts)), None)

    def _default_format(self, alias: str, style):
        """Proporzioni della valvola default_format: l'eccezione che corrisponde allo stile o al modello, se no la generale."""
        general = None
        names = [str((style or ("",))[0]).lower(), str(alias or "").lower()]
        for entry in str(self.valves.default_format or "").split(","):
            if "=" in entry:
                part, shape = (x.strip() for x in entry.split("=", 1))
                if part and any(part.lower() in n for n in names if n):
                    return _ratio(shape)
            elif entry.strip() and general is None:
                general = _ratio(entry)
        return general

    def _preferred_style(self, __user__):
        """Lo stile scelto nella preferenza «🖌 Stile» dell'utente, o None."""
        choice = _user_valve(__user__, "style").split(" · ")[0].strip().lower()
        return next((s for s in self._styles() if s[0].lower() == choice), None)

    def _asked_style(self, prompt: str, __user__, message=None):
        """(stile o None, prompt). Prima «stile Nome» / «style Nome» (anche senza la prima parola: «stile Watercolor»)
        o il nome intero nel prompt, che poi si toglie dal prompt; altrimenti il menu «🖌 Stile» dell'utente.
        Il prompt lo scrive il modello di chat: con `messaggio` (l'utente ha già scelto un modello o uno stile) contano
        solo gli stili scritti anche lì."""
        styles = self._styles()
        text = str(prompt or "")
        for style in sorted(styles, key=lambda s: -len(s[0])):
            if message is not None and not self._written_style(style, message):
                continue
            name = style[0]
            shapes = [name] + ([name.split(" ", 1)[1]] if " " in name else [])
            for shape in shapes:
                m = re.search("⟦words.style_in_prompt⟧" + re.escape(shape) + r"\b[»\"']?", text)
                if not m and shape == name:
                    m = re.search(r"(?i)[,;]?\s*\b" + re.escape(name) + r"\b", text)
                if m:
                    clean = (text[: m.start()] + text[m.end():]).strip(" ,;")
                    return style, clean or text
        return self._preferred_style(__user__), prompt

    def _alias_with_style(self, style, alias_chat: str, chosen: bool):
        """(alias da usare, nota). Il modello chiesto se è della famiglia dello stile (o è già lo stile), altrimenti
        l'alias dello stile; la nota (avviso per l'utente) solo se il modello l'aveva scelto l'utente."""
        name, style_alias, _, _, family = style
        current = str(alias_chat or "").lower()
        if name.lower() in current:
            return alias_chat, ""
        of_family = any(f.lower() in current for f in family)
        other_style = any(s[0].lower() in current for s in self._styles())
        if of_family and not other_style and chosen:   # senza un modello chiesto vale quello dello stile
            return alias_chat, ""
        if not chosen or of_family:
            return style_alias, ""
        where = ", ".join(family) if family else style_alias
        return style_alias, f"⟦images.style_works_only_image_made_instead|name=name|where=where|alias=style_alias|alias2=alias_chat⟧"

    @staticmethod
    def _pairs(text: str) -> dict:
        output = {}
        for entry in str(text or "").split(";"):
            k, sep, val = entry.partition("=")
            if sep and k.strip() and val.strip():
                output[k.strip().lower()] = val.strip()
        return output

    @staticmethod
    async def _menu_names() -> list:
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
    def _last_message(messages) -> str:
        """Il testo dell'ultimo messaggio dell'utente ('' se non c'è)."""
        for m in reversed(messages or []):
            if isinstance(m, dict) and m.get("role") == "user":
                content = m.get("content")
                if isinstance(content, list):
                    content = " ".join(str(x.get("text") or "") for x in content if isinstance(x, dict) and x.get("type") == "text")
                return str(content or "").split("\n\n[Automatic note for Lettering")[0]   # senza la nota delle etichette
        return ""

    @staticmethod
    def _asked_model(metadata) -> str:
        """Il modello di immagini scelto dall'utente nella chat ('' = il predefinito dell'amministratore)."""
        try:
            from open_webui.utils.images.connections import get_requested_image_model

            chosen = str(get_requested_image_model(metadata) or "")
        except Exception:
            return ""
        # Open WebUI lo dà come «id della connessione:nome del modello»; i nomi del menu non hanno «:»
        return chosen.split(":", 1)[1] if ":" in chosen else chosen

    def _prompt_for(self, alias: str) -> str:
        """Il testo della valvola model_prompt per questo modello ('' se nessuna voce corrisponde)."""
        name = str(alias or "").lower()
        for entry in str(self.valves.model_prompt or "").split(";"):
            if "=" not in entry:
                continue
            key, text = entry.split("=", 1)
            if key.strip() and key.strip().lower() in name:
                return text.strip().strip(",").strip()
        return ""

    def _max_images(self, alias: str) -> int:
        """Immagini di partenza ammesse per una modifica con questo modello (valvole max_images_per_model e max_edit_images)."""
        for entry in str(self.valves.max_images_per_model or "").split(","):
            if "=" in entry:
                part, number = entry.rsplit("=", 1)
                if part.strip() and part.strip().lower() in str(alias or "").lower():
                    try:
                        return max(1, int(number))
                    except ValueError:
                        pass
        return max(1, int(self.valves.max_edit_images or 1))

    def _edit_model(self, alias_chat: str) -> str:
        """Il modello di llama-swap per una modifica: quello della chat se è fra quelli che sanno modificare, altrimenti il primo della valvola."""
        entries = [entry.strip() for entry in str(self.valves.edit_models or "").split(",") if entry.strip()]
        if not entries:
            return alias_chat
        for entry in entries:
            if entry.lower() in str(alias_chat or "").lower():
                return alias_chat
        return entries[0]

    def _choose_upscaler(self, list_, alias: str) -> tuple:
        """(nome, percorso) del modello di ingrandimento, dall'elenco di /sdapi/v1/upscalers (Lanczos e Nearest non hanno percorso)."""
        suitable = {str(u["name"]): str(u["model_path"]) for u in (list_ if isinstance(list_, list) else [])
                  if isinstance(u, dict) and u.get("name") and u.get("model_path")}
        if not suitable:
            raise ImageError(
                f"⟦images.sd_server_has_no_upscale_models|alias=alias⟧"
            )
        wanted = re.sub(r"\.(pth|pt|safetensors|sft|gguf|ckpt|bin)$", "", str(self.valves.upscaler or "").strip(), flags=re.I)
        if not wanted:
            return next(iter(suitable.items()))
        for name, path in suitable.items():
            if name.lower() == wanted.lower():
                return name, path
        raise ImageError(f"⟦images.upscale_model_valve_upscaler_not_sd|wanted=wanted|join=', '.join(suitable)⟧")

    async def _dgl_job(self, session, root: str, body: dict, alias: str, label: str, start: float, deadline: float, status, title: str):
        """Manda un programma DGL a sd-server e lo segue. Restituisce (PNG, {fase: secondi})."""
        async def dgl_status(text, *a, **k):   # durante il disegno DGL sd-server non dice a che punto è, e la fase restava «preparazione»
            await status(str(text).replace("· ⟦!images.preparazione⟧ ·", "⟦images.redrawing_details⟧"), *a, **k)
        job = await self._json(session, "POST", f"{root}/sdcpp/v1/dgl/jobs", body)
        job_id = str(job.get("id") or "")
        if not job_id:
            raise ImageError(f"⟦images.sd_server_did_not_accept_dgl|json=json.dumps(job)[:300]⟧")
        final_job, phases, _ = await self._follow(session, root, job_id, alias, label, start, deadline, dgl_status, None, title)
        media = ((final_job.get("result") or {}).get("media") or [{}])[0] or {}
        png = base64.b64decode(media.get("b64_json") or "")
        if not png:
            raise ImageError("⟦images.sd_server_finished_dgl_job_but⟧")
        return png, phases

    def _compute_sizes(self, size: str, alias: str, default: str, capabilities: dict, ratio=None, level=None):
        """(larghezza, altezza, nota). size esplicita > proporzione/livello > dimensione predefinita della connessione.
        I modelli di fixed_sizes tengono la loro area: cambiano solo le proporzioni."""
        v = self.valves
        note = ""
        multiple = 16
        try:
            multiple = int(((capabilities.get("runtime") or {}).get("runtime_recipe") or {}).get("size_multiple") or 16)
        except (TypeError, ValueError, AttributeError):
            pass
        multiple = max(16, multiple)  # FLUX.2 vuole multipli di 16
        asked = _sizes(size)

        for entry in str(v.fixed_sizes or "").split(","):
            if "=" not in entry:
                continue
            part, dim = entry.split("=", 1)
            fixed = _sizes(dim)
            if part.strip() and fixed and part.strip().lower() in alias.lower():
                shape = asked or ratio
                if not shape:
                    if level:
                        note = f"this model always renders {fixed[0]}x{fixed[1]}"
                    return fixed[0], fixed[1], note
                width, height = _from_area(fixed[0] * fixed[1], shape)
                width, height = _round(width, multiple), _round(height, multiple)
                if level or (asked and (width, height) != asked):
                    note = f"this model always renders about {fixed[0] * fixed[1] / 1e6:.1f} megapixels; proportions kept"
                return width, height, note

        if asked:
            width, height = asked
        elif ratio or level:
            base = _sizes(default) or (512, 512)
            area = _AREAS.get(level) or base[0] * base[1]
            width, height = _from_area(area, ratio or base)
        else:
            width, height = _sizes(default) or (512, 512)
        return _round(width, multiple), _round(height, multiple), note

    def _edit_sizes(self, size: str, alias: str, default: str, capabilities: dict, source, ratio=None, level=None):
        """(larghezza, altezza, nota). Senza una dimensione chiesta si tengono le proporzioni della prima
        immagine di partenza (o quelle chieste), entro l'area del livello o della valvola edit_megapixel."""
        if _sizes(size):
            return self._compute_sizes(size, alias, default, capabilities)
        width0, height0 = source
        max_ = float(self.valves.edit_megapixel or 0) * 1_000_000
        if max_ <= 0:
            width_p, height_p = _sizes(default) or (512, 512)
            max_ = width_p * height_p
        if level:
            area = _AREAS[level]
        else:
            area = min(max_, max(width0 * height0, 256 * 256))
        width_c, height_c = _from_area(area, ratio or (width0, height0))
        scale = math.sqrt(area / (width0 * height0))
        asked = f"{max(64, round(width_c))}x{max(64, round(height_c))}"
        width, height, note = self._compute_sizes(asked, alias, default, capabilities)
        if not note and scale < 0.99 and not level and not ratio:
            note = (
                f"the source image is {width0}x{height0}; the result is {width}x{height} "
                "because larger edits take too long on this server"
            )
        elif note:
            note += f" (the source image is {width0}x{height0})"
        return width, height, note

    async def _follow(self, session, root, job_id, name, size, start, deadline, status, new_preview, title: str = "⟦images.image⟧"):
        """Segue il lavoro fino alla fine. Restituisce (job finale, {fase: secondi}, (passi, secondi di disegno))."""
        v = self.valves
        pause = max(0.3, float(v.poll_interval))
        every = max(2.0, float(v.status_interval))
        phases = {}  # fase -> secondi, dal tempo misurato da sd-server
        current_phase, start_phase = None, 0.0
        last_status_text, next_status = "", 0.0
        last_preview_step = None
        total_steps = 0
        seen_step, last_step_end = 0, None  # passi completati e quando (orologio di sd-server)
        errors = 0
        try:
            while True:
                if time.monotonic() >= deadline:
                    raise ImageError(f"⟦images.maximum_time_exceeded_job_cancelled|duration=_duration(deadline - start)⟧")
                try:
                    job = await self._json(session, "GET", f"{root}/sdcpp/v1/jobs/{job_id}")
                    errors = 0
                except ImageError as error:
                    if "HTTP 404" in str(error) or "HTTP 410" in str(error):
                        raise ImageError(
                            "⟦images.sd_server_was_closed_middle_job⟧"
                        ) from None
                    errors += 1
                    if errors >= _MAX_POLLING_ERRORS:
                        raise
                    await asyncio.sleep(pause)
                    continue

                condition = str(job.get("status") or "")
                p = job.get("progress") or {}
                phase = str(p.get("stage") or condition or "")
                ms_elapsed = int(p.get("elapsed_ms") or 0)
                this_start = (ms_elapsed - int(p.get("stage_elapsed_ms") or 0)) / 1000.0

                # Tempi per fase: l'inizio di una fase chiude la precedente (orologio di sd-server)
                if phase and phase != current_phase:
                    if current_phase is not None:
                        phases[current_phase] = phases.get(current_phase, 0.0) + max(0.0, this_start - start_phase)
                    current_phase, start_phase = phase, this_start
                if phase == "sampling" and p.get("total"):
                    total_steps = max(total_steps, int(p.get("total") or 0))
                    if int(p.get("completed") or 0) != seen_step:
                        seen_step, last_step_end = int(p.get("completed") or 0), ms_elapsed / 1000.0

                if condition in _TERMINALS:
                    if current_phase is not None and condition == "completed":
                        phases[current_phase] = phases.get(current_phase, 0.0) + max(0.0, ms_elapsed / 1000.0 - start_phase)
                    if condition == "failed":
                        error = job.get("error") or {}
                        raise ImageError(f"⟦images.sd_server_reported_error|error=error.get('message') or error⟧")
                    if condition == "cancelled":
                        raise ImageError("⟦images.job_was_cancelled_sd_server⟧")
                    return job, phases, (total_steps, phases.get("sampling", 0.0))

                # Anteprima nuova
                preview = job.get("preview") or {}
                if new_preview and preview.get("b64_json"):
                    key = (preview.get("pass"), preview.get("step"))
                    if key != last_preview_step:
                        last_preview_step = key
                        await new_preview(preview["b64_json"], int(preview.get("step") or 0), int(preview.get("total_steps") or 0))

                # Riga di stato: subito quando cambia la fase o il passo, altrimenti ogni "ogni" secondi
                description = _PHASES.get(phase, phase or "⟦images.running⟧")
                if phase == "sampling" and p.get("total"):
                    done = int(p.get("completed") or 0)
                    description += f"⟦images.step|min=min(done + 1, int(p['total']))|p=p['total']⟧"
                    if done > 0 and last_step_end is not None and done == seen_step:
                        per_step = (last_step_end - this_start) / done
                        description += f"⟦images.per_step|duration=_duration(per_step)⟧"
                elif phase == "tiling" and p.get("total"):
                    description += f"⟦images.of|p=int(p.get('completed') or 0)|p2=p['total']⟧"
                elif phase == "queued" and job.get("queue_position"):
                    description += f"⟦images.position|n=job['queue_position']⟧"
                text = f"{title} ({name}, {size}) · {description} · {_duration(time.monotonic() - start)}"
                now = time.monotonic()
                if description != last_status_text or now >= next_status:
                    await status(text)
                    last_status_text, next_status = description, now + every
                await asyncio.sleep(pause)
        except (ImageError, asyncio.CancelledError):
            # Tempo scaduto, errore o "Stop" nella chat: non lasciare il lavoro a consumare CPU.
            try:
                await asyncio.shield(self._json(session, "POST", f"{root}/sdcpp/v1/jobs/{job_id}/cancel", {}, reading=5))
            except Exception:
                pass
            raise

    def _preview_data_url(self, png_b64: str) -> str:
        width = max(0, int(self.valves.preview_width or 0))
        if not width:
            return f"data:image/png;base64,{png_b64}"
        try:
            from PIL import Image

            image = Image.open(io.BytesIO(base64.b64decode(png_b64)))
            if image.width < width:
                height = max(1, round(image.height * width / image.width))
                image = image.convert("RGB").resize((width, height), Image.BILINEAR)
            output = io.BytesIO()
            image.save(output, format="JPEG", quality=80)
            return "data:image/jpeg;base64," + base64.b64encode(output.getvalue()).decode("ascii")
        except Exception:
            return f"data:image/png;base64,{png_b64}"

    @staticmethod
    def _summary(total: float, loading, phases: dict, steps, final_job: dict):
        parts = ["⟦images.model_already_memory⟧" if loading is None else f"⟦images.model_loading|duration=_duration(loading)⟧"]
        times = {"total": round(total, 1), "model_load": round(loading, 1) if loading is not None else 0.0}
        wait = phases.get("queued", 0.0) + phases.get("waiting", 0.0)
        if wait >= 1:
            parts.append(f"⟦images.wait|duration=_duration(wait)⟧")
            times["queue"] = round(wait, 1)
        n_steps, drawing_sec = steps
        known = set()
        for phase, label in _SUMMARY:
            if phase not in phases:
                continue
            known.add(phase)
            seconds = phases[phase]
            if phase == "sampling" and n_steps:
                parts.append(f"⟦images.steps_per_step|n=n_steps|duration=_duration(seconds)|durata2=_duration(seconds / n_steps)⟧")
                times["steps"] = n_steps
            elif seconds >= 0.5:
                parts.append(f"{label} {_duration(seconds)}")
            times[phase] = round(seconds, 1)
        other = sum(s for f, s in phases.items() if f not in known and f not in ("queued", "waiting"))
        if other >= 1:
            parts.append(f"⟦images.other|duration=_duration(other)⟧")
        return " · ".join(parts), times
