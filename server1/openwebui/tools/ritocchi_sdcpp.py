"""
title: 🪄 Retouch (sd.cpp)
description: Upscales images, removes their background, repairs faces in photos and converts icons, charts and diagrams to SVG (stable-diffusion.cpp sd-server, BiRefNet and Unlimited-SVG via llama-swap), with progress and timings in the chat. Generated from the Images tool by ~/owui/ritocchi.py.
version: 0.14.3
"""


# Tool per Open WebUI (scritto sulla 0.13.4, chiamata degli strumenti "Native").
#
# I metodi generate_image ed edit_image si chiamano come gli strumenti di serie: in Open WebUI gli
# strumenti installati hanno la precedenza su quelli di serie con lo stesso nome
# (utils/middleware.py: "if name not in tools_dict"), quindi sui modelli che hanno
# questo tool il modello della chat usa questi, con gli stessi parametri. upscale_image è in più.
#
# Generazione e modifica (API asincrona di sd-server, vista attraverso llama-swap /upstream/<alias>):
#   1. GET  /sdcpp/v1/capabilities  -> fa caricare il modello a llama-swap (se serve); intanto
#      si legge il log di llama-swap per mostrare la percentuale di caricamento
#   2. POST /sdcpp/v1/img_gen       -> {"id": ...}; per una modifica il corpo ha in più "ref_images":
#      le immagini di partenza come PNG in base64 (examples/server/api.md, "Image Encoding Rules")
#   3. GET  /sdcpp/v1/jobs/{id}     -> progress.stage / completed / total + anteprima, fino a "completed"
#   4. il PNG viene salvato nei file di Open WebUI e allegato al messaggio come fa lo strumento di serie
#
# Ingrandimento: con sd.cpp recenti (dal master-1172, che non ha più /sdcpp/v1/upscale) un lavoro DGL
# (POST /sdcpp/v1/dgl/jobs: load_upscaler + upscale + image::encode, immagine come tensor::literal RGB) seguito
# con GET /sdcpp/v1/jobs/{id} e annullabile; il file del modello lo dice GET /sdapi/v1/upscalers (model_path).
# Con gli sd-server che hanno ancora POST /sdcpp/v1/upscale (capabilities con "image_upscale") si usa quella,
# sincrona e senza annullamento. In tutti e due i casi l'avanzamento è il tempo trascorso più, se sd-server le
# scrive nel log, la percentuale dei tasselli elaborati.
#
# Le immagini di partenza si trovano come fa edit_image di serie (tools/builtin.py e
# routers/images.py load_url_image): URL "/api/v1/files/<id>/content", id di un file, data URL,
# URL web, percorso nel terminale. In più, se il modello della chat non ne indica o ne indica una
# che non si legge, si usa l'immagine più recente della conversazione.
#
# Nota sull'intestazione: la riga "requirements" manca di proposito (aiohttp, pydantic e
# Pillow sono già nell'immagine di Open WebUI).

import asyncio
import base64
import hashlib
import io
import json
import math
import random
import re
import time
import unicodedata
from urllib.parse import quote

import aiohttp
from pydantic import BaseModel, Field

# Nomi italiani delle fasi di sd-server (progress.stage)
_FASI = {
    "queued": "in coda",
    "waiting": "in attesa che finisca un'altra immagine",
    "preparing": "preparazione",
    "conditioning": "lettura del prompt",
    "sampling": "disegno",
    "vae_encode": "codifica",
    "vae_decode": "decodifica dell'immagine",
    "upscaling": "ingrandimento",
    "adetailer": "ritocco",
    "encoding": "salvataggio del PNG",
}
# Fasi riportate nel riepilogo finale, in quest'ordine (le altre finiscono in "altro")
_RIEPILOGO = [
    ("conditioning", "prompt"),
    ("vae_encode", "codifica delle immagini di partenza"),
    ("sampling", "disegno"),
    ("vae_decode", "decodifica"),
    ("encoding", "PNG"),
]
_TERMINALI = ("completed", "failed", "cancelled")
# Barra di caricamento di sd-server nel log di llama-swap: "|#####     | 208/386 - 110.5MB/s"
# (stessa forma per i tasselli dell'ingrandimento: "|=====>    | 3/25 - 1.20s/it")
_BARRA = re.compile(r"\|[#=> .-]*\|\s*(\d+)/(\d+)")
_MAX_ERRORI_POLLING = 5
# Testi che cambiano fra generazione e modifica
_TESTI = {
    False: {
        "titolo": "Immagine",
        "manca": "Manca la descrizione dell'immagine (prompt).",
        "pronta": "Immagine pronta",
        "interrotta": "Immagine interrotta",
        "fallita": "Immagine non generata",
        "messaggio": (
            "Image shown in chat. Request complete: do not call again unless the user asked for several images. Reply in one short sentence, no links or markdown images."
        ),
    },
    True: {
        "titolo": "Modifica",
        "manca": "Manca la descrizione della modifica (prompt).",
        "pronta": "Modifica pronta",
        "interrotta": "Modifica interrotta",
        "fallita": "Immagine non modificata",
        "messaggio": (
            "Edited image shown in chat. Request complete: do not call again unless the user asked for several images. Reply in one short sentence, no links or markdown images."
        ),
    },
}


class _Segnaposto:
    """Tiene occupato il modello in llama-swap per tutta la durata di un lavoro, così le richieste che lo
    chiuderebbero (un altro modello dello stesso tipo, una chat che non ci sta in memoria) aspettano in coda.

    llama-swap non chiude un modello che ha richieste HTTP in corso: le richieste che lo dovrebbero sfrattare
    restano in coda (scheduler FIFO, verificato nel sorgente di llama-swap e provato). I lavori di
    sd-server, sa3-server e del servizio volti però sono asincroni (si avvia il lavoro e se ne chiede lo stato),
    quindi fra un controllo e l'altro llama-swap non vede niente in corso. Qui si tiene aperta per tutto il
    lavoro una POST con il corpo mandato un byte ogni 2 secondi (senza Content-Length: a pezzi): il server
    aspetta il resto del corpo e non fa niente, llama-swap la conta come richiesta in corso. Alla fine si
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

fn main() {
    unet = load_unet(weights)
    text = load_text_encoder(weights)
    vae = load_vae(@VAE@)
    image0 = @IMMAGINE@
@PASSAGGI@
    return image::encode(image@N@, format = "png")
}
"""

class ErroreImmagine(Exception):
    pass


def _durata(secondi: float) -> str:
    """'45 s', '1:05', '12:30'."""
    secondi = max(0, int(round(secondi)))
    if secondi < 60:
        return f"{secondi} s"
    return f"{secondi // 60}:{secondi % 60:02d}"


def _dimensioni(testo: str):
    m = re.match(r"^\s*(\d{2,5})\s*[x×*]\s*(\d{2,5})\s*$", str(testo or ""))
    return (int(m.group(1)), int(m.group(2))) if m else None


# Novità della 0.5.0: proporzioni e dimensione senza scrivere i pixel. Il modello della chat può
# passare aspect_ratio ("16:9", "verticale"...) e resolution ("small"/"medium"/"large"); in più due menu a
# tendina personali (UserValves, Chat Controls → Valves) valgono quando la richiesta non dice niente.
_PREDEFINITO = "predefinito · dimensione della connessione (Admin → Images)"
# Stili: (nome, voce di llama-swap, lora:forza+lora:forza, parole chiave, famiglia, sinonimi); nella valvola stili
# diventano 'Nome=voce|LoRA|parole|famiglia|sinonimi', separati da punto e virgola.
_STILI = [
    ('Franco-Belgian comic', 'img-flux2-klein-9b', 'klein9b_tuniques_bleues.safetensors:1.0', 'comic style', 'klein 9B', 'Fumetto franco-belga, fumetto francese, franco-belga, francobelga, bande dessinée, BD, French comic, fumetto europeo, European comic, Giubbe Blu, Tuniques Bleues, Blueberry, Asterix'),
    ('Ligne claire comic', 'img-flux2-klein-9b', 'klein9b_tintin_comic.safetensors:1.0', 'comic style', 'klein 9B', 'Fumetto a linea chiara, linea chiara, ligne claire, Tintin, Hergé, fumetto belga'),
    ('Vintage American comic', 'img-flux3-klein', '', '1950s American comic book panel, halftone dots, bold ink outlines', 'FLUX.3 Klein', "Fumetto americano d'epoca, fumetto americano, American comic, fumetto, comic, comics, comic book, supereroi, fumetto anni 60, fumetto vintage, Marvel"),
    ('Pratt-style watercolor comic', 'img-z-image-turbo', 'zit_hugo_pratt.safetensors:1.0', 'z_pratt_watercolor', 'Z-Image, BEYOND REALITY', 'Fumetto ad acquerello alla Pratt, Hugo Pratt, Pratt, Corto Maltese, fumetto ad acquerello'),
    ('Black and white manga', 'img-anima-turbo-12b', 'anima_urasawa_manga.safetensors:1.0', 'monochrome, greyscale, manga', 'Anima', 'Manga in bianco e nero, manga, retini, retinato, Urasawa, seinen'),
    ('Retro PC-98 anime', 'img-anima-turbo-12b', 'anima_pc98.safetensors:1.0', 'pc98gal_style', 'Anima', 'Anime retrò PC-98, PC-98, PC98, anime pixel retrò, visual novel, gal game'),
    ('1990s retro anime', 'img-one-obsession', '', 'retro artstyle, 1990s (style)', 'One Obsession, WAI, Nova Comic, Raehoshi', "Anime anni '90, anime anni 80, anime retrò, anime vintage, cel anime, Sailor Moon, Evangelion, One Obsession Retro"),
    ('Manhwa webtoon', 'img-wai-illustrious', 'il_manhwa_artstyle.safetensors:0.6', 'manhwa-artstyle', 'WAI, One Obsession, Raehoshi', 'Manhwa e webtoon, manhwa, webtoon, fumetto coreano, fumetti coreani, stile coreano, manhua, fumetto cinese, Korean comic'),
    ('Chinese ink painting', 'img-flux3-klein', '', 'traditional Chinese ink painting on rice paper', 'FLUX.3 Klein', 'Pittura cinese a inchiostro, pittura cinese, inchiostro cinese, pittura a inchiostro cinese, shuimo, guohua, Chinese ink, 水墨, 水墨风'),
    ('Sumi-e ink wash', 'img-flux2-klein-4b', 'klein4b_ars_sumie.safetensors:0.8', 'ArsMJStyle, Zen Ink Wash Sumi-e', 'klein 4B', 'Sumi-e a inchiostro, sumi-e, sumie, inchiostro giapponese, pittura giapponese a inchiostro, ink wash'),
    ('Ukiyo-e woodblock print', 'img-anima-turbo-12b', 'anima_hiroshige.safetensors:0.8', '@utagawahiroshige, ukiyo-e, woodblock_print, traditional_media', 'Anima', 'Stampa ukiyo-e, ukiyo-e, ukiyoe, stampa giapponese, xilografia giapponese, Hiroshige, Hokusai'),
    ('Ukiyo-e woodblock print FLUX.3', 'img-flux3-klein', '', 'Japanese ukiyo-e woodblock print in the style of Hiroshige', 'FLUX.3 Klein', 'Stampa ukiyo-e FLUX.3, Ukiyo-e woodblock print FLUX.3'),
    ('Art Nouveau', 'img-flux2-klein-4b', 'klein4b_ars_art_nouveau.safetensors:0.8', 'ArsMJStyle, art nouveau', 'klein 4B', 'Liberty, art nouveau, stile liberty, Mucha, Jugendstil'),
    ('Art Nouveau FLUX.3', 'img-flux3-klein', '', 'Art Nouveau poster in the style of Alphonse Mucha', 'FLUX.3 Klein', 'Liberty FLUX.3, Art Nouveau FLUX.3'),
    ('Claymation', 'img-flux2-klein-4b', 'klein4b_claymation.safetensors:1.0', 'Claymation', 'klein 4B', 'Pupazzi di plastilina, plastilina, claymation, stop motion, animazione in plastilina'),
    ('Claymation FLUX.3', 'img-flux3-klein', '', 'claymation, stop-motion plasticine figures', 'FLUX.3 Klein', 'Pupazzi di plastilina FLUX.3, Claymation FLUX.3'),
    ('Soviet propaganda poster', 'img-nova-comic', 'sdxl_soviet_poster.safetensors:1.0', 'soviet poster', 'Nova Comic, WAI, One Obsession, Raehoshi', 'Manifesto sovietico, poster sovietico, propaganda sovietica, costruttivismo, manifesto di propaganda, soviet poster'),
    ('Risograph print', 'img-anima-turbo-12b', 'anima_silbrio_risograph.safetensors:1.5', 'silbriorisograph, risograph print, traditional_media', 'Anima', 'Stampa risograph, risograph, risografia, riso print'),
    ('Ancient Egyptian mural', 'img-wai-illustrious', 'il_ep_egypt.safetensors:0.8', 'egypt, traditional media, mural, egyptian art', 'WAI, One Obsession, Raehoshi', 'Pittura murale egizia, arte egizia, pittura egizia, egizio, egiziano, affresco egizio, papiro egizio, Egyptian art'),
    ('Pompeian fresco', 'img-sdxl-base', 'sdxl_ep_pompeii.safetensors:0.9', 'PompeiiPainting', 'SDXL 1.0 base, DreamShaper, RealVisXL', 'Affresco pompeiano, affreschi pompeiani, affreschi di Pompei, Pompei, pittura romana, affresco romano, Roman fresco'),
    ('Byzantine icon', 'img-flux3-klein', '', 'Byzantine icon, egg tempera and gold leaf on wood', 'FLUX.3 Klein', 'Icona bizantina, icone bizantine, arte bizantina, bizantino, iconografia, icona ortodossa, Byzantine'),
    ('Illuminated manuscript', 'img-flux2-klein-9b', 'klein9b_ep_illumination.safetensors:0.8', 'Religious Illumination Fantasy', 'klein 9B', 'Manoscritto miniato, miniatura medievale, codice miniato, miniatura, illuminated manuscript, amanuense'),
    ('Medieval painting', 'img-flux2-klein-9b', 'klein9bbase_ep_medieval.safetensors:1.0', 'medieval painting', 'klein 9B', 'Pittura medievale, arte medievale, dipinto medievale, medievale, medioevo, medieval'),
    ('Sienese gold-ground painting', 'img-dreamshaper-xl', 'sdxl_ep_simone_martini.safetensors:0.9', 'Simone Martini Style', 'SDXL 1.0 base, DreamShaper, RealVisXL', 'Pittura senese su fondo oro, Simone Martini, fondo oro, pittura senese, scuola senese, gotico senese, gotico internazionale, Trecento'),
    ('Stained glass', 'img-flux2-klein-9b', 'klein9b_ep_stained_glass.safetensors:0.8', 'Stained Glass', 'klein 9B', 'Vetrata gotica, vetrata, vetrate, vetro colorato, vetrata colorata, stained glass window'),
    ('Stained glass FLUX.3', 'img-flux3-klein', '', 'gothic stained-glass window, lead lines, glowing coloured glass', 'FLUX.3 Klein', 'Vetrata gotica FLUX.3, Stained glass FLUX.3'),
    ('Medieval tapestry', 'img-sdxl-base', 'sdxl_ep_tapestry.safetensors:0.9', 'medieval tapestry style', 'SDXL 1.0 base, DreamShaper, RealVisXL', "Arazzo medievale, arazzo, arazzi, tapestry, unicorno nell'arazzo"),
    ('Bayeux tapestry embroidery', 'img-sdxl-base', 'sdxl_ep_bayeux.safetensors:0.9', 'bayeux', 'SDXL 1.0 base, DreamShaper, RealVisXL', 'Ricamo di Bayeux, arazzo di Bayeux, Bayeux, ricamo medievale, ricamo'),
    ('Celtic knotwork', 'img-sd15', 'sd15_ep_celtic_knotwork.safetensors:0.8', 'celtic knotwork', 'SD 1.5', 'Intrecci celtici, nodi celtici, nodo celtico, intreccio celtico, arte celtica, celtico, Book of Kells, libro di Kells'),
    ('Van Eyck Flemish painting', 'img-sdxl-base', 'sdxl_ep_van_eyck.safetensors:0.9', 'Jan van Eyck Style', 'SDXL 1.0 base, DreamShaper, RealVisXL', 'Pittura fiamminga alla van Eyck, van Eyck, Jan van Eyck, pittura fiamminga, primitivi fiamminghi, fiammingo, Flemish painting'),
    ('Old masters painting', 'img-z-image-turbo', 'zit_ep_classic_painting.safetensors:0.9', 'class1cpa1nt', 'Z-Image, BEYOND REALITY', 'Antichi maestri, pittura classica, dipinto classico, pittura rinascimentale, rinascimento, Raffaello, Leonardo, old masters'),
    ('Classical oil painting', 'img-sdxl-base', 'sdxl_ep_classipeint.safetensors:0.9', 'oil painting', 'SDXL 1.0 base, DreamShaper, RealVisXL', 'Pittura a olio classica, olio classico, dipinto a olio classico, classipeint'),
    ('Etching', 'img-flux2-klein-9b', 'klein9b_ep_etching.safetensors:0.8', 'Monochrome Graphic Etching', 'klein 9B', 'Acquaforte, incisione, incisione su rame, stampa incisa, Dürer, engraving'),
    ('Baroque painting', 'img-flux2-klein-9b', 'klein9b_ep_baroque.safetensors:0.8', 'Baroque Fantasy Realism', 'klein 9B', 'Pittura barocca, arte barocca, dipinto barocco, barocco, Baroque'),
    ('Chiaroscuro fantasy', 'img-flux2-klein-9b', 'klein9b_ep_chiaroscuro.safetensors:0.8', 'ArsMJStyle, ChiaroscuroFantasy', 'klein 9B', 'Chiaroscuro alla Caravaggio, chiaroscuro, Caravaggio, caravaggesco, alla Caravaggio, luce di candela'),
    ('Tenebrism', 'img-z-image-turbo', 'zit_ep_v67_chiaroscuro.safetensors:0.9', '(chiaroscuro), dramatic lighting, tenebrism', 'Z-Image, BEYOND REALITY', 'Tenebrismo, tenebrism, notturno caravaggesco'),
    ('Vermeer', 'img-realvisxl-v5-lightning', 'sdxl_ep_vermeer.safetensors:0.9', 'JohannesVermeerXL', 'SDXL 1.0 base, DreamShaper, RealVisXL', "Interni alla Vermeer, Vermeer, Johannes Vermeer, pittura olandese, secolo d'oro olandese, Dutch golden age"),
    ('Rococo opera', 'img-flux2-klein-9b', 'klein9b_ep_rococo_opera.safetensors:0.8', 'ArsMovieStill, movie still from a pastel-colored 1890s Rococo fantasy opera movie', 'klein 9B', 'Rococò da opera, rococò, rococo, pittura rococò, opera rococò, Settecento galante'),
    ('Bouguereau academic painting', 'img-sd15', 'sd15_ep_bouguereau.safetensors:0.8', 'neoclassical painting by William Bouguereau', 'SD 1.5', 'Pittura accademica alla Bouguereau, Bouguereau, neoclassico, neoclassicismo, pittura accademica, accademismo'),
    ('John Martin apocalyptic', 'img-realvisxl-v5-lightning', 'sdxl_ep_john_martin.safetensors:0.9', 'John Martin Style', 'SDXL 1.0 base, DreamShaper, RealVisXL', 'Apocalisse alla John Martin, John Martin, sublime, apocalittico, romanticismo apocalittico, apocalisse dipinta'),
    ('Aivazovsky seascape', 'img-flux2-klein-9b', 'klein9b_ep_aivazovsky.safetensors:0.8', 'oil painting by Ivan Aivazovsky', 'klein 9B', 'Marina alla Aivazovsky, Aivazovsky, Ajvazovskij, marina, marine, pittura di marina, seascape'),
    ('Courbet realism', 'img-wai-illustrious', 'il_ep_courbet.safetensors:0.8', 'gustavecourbet_style', 'WAI, One Obsession, Raehoshi', 'Realismo alla Courbet, Courbet, Gustave Courbet, realismo, realismo francese, pittura realista'),
    ('Shishkin forest landscape', 'img-sd15', 'sd15_ep_shishkin.safetensors:0.8', 'oil painting by Ivan Shishkin, Russian realism', 'SD 1.5', 'Bosco alla Shishkin, Shishkin, Šiškin, paesaggio russo, realismo russo, bosco russo'),
    ('Pre-Raphaelite', 'img-z-image-turbo', 'zit_ep_prerafaelite.safetensors:0.9', '(Pre-Raphaelite:1.2), meticulous detail, vivid colors', 'Z-Image, BEYOND REALITY', 'Preraffaelliti, preraffaellita, Pre-Raphaelite, Rossetti, Millais'),
    ('Waterhouse', 'img-sdxl-base', 'sdxl_ep_waterhouse.safetensors:0.9', 'John William Waterhouse Style', 'SDXL 1.0 base, DreamShaper, RealVisXL', 'Dame alla Waterhouse, Waterhouse, John William Waterhouse, stile vittoriano'),
    ('Impressionism', 'img-flux2-klein-9b', 'klein9b_ep_impressionism.safetensors:0.8', 'ArsMJStyle, Impressionism', 'klein 9B', 'Impressionismo, impressionista, pittura impressionista, Monet, Renoir, en plein air, Impressionism'),
    ('Impressionist oil painting', 'img-flux2-klein-9b', 'klein9b_ep_impressionism_oil.safetensors:0.8', 'Impressionist painting', 'klein 9B', 'Olio impressionista, dipinto impressionista a olio, impressionismo a olio'),
    ('Impressionist brushwork', 'img-sd15', 'sd15_ep_oil_brush.safetensors:0.8', 'bichu, oil painting, Impressionism', 'SD 1.5', 'Pennellata impressionista, pennellate, pennellate impressioniste, pennellata visibile'),
    ('Van Gogh', 'img-flux3-klein', '', 'painting in the style of Vincent van Gogh, thick swirling brushstrokes', 'FLUX.3 Klein', 'Alla Van Gogh, Van Gogh, Vincent van Gogh, post-impressionismo, postimpressionismo, pennellate di Van Gogh'),
    ('Klimt gold', 'img-flux3-klein', '', 'painting in the style of Gustav Klimt, gold leaf patterns', 'FLUX.3 Klein', 'Oro di Klimt, Klimt, Gustav Klimt, stile oro, Secessione viennese, secessione'),
    ('Anton Pieck illustration', 'img-sd15', 'sd15_ep_anton_pieck.safetensors:0.8', 'anton pieck style', 'SD 1.5', "Illustrazione alla Anton Pieck, Anton Pieck, Pieck, illustrazione olandese, illustrazione d'epoca"),
    ('Egon Schiele', 'img-z-image-turbo', 'zit_ep_schiele.safetensors:0.9', 'by egonschiele', 'Z-Image, BEYOND REALITY', 'Alla Egon Schiele, Schiele, Egon Schiele, espressionismo austriaco'),
    ('Munch', 'img-sdxl-base', 'sdxl_ep_munch.safetensors:0.9', 'style of Edvard Munch', 'SDXL 1.0 base, DreamShaper, RealVisXL', "Alla Munch, Munch, Edvard Munch, stile dell'Urlo"),
    ('German Expressionism', 'img-sdxl-base', 'sdxl_ep_german_expr.safetensors:0.9', 'GermanExpressionism', 'SDXL 1.0 base, DreamShaper, RealVisXL', 'Espressionismo tedesco, espressionismo, espressionista, Die Brücke, Kirchner'),
    ('Fauvism', 'img-sdxl-base', 'sdxl_ep_derain.safetensors:0.9', 'Andre Derain Style', 'SDXL 1.0 base, DreamShaper, RealVisXL', 'Fauvismo, fauves, fauve, Derain, André Derain, Matisse'),
    ('Cubism', 'img-z-image-turbo', 'zit_ep_geometric.safetensors:0.9', 'cubist painting', 'Z-Image, BEYOND REALITY', 'Cubismo, cubista, Braque, pittura cubista'),
    ('Picasso', 'img-sdxl-base', 'sdxl_ep_picasso.safetensors:0.9', 'p1c4ss0', 'SDXL 1.0 base, DreamShaper, RealVisXL', 'Alla Picasso, Picasso, Pablo Picasso, cubismo di Picasso'),
    ('Magritte surrealism', 'img-sdxl-base', 'sdxl_ep_magritte.safetensors:0.9', 'Rene Magritte Style', 'SDXL 1.0 base, DreamShaper, RealVisXL', 'Surrealismo alla Magritte, Magritte, René Magritte, surrealismo, surrealista, pittura surrealista'),
    ('Symbolic surrealism', 'img-z-image-turbo', 'zit_ep_symbolic_surreal.safetensors:0.9', '(Symbolic Surrealism, Metamorphica)', 'Z-Image, BEYOND REALITY', 'Surrealismo simbolico, metamorfosi, Dalí, Dali'),
    ('Beksinski dystopian', 'img-sd15', 'sd15_ep_beksinski.safetensors:0.8', 'by Zdzislaw Beksinski', 'SD 1.5', 'Distopia alla Beksinski, Beksinski, Beksiński, distopico, surrealismo cupo, incubo dipinto'),
    ('Giger biomechanical', 'img-sdxl-base', 'sdxl_ep_giger.safetensors:0.9', 'g1g3r', 'SDXL 1.0 base, DreamShaper, RealVisXL', 'Biomeccanico alla Giger, Giger, H. R. Giger, biomeccanico, biomeccanica'),
    ('Art Deco retro-future', 'img-flux2-klein-9b', 'klein9b_ep_art_deco_vf.safetensors:0.8', 'ARSMJSTYLE, ArtDecoVintageFuture', 'klein 9B', 'Retrofuturo Art Déco, retrofuturismo, retro-futuro, retrofuturistico, art déco fantascienza, fantascienza art déco'),
    ('Art Deco poster', 'img-z-image-turbo', 'zit_ep_art_deco_ce.safetensors:0.9', 'Art Deco poster', 'Z-Image, BEYOND REALITY', 'Manifesto Art Déco, art déco, art deco, déco, poster art déco'),
    ('Tamara de Lempicka', 'img-sdxl-base', 'sdxl_ep_lempicka.safetensors:0.9', 'Tamara De Lempicka Style', 'SDXL 1.0 base, DreamShaper, RealVisXL', 'Alla Tamara de Lempicka, Lempicka, Tamara de Lempicka, Tamara Lempicka'),
    ('Suprematism', 'img-sdxl-base', 'sdxl_ep_malevich.safetensors:0.9', 'in the style of kazimir malevich, suprematism', 'SDXL 1.0 base, DreamShaper, RealVisXL', 'Suprematismo, Malevich, Malevič, Kazimir Malevich, astrattismo geometrico'),
    ('Bauhaus and De Stijl', 'img-z-image-turbo', 'zit_ep_avantgarde.safetensors:0.9', '(Bauhaus, De Stijl:1.3), primary colors, geometric blocks', 'Z-Image, BEYOND REALITY', 'Bauhaus e De Stijl, Bauhaus, De Stijl, Mondrian, neoplasticismo, avanguardie, avanguardia'),
    ('Drip painting', 'img-sdxl-base', 'sdxl_ep_dripping.safetensors:0.9', 'Dripping Art', 'SDXL 1.0 base, DreamShaper, RealVisXL', 'Dripping alla Pollock, dripping, Pollock, Jackson Pollock, espressionismo astratto, action painting, sgocciolatura'),
    ('Pop Art', 'img-flux2-klein-9b', 'klein9bbase_ep_pop_art.safetensors:1.0', 'pop art, Ben-Day dots', 'klein 9B', 'Arte pop, pop art, Warhol, Andy Warhol, Lichtenstein, retino Ben-Day, punti Ben-Day'),
    ('Pop Art FLUX.3', 'img-flux3-klein', '', 'Pop Art in the style of Roy Lichtenstein, Ben-Day dots', 'FLUX.3 Klein', 'Arte pop FLUX.3, Pop Art FLUX.3'),
    ('Op Art', 'img-sdxl-base', 'sdxl_ep_op_art.safetensors:0.9', 'Op Art', 'SDXL 1.0 base, DreamShaper, RealVisXL', 'Arte ottica, op art, Vasarely, Bridget Riley'),
    ('MoXin ink painting', 'img-sd15', 'sd15_ep_moxin.safetensors:0.8', 'shuimobysim, traditional Chinese ink painting', 'SD 1.5', 'Inchiostro cinese MoXin, MoXin, 墨心, inchiostro cinese delicato, shuimo leggero'),
    ('Chinese landscape painting', 'img-sdxl-base', 'sdxl_ep_guohua_shanshui.safetensors:0.9', 'QIEMANCN, Chinese ink painting', 'SDXL 1.0 base, DreamShaper, RealVisXL', 'Paesaggio cinese shanshui, shanshui, paesaggio cinese, pittura di paesaggio cinese, 山水画, montagne e acqua'),
    ('Chinese watercolor', 'img-sd15', 'sd15_ep_colorwater.safetensors:0.8', 'Chinese watercolor painting', 'SD 1.5', 'Acquerello cinese, acquerelli cinesi, Colorwater, 沁彩'),
    ('Gongbi painting', 'img-sdxl-base', 'sdxl_ep_gongbi.safetensors:0.9', 'gongbi painting', 'SDXL 1.0 base, DreamShaper, RealVisXL', 'Pittura gongbi, gongbi, 工笔, pittura cinese dettagliata'),
    ('Guofeng illustration', 'img-sdxl-base', 'sdxl_ep_guofeng.safetensors:0.9', 'guofeng, chinese style', 'SDXL 1.0 base, DreamShaper, RealVisXL', 'Illustrazione guofeng, guofeng, 国风, illustrazione cinese, stile cinese moderno'),
    ('Dunhuang mural', 'img-z-image-turbo', 'zit_ep_dunhuang.safetensors:0.9', 'Dunhuang mural', 'Z-Image, BEYOND REALITY', 'Pittura murale di Dunhuang, Dunhuang, affreschi di Dunhuang, grotte di Mogao, arte buddista cinese'),
    ('Xiaorenshu line comic', 'img-sd15', 'sd15_ep_xiaorenshu.safetensors:0.8', 'lianhuanhua, Chinese comic book illustration, black and white line drawing', 'SD 1.5', 'Fumetto tascabile cinese, xiaorenshu, 小人书, fumetto cinese in bianco e nero, fumetto cinese a linee'),
    ('Chinese ink comic', 'img-sdxl-base', 'sdxl_ep_lianhuanhua.safetensors:0.9', 'Chinese ink painting, traditional media, liujiyou, comic strip panel', 'SDXL 1.0 base, DreamShaper, RealVisXL', "Fumetto cinese a inchiostro, lianhuanhua, 连环画, fumetto cinese d'epoca"),
    ('Water Margin figure painting', 'img-sd15', 'sd15_ep_water_margin.safetensors:0.8', 'Chinese traditional figure painting, Water Margin', 'SD 1.5', "Eroi del Margine dell'acqua, Water Margin, Shuihu, 水浒, Dai Dunbang, pittura di figure cinese, i briganti"),
    ('Chinese door gods', 'img-sd15', 'sd15_ep_door_gods.safetensors:0.8', 'chinese door gods', 'SD 1.5', 'Dei delle porte cinesi, dei delle porte, menshen, 门神, nianhua, stampa popolare cinese'),
    ('Kawase Hasui print', 'img-sdxl-base', 'sdxl_ep_hasui.safetensors:0.9', 'Hasui Kawase Style', 'SDXL 1.0 base, DreamShaper, RealVisXL', 'Stampa alla Kawase Hasui, Kawase Hasui, Hasui, stampa di Hasui'),
    ('Shin-hanga print', 'img-sd15', 'sd15_ep_kawase_hasui.safetensors:0.8', 'ukiyo-e, shin-hanga woodblock print', 'SD 1.5', 'Stampa shin-hanga, shin-hanga, shinhanga, 新版画'),
    ('Mughal miniature', 'img-wai-illustrious', 'il_ep_mughal.safetensors:0.8', 'mughal_art', 'WAI, One Obsession, Raehoshi', 'Miniatura moghul, moghul, Mughal, miniatura indiana, pittura moghul'),
    ('Pattachitra', 'img-wai-illustrious', 'il_ep_pattachitra.safetensors:0.8', 'pattachitra', 'WAI, One Obsession, Raehoshi', "Pittura pattachitra, pattachitra, pittura dell'Orissa, arte popolare indiana"),
    ('Madhubani painting', 'img-sd15', 'sd15_ep_madhubani.safetensors:0.8', 'madhubani painting', 'SD 1.5', 'Pittura madhubani, madhubani, mithila, arte del Bihar'),
    ('Aztec codex', 'img-sd15', 'sd15_ep_aztec.safetensors:0.8', 'aztec style', 'SD 1.5', 'Codice azteco, arte azteca, azteco, mesoamericano, arte mesoamericana'),
    ('Mexican muralism', 'img-sdxl-base', 'sdxl_ep_diego_rivera.safetensors:0.9', 'Mexican muralism, Diego Rivera style mural', 'SDXL 1.0 base, DreamShaper, RealVisXL', 'Muralismo messicano, murale messicano, Diego Rivera, muralismo'),
    ('Aboriginal dot painting', 'img-sdxl-base', 'sdxl_ep_aboriginal.safetensors:0.9', 'Aboriginalx', 'SDXL 1.0 base, DreamShaper, RealVisXL', 'Pittura aborigena a punti, arte aborigena, pittura aborigena, aborigeno, pittura a puntini, dot painting'),
    ('Metal Hurlant comic', 'img-sd15', 'sd15_ep_metal_hurlant.safetensors:0.8', 'methurlant, intricate, surreal', 'SD 1.5', 'Fumetto alla Métal Hurlant, Métal Hurlant, Metal Hurlant, Heavy Metal, Bilal, Druillet, fantascienza anni 70'),
    ('Moebius comic', 'img-sdxl-base', 'sdxl_ep_moebius.safetensors:0.9', 'Moebius (Jean Giraud) Style', 'SDXL 1.0 base, DreamShaper, RealVisXL', 'Fumetto alla Moebius, Moebius, Jean Giraud, Giraud, Arzach, linea alla Moebius'),
    ('Moebius sci-fi illustration', 'img-flux2-klein-9b', 'klein9b_ep_moebius.safetensors:0.8', 'Moebius style', 'klein 9B', 'Fantascienza alla Moebius, illustrazione alla Moebius, illustrazione fantascientifica alla Moebius'),
    ('Frazetta fantasy painting', 'img-sd15', 'sd15_ep_frazetta.safetensors:0.8', 'Frazetta, dramatic oil painting', 'SD 1.5', 'Fantasy alla Frazetta, Frazetta, Frank Frazetta, sword and sorcery'),
    ('Studio Ghibli', 'img-flux2-klein-9b', 'klein9b_ep_ghibli.safetensors:0.8', 'Studio Ghibli style', 'klein 9B', 'Alla Studio Ghibli, Ghibli, Studio Ghibli, stile Ghibli, Miyazaki, Hayao Miyazaki'),
    ('Tarot card', 'img-wai-illustrious', 'il_ep_tarot.safetensors:0.8', 'tarot_illustration_style', 'WAI, One Obsession, Raehoshi', 'Carta dei tarocchi, tarocchi, carte dei tarocchi, tarot, tarot card'),
    ('Anime illustration', 'img-flux2-klein-4b', 'klein4b_anime_koni.safetensors:1.0', 'anime_style', 'klein 4B', 'Illustrazione anime, anime, stile anime, disegno anime, anime moderno'),
    ('Epic fantasy painting', 'img-anima-turbo-12b', 'anima-greg-rutkowski-style.safetensors:1.0', '@greg rutkowski', 'Anima', 'Pittura fantasy epica, Greg Rutkowski, Rutkowski, fantasy, dipinto fantasy, pittura fantasy, fantasy epico'),
    ('Fantasy illustration', 'img-flux2-klein-9b', 'klein9b_painterly_fantasy.safetensors:0.9', 'in the style of ckpf', 'klein 9B', 'Illustrazione fantasy, concept art, illustrazione fantastica, klein Fantasy'),
    ('Oil painting', 'img-anima-turbo-12b', 'anima_painterly_v2.safetensors:1.0', 'painterly, brushstroke, impasto, oil painting \\(medium\\)', 'Anima', 'Pittura a olio, olio, dipinto a olio, quadro a olio, quadro, Anima Painterly'),
    ('Watercolor', 'img-flux2-klein-4b', 'klein4b_ars_watercolor.safetensors:1.3', 'ArsMJStyle, Watercolor', 'klein 4B', 'Acquerello, acquarello, acquerelli, dipinto ad acquerello, watercolour'),
    ('Watercolor FLUX.3', 'img-flux3-klein', '', 'loose watercolor painting on textured paper', 'FLUX.3 Klein', 'Acquerello FLUX.3, Watercolor FLUX.3'),
    ('Gouache painting', 'img-moss-image', 'moss_gouache.safetensors:1.0', 'moss_vgouache_style', 'MOSS', 'Guazzo, gouache, tempera, dipinto a tempera'),
    ('Studio portrait photo', 'img-flux2-klein-4b', 'klein4b_realistic_skin_face.safetensors:1.3+klein4b_anatomy_fixer.safetensors:0.6', 'professional photography, studio portrait', 'klein 4B', 'Ritratto in studio, ritratto, ritratto fotografico, foto ritratto, ritratto professionale, portrait, primo piano'),
    ('Everyday realistic photo', 'img-z-image-turbo', 'lenovo_ultrareal_zit.safetensors:1.0', '', 'Z-Image, BEYOND REALITY', 'Foto di tutti i giorni, foto realistica, foto vera, foto amatoriale, foto del telefono, foto col cellulare, realistic photo'),
    ('35mm film photo', 'img-z-image-turbo', 'zit_35mm_photo.safetensors:1.0', '35mm Photo, film grain', 'Z-Image, BEYOND REALITY', 'Foto su pellicola 35 mm, 35mm, 35 mm, pellicola, foto su pellicola, foto analogica, grana della pellicola, film grain, analogico'),
    ('Cinematic movie still', 'img-z-image-turbo', 'zit_cinematic_shot.safetensors:1.0', 'cinematic still image', 'Z-Image, BEYOND REALITY', 'Fotogramma da film, scena da film, cinematografico, fotogramma, still da film, inquadratura da film, cinematic'),
    ('Technicolor film look', 'img-z-image-turbo', 'technically_color_zit.safetensors:1.0', 't3chnic4lly', 'Z-Image, BEYOND REALITY', "Film in Technicolor, Technicolor, film anni 50, film d'epoca a colori, vecchio film a colori"),
    ('Pixel art sprite', 'img-flux2-klein-4b', 'klein4b_pixel_art.safetensors:1.3', 'pixel art sprite', 'klein 4B', 'Pixel art da videogioco, sprite, 8 bit, 16 bit, videogioco retrò, grafica retrò, klein Pixel art'),
    ('Pixel art sprite FLUX.3', 'img-flux3-klein', '', '16-bit pixel art game sprite, plain background', 'FLUX.3 Klein', 'Pixel art da videogioco FLUX.3, Pixel art sprite FLUX.3'),
    ('Pixel art game icon', 'img-moss-image', 'moss_pixelart16.safetensors:1.3', 'pixel art 16x16 game icon', 'MOSS', 'Icona pixel art, icona pixel, icona di gioco, icona 16x16, game icon, icona, MOSS Pixel art'),
    ('Charcoal sketch', 'img-flux3-klein', 'f3_charcoal_sketch.safetensors:1.0', '炭笔素描', 'FLUX.3 Klein', 'Carboncino, disegno a carboncino, schizzo a carboncino, charcoal, charcoal drawing'),
    ('Dark Ghibli fairytale', 'img-flux3-klein', 'f3_dark_ghibli.safetensors:1.0', 'Studio Ghibli Dark Fairytale', 'FLUX.3 Klein', 'Ghibli cupo, fiaba cupa alla Ghibli, fiaba oscura, dark Ghibli'),
    ('80s fantasy movie', 'img-flux3-klein', 'f3_80s_fantasy_movie.safetensors:1.0', 'ArsMovieStill, 80s Fantasy Movie Still', 'FLUX.3 Klein', "Film fantasy anni '80, fantasy anni 80, fantasy anni ottanta, film fantasy anni 80, 80s fantasy"),
    ('Retro film photo', 'img-flux3-klein', 'f3base_retro_film.safetensors:1.0', 'retrofilm style', 'FLUX.3 Klein', 'Pellicola retrò, foto retrò, foto anni 70, foto anni settanta, retro film'),
    ('Ink sketch', 'img-flux3-klein', 'f3_sketchator.safetensors:1.0', 'sketchator', 'FLUX.3 Klein', 'Schizzo a china, disegno a china, schizzo a penna, disegno a penna, ink sketch, pen sketch'),
    ('Opulent darkness', 'img-flux3-klein', 'f3_opulent_darkness.safetensors:1.0', 'OpulentDarkness', 'FLUX.3 Klein', 'Opulenza oscura, gotico sontuoso, dark fantasy sontuoso, opulent darkness'),
    ('Storybook illustration', 'img-flux3-klein', 'f3_artgainz_storybook.safetensors:1.0', "children's storybook illustration", 'FLUX.3 Klein', 'Libro illustrato, illustrazione per bambini, libro per bambini, albo illustrato, fiaba illustrata, storybook'),
    ('Pastel', 'img-flux3-klein', 'f3base_pastel.safetensors:1.0', 'pastelstyle', 'FLUX.3 Klein', 'Pastello, colori pastello, anime pastello, pastel'),
]
_STILI_PREDEFINITI = "; ".join(f"{n}={v}|{l}|{p}|{f}|{s}" for n, v, l, p, f, s in _STILI)
_DGL_SEEDVR2 = """var {
    dit_path = @DIT@
    vae_path = @VAE@
    seed = 42
    window_size = 5
    factor = @FATTORE@
}

fn prepare_seedvr2_frames(frames, width, height, count) {
    aligned_width = math::ceil_div(width, 16) * 16
    aligned_height = math::ceil_div(height, 16) * 16
    padded_count = math::ceil_div(count - 1, 4) * 4 + 1
    planar = tensor::permute(tensor::cast(frames, "f32"), axes = [1, 2, 3, 0])
    pixels = tensor::div(planar, 255.0)
    scaled = tensor::clamp(tensor::interpolate(pixels, [width, height], mode = "bicubic"), min = 0, max = 1)
    padded = tensor::pad(scaled, [0, aligned_width - width, 0, aligned_height - height])
    tail = tensor::full([padded_count - count], count - 1, dtype = "i64")
    indices = tensor::concat([tensor::arange(0, count), tail], axis = 0)
    extended = tensor::index_select(padded, axis = 2, indices = indices)
    return tensor::reshape(extended, [aligned_width, aligned_height, padded_count, 3, 1])
}

fn upscale_window(frames, dit, vae, embedding, factor, rng) {
    shape = tensor::shape(frames)
    width = shape[1] * factor
    height = shape[2] * factor
    count = shape[3]
    pixels = prepare_seedvr2_frames(frames, width, height, count)
    encoded = vae_encode(vae, pixels, rng = rng, posterior = "mode")
    condition_latent = vae_to_dit_latents(vae, encoded)
    encoded_shape = tensor::shape(encoded)
    mask_shape = [encoded_shape[0], encoded_shape[1], encoded_shape[2], 1, encoded_shape[4]]
    mask = tensor::full(mask_shape, 1)
    condition = { crossattn = embedding, concat = tensor::concat([condition_latent, mask], axis = 3) }
    noise = tensor::randn_like(condition_latent, rng = rng)
    sigmas = tensor::vector([1.0, 0.0])
    sampling_predictor = predictor(dit, condition)
    latent = sample(noise, sigmas, predict = sampling_predictor, method = "euler", rng = rng)
    decoded = vae_decode(vae, dit_to_vae_latents(vae, latent), dtype = "f32")
    cropped = tensor::crop(decoded, axes = [0, 1, 2], start = [0, 0, 0], size = [width, height, count])
    planar = tensor::reshape(cropped, [width, height, count, 3])
    output = tensor::cast(tensor::mul(tensor::permute(planar, axes = [3, 0, 1, 2]), 255.0), "u8")
    return output
}

fn main() {
    dit = load_dit(dit_path)
    vae = load_vae(vae_path)
    image = @IMMAGINE@
    source_frames = tensor::unsqueeze(image, axis = 3)
    rng = make_rng("cuda", seed = seed)
    embedding = seedvr2::positive_embedding(dit)
    windows = video::split_windows(source_frames, size = window_size)
    upscaled = map(windows, process = upscale_window, dit = dit, vae = vae, embedding = embedding, factor = factor, rng = rng)
    output = video::join_windows(upscaled)
    return image::encode(output[:, :, :, 0], format = "png")
}
"""
_NESSUNO_STILE = "nessuno · il modello scelto dallo strumento"
_TIPI_PREDEFINITI = ("general=img-flux2-klein-9b; photo=img-z-image-turbo; art=img-flux2-klein-9b; anime=img-anima-turbo; comics=s:Vintage American comic; "
                     "text=img-moss-image; pixel=s:Pixel art game icon; explicit=img-z-image-turbo-nsfw; "
                     "francobelgian=s:Franco-Belgian comic; bd=s:Franco-Belgian comic; bandedessinee=s:Franco-Belgian comic; "
                     "europeancomics=s:Franco-Belgian comic; frenchcomics=s:Franco-Belgian comic; architecture=img-realarchvis; "
                     "interior=img-realarchvis; sticker=img-ming-image; transparent=img-ming-image; manga=s:Black and white manga; "
                     # sinonimi che il modello di chat potrebbe usare
                     "foto=img-z-image-turbo; painting=img-flux2-klein-9b; illustration=img-flux2-klein-9b; "
                     "poster=img-moss-image; logo=img-moss-image; lettering=img-moss-image; nsfw=img-z-image-turbo-nsfw")
_NOMI_PREDEFINITI = (
    "FLUX.2 klein 4B=img-flux2-klein-4b; FLUX.2 klein 9B=img-flux2-klein-9b; Z-Image=img-z-image-turbo; "
    "Z-Image NSFW=img-z-image-turbo-nsfw; Qwen-Image 2.1=img-qwen-image-2.1-turbo; Mage-Flow=img-mage-flow-turbo; "
    "Mage-Flow Edit=img-mage-flow-edit; LUSTIFY=img-lustify-endgame; RealVisXL=img-realvisxl-v5-lightning; "
    "MiniMax-H3=img-minimax-h3-image; MiniMax-H3 2-step=img-minimax-h3-2passi; Anima Turbo 1.2=img-anima-turbo; "
    "Anima 1.2b=img-anima-turbo-12b; ERNIE-Image=img-ernie-image-turbo; Iris=img-iris-3b-turbo; MOSS-Image=img-moss-image; "
    "WAI=img-wai-illustrious; One Obsession=img-one-obsession; Nova Comic=img-nova-comic; RealArchvis=img-realarchvis; "
    "Ming-Image=img-ming-image; BEYOND REALITY=img-beyond-reality; Ideogram 4.6=img-ideogram-4.6; Raehoshi XL=img-raehoshi; "
    "SDXL 1.0 base=img-sdxl-base; SDXL base=img-sdxl-base; DreamShaper XL=img-dreamshaper-xl; Stable Diffusion 1.5=img-sd15; SD 1.5=img-sd15; "
    "FLUX.3 Klein=img-flux3-klein; FLUX.3=img-flux3-klein; FLUX 3=img-flux3-klein; flux3=img-flux3-klein")
_OPZIONI_STILE = [_NESSUNO_STILE] + [s[5].split(",")[0].strip() for s in _STILI]   # nomi italiani (primo sinonimo)
_FAMIGLIE = {
    "flux": ["img-flux2-klein-9b", "img-flux2-klein-4b", "img-flux3-klein"], "flux.2": ["img-flux2-klein-9b", "img-flux2-klein-4b"],
    "klein": ["img-flux2-klein-9b", "img-flux2-klein-4b", "img-flux3-klein"], "flux.3": ["img-flux3-klein"], "flux3": ["img-flux3-klein"],
    "anima": ["img-anima-turbo", "img-anima-turbo-12b"],
    "minimax": ["img-minimax-h3-image", "img-minimax-h3-2passi"], "h3": ["img-minimax-h3-image", "img-minimax-h3-2passi"],
    "illustrious": ["img-wai-illustrious", "img-raehoshi", "img-one-obsession"],
    "sdxl": ["img-realvisxl-v5-lightning", "img-realarchvis", "img-wai-illustrious", "img-raehoshi", "img-one-obsession",
             "img-nova-comic", "img-lustify-endgame", "img-sdxl-base", "img-dreamshaper-xl"],
    "qwen": ["img-qwen-image-2.1-turbo"], "iris": ["img-iris-3b-turbo"], "mage": ["img-mage-flow-turbo"],
    "ernie": ["img-ernie-image-turbo"], "moss": ["img-moss-image"], "ming": ["img-ming-image"], "ideogram": ["img-ideogram-4.6"],
    "beyond": ["img-beyond-reality"], "realvis": ["img-realvisxl-v5-lightning"], "realarch": ["img-realarchvis"],
    "wai": ["img-wai-illustrious"], "nova": ["img-nova-comic"], "raehoshi": ["img-raehoshi"], "dreamshaper": ["img-dreamshaper-xl"],
}
_CON_SPIA = {"anima", "iris", "nova", "ming", "moss", "beyond", "wai", "qwen", "mage", "h3"}
_SPIE = r"(?:con|usa|usando|usare|usi|prova|modello|model|with|using|use|via|tramite)"
_NIENTE = {"auto", "default", "predefinito", "automatic", "any", "none", "nessuno"}
_SENZA_NOME = ["img-flux2-klein-9b", "img-z-image-turbo", "img-qwen-image-2.1-turbo", "img-anima-turbo", "s:Watercolor",
               "s:Oil painting", "s:Epic fantasy painting", "s:Vintage American comic", "img-mage-flow-turbo", "s:Pixel art game icon"]
_OPZIONI_ACCANTO = ["img-qwen-image-2.1-turbo", "img-mage-flow-turbo", "img-flux2-klein-9b", "img-z-image-turbo", "img-iris-3b-turbo"]
# <ETICHETTE> (generata da etichette.py dalla config di llama-swap: non modificare a mano)
_ETICHETTE = {
    'img-flux2-klein-4b': ('✏️ FLUX.2 klein 4B', 'veloce, modifiche · 45s'),
    'img-z-image-turbo': ('📷 Z-Image', 'le foto migliori · 1m35'),
    'img-z-image-turbo-nsfw': ('🔓 Z-Image NSFW', 'foto senza censura · 1m35'),
    'img-flux2-klein-9b': ('🎨 FLUX.2 klein 9B', 'alta qualità · 1m30'),
    'img-flux3-klein': ('🎨 FLUX.3 Klein', 'stili artistici, scritte · 1m30'),
    'img-mage-flow-turbo': ('🔤 Mage-Flow', 'scritte, rapido · 20s'),
    'img-qwen-image-2.1-turbo': ('🏆 Qwen-Image 2.1', 'qualità massima · 2m30'),
    'img-lustify-endgame': ('🔓 LUSTIFY', 'foto senza censura, rapido · 1m'),
    'img-realvisxl-v5-lightning': ('📷 RealVisXL', 'foto, rapido · 45s'),
    'img-minimax-h3-image': ('🧷 MiniMax-H3-Image', 'immagini di riferimento · 1m45'),
    'img-mage-flow-edit': ('🪄 Mage-Flow Edit', 'modifiche · 40s'),
    'img-anima-turbo': ('🌸 Anima Turbo 1.2', 'anime, il migliore · 45s'),
    'img-ernie-image-turbo': ('📰 ERNIE-Image Turbo', 'testi lunghi · 2m15'),
    'img-iris-3b-turbo': ('⭐ Iris-3B Turbo', 'per tutti i giorni · 2m45'),
    'img-anima-turbo-12b': ('🌸 Anima 1.2b', 'anime, colori piatti · 50s'),
    'img-moss-image': ('🔤 MOSS-Image', 'scritte, poster, stili · 1m10'),
    'img-wai-illustrious': ('🌸 WAI v17', 'anime, il più diffuso · 1m15'),
    'img-one-obsession': ('🌸 One Obsession', 'anime, retrò · 1m15'),
    'img-raehoshi': ('🌸 Raehoshi XL', 'anime, colori puliti · 1m15'),
    'img-nova-comic': ('🗯 Nova Comic XL', 'fumetto occidentale · 1m35'),
    'img-sdxl-base': ('🧱 SDXL 1.0 base', 'classico, stili pittorici · 1m10'),
    'img-dreamshaper-xl': ('🧱 DreamShaper XL', 'artistico, rapido · 1m15'),
    'img-sd15': ('🧱 SD 1.5', 'vecchio classico, 2 passate · 1m15'),
    'img-minimax-h3-2passi': ('🧩 MiniMax-H3 2 passi', 'riferimenti, rapido · 50s'),
    'img-realarchvis': ('🏛 RealArchvis XL', 'architettura, interni · 2m40'),
    'img-ideogram-4.6': ('🔤 Ideogram 4.6', 'poster, titoli · 3m40'),
    'img-ming-image': ('🪧 Ming-Image Design', 'poster, sfondo trasparente · 3m25'),
    'img-beyond-reality': ('📷 BEYOND REALITY', 'foto ancora più vere · 2m35'),
    's:Franco-Belgian comic': ('🖌 Fumetto franco-belga', 'stile su FLUX.2 klein 9B · 1m40'),
    's:Ligne claire comic': ('🖌 Fumetto a linea chiara', 'stile su FLUX.2 klein 9B · 1m30'),
    's:Vintage American comic': ("🖌 Fumetto americano d'epoca", 'stile su FLUX.3 Klein · 1m30'),
    's:Pratt-style watercolor comic': ('🖌 Fumetto ad acquerello alla Pratt', 'stile su Z-Image · 1m45'),
    's:Black and white manga': ('🖌 Manga in bianco e nero', 'stile su Anima 1.2b · 1m'),
    's:Retro PC-98 anime': ('🖌 Anime retrò PC-98', 'stile su Anima 1.2b · 1m'),
    's:1990s retro anime': ("🖌 Anime anni '90", 'stile su One Obsession · 1m10'),
    's:Manhwa webtoon': ('🖌 Manhwa e webtoon', 'stile su WAI v17 · 1m20'),
    's:Chinese ink painting': ('🖌 Pittura cinese a inchiostro', 'stile su FLUX.3 Klein · 1m30'),
    's:Sumi-e ink wash': ('🖌 Sumi-e a inchiostro', 'stile su FLUX.2 klein 4B · 50s'),
    's:Ukiyo-e woodblock print': ('🖌 Stampa ukiyo-e', 'stile su Anima 1.2b · 45s'),
    's:Ukiyo-e woodblock print FLUX.3': ('🖌 Stampa ukiyo-e FLUX.3', 'stile su FLUX.3 Klein · 1m30'),
    's:Art Nouveau': ('🖌 Liberty', 'stile su FLUX.2 klein 4B · 55s'),
    's:Art Nouveau FLUX.3': ('🖌 Liberty FLUX.3', 'stile su FLUX.3 Klein · 1m30'),
    's:Claymation': ('🖌 Pupazzi di plastilina', 'stile su FLUX.2 klein 4B · 55s'),
    's:Claymation FLUX.3': ('🖌 Pupazzi di plastilina FLUX.3', 'stile su FLUX.3 Klein · 1m30'),
    's:Soviet propaganda poster': ('🖌 Manifesto sovietico', 'stile su Nova Comic XL · 1m50'),
    's:Risograph print': ('🖌 Stampa risograph', 'stile su Anima 1.2b · 50s'),
    's:Ancient Egyptian mural': ('🖌 Pittura murale egizia', 'stile su WAI v17 · 1m20'),
    's:Pompeian fresco': ('🖌 Affresco pompeiano', 'stile su SDXL 1.0 base · 1m25'),
    's:Byzantine icon': ('🖌 Icona bizantina', 'stile su FLUX.3 Klein · 1m30'),
    's:Illuminated manuscript': ('🖌 Manoscritto miniato', 'stile su FLUX.2 klein 9B · 1m35'),
    's:Medieval painting': ('🖌 Pittura medievale', 'stile su FLUX.2 klein 9B · 1m35'),
    's:Sienese gold-ground painting': ('🖌 Pittura senese su fondo oro', 'stile su DreamShaper XL · 1m25'),
    's:Stained glass': ('🖌 Vetrata gotica', 'stile su FLUX.2 klein 9B · 1m35'),
    's:Stained glass FLUX.3': ('🖌 Vetrata gotica FLUX.3', 'stile su FLUX.3 Klein · 1m30'),
    's:Medieval tapestry': ('🖌 Arazzo medievale', 'stile su SDXL 1.0 base · 1m20'),
    's:Bayeux tapestry embroidery': ('🖌 Ricamo di Bayeux', 'stile su SDXL 1.0 base · 1m20'),
    's:Celtic knotwork': ('🖌 Intrecci celtici', 'stile su SD 1.5 · 1m25'),
    's:Van Eyck Flemish painting': ('🖌 Pittura fiamminga alla van Eyck', 'stile su SDXL 1.0 base · 1m20'),
    's:Old masters painting': ('🖌 Antichi maestri', 'stile su Z-Image · 1m45'),
    's:Classical oil painting': ('🖌 Pittura a olio classica', 'stile su SDXL 1.0 base · 1m20'),
    's:Etching': ('🖌 Acquaforte', 'stile su FLUX.2 klein 9B · 1m35'),
    's:Baroque painting': ('🖌 Pittura barocca', 'stile su FLUX.2 klein 9B · 1m35'),
    's:Chiaroscuro fantasy': ('🖌 Chiaroscuro alla Caravaggio', 'stile su FLUX.2 klein 9B · 1m45'),
    's:Tenebrism': ('🖌 Tenebrismo', 'stile su Z-Image · 1m45'),
    's:Vermeer': ('🖌 Interni alla Vermeer', 'stile su RealVisXL · 50s'),
    's:Rococo opera': ('🖌 Rococò da opera', 'stile su FLUX.2 klein 9B · 1m45'),
    's:Bouguereau academic painting': ('🖌 Pittura accademica alla Bouguereau', 'stile su SD 1.5 · 1m25'),
    's:John Martin apocalyptic': ('🖌 Apocalisse alla John Martin', 'stile su RealVisXL · 50s'),
    's:Aivazovsky seascape': ('🖌 Marina alla Aivazovsky', 'stile su FLUX.2 klein 9B · 1m35'),
    's:Courbet realism': ('🖌 Realismo alla Courbet', 'stile su WAI v17 · 1m25'),
    's:Shishkin forest landscape': ('🖌 Bosco alla Shishkin', 'stile su SD 1.5 · 1m25'),
    's:Pre-Raphaelite': ('🖌 Preraffaelliti', 'stile su Z-Image · 1m45'),
    's:Waterhouse': ('🖌 Dame alla Waterhouse', 'stile su SDXL 1.0 base · 1m20'),
    's:Impressionism': ('🖌 Impressionismo', 'stile su FLUX.2 klein 9B · 1m35'),
    's:Impressionist oil painting': ('🖌 Olio impressionista', 'stile su FLUX.2 klein 9B · 1m30'),
    's:Impressionist brushwork': ('🖌 Pennellata impressionista', 'stile su SD 1.5 · 1m20'),
    's:Van Gogh': ('🖌 Alla Van Gogh', 'stile su FLUX.3 Klein · 1m30'),
    's:Klimt gold': ('🖌 Oro di Klimt', 'stile su FLUX.3 Klein · 1m30'),
    's:Anton Pieck illustration': ('🖌 Illustrazione alla Anton Pieck', 'stile su SD 1.5 · 1m25'),
    's:Egon Schiele': ('🖌 Alla Egon Schiele', 'stile su Z-Image · 1m40'),
    's:Munch': ('🖌 Alla Munch', 'stile su SDXL 1.0 base · 1m20'),
    's:German Expressionism': ('🖌 Espressionismo tedesco', 'stile su SDXL 1.0 base · 1m20'),
    's:Fauvism': ('🖌 Fauvismo', 'stile su SDXL 1.0 base · 1m20'),
    's:Cubism': ('🖌 Cubismo', 'stile su Z-Image · 1m40'),
    's:Picasso': ('🖌 Alla Picasso', 'stile su SDXL 1.0 base · 1m25'),
    's:Magritte surrealism': ('🖌 Surrealismo alla Magritte', 'stile su SDXL 1.0 base · 1m20'),
    's:Symbolic surrealism': ('🖌 Surrealismo simbolico', 'stile su Z-Image · 1m45'),
    's:Beksinski dystopian': ('🖌 Distopia alla Beksinski', 'stile su SD 1.5 · 1m20'),
    's:Giger biomechanical': ('🖌 Biomeccanico alla Giger', 'stile su SDXL 1.0 base · 1m25'),
    's:Art Deco retro-future': ('🖌 Retrofuturo Art Déco', 'stile su FLUX.2 klein 9B · 1m35'),
    's:Art Deco poster': ('🖌 Manifesto Art Déco', 'stile su Z-Image · 1m40'),
    's:Tamara de Lempicka': ('🖌 Alla Tamara de Lempicka', 'stile su SDXL 1.0 base · 1m20'),
    's:Suprematism': ('🖌 Suprematismo', 'stile su SDXL 1.0 base · 1m20'),
    's:Bauhaus and De Stijl': ('🖌 Bauhaus e De Stijl', 'stile su Z-Image · 1m40'),
    's:Drip painting': ('🖌 Dripping alla Pollock', 'stile su SDXL 1.0 base · 1m20'),
    's:Pop Art': ('🖌 Arte pop', 'stile su FLUX.2 klein 9B · 1m35'),
    's:Pop Art FLUX.3': ('🖌 Arte pop FLUX.3', 'stile su FLUX.3 Klein · 1m30'),
    's:Op Art': ('🖌 Arte ottica', 'stile su SDXL 1.0 base · 1m20'),
    's:MoXin ink painting': ('🖌 Inchiostro cinese MoXin', 'stile su SD 1.5 · 1m25'),
    's:Chinese landscape painting': ('🖌 Paesaggio cinese shanshui', 'stile su SDXL 1.0 base · 1m15'),
    's:Chinese watercolor': ('🖌 Acquerello cinese', 'stile su SD 1.5 · 1m25'),
    's:Gongbi painting': ('🖌 Pittura gongbi', 'stile su SDXL 1.0 base · 1m30'),
    's:Guofeng illustration': ('🖌 Illustrazione guofeng', 'stile su SDXL 1.0 base · 1m20'),
    's:Dunhuang mural': ('🖌 Pittura murale di Dunhuang', 'stile su Z-Image · 1m40'),
    's:Xiaorenshu line comic': ('🖌 Fumetto tascabile cinese', 'stile su SD 1.5 · 1m25'),
    's:Chinese ink comic': ('🖌 Fumetto cinese a inchiostro', 'stile su SDXL 1.0 base · 1m20'),
    's:Water Margin figure painting': ("🖌 Eroi del Margine dell'acqua", 'stile su SD 1.5 · 1m20'),
    's:Chinese door gods': ('🖌 Dei delle porte cinesi', 'stile su SD 1.5 · 1m20'),
    's:Kawase Hasui print': ('🖌 Stampa alla Kawase Hasui', 'stile su SDXL 1.0 base · 1m20'),
    's:Shin-hanga print': ('🖌 Stampa shin-hanga', 'stile su SD 1.5 · 1m25'),
    's:Mughal miniature': ('🖌 Miniatura moghul', 'stile su WAI v17 · 1m20'),
    's:Pattachitra': ('🖌 Pittura pattachitra', 'stile su WAI v17 · 1m20'),
    's:Madhubani painting': ('🖌 Pittura madhubani', 'stile su SD 1.5 · 1m25'),
    's:Aztec codex': ('🖌 Codice azteco', 'stile su SD 1.5 · 1m20'),
    's:Mexican muralism': ('🖌 Muralismo messicano', 'stile su SDXL 1.0 base · 1m20'),
    's:Aboriginal dot painting': ('🖌 Pittura aborigena a punti', 'stile su SDXL 1.0 base · 1m20'),
    's:Metal Hurlant comic': ('🖌 Fumetto alla Métal Hurlant', 'stile su SD 1.5 · 1m25'),
    's:Moebius comic': ('🖌 Fumetto alla Moebius', 'stile su SDXL 1.0 base · 1m20'),
    's:Moebius sci-fi illustration': ('🖌 Fantascienza alla Moebius', 'stile su FLUX.2 klein 9B · 1m35'),
    's:Frazetta fantasy painting': ('🖌 Fantasy alla Frazetta', 'stile su SD 1.5 · 1m25'),
    's:Studio Ghibli': ('🖌 Alla Studio Ghibli', 'stile su FLUX.2 klein 9B · 1m35'),
    's:Tarot card': ('🖌 Carta dei tarocchi', 'stile su WAI v17 · 1m20'),
    's:Anime illustration': ('🖌 Illustrazione anime', 'stile su FLUX.2 klein 4B · 50s'),
    's:Epic fantasy painting': ('🖌 Pittura fantasy epica', 'stile su Anima 1.2b · 45s'),
    's:Fantasy illustration': ('🖌 Illustrazione fantasy', 'stile su FLUX.2 klein 9B · 1m35'),
    's:Oil painting': ('🖌 Pittura a olio', 'stile su Anima 1.2b · 45s'),
    's:Watercolor': ('🖌 Acquerello', 'stile su FLUX.2 klein 4B · 50s'),
    's:Watercolor FLUX.3': ('🖌 Acquerello FLUX.3', 'stile su FLUX.3 Klein · 1m30'),
    's:Gouache painting': ('🖌 Guazzo', 'stile su MOSS-Image · 1m25'),
    's:Studio portrait photo': ('🖌 Ritratto in studio', 'stile su FLUX.2 klein 4B · 55s'),
    's:Everyday realistic photo': ('🖌 Foto di tutti i giorni', 'stile su Z-Image · 1m45'),
    's:35mm film photo': ('🖌 Foto su pellicola 35 mm', 'stile su Z-Image · 1m45'),
    's:Cinematic movie still': ('🖌 Fotogramma da film', 'stile su Z-Image · 1m45'),
    's:Technicolor film look': ('🖌 Film in Technicolor', 'stile su Z-Image · 1m45'),
    's:Pixel art sprite': ('🖌 Pixel art da videogioco', 'stile su FLUX.2 klein 4B · 45s'),
    's:Pixel art sprite FLUX.3': ('🖌 Pixel art da videogioco FLUX.3', 'stile su FLUX.3 Klein · 1m30'),
    's:Pixel art game icon': ('🖌 Icona pixel art', 'stile su MOSS-Image · 1m10'),
    's:Charcoal sketch': ('🖌 Carboncino', 'stile su FLUX.3 Klein · 1m40'),
    's:Dark Ghibli fairytale': ('🖌 Ghibli cupo', 'stile su FLUX.3 Klein · 1m40'),
    's:80s fantasy movie': ("🖌 Film fantasy anni '80", 'stile su FLUX.3 Klein · 1m40'),
    's:Retro film photo': ('🖌 Pellicola retrò', 'stile su FLUX.3 Klein · 1m40'),
    's:Ink sketch': ('🖌 Schizzo a china', 'stile su FLUX.3 Klein · 1m40'),
    's:Opulent darkness': ('🖌 Opulenza oscura', 'stile su FLUX.3 Klein · 1m40'),
    's:Storybook illustration': ('🖌 Libro illustrato', 'stile su FLUX.3 Klein · 1m40'),
    's:Pastel': ('🖌 Pastello', 'stile su FLUX.3 Klein · 1m40'),
}
# </ETICHETTE>


class _Annullata(Exception):
    """L'utente non ha scelto il modello (Cancel, nessuna risposta): non si fa niente."""
_PREDEFINITO_FORMATO = "predefinito · 4:3 (icone 1:1)"
_OPZIONI_FORMATO = [
    _PREDEFINITO_FORMATO,
    "quadrato · 1:1",
    "verticale · 2:3, ritratto",
    "verticale · 3:4",
    "verticale · 9:16, schermo del telefono",
    "orizzontale · 3:2, foto",
    "orizzontale · 4:3",
    "orizzontale · 16:9, schermo",
    "panoramico · 21:9",
]
_OPZIONI_DIMENSIONE = [
    _PREDEFINITO,
    "piccola · circa 512×512, la più rapida",
    "media · circa 768×768, circa 2 volte il tempo",
    "grande · circa 1024×1024, circa 4 volte il tempo",
]
_AREE = {"piccola": 512 * 512, "media": 768 * 768, "grande": 1024 * 1024}
_PAROLE_DIMENSIONE = {
    "small": "piccola", "piccola": "piccola", "piccolo": "piccola", "s": "piccola", "low": "piccola", "fast": "piccola",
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


def _valvola_utente(__user__, nome: str) -> str:
    """Una preferenza dell'utente: Open WebUI passa le UserValves come oggetto o come dizionario."""
    valvole = (__user__ or {}).get("valves") if isinstance(__user__, dict) else None
    if isinstance(valvole, dict):
        return str(valvole.get(nome) or "")
    return str(getattr(valvole, nome, "") or "")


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


def _senza_dgl(png: bytes) -> bytes:
    """Il PNG senza i blocchi di testo con chiave «dgl»; gli altri blocchi restano identici. Se non è un PNG integro, com'è."""
    firma = b"\x89PNG\r\n\x1a\n"
    if not png.startswith(firma):
        return png
    pezzi, i = [firma], len(firma)
    while i + 12 <= len(png):
        fine = i + 12 + int.from_bytes(png[i:i + 4], "big")
        if fine > len(png):
            return png
        tipo = png[i + 4:i + 8]
        if not (tipo in (b"tEXt", b"zTXt", b"iTXt") and png[i + 8:fine - 4].split(b"\0", 1)[0] == b"dgl"):
            pezzi.append(png[i:fine])
        i = fine
        if tipo == b"IEND":
            return b"".join(pezzi)
    return png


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



_VUOTE = {"stile", "style", "di", "da", "del", "della", "in", "a", "al", "alla", "allo", "con", "e", "the", "of", "like", "un",
          "uno", "una", "il", "lo", "la", "look", "tipo", "come", "image", "immagine", "per", "in", "an"}
# parole troppo generiche per scegliere da sole uno stile (le copre già kind)
_GENERICHE = {"foto", "photo", "fotografia", "photography", "pittura", "painting", "dipinto", "disegno", "illustrazione",
              "illustration", "realistico", "realistic", "arte", "art", "nessuno", "none", "no", "default"}

_SOLO_CON_STILE = {"fumetto", "fumetti", "comic", "comics", "comic book", "manga", "anime", "fantasy", "olio", "quadro", "ritratto", "portrait",
                   "primo piano", "icona", "sprite", "pellicola", "analogico", "tempera", "rinascimento", "fotogramma", "supereroi", "bd",
                   "aborigeno", "apocalittico", "arazzi", "arazzo", "azteco", "barocco", "bauhaus", "bizantino", "celtico", "cubista", "distopico", "egiziano", "egizio", "espressionista", "fiammingo", "impressionista", "marina", "marine", "medieval", "medievale", "medioevo", "mesoamericano", "miniatura", "neoclassico", "pennellate", "realismo", "ricamo", "rinascimento", "sublime", "surrealista", "vetrata", "vetrate"}
# sinonimi che sono personaggi, opere o autori: da soli sono il soggetto dell'immagine, valgono con «stile X» o «alla X»
_SOGGETTI = {"tintin", "herge", "corto maltese", "hugo pratt", "pratt", "asterix", "blueberry", "giubbe blu", "tuniques bleues", "marvel",
             "sailor moon", "evangelion", "urasawa", "greg rutkowski", "rutkowski", "raffaello",
             "aivazovsky", "ajvazovskij", "andre derain", "andy warhol", "anton pieck", "beksinski", "bilal", "bouguereau", "braque", "bridget riley", "caravaggio", "courbet", "dai dunbang", "dali", "derain", "diego rivera", "druillet", "dunhuang", "durer", "edvard munch", "egon schiele", "frank frazetta", "frazetta", "giger", "giraud", "gustav klimt", "gustave courbet", "h r giger", "hasui", "hayao miyazaki", "jackson pollock", "jan van eyck", "jean giraud", "johannes vermeer", "john martin", "john william waterhouse", "kawase hasui", "kazimir malevich", "kirchner", "klimt", "lempicka", "leonardo", "lichtenstein", "magritte", "malevic", "malevich", "matisse", "millais", "miyazaki", "moebius", "mondrian", "monet", "munch", "pablo picasso", "picasso", "pieck", "pollock", "pompei", "raffaello", "rene magritte", "renoir", "rossetti", "schiele", "shishkin", "simone martini", "siskin", "tamara de lempicka", "tamara lempicka", "van eyck", "van gogh", "vasarely", "vermeer", "vincent van gogh", "warhol", "waterhouse"}
# la fine di un testo (nella forma di _piatto) che nega lo stile scritto subito dopo: «non in», «senza», «niente», «not in»...
_NEGATO = re.compile(r"(?:^| )(?:non|senza|niente|nessuno|mai|no|not|without|never|don t)(?: (?:e|in|nel|nello|nella|a|ad|al|con|il|lo|la|l|un|uno|una|di|"
                     r"stile|style|voglio|vorrei|usar\w*|far\w*|disegnar\w*|the|an|any|use|of))*$")


def _piatto(testo) -> str:
    """Minuscole, senza accenti, punteggiatura → spazi: «Bande dessinée» → "bande dessinee"."""
    t = unicodedata.normalize("NFKD", str(testo or "").lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^a-z0-9]+", " ", t).split())


def _scegli_stile(richiesto, voci: list, alias: str = ""):
    """Lo stile per il testo chiesto: nome o sinonimo uguale; poi la forma (nome o sinonimo) contenuta nel testo, a
    parole intere, con le parole più specifiche (una parola che compare in più stili, come «fumetto», vale poco); poi
    il testo contenuto in una forma (oltre 3 lettere; prima la famiglia del modello scelto, poi la forma più corta); poi
    le parole in comune, se indicano uno stile solo; altrimenti None."""
    k = _piatto(richiesto)
    if not k or k.startswith("nessuno") or k in _GENERICHE:
        return None
    forme = [(_piatto(f), v) for v in voci for f in [v["nome"]] + v.get("sinonimi", []) if _piatto(f)]
    for f, v in forme:
        if f == k:
            return v
    stili_di = {}
    for f, v in forme:
        for p in f.split():
            stili_di.setdefault(p, set()).add(v["nome"])
    dentro = [(sum(1 / len(stili_di[p]) for p in f.split() if p not in _VUOTE), len(f), v) for f, v in forme if f" {f} " in f" {k} "]
    if dentro:
        return max(dentro, key=lambda x: (x[0], x[1]))[2]
    if len(k) > 3:
        simili = [(f, v) for f, v in forme if f" {k} " in f" {f} "]
        if simili:
            adatti = [x for x in simili if any(p.lower() in str(alias or "").lower() for p in x[1]["famiglia"])]
            return min(adatti or simili, key=lambda x: len(x[0]))[1]
    parole = set(k.split()) - _VUOTE
    punti = {}
    for f, v in forme:
        n = len(parole & set(f.split()))
        if n:
            punti[v["nome"]] = max(punti.get(v["nome"], 0), n)
    if punti:
        meglio = max(punti.values())
        primi = [n for n, p in punti.items() if p == meglio]
        if len(primi) == 1:
            return next(v for v in voci if v["nome"] == primi[0])
    return None


_SVG_FATTI = {}  # id della risposta -> impronte delle immagini già convertite: una conversione per immagine a ogni richiesta


def _quadro_svg(immagine, lato: int = 2048) -> bytes:
    """PNG lato×lato con l'immagine intera al centro su grigio 127: la vista unica che Unlimited-SVG si aspetta."""
    from PIL import Image

    if immagine.mode != "RGB":
        immagine = immagine.convert("RGBA")
        immagine = Image.alpha_composite(Image.new("RGBA", immagine.size, (255, 255, 255, 255)), immagine).convert("RGB")
    scala = lato / max(immagine.size)
    immagine = immagine.resize((max(1, round(immagine.width * scala)), max(1, round(immagine.height * scala))), Image.BICUBIC)
    quadro = Image.new("RGB", (lato, lato), (127, 127, 127))
    quadro.paste(immagine, ((lato - immagine.width) // 2, (lato - immagine.height) // 2))
    uscita = io.BytesIO()
    quadro.save(uscita, "PNG", compress_level=1)
    return uscita.getvalue()


_PAROLE_ITALIANE = frozenset("""il gli della delle degli dello del dei nel nella nelle nei negli sul sulla sulle sui dal dalla
    alla alle agli allo una uno che con sono molto più sopra sotto mentre anche questo questa quello quella davanti dietro
    accanto dentro fuori tra fra stile foto immagine disegno ritratto colori sfondo piccolo piccola grande vecchio vecchia
    bambino bambina ragazzo ragazza donna uomo gatto cane casa cielo mare notte giorno sole luna albero fiori""".split())


def _non_inglese(testo: str) -> bool:
    """Vero se il prompt sembra scritto in un'altra lingua: due parole italiane comuni, lettere ceche o un terzo delle
    lettere non latine. Un falso allarme costa solo la traduzione (il testo inglese torna uguale)."""
    t = str(testo or "")
    parole = set(re.findall(r"[^\W\d_]+", t.lower()))
    if len(parole & _PAROLE_ITALIANE) >= 2:
        return True
    if re.search(r"[ěščřžůňťďĚŠČŘŽŮŇŤĎ]", t):
        return True
    lettere = [c for c in t if c.isalpha()]
    altre = sum(1 for c in lettere if not ("LATIN" in unicodedata.name(c, "")))
    return bool(lettere) and altre / len(lettere) > 0.3


def _in_ciclo(testo: str) -> bool:
    """Vero se il modello ripete lo stesso pezzo di codice."""
    return len(testo) > 8000 and testo[-8000:].count(testo[-160:]) >= 12


def _attributi_unici(codice: str) -> str:
    """Tiene solo il primo di ogni attributo ripetuto nello stesso elemento (codice già riscritto da lxml: virgolette doppie)."""
    def elemento(m):
        visti = set()

        def attributo(a):
            doppio = a.group(1) in visti
            visti.add(a.group(1))
            return "" if doppio else a.group(0)

        return re.sub(r'\s+([\w:.-]+)="[^"]*"', attributo, m.group(0))

    return re.sub(r'<[A-Za-z][^\s<>/]*(?:\s+[\w:.-]+="[^"]*")+', elemento, codice)


def _estrai_svg(testo: str, larghezza: int, altezza: int) -> bytes:
    """L'SVG nella risposta del modello: XML riparato se non è valido (o chiuso se incompleto), senza script né collegamenti
    esterni, ritagliato sulle proporzioni dell'immagine (la tela del modello è quadrata, con bordi grigi)."""
    from lxml import etree

    inizio, fine = testo.find("<svg"), testo.rfind("</svg>")
    if inizio < 0:
        raise ErroreImmagine("il modello non ha scritto un SVG.")
    fine = fine + 6 if fine > inizio else testo.rfind(">") + 1
    codice = re.sub(r"&(?!#?\w+;)", "&amp;", testo[inizio:fine])
    if "xmlns=" not in codice[:codice.find(">")]:
        codice = codice.replace("<svg", '<svg xmlns="http://www.w3.org/2000/svg"', 1)
    if "xlink:" in codice and "xmlns:xlink=" not in codice:
        codice = codice.replace("<svg", '<svg xmlns:xlink="http://www.w3.org/1999/xlink"', 1)
    radice = etree.fromstring(codice.encode("utf-8"), etree.XMLParser(recover=True, resolve_entities=False, no_network=True))
    if radice is None or not len(radice):
        raise ErroreImmagine("l'SVG scritto dal modello è illeggibile.")
    try:  # da qui in poi solo XML valido: i browser rifiutano tutto il disegno per un solo errore
        radice = etree.fromstring(_attributi_unici(etree.tostring(radice, encoding="unicode")).encode("utf-8"),
                                  etree.XMLParser(resolve_entities=False, no_network=True))
    except etree.XMLSyntaxError as errore:
        raise ErroreImmagine(f"l'SVG scritto dal modello non è valido ({errore}).")
    for nodo in list(radice.iter()):
        if not isinstance(nodo.tag, str):
            continue
        if etree.QName(nodo).localname.lower() in ("script", "foreignobject"):
            if nodo.getparent() is not None:
                nodo.getparent().remove(nodo)
            continue
        for nome, valore in list(nodo.attrib.items()):
            locale = etree.QName(nome).localname.lower()
            interno = valore.strip().lower().startswith(("#", "data:image/png", "data:image/jpeg", "data:image/webp"))
            if locale.startswith("on") or (locale == "href" and not interno):
                del nodo.attrib[nome]
    numeri = [float(x) for x in re.findall(r"-?\d+(?:\.\d+)?", radice.get("viewBox") or "")]
    if len(numeri) != 4:
        lati = [re.match(r"\d+(?:\.\d+)?", radice.get(k) or "") for k in ("width", "height")]
        numeri = [0.0, 0.0, *(float(m.group(0)) if m else 1024.0 for m in lati)]
    x, y, w, h = numeri
    if w > 0 and abs(w - h) < 0.01 * w:
        nw, nh = (w, w * altezza / larghezza) if larghezza >= altezza else (h * larghezza / altezza, h)
        x, y, w, h = x + (w - nw) / 2, y + (h - nh) / 2, nw, nh
        radice.set("viewBox", " ".join(f"{n:.6g}" for n in (x, y, w, h)))
        radice.set("width", f"{w:.0f}")
        radice.set("height", f"{h:.0f}")
    return etree.tostring(radice, encoding="utf-8")


def _pannello_svg(svg: bytes) -> str:
    """Embed con l'anteprima e il pulsante di download (stesso aspetto del pannello di Documents)."""
    uri = "data:image/svg+xml;base64," + base64.b64encode(svg).decode("ascii")
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>
:root{{color-scheme:light dark;--b:#d0d7de;--f:#f6f8fa;--t:#1f2328;--m:#59636e}}
@media (prefers-color-scheme:dark){{:root{{--b:#3d444d;--f:#151b23;--t:#e6edf3;--m:#9198a1}}}}
body{{margin:0;font:13px/1.4 system-ui,sans-serif;color:var(--t);background:transparent}}
.c{{border:1px solid var(--b);border-radius:12px;padding:10px 12px}}
img{{display:block;max-width:100%;max-height:520px;margin:0 auto 10px;background:#fff;border-radius:8px}}
.p{{display:inline-flex;gap:6px;align-items:center;padding:5px 10px;border:1px solid var(--b);border-radius:999px;
background:var(--f);color:var(--t);text-decoration:none}} .p:hover{{border-color:#0969da}} small{{color:var(--m)}}
</style></head><body><div class="c"><img alt="" src="{uri}">
<a class="p" download="image.svg" href="{uri}">📐 image.svg <small>{max(1, round(len(svg) / 1024))} KB</small></a></div>
<script>(function(){{function h(){{parent.postMessage({{type:'iframe:height',height:Math.ceil(document.body.getBoundingClientRect().height)+4}},'*')}}
window.addEventListener('load',h);new ResizeObserver(h).observe(document.body);h()}})();</script></body></html>"""


class Tools:
    class Valves(BaseModel):
        anteprima: str = Field(title="👀 Anteprima", 
            default="proj",
            description="Anteprima durante il disegno: 'proj' (quasi gratis, sfocata), 'tae' (più nitida, qualche secondo per passo, solo modelli TAE: sugli altri si usa 'proj'), 'none' (nessuna).",
        )
        larghezza_anteprima: int = Field(title="📏 Larghezza dell'anteprima", 
            default=512,
            description="Larghezza in pixel a cui ingrandire l'anteprima mostrata nella chat (0 = come arriva da sd-server).",
        )
        dimensioni_fisse: str = Field(title="📐 Modelli a dimensione fissa", 
            default="LUSTIFY=768x768, RealVisXL=768x768, Iris=1024x1024, WAI v17=768x768, img-wai-illustrious=768x768, One Obsession=768x768, img-one-obsession=768x768, Nova Comic=768x768, img-nova-comic=768x768, RealArchvis=768x768, img-realarchvis=768x768, Ideogram 4.6=768x768, img-ideogram-4.6=768x768, Raehoshi=768x768, SDXL 1.0 base=768x768, img-sdxl-base=768x768, DreamShaper=768x768, img-dreamshaper-xl=768x768, SD 1.5=512x512, img-sd15=512x512",
            description="Modelli con area fissa (gli SDXL rendono male sotto i 768 px, Iris è distillato intorno a 1 megapixel): 'parte del nome=LARGxALT', separati da virgole. Senza proporzioni chieste si usa quella dimensione; con proporzioni chieste si tiene la sua area.",
        )
        formato_predefinito: str = Field(title="📐 Formato senza proporzioni chieste",
            default="4:3, Pixel art game icon=1:1",
            description="Proporzioni delle immagini nuove quando né il messaggio né il menu 📐 Formato dell'utente le dicono: una generale ('4:3', '1:1'...) e, dopo una virgola, eccezioni 'parte del nome dello stile o del modello=proporzioni'. L'area resta quella del modello.",
        )
        avviso_megapixel: float = Field(title="🚧 Avviso oltre questi megapixel", 
            default=1.0,
            description="Oltre questa dimensione (in megapixel) la riga di stato avvisa che l'immagine richiederà molto tempo; la dimensione non viene toccata (0 = nessun avviso).",
        )
        # Modelli che sanno modificare un'immagine in sd.cpp (docs/guides/edit.md): la famiglia FLUX.2
        # (klein 4B e 9B, dev) con la stessa riga di avvio della generazione, senza opzioni in più.
        # Qui si potrebbero elencare anche img-flux2-klein-9b (più lento, non commerciale) e, dopo averle
        # provate, le varianti -tae (la codifica delle immagini di partenza richiede un TAE completo di
        # codificatore). Servirebbero invece voci nuove in llama-swap per FLUX.1 Kontext, Qwen Image Edit,
        # Mage-Flow-Edit (con --llm_vision), LongCat Edit, Boogu Edit. Non sanno modificare: Z-Image Turbo,
        # Qwen-Image 2.1 Turbo, Mage-Flow Turbo e gli SDXL (LUSTIFY, RealVisXL).
        tipi: str = Field(title="🧭 Modello per tipo di immagine",
            default=_TIPI_PREDEFINITI,
            description="Il modello per il parametro kind che sceglie il modello di chat: 'tipo=voce di llama-swap' o 'tipo=s:Stile' (lo stile porta il suo modello), separati da punto e virgola. Un tipo che manca, o kind vuoto, usa il modello predefinito di Admin → Images.",
        )
        nomi: str = Field(title="🏷 Nomi dei modelli",
            default=_NOMI_PREDEFINITI,
            description="Nomi con cui l'utente può chiedere un modello («fallo con RealVisXL», parametro model): 'Nome=voce di llama-swap', separati da punto e virgola. Il nome serve anche nella riga di stato.",
        )
        modelli_modifica: str = Field(title="🪄 Modelli che sanno modificare", 
            default="img-flux2-klein-4b, Mage-Flow Edit, img-mage-flow-edit, MiniMax-H3-Image, img-minimax-h3-image, MiniMax-H3 2-step, img-minimax-h3-2passi",
            description="Modelli di llama-swap (ID o alias) che sanno modificare un'immagine, separati da virgole. Di norma si usa il primo; se il modello scelto (menu o nome nel messaggio) è uno di questi, si usa quello; se non lo è, si chiede all'utente quale usare. Vuoto = sempre il modello scelto.",
        )
        # sd-server applica una LoRA solo se la richiesta la nomina (campo "lora"): non c'è un'opzione di avvio.
        # Il file va nella cartella data alla voce con --lora-model-dir (qui /srv/modelli/immagini/lora).
        lora_modelli: str = Field(title="🧬 LoRA per modello", 
            default="WAI v17=dmd2_sdxl_4step_lora_fp16.safetensors:1.0, img-wai-illustrious=dmd2_sdxl_4step_lora_fp16.safetensors:1.0, One Obsession=dmd2_sdxl_4step_lora_fp16.safetensors:1.0, img-one-obsession=dmd2_sdxl_4step_lora_fp16.safetensors:1.0, Nova Comic=dmd2_sdxl_4step_lora_fp16.safetensors:1.0, img-nova-comic=dmd2_sdxl_4step_lora_fp16.safetensors:1.0, Raehoshi=dmd2_sdxl_4step_lora_fp16.safetensors:1.0, MOSS-Image=moss_sft_4step_v2.safetensors:1.0, img-moss-image=moss_sft_4step_v2.safetensors:1.0, MiniMax-H3 2-step=minimax_h3_pdmd_2nfe_comfyui.safetensors:1.0, img-minimax-h3-2passi=minimax_h3_pdmd_2nfe_comfyui.safetensors:1.0, Ideogram 4.6=ideogram_4_turbotime_v1.safetensors:1.0, img-ideogram-4.6=ideogram_4_turbotime_v1.safetensors:1.0, SDXL 1.0 base=dmd2_sdxl_4step_lora_fp16.safetensors:1.0, img-sdxl-base=dmd2_sdxl_4step_lora_fp16.safetensors:1.0, SD 1.5=lcm_lora_sd15.safetensors:1.0, img-sd15=lcm_lora_sd15.safetensors:1.0",
            description="LoRA da applicare a certi modelli: 'parte del nome=file[:forza]', più LoRA dello stesso modello unite da '+', voci separate da virgole. Vale anche per le modifiche.",
        )
        stili: str = Field(title="🖌 Stili",
            default=_STILI_PREDEFINITI,
            description="Stili scelti dalla voce 🖌 Stile dell'utente o dal parametro style: 'Nome=voce di llama-swap|lora:forza+lora:forza|parole chiave|famiglia|sinonimi', separati da punto e virgola. Sinonimi = altri nomi con cui il modello di chat può chiedere lo stile, separati da virgole. Famiglia = parti del nome dei modelli su cui la LoRA funziona (separate da virgole): con uno di questi scelto nella chat si tiene quello, altrimenti si usa la voce dello stile. Nel menu delle immagini lo stile è la voce «🖌 Nome». Lo stile fa girare l'immagine su quella voce, aggiunge le LoRA (dalla cartella --lora-model-dir) a quelle della voce e mette le parole chiave in testa al prompt. Il menu della voce Stile mostra i nomi predefiniti.",
        )
        # Parole chiave delle LoRA di stile (trigger word): le aggiunge lo strumento, il modello di chat non le conosce.
        prompt_modelli: str = Field(title="💬 Parole in testa al prompt per modello",
            default="Raehoshi=masterpiece, best quality, absurdres",
            description="Testo da mettere in testa al prompt per certi modelli (per esempio le parole chiave di una LoRA di stile): 'parte del nome=testo', voci separate da punto e virgola. Vale la prima voce che corrisponde. Vale anche per le modifiche.",
        )
        megapixel_modifica: float = Field(title="📐 Megapixel massimi di una modifica", 
            default=0.27,
            description="Area massima (in megapixel) del risultato di una modifica quando non viene chiesta una dimensione: si tengono le proporzioni dell'immagine di partenza, riducendola se è più grande. 0.27 = circa 512x512; il tempo cresce con l'area (1.0 = circa 4 volte). 0 = l'area della dimensione predefinita.",
        )
        max_immagini_modifica: int = Field(title="🔢 Immagini di partenza, massimo", 
            default=3,
            description="Numero massimo di immagini di partenza per una modifica (ognuna allunga il lavoro all'incirca quanto un'immagine in più da disegnare); quelle in eccesso vengono ignorate.",
        )
        max_immagini_per_modello: str = Field(title="🔢 Immagini di partenza, eccezioni per modello", 
            default="MiniMax-H3-Image=16, img-minimax-h3-image=16, MiniMax-H3 2-step=16, img-minimax-h3-2passi=16",
            description="Eccezioni a max_immagini_modifica per modello: parte del nome (alias o ID)=numero, separate da virgole. MiniMax-H3-Image accetta fino a 16 riferimenti.",
        )
        modello_ingrandimento: str = Field(title="🔍 Voce che ingrandisce", 
            default="img-upscale",
            description="Modello di llama-swap (ID o alias) a cui chiedere gli ingrandimenti: un sd-server avviato con --hires-upscalers-dir, anche senza modello di immagini. Vuoto = il modello di immagini scelto nella chat (allora tutti gli sd-server devono avere --hires-upscalers-dir).",
        )
        upscaler: str = Field(title="🔍 Modello di ingrandimento", 
            default="",
            description="Nome del modello di ingrandimento (il file ESRGAN o MoSR senza estensione, es. 4xNomos2_hq_mosr). Vuoto = il primo che sd-server trova nella cartella.",
        )
        megapixel_ingrandimento: float = Field(title="📐 Megapixel massimi da ingrandire", 
            default=1.1,
            description="Oltre questa dimensione (in megapixel) un'immagine non viene ingrandita: il lavoro cresce con l'area (1.1 lascia passare 1024x1024, che a x4 diventa 4096x4096). 0 = nessun limite.",
        )
        ritocco_foto: str = Field(title="🩹 Ritocco di visi e mani: modello per le foto",
            default="/srv/modelli/immagini/realvisxl-v5-lightning/RealVisXL_V5.0_Lightning_fp16-Q4_0.gguf",
            description="Checkpoint SDXL (percorso visto dallo sd-server dell'ingrandimento) per fix_faces.",
        )
        ritocco_vae_foto: str = Field(title="🩹 Ritocco di visi e mani: VAE per le foto",
            default="/srv/modelli/immagini/realvisxl-v5-lightning/RealVisXL_V5.0_Lightning_fp16.safetensors",
            description="Checkpoint SDXL non quantizzato da cui prendere il VAE: quello dentro il GGUF Q4_0 di RealVisXL è in parte in q4_0 e lascia macchie nere. Vuoto = quello del checkpoint.",
        )
        ritocco_rilevatori: str = Field(title="🩹 Ritocco di visi e mani: cartella dei rilevatori",
            default="/srv/modelli/immagini/detectors",
            description="Cartella con face_yolov8n.safetensors e hand_yolov8n.safetensors (YOLOv8 convertiti per sd.cpp).",
        )
        ritocco_lato: int = Field(title="🩹 Ritocco di visi e mani: lato della zona ridisegnata",
            default=512,
            description="Ogni viso o mano trovato viene ridisegnato a questo lato (pixel) e rimesso al suo posto: 768 è due o tre volte più lento e nelle prove non è migliore.",
        )
        ritocco_megapixel: float = Field(title="🩹 Ritocco di visi e mani: megapixel massimi",
            default=2.5,
            description="Oltre questa dimensione (in megapixel) un'immagine non viene ritoccata. 0 = nessun limite.",
        )
        modello_svg: str = Field(title="📐 Voce che converte in SVG",
            default="svg-unlimited",
            description="Voce di llama-swap con Unlimited-SVG (llama-server con proiettore) usata da image_to_svg.",
        )
        modello_traduzione: str = Field(title="🌐 Voce che traduce il prompt in inglese",
            default="gemma-4-e2b",
            description="Voce di llama-swap che traduce in inglese i prompt di generate_image ed edit_image scritti in un'altra lingua; vuoto = mai.",
        )
        svg_token: int = Field(title="📐 SVG: token massimi",
            default=8000,
            description="Icone, grafici e schemi ne usano meno di 1000; foto e fumetti oltre 10000 (6-12 minuti), perciò qui si fermano.",
        )
        modello_sfondo: str = Field(title="✂️ Voce che toglie lo sfondo",
            default="img-sfondo",
            description="Modello di llama-swap del servizio utilità in modo sfondo (BiRefNet), usato da remove_background.",
        )
        sfondo_leggero: bool = Field(title="✂️ Sfondo: modello leggero",
            default=True,
            description="Usa BiRefNet lite (circa metà tempo; nella prova uguale o migliore di general) invece di BiRefNet general.",
        )
        seedvr2_dit: str = Field(title="🔬 Ingrandimento fine: modello",
            default="/srv/modelli/immagini/seedvr2/seedvr2_3b_int8_convrot.safetensors",
            description="File del DiT di SeedVR2 (percorso visto dallo sd-server dell'ingrandimento), per upscale_image con quality=fine.",
        )
        seedvr2_vae: str = Field(title="🔬 Ingrandimento fine: VAE",
            default="/srv/modelli/immagini/seedvr2/seedvr2_ema_vae_fp16.safetensors",
            description="File del VAE di SeedVR2.",
        )
        megapixel_seedvr2: float = Field(title="🔬 Ingrandimento fine: megapixel massimi",
            default=0.6,
            description="Area massima (megapixel) dell'immagine di partenza per l'ingrandimento fine ×2 (×3 e ×4 contano come area più grande). 768×768 = 0.59: 7–15 minuti. 0 = nessun limite.",
        )
        poll_interval: float = Field(title="🔁 Intervallo di controllo", default=1.0, description="Ogni quanti secondi chiedere a sd-server lo stato del lavoro.")
        status_interval: float = Field(title="📣 Intervallo della riga di stato", default=5.0, description="Ogni quanti secondi aggiornare la riga di stato anche se la fase non cambia.")
        timeout: int = Field(title="⏳ Tempo massimo", default=3600, description="Tempo massimo in secondi per un'immagine (caricamento compreso); oltre, il lavoro viene annullato.")
        timeout_caricamento: int = Field(title="⏳ Tempo massimo di caricamento", default=900, description="Tempo massimo in secondi per il caricamento del modello di immagini.")

    class UserValves(BaseModel):
        # str con "enum" nello schema (non Literal): Open WebUI mostra il menu a tendina, e un valore
        formato: str = Field(title="📐 Formato", 
            default=_PREDEFINITO_FORMATO,
            description="Proporzioni delle immagini nuove, se nel messaggio non le indichi; «predefinito» = 4:3, le icone 1:1 (le modifiche tengono quelle dell'immagine di partenza).",
            json_schema_extra={"enum": _OPZIONI_FORMATO},
        )
        dimensione: str = Field(title="📏 Dimensione", 
            default=_PREDEFINITO,
            description="Dimensione delle immagini, se nel messaggio non la indichi: più è grande, più tempo serve. Alcuni modelli hanno un'area fissa (SDXL 768×768, Iris 1024×1024).",
            json_schema_extra={"enum": _OPZIONI_DIMENSIONE},
        )
        stile: str = Field(title="🖌 Stile",
            default=_NESSUNO_STILE,
            description="Stile delle immagini nuove (LoRA di stile su klein, Anima, Z-Image, MOSS...): l'immagine gira sul modello dello stile. Con un modello scelto nel menu «Image» o nominato nel messaggio vale solo se funziona su quel modello. Il messaggio può chiederne un altro per nome.",
            json_schema_extra={"enum": _OPZIONI_STILE},
        )

    def __init__(self):
        self.valves = self.Valves()

    # ------------------------------------------------------------------
    # Metodi esposti al modello della chat
    # ------------------------------------------------------------------
    async def _generate_image(
        self,
        prompt: str,
        style: str = "",
        shape: str = "",
        model: str = "",
        __request__=None,
        __user__=None,
        __event_emitter__=None,
        __chat_id__=None,
        __message_id__=None,
        __metadata__=None,
        __messages__=None,
        __event_call__=None,
    ) -> str:
        """Make a new image; it appears in the chat. Call it at once, once per image: never choose a model or style yourself, the tool asks the user.

        :param prompt: Always in English, also when the user writes another language: the picture, detailed, with any look asked for; no model names.
        :param style: Only the style the user wrote, in their words; else "".
        :param shape: Only if asked: e.g. "16:9", "portrait", "large".
        :param model: Only if the user names an image model: their exact words.
        """
        return await self._crea(
            False, prompt, shape, None, __request__, __user__, __event_emitter__, __chat_id__, __message_id__, __metadata__,
            shape, shape, style, "", model, __messages__, __event_call__,
        )

    async def _edit_image(
        self,
        prompt: str,
        image_urls: list[str] = [],
        shape: str = "",
        model: str = "",
        __request__=None,
        __user__=None,
        __event_emitter__=None,
        __chat_id__=None,
        __message_id__=None,
        __metadata__=None,
        __messages__=None,
        __event_call__=None,
    ) -> str:
        """To redo a generated image in another style use generate_image, not this. Change or combine images of the chat (add, remove). Several minutes: call once per edit.

        :param prompt: The change, always in English.
        :param image_urls: Image urls copied from the chat; [] = the latest image.
        :param shape: Only if asked, as in generate_image.
        :param model: Only if the user names an image model.
        """
        return await self._crea(
            True, prompt, shape, image_urls, __request__, __user__, __event_emitter__, __chat_id__, __message_id__, __metadata__,
            shape, shape, "", "", model, __messages__, __event_call__,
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
        """Enlarge an image of the chat, sharper (usually 4x, under a minute).

        :param image_url: Image url from the chat; empty = the latest.
        :param scale: Only if asked: 2-4.
        :param quality: "fine" only if asked for the best detail (5-15 min).
        """
        v = self.valves
        inizio = time.monotonic()
        nome_modello = "ingrandimento"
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
                image_url, __request__, utente, __metadata__, __chat_id__, __message_id__, 1, "ingrandire"
            )
            sorgente = sorgenti[0]
            larghezza0, altezza0 = sorgente.size
            fine = str(quality or "").strip().lower() in ("fine", "detail", "dettaglio", "dettagli", "seedvr2", "max", "massima", "alta", "high")
            fattore_fine = 0
            if fine:
                voluto_fine = _numero(scale)
                fattore_fine = int(round(voluto_fine)) if 2 <= voluto_fine <= 4 else 2
                limite_fine = float(v.megapixel_seedvr2 or 0) * 1_000_000
                if limite_fine > 0 and larghezza0 * altezza0 * (fattore_fine / 2) ** 2 > limite_fine:
                    raise ErroreImmagine(
                        f"l'immagine è {larghezza0}×{altezza0}: l'ingrandimento fine ×{fattore_fine} (SeedVR2) qui richiederebbe troppo tempo "
                        f"(limite {v.megapixel_seedvr2:g} megapixel per ×2, valvola megapixel_seedvr2); senza quality=fine si può ingrandire in meno di un minuto"
                    )
            limite = float(v.megapixel_ingrandimento or 0) * 1_000_000
            if not fine and limite > 0 and larghezza0 * altezza0 > limite:
                raise ErroreImmagine(
                    f"l'immagine è già {larghezza0}×{altezza0}: ingrandirla ancora richiederebbe troppo tempo su questo server "
                    f"(limite {v.megapixel_ingrandimento:g} megapixel, valvola megapixel_ingrandimento)"
                )
            # sd-server ingrandisce in RGB e scarta la trasparenza: meglio uno sfondo bianco che uno casuale
            png_partenza, _, _ = await asyncio.to_thread(_png, sorgente, None, True)

            scadenza = inizio + max(60, int(v.timeout))
            tempi_http = aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=60)
            async with aiohttp.ClientSession(timeout=tempi_http, headers=intestazioni) as sessione, _Segnaposto(sessione, base, radice) as segnaposto:
                # 1. Avvio di sd-server (llama-swap lo avvia alla prima richiesta)
                try:
                    capacita, caricamento = await self._carica(sessione, base, radice, alias, inizio, stato, "Ingrandimento", segnaposto)
                except ErroreImmagine as errore:
                    if dalla_valvola:
                        raise ErroreImmagine(
                            f"{errore} — in llama-swap c'è la voce «{alias}»? (valvola modello_ingrandimento)"
                        ) from None
                    raise
                upscaler = self._scegli_upscaler(capacita, alias)
                etichetta = f"{alias}, {larghezza0}×{altezza0}"

                if fine:
                    # 2c. SeedVR2 3B come lavoro DGL (ridisegna i dettagli)
                    etichetta = f"SeedVR2 3B ×{fattore_fine}, {larghezza0}×{altezza0}"
                    risposta, secondi = await self._ingrandisci_dgl(
                        sessione, base, radice, upscaler, png_partenza, etichetta, inizio, scadenza, stato, fattore_fine
                    )
                elif any(isinstance(u, dict) and u.get("image_upscale") for u in (capacita.get("upscalers") or [])):
                    # 2a. sd-server con POST /sdcpp/v1/upscale (una sola richiesta, che risponde a lavoro finito)
                    corpo = {
                        "image": base64.b64encode(png_partenza).decode("ascii"),
                        "repeats": 1,
                        "output_format": "png",
                    }
                    if upscaler:
                        corpo["upscaler"] = upscaler
                    risposta, secondi = await self._ingrandisci(sessione, base, radice, corpo, etichetta, inizio, scadenza, stato)
                else:
                    # 2b. sd-server recente: lavoro DGL
                    risposta, secondi = await self._ingrandisci_dgl(
                        sessione, base, radice, upscaler, png_partenza, etichetta, inizio, scadenza, stato
                    )

            png = base64.b64decode((((risposta.get("images") or [{}])[0]) or {}).get("b64_json") or "")
            if not png:
                raise ErroreImmagine("sd-server ha finito l'ingrandimento ma non ha restituito l'immagine.")
            upscaler = str(risposta.get("upscaler") or upscaler or "")
            ingrandita = await asyncio.to_thread(_apri_immagine, png)
            larghezza, altezza = ingrandita.size
            fattore = float(risposta.get("scale") or 0) or round(larghezza / larghezza0, 2)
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
            descrizione = f"ingrandimento ×{fattore:g} di un'immagine {larghezza0}×{altezza0}" + (f" ({upscaler})" if upscaler else "")
            immagini, files = await self._salva(
                __request__, utente, png, {"prompt": descrizione, "width": larghezza, "height": altezza}, alias, __chat_id__, __message_id__
            )
            await mostra_file(files)

            totale = time.monotonic() - inizio
            parti = [
                f"da {larghezza0}×{altezza0} a {larghezza}×{altezza} (×{fattore:g}" + (f", {upscaler})" if upscaler else ")"),
                "sd-server già avviato" if caricamento is None else f"avvio di sd-server {_durata(caricamento)}",
                f"calcolo {_durata(secondi)}",
            ]
            await stato(f"Immagine ingrandita in {_durata(totale)} · " + " · ".join(parti), finito=True)

            note = [nota for nota in (nota_immagini, nota_fattore) if nota]
            return json.dumps(
                {
                    "status": "success",
                    "message": (
                        "Upscaled image shown in chat. Reply in one short sentence, no links or markdown images."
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
            await stato(f"Ingrandimento interrotto dopo {_durata(time.monotonic() - inizio)}", finito=True)
            raise
        except Exception as errore:  # imprevisto: all'utente un messaggio, non un traceback
            messaggio = f"Errore imprevisto ({type(errore).__name__}: {errore})"

        await stato(f"Immagine non ingrandita ({nome_modello}): {messaggio}", finito=True)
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
        nome_modello = "ritocco"
        stato, mostra_file = self._emettitori(__event_emitter__)

        try:
            utente = self._utente(__user__)
            base, chiave, alias, _ = await self._risolvi_modello(__request__, utente, __metadata__)
            alias = str(v.modello_ingrandimento or "").strip() or alias
            nome_modello = alias
            intestazioni = {"Authorization": f"Bearer {chiave}"} if chiave else {}
            radice = f"{base}/upstream/{quote(alias, safe='')}"

            p = str(parts or "").strip().lower()
            mani = any(x in p for x in ("hand", "man", "dit", "finger"))
            visi = any(x in p for x in ("fac", "vis", "volt")) or not mani
            if any(x in p for x in ("both", "entramb", "tutt", "all")):
                visi = mani = True
            descrizione = str(prompt or "").strip()
            pesi, vae, impost = str(v.ritocco_foto), str(v.ritocco_vae_foto or "").strip(), {"PASSI": 12, "FORZA": 0.45, "CFG": 1.5, "METODO": "dpm++2m", "SCHEDULER": "karras"}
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
            programma = _DGL_RITOCCO.replace("@PESI@", json.dumps(pesi)).replace("@VAE@", json.dumps(vae or pesi)).replace("@NEGATIVO@", json.dumps(negativo)) \
                .replace("@LATO@", str(max(256, int(v.ritocco_lato) // 64 * 64))).replace("@PASSAGGI@", "\n".join(passaggi)) \
                .replace("@N@", str(len(passaggi)))
            for k, valore in impost.items():
                programma = programma.replace(f"@{k}@", json.dumps(valore))
            cosa = " e ".join(n for n, a in (("visi", visi), ("mani", mani)) if a)
            nome_ritocco = cosa

            sorgenti, nota_immagini = await self._immagini_di_partenza(
                image_url, __request__, utente, __metadata__, __chat_id__, __message_id__, 1, "ritoccare"
            )
            sorgente = sorgenti[0]
            larghezza0, altezza0 = sorgente.size
            limite = float(v.ritocco_megapixel or 0) * 1_000_000
            if limite > 0 and larghezza0 * altezza0 > limite:
                raise ErroreImmagine(
                    f"l'immagine è {larghezza0}×{altezza0}: troppo grande per il ritocco su questo server "
                    f"(limite {v.ritocco_megapixel:g} megapixel, valvola ritocco_megapixel)"
                )
            png_partenza, _, _ = await asyncio.to_thread(_png, sorgente, None, True)

            scadenza = inizio + max(60, int(v.timeout))
            tempi_http = aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=60)
            async with aiohttp.ClientSession(timeout=tempi_http, headers=intestazioni) as sessione, _Segnaposto(sessione, base, radice) as segnaposto:
                _, caricamento = await self._carica(sessione, base, radice, alias, inizio, stato, "Ritocco", segnaposto)
                risposta, secondi = await self._ingrandisci_dgl(
                    sessione, base, radice, "", png_partenza, f"{larghezza0}×{altezza0}", inizio, scadenza, stato,
                    ritocco={"nome": nome_ritocco, "programma": programma},
                )
            png = base64.b64decode((((risposta.get("images") or [{}])[0]) or {}).get("b64_json") or "")
            if not png:
                raise ErroreImmagine("sd-server ha finito il ritocco ma non ha restituito l'immagine.")
            # nessuna zona trovata: l'immagine torna identica, inutile mostrarla di nuovo
            if await asyncio.to_thread(lambda: _apri_immagine(png).convert("RGB").tobytes() == _apri_immagine(png_partenza).convert("RGB").tobytes()):
                await stato(f"Ritocco: nessun viso o mano da ritoccare ({cosa}) · {_durata(time.monotonic() - inizio)}", finito=True)
                return json.dumps({"status": "nothing_found", "message": f"No {'faces or hands' if visi and mani else 'faces' if visi else 'hands'} "
                                   "detected: image unchanged. Tell the user in one short sentence."}, ensure_ascii=False)
            immagini, files = await self._salva(
                __request__, utente, png, {"prompt": f"ritocco di {cosa} di un'immagine {larghezza0}×{altezza0}",
                                           "width": larghezza0, "height": altezza0}, alias, __chat_id__, __message_id__
            )
            await mostra_file(files)
            totale = time.monotonic() - inizio
            parti = [nome_ritocco, "sd-server già avviato" if caricamento is None else f"avvio di sd-server {_durata(caricamento)}",
                     f"calcolo {_durata(secondi)}"]
            await stato(f"Immagine ritoccata in {_durata(totale)} · " + " · ".join(parti), finito=True)
            return json.dumps(
                {
                    "status": "success",
                    "message": ("Retouched image shown in chat. "
                                "Reply in one short sentence, no links or markdown images."),
                    "images": immagini,
                    "parts": cosa,
                    **({"note": nota_immagini} if nota_immagini else {}),
                    "times_seconds": {"total": round(totale, 1), "model_load": round(caricamento or 0.0, 1), "retouch": round(secondi, 1)},
                },
                ensure_ascii=False,
            )

        except ErroreImmagine as errore:
            messaggio = str(errore)
        except asyncio.CancelledError:
            await stato(f"Ritocco interrotto dopo {_durata(time.monotonic() - inizio)}", finito=True)
            raise
        except Exception as errore:  # imprevisto: all'utente un messaggio, non un traceback
            messaggio = f"Errore imprevisto ({type(errore).__name__}: {errore})"

        await stato(f"Immagine non ritoccata ({nome_modello}): {messaggio}", finito=True)
        return json.dumps({"error": messaggio, "instructions": "Tell the user in their language; do not retry on your own."}, ensure_ascii=False)

    async def image_to_svg(
        self,
        image_url: str = "",
        other_version: bool = False,
        __request__=None,
        __user__=None,
        __event_emitter__=None,
        __chat_id__=None,
        __message_id__=None,
        __metadata__=None,
    ):
        """Convert an icon, logo, chart or diagram of the chat to SVG (~1 min). Not for photos or comics.

        :param image_url: Image url from the chat; empty = the latest.
        :param other_version: true only if the user wants a different drawing of an image already converted.
        """
        from fastapi.responses import HTMLResponse

        v = self.valves
        inizio = time.monotonic()
        voce = str(v.modello_svg or "svg-unlimited").strip()
        stato, _ = self._emettitori(__event_emitter__)
        try:
            utente = self._utente(__user__)
            base, chiave, _, _ = await self._risolvi_modello(__request__, utente, __metadata__)
            sorgenti, nota_immagini = await self._immagini_di_partenza(
                image_url, __request__, utente, __metadata__, __chat_id__, __message_id__, 1, "convertire in SVG"
            )
            impronta = hashlib.sha256(sorgenti[0].tobytes()).hexdigest()
            fatte = _SVG_FATTI.setdefault(__message_id__, set()) if __message_id__ else set()
            if impronta in fatte:
                return json.dumps({"status": "already_done", "message": "The requested drawing is now in the chat. Say so in one short sentence; call no more tools."})
            seme = random.randrange(1, 2**31) if other_version else 0
            quadro = await asyncio.to_thread(_quadro_svg, sorgenti[0])
            corpo = {
                "model": voce, "stream": True, "cache_prompt": False, "seed": seme, "temperature": 0.3 if other_version else 0, "top_p": 1, "top_k": 0, "min_p": 0, "repeat_penalty": 1,
                "max_tokens": max(500, int(v.svg_token)),
                "messages": [{"role": "user", "content": [
                    {"type": "image_url", "image_url": {"url": "data:image/png;base64," + base64.b64encode(quadro).decode("ascii")}},
                    {"type": "text", "text": "SVG:"}]}],
            }
            intestazioni = {"Authorization": f"Bearer {chiave}"} if chiave else {}
            testo, token, motivo = [], 0, ""

            async def leggi():
                nonlocal token, motivo
                tempi = aiohttp.ClientTimeout(total=max(60, int(v.timeout)), sock_connect=10)
                async with aiohttp.ClientSession(timeout=tempi, headers=intestazioni) as sessione:
                    async with sessione.post(f"{base}/v1/chat/completions", json=corpo) as risposta:
                        if risposta.status != 200:
                            raise ErroreImmagine(f"la voce «{voce}» di llama-swap ha risposto {risposta.status}: {(await risposta.text())[:200]}")
                        async for riga in risposta.content:
                            riga = riga.decode("utf-8", "replace").strip()
                            if not riga.startswith("data:") or riga == "data: [DONE]":
                                continue
                            scelte = json.loads(riga[5:]).get("choices") or []
                            if scelte:
                                motivo = scelte[0].get("finish_reason") or motivo
                                pezzo = (scelte[0].get("delta") or {}).get("content")
                                if pezzo:
                                    testo.append(pezzo)
                                    token += 1
                                    if token % 50 == 0 and _in_ciclo("".join(testo[-8000:])):
                                        motivo = "ripetizione"
                                        return

            lavoro = asyncio.ensure_future(leggi())
            try:
                while not lavoro.done():
                    fase = f"disegno, {token} token" if token else "lettura dell'immagine"
                    await stato(f"SVG · {fase} · {_durata(time.monotonic() - inizio)}")
                    await asyncio.wait({lavoro}, timeout=max(1.0, float(v.status_interval) / 2))
                lavoro.result()
            finally:
                lavoro.cancel()
            incompleto = motivo in ("length", "ripetizione")
            svg = await asyncio.to_thread(_estrai_svg, "".join(testo), *sorgenti[0].size)
            totale = time.monotonic() - inizio
            await stato(f"SVG pronto in {_durata(totale)} · {token} token" + (f" · altra versione (seme {seme})" if other_version else "") + (" · ⚠ incompleto: immagine troppo complessa" if incompleto else ""), finito=True)
            fatte.add(impronta)
            while len(_SVG_FATTI) > 200:
                _SVG_FATTI.pop(next(iter(_SVG_FATTI)))
            contesto = {"status": "success", "message": "SVG preview and download button shown in chat. Request complete: do not call again. Reply in one short sentence: no links, no SVG code.",
                        **({"incomplete": "image too complex, drawing cut short"} if incompleto else {}),
                        **({"note": nota_immagini} if nota_immagini else {}), "seconds": round(totale, 1)}
            return HTMLResponse(content=_pannello_svg(svg), headers={"Content-Disposition": "inline"}), json.dumps(contesto, ensure_ascii=False)
        except ErroreImmagine as errore:
            messaggio = str(errore)
        except asyncio.CancelledError:
            await stato(f"SVG interrotto dopo {_durata(time.monotonic() - inizio)}", finito=True)
            raise
        except asyncio.TimeoutError:
            messaggio = f"tempo massimo di {_durata(max(60, int(v.timeout)))} superato"
        except Exception as errore:
            messaggio = f"Errore imprevisto ({type(errore).__name__}: {errore})"
        await stato(f"SVG non riuscito: {messaggio}", finito=True)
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
        """Cut out the subject of an image of the chat onto a transparent background (10-40 s).

        :param image_url: Image url from the chat; empty = the latest.
        """
        v = self.valves
        inizio = time.monotonic()
        voce = str(v.modello_sfondo or "img-sfondo").strip()
        stato, mostra_file = self._emettitori(__event_emitter__)
        try:
            utente = self._utente(__user__)
            base, chiave, _, _ = await self._risolvi_modello(__request__, utente, __metadata__)
            sorgenti, nota_immagini = await self._immagini_di_partenza(
                image_url, __request__, utente, __metadata__, __chat_id__, __message_id__, 1, "scontornare"
            )
            sorgente = sorgenti[0]
            larghezza, altezza = sorgente.size
            png_partenza, _, _ = await asyncio.to_thread(_png, sorgente, None)
            intestazioni = {"Authorization": f"Bearer {chiave}"} if chiave else {}
            radice = f"{base}/upstream/{quote(voce, safe='')}"
            scadenza = inizio + max(60, int(v.timeout))
            tempi_http = aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=60)
            async with aiohttp.ClientSession(timeout=tempi_http, headers=intestazioni) as sessione, _Segnaposto(sessione, base, radice) as segnaposto:
                # 1. avvio del servizio (llama-swap lo avvia alla prima richiesta; /health risponde quando il modello è carico)
                richiesta = asyncio.ensure_future(self._json(sessione, "GET", f"{radice}/health", lettura=max(60, int(v.timeout_caricamento))))
                caricamento = None
                done, _ = await asyncio.wait({richiesta}, timeout=1.5)
                if richiesta not in done:
                    avvio = time.monotonic()
                    while richiesta not in done:
                        attesa = "in coda" if await segnaposto.in_coda() else "avvio del servizio"
                        await stato(f"Togli sfondo · {attesa} · {_durata(time.monotonic() - inizio)}")
                        done, _ = await asyncio.wait({richiesta}, timeout=max(1.0, float(v.status_interval) / 2))
                    caricamento = time.monotonic() - avvio
                try:
                    richiesta.result()
                except ErroreImmagine as errore:
                    raise ErroreImmagine(f"{errore} — in llama-swap c'è la voce «{voce}»? (valvola modello_sfondo)") from None
                # 2. lavoro
                corpo = {"image": base64.b64encode(png_partenza).decode("ascii"),
                         "model": "birefnet-general-lite" if v.sfondo_leggero else "birefnet-general"}
                lavoro = await self._json(sessione, "POST", f"{radice}/jobs", corpo, lettura=120)
                id_lavoro = str(lavoro.get("id") or "")
                if not id_lavoro:
                    raise ErroreImmagine(f"il servizio non ha accettato il lavoro: {str(lavoro)[:200]}")
                avvio_calcolo, errori = time.monotonic(), 0
                try:
                    while True:
                        if time.monotonic() >= scadenza:
                            raise ErroreImmagine(f"tempo massimo di {_durata(scadenza - inizio)} superato")
                        await asyncio.sleep(max(0.3, float(v.poll_interval)))
                        try:
                            stato_lavoro = await self._json(sessione, "GET", f"{radice}/jobs/{id_lavoro}")
                            errori = 0
                        except ErroreImmagine:
                            errori += 1
                            if errori >= _MAX_ERRORI_POLLING:
                                raise
                            continue
                        condizione = str(stato_lavoro.get("status") or "")
                        if condizione == "completed":
                            break
                        if condizione in ("failed", "cancelled"):
                            errore = stato_lavoro.get("error") or {}
                            raise ErroreImmagine(f"il servizio ha segnalato: {errore.get('message') if isinstance(errore, dict) else errore or condizione}")
                        fase = "in coda" if condizione == "queued" else "calcolo"
                        await stato(f"Togli sfondo ({larghezza}×{altezza}) · {fase} · {_durata(time.monotonic() - inizio)}")
                except (ErroreImmagine, asyncio.CancelledError):
                    try:
                        await asyncio.shield(self._json(sessione, "POST", f"{radice}/jobs/{id_lavoro}/cancel", {}, lettura=5))
                    except Exception:
                        pass
                    raise
                secondi = time.monotonic() - avvio_calcolo
            risultato = stato_lavoro.get("result") or {}
            png = base64.b64decode(risultato.get("png_b64") or "")
            if not png:
                raise ErroreImmagine("il servizio ha finito ma non ha restituito l'immagine.")
            immagini, files = await self._salva(
                __request__, utente, png, {"prompt": f"sfondo tolto ({risultato.get('model', '')})", "width": larghezza, "height": altezza},
                voce, __chat_id__, __message_id__,
            )
            await mostra_file(files)
            totale = time.monotonic() - inizio
            parti = [f"{larghezza}×{altezza}", "servizio già avviato" if caricamento is None else f"avvio {_durata(caricamento)}", f"calcolo {_durata(secondi)}"]
            await stato(f"Sfondo tolto in {_durata(totale)} · " + " · ".join(parti), finito=True)
            return json.dumps(
                {
                    "status": "success",
                    "message": "Cut-out image shown in chat. Reply in one short sentence, no links or markdown images.",
                    "images": immagini,
                    "size": f"{larghezza}x{altezza}",
                    **({"note": nota_immagini} if nota_immagini else {}),
                    "times_seconds": {"total": round(totale, 1), "model_load": round(caricamento or 0, 1), "work": round(secondi, 1)},
                },
                ensure_ascii=False,
            )
        except ErroreImmagine as errore:
            messaggio = str(errore)
        except asyncio.CancelledError:
            await stato(f"Togli sfondo interrotto dopo {_durata(time.monotonic() - inizio)}", finito=True)
            raise
        except Exception as errore:
            messaggio = f"Errore imprevisto ({type(errore).__name__}: {errore})"
        await stato(f"Sfondo non tolto: {messaggio}", finito=True)
        return json.dumps({"error": messaggio, "instructions": "Tell the user in their language; do not retry on your own."}, ensure_ascii=False)

    # ------------------------------------------------------------------
    # Generazione e modifica: stesso flusso, la modifica ha in più le immagini di partenza
    # ------------------------------------------------------------------
    async def _crea(
        self, modifica: bool, prompt, size, image_urls, __request__, __user__, __event_emitter__, __chat_id__, __message_id__, __metadata__,
        aspect_ratio="", resolution="", style="", kind="", model="", messaggi=None, event_call=None,
    ) -> str:
        v = self.valves
        testi = _TESTI[bool(modifica)]
        inizio = time.monotonic()
        nome_modello = "immagine"
        file_esistenti = []
        anteprima_mostrata = False
        stato, mostra_file = self._emettitori(__event_emitter__)

        try:
            if not str(prompt or "").strip():
                raise ErroreImmagine(testi["manca"])

            utente = self._utente(__user__)
            base, chiave, alias, dimensione_predefinita = await self._risolvi_modello(__request__, utente, __metadata__)
            sorgenti, nota_immagini = [], ""
            nota_stile = ""
            alias, stile, nota_stile = await self._scegli(
                bool(modifica), alias, model, style, kind, __metadata__, messaggi, __user__, event_call, stato)
            alias_chat = alias
            nome_modello = f"{self._etichetta(alias)} · stile {stile['nome']}" if stile else self._etichetta(alias)
            intestazioni = {"Authorization": f"Bearer {chiave}"} if chiave else {}
            radice = f"{base}/upstream/{quote(alias, safe='')}"
            prompt = await self._in_inglese(base, intestazioni, str(prompt).strip(), stato)
            if modifica:
                # Prima di far caricare il modello: se l'immagine non c'è, inutile scomodare llama-swap
                sorgenti, nota_immagini = await self._immagini_di_partenza(
                    image_urls, __request__, utente, __metadata__, __chat_id__, __message_id__,
                    self._max_immagini(alias), "modificare",
                )

            # Anteprime solo nelle chat salvate: in quelle temporanee l'interfaccia accoda i file invece di sostituirli.
            anteprime = str(v.anteprima or "none").strip().lower()
            if anteprime not in ("proj", "tae", "vae"):
                anteprime = "none"
            if anteprime == "tae" and "tae" not in alias.lower():
                anteprime = "proj"
            if not self._chat_salvata(__chat_id__) or not __message_id__:
                anteprime = "none"
            if anteprime != "none":
                file_esistenti = await self._file_del_messaggio(__chat_id__, __message_id__)

            scadenza = inizio + max(60, int(v.timeout))
            tempi_http = aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=60)
            async with aiohttp.ClientSession(timeout=tempi_http, headers=intestazioni) as sessione, _Segnaposto(sessione, base, radice) as segnaposto:
                # 1. Caricamento del modello (llama-swap lo avvia alla prima richiesta)
                try:
                    capacita, caricamento = await self._carica(sessione, base, radice, alias, inizio, stato, testi["titolo"], segnaposto)
                except ErroreImmagine as errore:
                    if alias != alias_chat:
                        raise ErroreImmagine(f"{errore} — in llama-swap c'è la voce «{alias}»? (valvola modelli_modifica)") from None
                    raise

                # 2. Dimensioni
                proporzione = _proporzione(aspect_ratio) or (None if modifica else _proporzione(_valvola_utente(__user__, "formato")))
                if not modifica and not proporzione and not _dimensioni(size):
                    proporzione = self._formato_predefinito(alias, stile)
                livello = _livello_dimensione(resolution) or _livello_dimensione(_valvola_utente(__user__, "dimensione"))
                if modifica:
                    larghezza, altezza, nota_dimensione = self._dimensioni_modifica(
                        size, alias, dimensione_predefinita, capacita, sorgenti[0].size, proporzione, livello
                    )
                else:
                    larghezza, altezza, nota_dimensione = self._calcola_dimensioni(
                        size, alias, dimensione_predefinita, capacita, proporzione, livello
                    )
                etichetta = f"{larghezza}×{altezza}"
                if modifica:
                    etichetta += " · 1 immagine di partenza" if len(sorgenti) == 1 else f" · {len(sorgenti)} immagini di partenza"
                soglia = float(v.avviso_megapixel or 0)
                if soglia > 0 and larghezza * altezza > soglia * 1_000_000:
                    volte = larghezza * altezza / (512 * 512)
                    etichetta += f" ⚠ grande, circa {volte:.0f} volte il lavoro di 512×512"

                # 3. Lavoro asincrono
                testo_prompt = str(prompt).strip()
                prefisso = self._prompt_per(alias)
                if stile and stile["parole"]:
                    prefisso = f"{stile['parole']}, {prefisso}" if prefisso else stile["parole"]
                if prefisso and not testo_prompt.lower().startswith(prefisso.lower()):
                    testo_prompt = f"{prefisso}, {testo_prompt}"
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
                if modifica:
                    # Immagini di partenza in PNG. sd-server porta comunque ognuna all'area del risultato prima di
                    # codificarla, ma senza filtro (interpolazione "nearest"): lo stesso ridimensionamento si fa
                    # qui con Lanczos, così una foto grande non arriva sgranata e non viaggia intera.
                    corpo["ref_images"] = []
                    for sorgente in sorgenti:
                        esatte = _dimensioni_riferimento(*sorgente.size, larghezza * altezza)
                        png_partenza, _, _ = await asyncio.to_thread(_png, sorgente, esatte)
                        corpo["ref_images"].append(base64.b64encode(png_partenza).decode("ascii"))
                lora = self._lora_per(alias) + (stile["lora"] if stile else [])
                if lora:
                    corpo["lora"] = lora
                lavoro = await self._json(sessione, "POST", f"{radice}/sdcpp/v1/img_gen", corpo)
                id_lavoro = str(lavoro.get("id") or "")
                if not id_lavoro:
                    raise ErroreImmagine(f"sd-server non ha accettato il lavoro: {json.dumps(lavoro)[:300]}")

                async def nuova_anteprima(png_b64: str, passo: int, totale: int):
                    nonlocal anteprima_mostrata
                    url = self._anteprima_data_url(png_b64)
                    if url:
                        anteprima_mostrata = True
                        await mostra_file(file_esistenti + [{
                            "type": "image",
                            "url": url,
                            "name": f"anteprima {passo}/{totale}",
                            "content_type": "image/png",
                        }])

                finale, fasi, passi = await self._segui(
                    sessione, radice, id_lavoro, nome_modello, etichetta, inizio, scadenza, stato,
                    nuova_anteprima if anteprime != "none" else None, testi["titolo"],
                )

            png = base64.b64decode(((finale.get("result") or {}).get("images") or [{}])[0].get("b64_json") or "")
            if not png:
                raise ErroreImmagine("sd-server ha finito il lavoro ma non ha restituito l'immagine.")

            # 4. Salvataggio come lo strumento di serie
            immagini, files = await self._salva(__request__, utente, png, corpo, alias, __chat_id__, __message_id__)
            anteprima_mostrata = False
            await mostra_file(files)

            totale = time.monotonic() - inizio
            riepilogo, tempi = self._riepilogo(totale, caricamento, fasi, passi, finale)
            await stato(f"{testi['pronta']} in {_durata(totale)} · {riepilogo}" + (f" · ⚠ {nota_stile}" if nota_stile else ""), finito=True)

            return json.dumps(
                {
                    "status": "success",
                    "message": testi["messaggio"],
                    "images": immagini,
                    "model": alias,
                    "size": f"{larghezza}x{altezza}",
                    **({"size_note": nota_dimensione} if nota_dimensione else {}),
                    **({"style": stile["nome"]} if stile else {}),
                    **({"style_note": nota_stile + ". Tell the user."} if nota_stile else {}),
                    **({"source_images": len(sorgenti)} if modifica else {}),
                    **({"source_images_note": nota_immagini} if nota_immagini else {}),
                    "times_seconds": tempi,
                },
                ensure_ascii=False,
            )

        except _Annullata as errore:
            await stato(f"{testi['fallita']}: {errore}", finito=True)
            return json.dumps({"status": "cancelled", "message": f"No image was made: {errore}. Tell the user in one short "
                               "sentence, in their language; do not call again unless they ask."}, ensure_ascii=False)
        except ErroreImmagine as errore:
            messaggio = str(errore)
        except asyncio.CancelledError:
            if anteprima_mostrata:
                await mostra_file(file_esistenti)
            await stato(f"{testi['interrotta']} dopo {_durata(time.monotonic() - inizio)}", finito=True)
            raise
        except Exception as errore:  # imprevisto: all'utente un messaggio, non un traceback
            messaggio = f"Errore imprevisto ({type(errore).__name__}: {errore})"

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
            raise ErroreImmagine("Contesto di Open WebUI non disponibile.")
        from open_webui.utils.images.connections import get_requested_image_model, resolve_image_model

        connessione, modello = await resolve_image_model(
            request, utente, "image_generation", get_requested_image_model(metadata)
        )
        if connessione.get("type") != "openai":
            raise ErroreImmagine(f"La connessione immagini «{connessione.get('name')}» non è di tipo OpenAI (llama-swap).")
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

    async def _salva(self, request, utente, png: bytes, corpo: dict, alias: str, chat_id, message_id):
        """Come generate_image di serie: file in Open WebUI, collegato al messaggio. Restituisce (immagini, files)."""
        from open_webui.models.chats import Chats
        from open_webui.routers.images import upload_image

        _, immagine = await upload_image(
            request, _senza_dgl(png), "image/png", {"model": alias, "prompt": corpo["prompt"], "size": f"{corpo['width']}x{corpo['height']}"}, utente
        )
        immagini = [immagine]
        files = [{"type": "image", **immagine}]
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
            try:  # Open WebUI 0.13.5: i terminali sono diventati "machines"
                from open_webui.utils.machines import get_machine_file as leggi_file
            except ImportError:
                from open_webui.utils.terminals import get_terminal_file as leggi_file

            dati = await leggi_file(request, utente, metadata or {}, url, max_bytes=50 * 1024 * 1024)
        else:
            # Data URL, URL web (con i controlli di Open WebUI), "/api/v1/files/<id>/content" o id del file:
            # load_url_image (routers/images.py) restituisce un data URL, oppure il testo com'era se non trova nulla
            risolto = await load_url_image(url, utente)
            if not isinstance(risolto, str) or not risolto.startswith("data:") or "," not in risolto:
                raise ValueError("nessuna immagine a questo indirizzo")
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
                    return [[url for url in gruppo if url] for gruppo in get_images_from_messages(messaggi)]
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
                    f"non riesco a leggere l'immagine da {verbo} ({', '.join(u[:80] for u in indicati[:3])}) "
                    "e nella conversazione non ne trovo altre: allegane una o generane una prima."
                )
            raise ErroreImmagine(f"in questa conversazione non trovo nessuna immagine da {verbo}: allegane una o generane una prima.")
        if len(immagini) > massimo:
            note.append(f"only the first {massimo} of {len(immagini)} source images were used")
            immagini = immagini[:massimo]
        return immagini, "; ".join(note)

    # ------------------------------------------------------------------
    # sd-server e llama-swap
    # ------------------------------------------------------------------
    async def _in_inglese(self, base: str, intestazioni: dict, testo: str, stato) -> str:
        """prompt non inglese → traduzione con la voce piccola della valvola modello_traduzione; se non riesce, il
        testo com'era."""
        voce = str(self.valves.modello_traduzione or "").strip()
        if not voce or not _non_inglese(testo):
            return testo
        await stato("Traduco il prompt in inglese…")
        corpo = {
            "model": voce, "stream": False, "cache_prompt": False, "temperature": 0, "seed": 1,
            "max_tokens": min(1500, 3 * len(testo.split()) + 100),
            "messages": [
                {"role": "system", "content": "You translate descriptions for an image generator into English. Reply with the "
                 "English text only: no comments, no notes, no quotes around it. Keep names, brands and any text in quotes "
                 "(words to be written in the picture) exactly as they are. If the text is already in English, repeat it unchanged."},
                {"role": "user", "content": testo},
            ],
        }
        try:
            tempi = aiohttp.ClientTimeout(total=90, sock_connect=10)
            async with aiohttp.ClientSession(timeout=tempi, headers=intestazioni) as sessione:
                async with sessione.post(f"{base}/v1/chat/completions", json=corpo) as risposta:
                    if risposta.status != 200:
                        return testo
                    dati = await risposta.json(content_type=None)
            tradotto = str(((dati.get("choices") or [{}])[0].get("message") or {}).get("content") or "").strip()
            tradotto = re.sub(r"^(english( translation)?|translation)\s*:\s*", "", tradotto, flags=re.I).strip()
            if len(tradotto) > 2 and tradotto[0] == tradotto[-1] and tradotto[0] in "\"'«“":
                tradotto = tradotto[1:-1].strip()
            if not tradotto or not (0.3 <= len(tradotto) / max(1, len(testo)) <= 3):
                return testo
            return tradotto
        except Exception:
            return testo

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
                    raise ErroreImmagine(f"sd-server/llama-swap ha risposto HTTP {risposta.status}: {dettaglio}")
                return json.loads(testo) if testo.strip() else {}
        except aiohttp.ClientError as errore:
            raise ErroreImmagine(f"llama-swap non raggiungibile ({type(errore).__name__}: {errore})") from None
        except asyncio.TimeoutError:
            raise ErroreImmagine("llama-swap non ha risposto in tempo.") from None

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

    async def _carica(self, sessione, base: str, radice: str, alias: str, inizio: float, stato, titolo: str = "Immagine", segnaposto=None):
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
                    await stato(f"{titolo} ({alias}) · in coda, aspetto che finisca un'altra generazione · {_durata(trascorso)}")
                else:
                    await stato(f"{titolo} ({alias}) · caricamento del modello{quanto} · {_durata(trascorso)}")
                done, _ = await asyncio.wait({richiesta}, timeout=max(1.0, float(v.status_interval) / 2))
                if richiesta in done:
                    return richiesta.result(), time.monotonic() - avvio
        except asyncio.CancelledError:
            richiesta.cancel()
            raise
        finally:
            lettore.cancel()

    def _lora_per(self, alias: str) -> list:
        """Le LoRA della valvola lora_modelli per questo modello: [{"path": file, "multiplier": forza}, ...]."""
        nome = str(alias or "").lower()
        for voce in str(self.valves.lora_modelli or "").split(","):
            if "=" not in voce:
                continue
            chiave, elenco = voce.split("=", 1)
            if not chiave.strip() or chiave.strip().lower() not in nome:
                continue
            uscita = []
            for parte in elenco.split("+"):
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
        return []

    def _stile(self, richiesto: str, alias: str = ""):
        """Lo stile chiesto dalla valvola stili (nome, sinonimo o descrizione: _scegli_stile):
        {"nome", "voce", "lora": [...], "parole", "famiglia": [...], "sinonimi": [...]}; None se nessuno o sconosciuto."""
        voci = []
        for voce in str(self.valves.stili or "").split(";"):
            if "=" not in voce:
                continue
            nome, resto = voce.split("=", 1)
            parti = (resto.split("|") + ["", "", "", ""])[:5]
            lora = []
            for parte in parti[1].split("+"):
                parte = parte.strip()
                if not parte:
                    continue
                file, forza = parte, 1.0
                if ":" in parte:
                    file, _, f = parte.rpartition(":")
                    try:
                        forza = float(f)
                    except ValueError:
                        file, forza = parte, 1.0
                lora.append({"path": file.strip(), "multiplier": forza})
            voci.append({"nome": nome.strip(), "voce": parti[0].strip(), "lora": lora, "parole": parti[2].strip().strip(",").strip(),
                         "famiglia": [p.strip() for p in parti[3].split(",") if p.strip()],
                         "sinonimi": [p.strip() for p in parti[4].split(",") if p.strip()]})
        return _scegli_stile(richiesto, voci, alias)

    @staticmethod
    def _coppie(testo: str) -> list:
        """[(chiave, valore)] da 'a=b; c=d'."""
        uscita = []
        for voce in str(testo or "").split(";"):
            if "=" in voce:
                k, v = voce.split("=", 1)
                if k.strip() and v.strip():
                    uscita.append((k.strip(), v.strip()))
        return uscita

    def _da_tipo(self, kind: str) -> str:
        """La voce di llama-swap (o «s:Stile») per il tipo chiesto dal modello di chat; '' = il predefinito."""
        k = re.sub(r"[^a-z]", "", str(kind or "").lower())
        if not k or k in ("generale", "default", "any", "other"):
            k = "general"
        for chiave, valore in self._coppie(self.valves.tipi):
            c = re.sub(r"[^a-z]", "", chiave.lower())
            if c == k or (len(k) >= 4 and (c.startswith(k) or k.startswith(c))):
                return valore
        if k != "general":
            return self._da_tipo("general")
        return "img-flux2-klein-9b"

    # ------------------------------------------------------------------
    async def _scegli(self, modifica: bool, alias: str, model, style, kind, metadata, messaggi, user, event_call, stato):
        """(alias o voce di llama-swap, stile o None, nota per la riga di stato). alias = quello che dà Open WebUI: la voce
        scelta nel menu «Image», o il predefinito di Admin → Images se nel menu c'è «Auto»."""
        note = []
        nominati, sconosciuto = self._nominati(model, messaggi)
        stile_valvola = _valvola_utente(user, "stile")
        if self._modello_chiesto(metadata):
            # 1. il menu vince su tutto
            voce_menu = self._voce_di(alias)
            stile = None if modifica else self._stile_da_alias(alias)
            su = stile["voce"] if stile else voce_menu
            if nominati and su not in nominati:
                note.append(f"vale il modello del menu, {self._etichetta(voce_menu or alias)}, non {self._etichetta(nominati[0])} "
                            "nominato nel messaggio (per usarlo metti Auto nel menu)")
            if modifica:
                if not self._sa_modificare(voce_menu or alias):
                    alias = await self._chiedi(event_call, stato, f"{self._etichetta(voce_menu or alias)} (chosen in the Image menu) "
                                               "can't edit images. Which model should make this edit?", self._voci_modifica(), "✏️ Edit model")
                return alias, None, "; ".join(note)
            if stile:
                return stile["voce"], stile, "; ".join(note)
            for richiesto, dove in ((stile_valvola, "del menu 🖌 Stile"), (self._stile_esplicito(messaggi), "chiesto nel messaggio")):
                s = self._stile(richiesto, alias)
                if not s:
                    continue
                if self._compatibile(s, alias):
                    return alias, s, "; ".join(note)
                if self._gemello(s, alias):
                    return alias, self._gemello(s, alias), "; ".join(note)
                note.append(f"stile «{s['nome']}» {dove} non usato: funziona solo con {self._famiglia(s)}, nel menu c'è "
                            f"{self._etichetta(voce_menu or alias)}")
                break
            return alias, None, "; ".join(note)

        # 2. Auto nel menu: il modello nominato, con una domanda se il nome vale per più modelli o non si trova
        voce = ""
        if len(nominati) > 1:
            voce = await self._chiedi(event_call, stato, "Your message fits more than one image model. Which one?", nominati, "🎨 Image model")
        elif nominati:
            voce = nominati[0]
        elif sconosciuto:
            auto = self._da_tipo(kind)
            voce = await self._chiedi(event_call, stato, f"There is no image model called «{str(model).strip()}». Which one should I use?",
                                      [auto] + [v for v in _OPZIONI_ACCANTO if v != auto][:3], "🎨 Image model")
        if voce.startswith("s:"):   # «Other» con il nome di uno stile
            s = self._stile(voce[2:])
            if modifica or not s:
                voce = s["voce"] if s else ""
            else:
                return s["voce"], s, "; ".join(note)
        if voce:
            if modifica:
                if not self._sa_modificare(voce):
                    voce = await self._chiedi(event_call, stato, f"{self._etichetta(voce)} can't edit images. Which model should make this edit?",
                                              self._voci_modifica(), "✏️ Edit model")
                return voce, None, "; ".join(note)
            sv = self._stile(stile_valvola, voce)
            sv = (self._gemello(sv, voce) or sv) if sv and not self._compatibile(sv, voce) else sv
            if sv and self._compatibile(sv, voce):
                return voce, sv, "; ".join(note)   # il menu 🖌 Stile prima della chat
            if sv:
                note.append(f"stile «{sv['nome']}» del menu 🖌 Stile non usato: funziona solo con {self._famiglia(sv)}")
            esplicito = self._stile_esplicito(messaggi)
            s = self._stile(esplicito or (style if self._stile_scritto(style, messaggi) else ""), voce)
            s = (self._gemello(s, voce) or s) if s and not self._compatibile(s, voce) else s
            if s and not self._compatibile(s, voce):
                if True:   # qui lo stile è sempre scritto dall'utente
                    scelta = await self._chiedi(
                        event_call, stato, f"The «{s['nome']}» style only works with {self._famiglia(s)}, not with "
                        f"{self._etichetta(voce)}. Which do you prefer?", [f"s:{s['nome']}", voce], "🖌 Style or model")
                    return (s["voce"], s, "; ".join(note)) if scelta.startswith("s:") else (scelta, None, "; ".join(note))
            return voce, s, "; ".join(note)

        # 3. nessun modello nominato: tipo, poi la voce generale; lo stile può portare il suo modello
        if modifica:
            return self._modello_modifica(alias), None, "; ".join(note)
        esplicito = self._stile_esplicito(messaggi)
        if style and not self._stile_scritto(style, messaggi):
            style = ""   # stile aggiunto dal modello di chat: vale quello del messaggio
        style = style or esplicito
        if self._stile(stile_valvola):
            style = stile_valvola   # il menu 🖌 Stile vince sullo stile scritto in chat
        if style and not self._stile(style):   # stile scritto che non abbiamo
            voce = await self._chiedi(event_call, stato, f"There is no «{style}» style here. Which image model or style should I use? "
                                      "(FLUX.2 klein 9B follows the style written in the prompt.)", _SENZA_NOME, "🎨 Image model")
            if voce.startswith("s:"):
                st = self._stile(voce[2:])
                return (st["voce"], st, "; ".join(note)) if st else (alias, None, "; ".join(note))
            return voce, None, "; ".join(note)
        if not style and not self._stile(stile_valvola):
            auto = self._da_tipo(kind) or self._voce_di(alias) or alias
            voce = await self._chiedi(event_call, stato, "Which image model or style should I use? (To skip this question, "
                                      "pick one in the Image menu or name it in your message.)", [auto] + _SENZA_NOME, "🎨 Image model")
            if voce.startswith("s:"):
                st = self._stile(voce[2:])
                return (st["voce"], st, "; ".join(note)) if st else (alias, None, "; ".join(note))
            return voce, None, "; ".join(note)
        stile_tipo = ""
        scelta = self._da_tipo(kind)
        if scelta.startswith("s:"):
            stile_tipo = scelta[2:].strip()
        elif scelta:
            alias = scelta
        stile = self._stile(style or stile_valvola, alias) or self._stile(stile_tipo, alias)
        if stile and not self._compatibile(stile, alias):
            alias = stile["voce"]
        return alias, stile, "; ".join(note)

    async def _chiedi(self, event_call, stato, domanda: str, voci: list, intestazione: str) -> str:
        """Scelta multipla nella chat (la scheda di ask_user); restituisce la voce scelta. La prima voce è la consigliata."""
        voci = list(dict.fromkeys(v for v in voci if v))[:10]
        if not voci:
            raise ErroreImmagine("nessun modello da proporre")
        if len(voci) == 1:
            return voci[0]
        if event_call is None:   # senza browser (chiamate dall'API): la consigliata
            return voci[0]
        await stato("In attesa della tua scelta del modello…")
        opzioni = [{"label": self._etichetta(v), "description": self._uso(v)} for v in voci]
        try:
            risposta = await event_call({"type": "request:user_input", "data": {
                "questions": [{"id": "modello", "header": intestazione, "question": domanda, "options": opzioni, "allow_other": True}],
                "allow_other": True, "timeout_ms": 240000}})
        except Exception as errore:
            raise _Annullata(f"nessuna risposta alla scelta del modello ({type(errore).__name__})") from None
        if not isinstance(risposta, dict) or risposta.get("error"):
            raise _Annullata("nessuna risposta alla scelta del modello")
        if risposta.get("status") == "cancelled":
            raise _Annullata("scelta del modello annullata")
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
            trovate = self._voci_nel_testo(testo, False)
            if trovate:
                return trovate[0]
            s = self._stile(testo)
            if s:
                return f"s:{s['nome']}"
            raise ErroreImmagine(f"modello «{testo}» non trovato")
        raise _Annullata("nessuna scelta")

    def _nominati(self, model, messaggi):
        """(voci nominate, vero se il parametro model nomina un modello che non c'è). Prima il messaggio, poi il parametro."""
        trovate = self._voci_nel_testo(self._ultimo_messaggio(messaggi), True)
        if trovate:
            return trovate, False
        m = str(model or "").strip()
        if not m or _piatto(m) in _NIENTE or self._da_tipo_esatto(m):
            return [], False
        trovate = self._voci_nel_testo(m, False)
        return trovate, not trovate

    def _voci_nel_testo(self, testo: str, messaggio: bool) -> list:
        """Le voci di llama-swap che il testo nomina: un nome intero (valvola nomi, il più lungo) o le parole di _FAMIGLIE."""
        piatto = lambda x: " ".join(re.sub(r"[^a-z0-9.]+", " ", str(x or "").lower()).split())
        t = piatto(testo)
        if not t:
            return []
        coppie = self._coppie(self.valves.nomi)
        if not messaggio:
            for n, v in coppie:
                if t in (piatto(n), piatto(v)):
                    return [v]
        bordi = lambda p: r"(?<![a-z0-9.])" + p + r"(?![a-z0-9]|\.[0-9])"
        interi = [(len(piatto(n)), v) for n, v in coppie
                  if (len(piatto(n)) >= 5 or not messaggio) and re.search(bordi(re.escape(piatto(n))), t)]
        if interi:
            return [max(interi)[1]]
        candidate = []
        for parola, voci in _FAMIGLIE.items():
            p = re.escape(parola)
            if messaggio and parola in _CON_SPIA:
                altre = {w for v in voci for w in piatto(self._nome_di(v)).split()} - {parola}
                p = (_SPIE + r" (?:il |lo |la |l |the |a )?(?:modello |model )?" + p
                     + (r"|" + p + r" (?:" + "|".join(re.escape(w) for w in sorted(altre)) + r")" if altre else ""))
            if re.search(bordi("(?:" + p + ")"), t):
                candidate += [v for v in voci if v not in candidate]
        if not candidate and not messaggio and len(t) >= 3:
            candidate = [v for n, v in coppie if t in piatto(n)]
        if len(candidate) > 1:   # una parola del nome che distingue («9b», «2 step», «nsfw») restringe
            parole = set(t.split())
            nomi = {v: set(piatto(self._nome_di(v)).split()) for v in candidate}
            tenute = [v for v in candidate if (nomi[v] - set().union(*(nomi[x] for x in candidate if x != v))) & parole]
            candidate = tenute or candidate
        return candidate

    def _da_tipo_esatto(self, testo: str) -> bool:
        """Vero se il testo è uno dei tipi della valvola tipi (il modello di chat a volte passa il tipo come model)."""
        k = re.sub(r"[^a-z]", "", str(testo or "").lower())
        return any(re.sub(r"[^a-z]", "", c.lower()) == k for c, _ in self._coppie(self.valves.tipi))

    @staticmethod
    def _voce_di(alias: str) -> str:
        """La voce di llama-swap («img-…» o «s:Stile») di un nome del menu («🎨 FLUX.2 klein 9B - high quality (2m30)»); '' se non nota."""
        a = str(alias or "").replace(" ✅", "").strip()
        if a in _ETICHETTE:
            return a
        trovate = [(len(e), v) for v, (e, _) in _ETICHETTE.items() if a == e or a.startswith(e + " - ") or a.startswith(e + " (")]
        return max(trovate)[1] if trovate else ""

    def _etichetta(self, voce: str) -> str:
        """Il nome del menu senza uso e tempo («🎨 FLUX.2 klein 9B», «🖌 Watercolor»): etichetta della scelta multipla."""
        if voce in _ETICHETTE:
            return _ETICHETTE[voce][0]
        if str(voce).startswith("s:"):
            return f"🖌 {voce[2:]}"
        v = self._voce_di(voce)
        return _ETICHETTE[v][0] if v else self._nome_di(voce)

    def _uso(self, voce: str) -> str:
        v = voce if voce in _ETICHETTE else self._voce_di(voce)
        return _ETICHETTE[v][1] if v else "image model"

    def _famiglia(self, stile) -> str:
        return ", ".join(stile["famiglia"]) or self._etichetta(stile["voce"])

    def _gemello(self, stile, voce: str):
        """lo stesso stile nella versione che gira sul modello scelto («Pop Art» ↔ «Pop Art FLUX.3»); None se non c'è."""
        base = re.sub(r" FLUX\.3$", "", stile["nome"])
        for nome in (base, base + " FLUX.3"):
            s = self._stile(nome) if nome != stile["nome"] else None
            if s and s["nome"] == nome and self._compatibile(s, voce):
                return s
        return None

    def _compatibile(self, stile, alias: str) -> bool:
        """Vero se lo stile gira sul modello: è la sua voce o il nome del modello contiene la famiglia dello stile."""
        voce = self._voce_di(alias) or str(alias)
        if stile["voce"] in (alias, voce):
            return True
        testi = [_piatto(alias), _piatto(voce), _piatto(self._etichetta(voce))]
        return any(_piatto(p) and any(_piatto(p) in t for t in testi) for p in stile["famiglia"])

    def _voci_modifica(self) -> list:
        return [v.strip() for v in str(self.valves.modelli_modifica or "").split(",") if v.strip().startswith("img-")]

    def _sa_modificare(self, alias: str) -> bool:
        voci = [v.strip() for v in str(self.valves.modelli_modifica or "").split(",") if v.strip()]
        if not voci:
            return True
        testi = [str(alias or "").lower(), (self._voce_di(alias) or "").lower(), self._etichetta(alias).lower()]
        return any(v.lower() in t or v.lower() == t for v in voci for t in testi if t)

    def _stile_da_alias(self, alias: str):
        """Lo stile di una voce «🖌 Nome (tempo)» del menu delle immagini (None per le voci normali)."""
        testo = str(alias or "").strip()
        if not testo.startswith("🖌"):
            return None
        testo = testo.lstrip("🖌\ufe0f ").split(" · ")[0]
        testo = re.sub(r"\s*\([^()]*\)\s*$", "", testo).replace("✅", "").strip()
        return self._stile(testo)

    @staticmethod
    def _modello_chiesto(metadata) -> bool:
        """True se l'utente ha scelto un modello nel menu «Image» della chat (pulsante acceso e una voce scelta)."""
        try:
            from open_webui.utils.images.connections import get_requested_image_model

            return bool(get_requested_image_model(metadata))
        except Exception:
            return False

    @staticmethod
    def _ultimo_messaggio(messaggi) -> str:
        """Il testo dell'ultimo messaggio dell'utente."""
        for m in reversed(messaggi or []):
            if isinstance(m, dict) and m.get("role") == "user":
                testo = m.get("content")
                if isinstance(testo, list):
                    testo = " ".join(str(x.get("text") or "") for x in testo if isinstance(x, dict) and x.get("type") == "text")
                return str(testo or "")
        return ""

    def _stile_esplicito(self, messaggi) -> str:
        """Lo stile che l'ultimo messaggio dell'utente chiede in modo esplicito, come testo per _stile; '' se nessuno.
        Prima «stile X» (nome o sinonimo, o le prime due o più parole di un nome) e «X style»; poi un nome o sinonimo che non è
        generico (_SOLO_CON_STILE) né il soggetto (_SOGGETTI, a meno di «alla X»). Gli stili negati non contano."""
        testo = self._ultimo_messaggio(messaggi)
        forme = {_piatto(f) for voce in str(self.valves.stili or "").split(";") if "=" in voce
                 for f in [voce.split("=", 1)[0], *(voce.split("|") + [""] * 5)[4].split(",")] if _piatto(f)}
        frasi = re.split(r"[,;.!?\n]", testo)
        for frase in frasi:
            for m in re.finditer(r"(?i)\b(?:stile|style)\b", frase):
                prima = _piatto(frase[:m.start()]).split()
                if _NEGATO.search(" ".join(prima)):
                    continue
                dopo = _piatto(frase[m.end():]).split()
                while dopo and dopo[0] in _VUOTE:
                    dopo.pop(0)
                inizi = [" ".join(dopo[:n]) for n in range(min(6, len(dopo)), 0, -1)]
                for k in inizi:
                    if k in forme:
                        return k
                if m.group(0).lower() == "style":
                    for n in range(min(6, len(prima)), 0, -1):
                        if " ".join(prima[-n:]) in forme and not _NEGATO.search(" ".join(prima[:-n])):
                            return " ".join(prima[-n:])
                for k in inizi:
                    if " " in k and any(f.startswith(k + " ") for f in forme):
                        return k
        if not forme:
            return ""
        nome = re.compile(r"(?<![^ ])(?:" + "|".join(re.escape(f) for f in sorted(forme, key=len, reverse=True)) + r")(?![^ ])")
        trovati = []
        for frase in map(_piatto, frasi):
            for m in nome.finditer(frase):
                f, prima = m.group(0), frase[:m.start()].strip()
                if f in _SOLO_CON_STILE or (f in _SOGGETTI and not prima.endswith("alla")) or _NEGATO.search(prima):
                    continue
                trovati.append(f)
        return max(trovati, key=len, default="")

    def _stile_scritto(self, style, messaggi) -> bool:
        """Vero se l'ultimo messaggio dell'utente contiene il nome o un sinonimo dello stile."""
        stile = self._stile(style)
        testo = f" {_piatto(self._ultimo_messaggio(messaggi))} "
        if not _piatto(style):
            return False
        parole = [p for p in _piatto(style).split() if len(p) >= 3 and p not in _VUOTE]
        if parole and all(f" {p} " in testo for p in parole):   # le parole dell'utente («alla maniera di Hokusai»)
            return True
        return bool(stile) and any(f" {_piatto(f)} " in testo for f in [stile["nome"], *stile["sinonimi"]] if _piatto(f))

    def _nome_di(self, voce: str) -> str:
        """Il nome leggibile di una voce di llama-swap (valvola nomi), per la riga di stato."""
        for nome, v in self._coppie(self.valves.nomi):
            if v == voce:
                return nome
        return str(voce)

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

    def _scegli_upscaler(self, capacita: dict, alias: str) -> str:
        """Nome del modello di ingrandimento da chiedere a sd-server ('' = decide lui), dall'elenco di /capabilities."""
        elenco = capacita.get("upscalers")
        # "image_upscale": sd-server con /sdcpp/v1/upscale; "model": true: sd-server recenti (file ESRGAN/MoSR, ingrandimento DGL)
        adatti = [str(u.get("name")) for u in (elenco or [])
                  if isinstance(u, dict) and (u.get("image_upscale") or u.get("model") is True) and u.get("name")]
        voluto = re.sub(r"\.(pth|pt|safetensors|sft|gguf|ckpt|bin)$", "", str(self.valves.upscaler or "").strip(), flags=re.I)
        if voluto:
            for nome in adatti:
                if nome.lower() == voluto.lower():
                    return nome
            if adatti:
                raise ErroreImmagine(
                    f"il modello di ingrandimento «{voluto}» (valvola upscaler) non c'è su sd-server; ci sono: {', '.join(adatti)}"
                )
        if adatti:
            return adatti[0]
        if isinstance(elenco, list) or capacita.get("upscale") is False:
            raise ErroreImmagine(
                f"lo sd-server di «{alias}» non ha modelli per ingrandire: va avviato con --hires-upscalers-dir "
                "e nella cartella deve esserci un file ESRGAN o MoSR"
            )
        return voluto  # sd-server senza elenco nelle capabilities: si prova lo stesso

    async def _ingrandisci(self, sessione, base: str, radice: str, corpo: dict, etichetta: str, inizio: float, scadenza: float, stato):
        """POST /sdcpp/v1/upscale. Restituisce (risposta, secondi). Intanto mostra il tempo e la percentuale dei tasselli letta dal log."""
        v = self.valves
        avvio = time.monotonic()
        richiesta = asyncio.ensure_future(
            self._json(sessione, "POST", f"{radice}/sdcpp/v1/upscale", corpo, lettura=max(60.0, scadenza - avvio))
        )
        percentuale = {"valore": None}
        lettore = asyncio.ensure_future(self._leggi_barre(sessione, base, percentuale))
        try:
            while True:
                rimasto = scadenza - time.monotonic()
                if rimasto <= 0:
                    # sd-server non sa interrompere un ingrandimento: qui si smette solo di aspettarlo
                    raise ErroreImmagine(f"tempo massimo di {_durata(scadenza - inizio)} superato")
                quanto = f" {percentuale['valore']}%" if percentuale["valore"] is not None else ""
                await stato(f"Ingrandimento ({etichetta}) · calcolo{quanto} · {_durata(time.monotonic() - inizio)}")
                done, _ = await asyncio.wait({richiesta}, timeout=min(rimasto, max(1.0, float(v.status_interval) / 2)))
                if richiesta in done:
                    return richiesta.result(), time.monotonic() - avvio
        finally:
            lettore.cancel()
            if not richiesta.done():
                richiesta.cancel()

    def _formato_predefinito(self, alias: str, stile):
        """Proporzioni della valvola formato_predefinito: l'eccezione che corrisponde allo stile o al modello, se no la generale."""
        generale = None
        nomi = [str((stile or {}).get("nome") or "").lower(), alias.lower(), self._etichetta(alias).lower()]
        for voce in str(self.valves.formato_predefinito or "").split(","):
            if "=" in voce:
                parte, forma = (x.strip() for x in voce.split("=", 1))
                if parte and any(parte.lower() in n for n in nomi if n):
                    return _proporzione(forma)
            elif voce.strip() and generale is None:
                generale = _proporzione(voce)
        return generale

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

    async def _ingrandisci_dgl(self, sessione, base: str, radice: str, upscaler: str, png_partenza: bytes, etichetta: str,
                               inizio: float, scadenza: float, stato, seedvr2_fattore: int = 0, ritocco=None):
        """Ingrandimento con un lavoro DGL (sd.cpp master-1172 e successivi, senza /sdcpp/v1/upscale).
        Restituisce (risposta nella forma di /sdcpp/v1/upscale, secondi). Tempo scaduto, errore o "Stop": lavoro annullato."""
        v = self.valves
        titolo = "Ritocco" if ritocco else "Ingrandimento"
        if ritocco:
            scelto = {"name": ritocco["nome"], "scale": 1}
        elif seedvr2_fattore:
            scelto = {"name": "SeedVR2 3B", "scale": seedvr2_fattore}
        else:
            # File del modello: lo sd-server lo dice in /sdapi/v1/upscalers (DGL legge solo da --hires-upscalers-dir)
            elenco = await self._json(sessione, "GET", f"{radice}/sdapi/v1/upscalers")
            modelli = [u for u in (elenco if isinstance(elenco, list) else []) if isinstance(u, dict) and u.get("model_path")]
            scelto = next((u for u in modelli if str(u.get("name") or "").lower() == str(upscaler or "").lower()), None) \
                or (modelli[0] if modelli else None)
            if not scelto:
                raise ErroreImmagine("sd-server non ha modelli per ingrandire (va avviato con --hires-upscalers-dir)")
        upscaler = str(scelto.get("name") or upscaler)

        def pixel():
            from PIL import Image

            with Image.open(io.BytesIO(png_partenza)) as immagine:
                rgb = immagine.convert("RGB")
                return rgb.size, base64.b64encode(rgb.tobytes()).decode("ascii")

        (larghezza, altezza), dati = await asyncio.to_thread(pixel)
        # Tensore U8 [canali, larghezza, altezza] (asse più basso per primo) = byte RGB riga per riga come li dà Pillow
        if ritocco:
            sorgente = ritocco["programma"].replace("@IMMAGINE@", f'tensor::literal("u8", [3, {larghezza}, {altezza}], "{dati}")')
        elif seedvr2_fattore:
            sorgente = (
                _DGL_SEEDVR2.replace("@DIT@", json.dumps(str(v.seedvr2_dit))).replace("@VAE@", json.dumps(str(v.seedvr2_vae)))
                .replace("@FATTORE@", str(int(seedvr2_fattore)))
                .replace("@IMMAGINE@", f'tensor::literal("u8", [3, {larghezza}, {altezza}], "{dati}")')
            )
        else:
            sorgente = (
                "fn main() {\n"
                f"    upscaler = load_upscaler({json.dumps(str(scelto['model_path']))})\n"
                f'    image = tensor::literal("u8", [3, {larghezza}, {altezza}], "{dati}")\n'
                '    return image::encode(upscale(upscaler, image), format="png")\n'
                "}\n"
            )
        avvio = time.monotonic()
        lavoro = await self._json(sessione, "POST", f"{radice}/sdcpp/v1/dgl/jobs", {"source": sorgente}, lettura=120)
        id_lavoro = lavoro.get("id")
        if not id_lavoro:
            raise ErroreImmagine(f"sd-server non ha accettato l'ingrandimento: {str(lavoro)[:200]}")
        percentuale = {"valore": None}
        lettore = asyncio.ensure_future(self._leggi_barre(sessione, base, percentuale))
        pausa = max(0.3, float(v.poll_interval))
        errori, prossimo_stato = 0, 0.0
        try:
            while True:
                if time.monotonic() >= scadenza:
                    raise ErroreImmagine(f"tempo massimo di {_durata(scadenza - inizio)} superato, ingrandimento annullato")
                try:
                    stato_lavoro = await self._json(sessione, "GET", f"{radice}/sdcpp/v1/jobs/{id_lavoro}")
                    errori = 0
                except ErroreImmagine as errore:
                    if "HTTP 404" in str(errore) or "HTTP 410" in str(errore):
                        raise ErroreImmagine("sd-server è stato chiuso a metà ingrandimento (modello scaricato da llama-swap)") from None
                    errori += 1
                    if errori >= _MAX_ERRORI_POLLING:
                        raise
                    await asyncio.sleep(pausa)
                    continue
                condizione = str(stato_lavoro.get("status") or "")
                if condizione == "completed":
                    media = ((stato_lavoro.get("result") or {}).get("media") or [{}])[0] or {}
                    risposta = {"images": [{"b64_json": media.get("b64_json") or ""}], "upscaler": upscaler,
                                "scale": scelto.get("scale") or 0}
                    return risposta, time.monotonic() - avvio
                if condizione == "failed":
                    errore = stato_lavoro.get("error") or {}
                    raise ErroreImmagine(f"sd-server ha segnalato un errore: {errore.get('message') or errore}")
                if condizione == "cancelled":
                    raise ErroreImmagine("l'ingrandimento è stato annullato su sd-server")
                adesso = time.monotonic()
                if adesso >= prossimo_stato:
                    if condizione == "queued":
                        fase = "in coda"
                    else:
                        fase = "calcolo" + (f" {percentuale['valore']}%" if percentuale["valore"] is not None else "")
                    await stato(f"{titolo} ({etichetta}, {upscaler}) · {fase} · {_durata(adesso - inizio)}")
                    prossimo_stato = adesso + max(1.0, float(v.status_interval) / 2)
                await asyncio.sleep(pausa)
        except (ErroreImmagine, asyncio.CancelledError):
            try:
                await asyncio.shield(self._json(sessione, "POST", f"{radice}/sdcpp/v1/jobs/{id_lavoro}/cancel", {}, lettura=5))
            except Exception:
                pass
            raise
        finally:
            lettore.cancel()

    async def _segui(self, sessione, radice, id_lavoro, nome, dimensione, inizio, scadenza, stato, nuova_anteprima, titolo: str = "Immagine"):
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
                    raise ErroreImmagine(f"tempo massimo di {_durata(scadenza - inizio)} superato, lavoro annullato")
                try:
                    lavoro = await self._json(sessione, "GET", f"{radice}/sdcpp/v1/jobs/{id_lavoro}")
                    errori = 0
                except ErroreImmagine as errore:
                    if "HTTP 404" in str(errore) or "HTTP 410" in str(errore):
                        raise ErroreImmagine(
                            "sd-server è stato chiuso a metà lavoro: il modello è stato scaricato da llama-swap "
                            "(a mano o con un riavvio)"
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
                        raise ErroreImmagine(f"sd-server ha segnalato un errore: {errore.get('message') or errore}")
                    if condizione == "cancelled":
                        raise ErroreImmagine("il lavoro è stato annullato su sd-server")
                    return lavoro, fasi, (passi_totali, fasi.get("sampling", 0.0))

                # Anteprima nuova
                anteprima = lavoro.get("preview") or {}
                if nuova_anteprima and anteprima.get("b64_json"):
                    chiave = (anteprima.get("pass"), anteprima.get("step"))
                    if chiave != ultimo_passo_anteprima:
                        ultimo_passo_anteprima = chiave
                        await nuova_anteprima(anteprima["b64_json"], int(anteprima.get("step") or 0), int(anteprima.get("total_steps") or 0))

                # Riga di stato: subito quando cambia la fase o il passo, altrimenti ogni "ogni" secondi
                descrizione = _FASI.get(fase, fase or "in corso")
                if fase == "sampling" and p.get("total"):
                    fatti = int(p.get("completed") or 0)
                    descrizione += f" · passo {min(fatti + 1, int(p['total']))} di {p['total']}"
                    if fatti > 0 and fine_ultimo_passo is not None and fatti == passo_visto:
                        al_passo = (fine_ultimo_passo - inizio_questa) / fatti
                        descrizione += f" ({_durata(al_passo)} a passo)"
                elif fase == "queued" and lavoro.get("queue_position"):
                    descrizione += f" (posizione {lavoro['queue_position']})"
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
        parti = ["modello già in memoria" if caricamento is None else f"caricamento modello {_durata(caricamento)}"]
        tempi = {"total": round(totale, 1), "model_load": round(caricamento, 1) if caricamento is not None else 0.0}
        attesa = fasi.get("queued", 0.0) + fasi.get("waiting", 0.0)
        if attesa >= 1:
            parti.append(f"attesa {_durata(attesa)}")
            tempi["queue"] = round(attesa, 1)
        n_passi, sec_disegno = passi
        noti = set()
        for fase, etichetta in _RIEPILOGO:
            if fase not in fasi:
                continue
            noti.add(fase)
            secondi = fasi[fase]
            if fase == "sampling" and n_passi:
                parti.append(f"{n_passi} passi {_durata(secondi)} ({_durata(secondi / n_passi)} a passo)")
                tempi["steps"] = n_passi
            elif secondi >= 0.5:
                parti.append(f"{etichetta} {_durata(secondi)}")
            tempi[fase] = round(secondi, 1)
        altro = sum(s for f, s in fasi.items() if f not in noti and f not in ("queued", "waiting"))
        if altro >= 1:
            parti.append(f"altro {_durata(altro)}")
        return " · ".join(parti), tempi
