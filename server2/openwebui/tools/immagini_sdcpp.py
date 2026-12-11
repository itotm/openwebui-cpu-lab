"""
title: 🎨 Images (sd.cpp)
description: Creates and edits images with stable-diffusion.cpp sd-server via llama-swap, with progress, preview and timings in the chat. Replaces the built-in generate_image and edit_image (upscale and background removal: Retouch tool).
version: 0.8.8
"""

# Tool per Open WebUI (scritto sulla 0.13.4, chiamata degli strumenti "Native").
#
# I metodi generate_image ed edit_image si chiamano come gli strumenti di serie: in Open WebUI gli
# strumenti installati hanno la precedenza su quelli di serie con lo stesso nome
# (utils/middleware.py: "if name not in tools_dict"), quindi sui modelli che hanno
# questo tool il modello della chat usa questi, con gli stessi parametri. upscale_image è in più.
#
# Il modello di immagini si sceglie in quest'ordine:
#   1. il nome scritto nel messaggio (parametro model, cercato fra i nomi del menu e nella valvola `nomi`);
#   2. la voce scelta nel menu «Image» della chat (una voce 🖌 è uno stile sul suo modello);
#   3. il tipo di immagine (parametro kind, valvola `tipi`: photo, anime, architecture, text, sticker, explicit, e i
#      generi che sono anche stili: comics, francobelgian, manga, pixel, cartoon);
#   4. altrimenti il predefinito dell'amministratore (Admin → Images), risolto da Open WebUI.
# kind e model il modello di chat li passa solo se l'utente li chiede: un parametro messo a sproposito
# (es. kind photo per una casa sull'albero) sposterebbe l'immagine su un altro modello.
# Lo stile: parametro style, con i nomi del genere («Franco-Belgian
# comic»), che la chat sceglie anche quando l'utente lo descrive («un fumetto francese»); uno stile sconosciuto non dà
# errore (immagine senza stile). Senza style restano «stile Nome» nel prompt e il menu «🖌 Stile» dell'utente.
# Per le modifiche e gli ingrandimenti il modello è invece quello delle valvole (vedi sotto).
#
# Generazione e modifica (API asincrona di sd-server, vista attraverso llama-swap /upstream/<alias>):
#   1. GET  /sdcpp/v1/capabilities  -> fa caricare il modello a llama-swap (se serve); intanto
#      si legge il log di llama-swap per mostrare la percentuale di caricamento
#   2. POST /sdcpp/v1/img_gen       -> {"id": ...}; per una modifica il corpo ha in più "ref_images":
#      le immagini di partenza come PNG in base64 (examples/server/api.md, "Image Encoding Rules")
#   3. GET  /sdcpp/v1/jobs/{id}     -> progress.stage / completed / total + anteprima, fino a "completed"
#   4. il PNG viene salvato nei file di Open WebUI e allegato al messaggio come fa lo strumento di serie
#
# Ingrandimento x4: lavoro DGL (POST /sdcpp/v1/dgl/jobs, load_upscaler + upscale) seguito come una
# generazione, con i tasselli nella riga di stato e l'annullamento; il percorso del modello viene da
# /sdapi/v1/upscalers.
#
# Le immagini di partenza si trovano come fa edit_image di serie (tools/builtin.py e
# routers/images.py load_url_image): URL "/api/v1/files/<id>/content", id di un file, data URL,
# URL web, percorso nel terminale. In più, se il modello della chat non ne indica o ne indica una
# che non si legge, si usa l'immagine più recente della conversazione.
#
#
# Nota sull'intestazione: la riga "requirements" manca di proposito (aiohttp, pydantic e
# Pillow sono già nell'immagine di Open WebUI).

import asyncio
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
    "queued": "in coda",
    "waiting": "in attesa che finisca un'altra immagine",
    "preparing": "preparazione",
    "conditioning": "lettura del prompt",
    "sampling": "disegno",
    "vae_encode": "codifica",
    "vae_decode": "decodifica dell'immagine",
    "upscaling": "ingrandimento",
    "loading": "caricamento del modello",
    "tiling": "tasselli",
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
# Menu «🖌 Stile» dell'utente: l'elenco lo scrive owui/icone.py dagli stili di voci_en.py (solo quelli con i file LoRA).
_NESSUNO_STILE = "nessuno · lo stile del modello scelto"
_OPZIONI_STILE = [_NESSUNO_STILE] + ['Pittura a olio · impressionismo', 'Dipinto fantasy epico · pittura fantasy', 'Manga in bianco e nero · retini, Urasawa', 'Acquerello · dipinto leggero', 'Ritratto in studio · pelle realistica', 'Illustrazione fantasy · fantasy, concept art', 'Fumetto belga alla Tintin · linea chiara', 'Fumetto francese · alla Giubbe Blu', 'Foto realistica · foto di tutti i giorni', "Film Technicolor · film d'epoca a colori", 'Foto su pellicola 35mm · paesaggi, natura', 'Scena da film · fotogramma', 'Fumetto americano vintage · anni 50-60', 'Fumetto alla Manara · Milo Manara', 'Fumetto alla Pratt · Corto Maltese', 'Animazione 3D · stile Pixar', 'Cartone animato classico · Disney 2D', 'Pixel art · videogioco retrò']
# Ingrandimento x4: programma DGL per i modelli ESRGAN e MoSR (dgl-templates/esrgan). L'immagine arriva in "upload".
_DGL_INGRANDIMENTO = """# version: 0.0.0
fn main(upload) {
    out = upscale(load_upscaler(@MODELLO@), image::decode(upload, channels = 3))
    return image::encode(out, format = "png", metadata = "")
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
_PAROLE_FINE = ("fine", "detail", "detailed", "high", "best", "ai", "seedvr2", "seedvr", "dettagli", "alta", "massima")
# Testi che cambiano fra generazione e modifica
_TESTI = {
    False: {
        "titolo": "Immagine",
        "manca": "Manca la descrizione dell'immagine (prompt).",
        "pronta": "Immagine pronta",
        "interrotta": "Immagine interrotta",
        "fallita": "Immagine non generata",
        "messaggio": (
            "The image is already visible in chat, with the generation times in the status line above it. "
            "Request complete: do not call again unless the user asked for several images. "
            "Reply briefly; do not create links or markdown images."
        ),
    },
    True: {
        "titolo": "Modifica",
        "manca": "Manca la descrizione della modifica (prompt).",
        "pronta": "Modifica pronta",
        "interrotta": "Modifica interrotta",
        "fallita": "Immagine non modificata",
        "messaggio": (
            "The edited image is already visible in chat, with the editing times in the status line above it. "
            "Request complete: do not call again unless the user asked for several images. "
            "Reply briefly; do not create links or markdown images."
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


# Proporzioni e dimensione senza scrivere i pixel. Il modello della chat può
# passare aspect_ratio ("16:9", "verticale"...) e resolution ("small"/"medium"/"large"); in più due menu a
# tendina personali (UserValves, Chat Controls → Valves) valgono quando la richiesta non dice niente.
# Ordine: size esplicita > parametri della chiamata > menu dell'utente > dimensione predefinita della connessione.
_PREDEFINITO = "predefinito · dimensione della connessione (Admin → Images)"
_OPZIONI_FORMATO = [
    _PREDEFINITO,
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
        raise ErroreImmagine("il modello non ha scritto codice SVG per questa immagine.")
    fine = testo.rfind("</svg>")
    completo = fine > inizio
    codice = testo[inizio : fine + 6] if completo else testo[inizio : testo.rfind(">") + 1]
    codice = re.sub(r"&(?!#?\w+;)", "&amp;", codice)
    if re.search(r"<!(DOCTYPE|ENTITY)", codice, re.I):
        raise ErroreImmagine("il codice SVG contiene dichiarazioni non ammesse.")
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
        raise ErroreImmagine(f"il codice SVG scritto dal modello non è valido ({errore}).") from None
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
        raise ErroreImmagine("il modello ha scritto un SVG vuoto.")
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
            default="LUSTIFY=768x768, RealVisXL=768x768, Iris=1024x1024",
            description="Modelli con area fissa (gli SDXL rendono male sotto i 768 px, Iris è distillato intorno a 1 megapixel): 'parte del nome=LARGxALT', separati da virgole. Senza proporzioni chieste si usa quella dimensione; con proporzioni chieste si tiene la sua area.",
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
        modelli_modifica: str = Field(title="🪄 Modelli che sanno modificare", 
            default="img-flux2-klein-4b, Mage-Flow Edit, img-mage-flow-edit, MiniMax-H3-Image, img-minimax-h3-image",
            description="Modelli di llama-swap (ID o alias) che sanno modificare un'immagine, separati da virgole. Di norma si usa il primo; se il nome del modello di immagini scelto nella chat contiene una delle voci, si usa quello. Vuoto = sempre il modello scelto nella chat.",
        )
        # sd-server applica una LoRA solo se la richiesta la nomina (campo "lora"): non c'è un'opzione di avvio.
        # Il file va nella cartella data alla voce con --lora-model-dir (qui /srv/modelli/immagini/lora).
        lora_modelli: str = Field(title="🧬 LoRA per modello", 
            default="",
            description="LoRA da applicare a certi modelli: 'parte del nome=file[:forza]', più LoRA dello stesso modello unite da '+', voci separate da virgole. Vale anche per le modifiche.",
        )
        # Parole chiave delle LoRA di stile (trigger word): le aggiunge lo strumento, il modello di chat non le conosce.
        prompt_modelli: str = Field(title="💬 Parole in testa al prompt per modello", 
            default="",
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
            default="MiniMax-H3-Image=16, img-minimax-h3-image=16",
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
        stili: str = Field(title="🖌 Stili per nome e famiglia", 
            default="",
            description="Stili LoRA che si possono chiedere per nome (menu «🖌 Stile» o «stile Nome» nel messaggio): 'Nome=alias della voce|file:forza+file:forza|parole in testa al prompt|famiglia', voci separate da punto e virgola. Famiglia = parti del nome dei modelli su cui lo stile funziona, separate da virgole: se il modello scelto nella chat ne fa parte lo stile si applica lì, altrimenti si usa l'alias dello stile. Un quinto campo facoltativo: sinonimi separati da virgole (altri nomi con cui il modello di chat può chiedere lo stile, anche in inglese).",
        )
        tipi: str = Field(title="🗂 Modello per tipo di immagine (scelta automatica)", 
            default="",
            description="Modello per tipo di immagine (parametro kind), usato quando nel menu Image non è scelto niente e il messaggio non nomina un modello: 'tipo=nome del menu o alias di llama-swap', voci separate da punto e virgola. Tipi: photo, anime, architecture, text, sticker, explicit, comics, francobelgian, manga, pixel, cartoon.",
        )
        nomi: str = Field(title="🏷 Nomi in più dei modelli", 
            default="",
            description="Nomi in più con cui l'utente può chiedere un modello nel messaggio (parametro model): 'nome=nome del menu o alias', separati da punto e virgola. Senza voce si cerca il nome fra i nomi del menu Image.",
        )
        modello_sfondo: str = Field(title="✂️ Voce che toglie lo sfondo", 
            default="img-sfondo",
            description="Voce di llama-swap che toglie lo sfondo (BiRefNet: POST /rimuovi con i pixel RGB 1024×1024, risponde la maschera).",
        )
        modello_fine: str = Field(title="🔬 Voce dell'ingrandimento fine", 
            default="img-seedvr2",
            description="Voce di llama-swap per l'ingrandimento fine (quality=\"fine\"): un sd-server con i lavori DGL (build master-1187 o successivo).",
        )
        file_seedvr2: str = Field(title="📦 File di SeedVR2", 
            default="/srv/modelli/immagini/seedvr2/seedvr2_3b_int8_convrot.safetensors, /srv/modelli/immagini/seedvr2/seedvr2_ema_vae_fp16.safetensors",
            description="DiT e VAE di SeedVR2 3B come li vede sd-server (dentro una sua --model-dir), separati da una virgola.",
        )
        megapixel_seedvr2: float = Field(title="📐 Megapixel massimi dell'ingrandimento fine", 
            default=0.6,
            description="Area massima (in megapixel) dell'immagine da ingrandire con SeedVR2: oltre, prima la si riduce. SeedVR2 lavora all'area d'uscita (×2 per lato, 4 volte i pixel): 0.6 ≈ 775×775 → 1550×1550. 0 = nessun limite.",
        )
        modello_svg: str = Field(title="📐 Voce che crea gli SVG", 
            default="svg-unlimited",
            description="Voce di llama-swap che trasforma un'immagine in SVG (Unlimited-SVG: llama-server, immagine e testo ' SVG:').",
        )
        token_svg: int = Field(title="📏 Lunghezza massima di un SVG (token)", 
            default=12000,
            description="Lunghezza massima del codice SVG in token (al massimo circa 30000): oltre, il disegno si chiude all'ultimo elemento finito. I disegni complessi ne usano molti e il tempo cresce con i token.",
        )
        poll_interval: float = Field(title="🔁 Intervallo di controllo", default=1.0, description="Ogni quanti secondi chiedere a sd-server lo stato del lavoro.")
        status_interval: float = Field(title="📣 Intervallo della riga di stato", default=5.0, description="Ogni quanti secondi aggiornare la riga di stato anche se la fase non cambia.")
        timeout: int = Field(title="⏳ Tempo massimo", default=3600, description="Tempo massimo in secondi per un'immagine (caricamento compreso); oltre, il lavoro viene annullato.")
        timeout_caricamento: int = Field(title="⏳ Tempo massimo di caricamento", default=900, description="Tempo massimo in secondi per il caricamento del modello di immagini.")

    class UserValves(BaseModel):
        # str con "enum" nello schema (non Literal): Open WebUI mostra il menu a tendina, e un valore
        # salvato che non è fra le scelte non fa fallire la validazione (si ricade sul predefinito).
        formato: str = Field(title="📐 Formato", 
            default=_PREDEFINITO,
            description="Proporzioni delle immagini nuove, se nel messaggio non le indichi (le modifiche tengono quelle dell'immagine di partenza).",
            json_schema_extra={"enum": _OPZIONI_FORMATO},
        )
        dimensione: str = Field(title="📏 Dimensione", 
            default=_PREDEFINITO,
            description="Dimensione delle immagini, se nel messaggio non la indichi: più è grande, più tempo serve. Alcuni modelli hanno un'area fissa (SDXL 768×768, Iris 1024×1024).",
            json_schema_extra={"enum": _OPZIONI_DIMENSIONE},
        )
        stile: str = Field(title="🖌 Stile", 
            default=_NESSUNO_STILE,
            description="Stile LoRA delle immagini nuove, se nel messaggio non ne chiedi uno: si applica al modello scelto se è della famiglia giusta, altrimenti l'immagine si fa con il modello dello stile.",
            json_schema_extra={"enum": _OPZIONI_STILE},
        )

    def __init__(self):
        self.valves = self.Valves()

    # ------------------------------------------------------------------
    # Metodi esposti al modello della chat
    # ------------------------------------------------------------------
    async def generate_image(
        self,
        prompt: str,
        size: str = "",
        kind: str = "",
        style: str = "",
        model: str = "",
        __request__=None,
        __user__=None,
        __event_emitter__=None,
        __chat_id__=None,
        __message_id__=None,
        __metadata__=None,
        __messages__=None,
    ) -> str:
        """Create an image (CPU, about a minute; call once per image).

        :param prompt: Detailed description of the image.
        :param size: Only if asked: "16:9", "portrait", "large", "1536x1024"...
        :param kind: Only if asked: photo, anime, architecture, text (posters), sticker, explicit.
        :param style: Only if a look is asked: the closest name among Pittura a olio, Dipinto fantasy epico, Manga in bianco e nero, Acquerello, Ritratto in studio, Illustrazione fantasy, Fumetto belga alla Tintin, Fumetto francese, Foto realistica, Film Technicolor, Foto su pellicola 35mm, Scena da film, Fumetto americano vintage, Fumetto alla Manara, Fumetto alla Pratt, Animazione 3D, Cartone animato classico, Pixel art.
        :param model: The image model if the user names one, as written: "Ideogram 4.6", "Z-Image"... (installed here).
        """
        model = str(model or "").strip() or await self._modello_nel_messaggio(__messages__)
        messaggio = None
        if self._modello_chiesto(__metadata__) or self._stile_preferito(__user__):
            # l'utente ha scelto: vale «stile X» del messaggio, o lo stile del modello di chat se è scritto anche lì
            messaggio = self._ultimo_messaggio(__messages__)
            esplicito = self._stile_esplicito(messaggio)
            if esplicito:
                style = esplicito[0]
            elif not self._stile_scritto(self._stile_per_nome(style), messaggio):
                style = ""
        return await self._crea(
            False, prompt, size, None, __request__, __user__, __event_emitter__, __chat_id__, __message_id__, __metadata__,
            size, size, kind, model, style, messaggio,
        )

    async def edit_image(
        self,
        prompt: str,
        image_urls: list[str],
        size: str = "",
        __request__=None,
        __user__=None,
        __event_emitter__=None,
        __chat_id__=None,
        __message_id__=None,
        __metadata__=None,
    ) -> str:
        """Edit images of the chat with a text prompt: add, remove, combine (call once per edit). To redo a generated image in another style use generate_image.

        :param prompt: The change to make.
        :param image_urls: Image "url"s exactly as in the chat; [] = the latest image.
        :param size: Only if asked: other proportions, "large" or pixels.
        """
        return await self._crea(
            True, prompt, size, image_urls, __request__, __user__, __event_emitter__, __chat_id__, __message_id__, __metadata__,
            size, size,
        )

    async def _upscale_image(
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
        :param scale: 2-4; 0 = default (4).
        :param quality: "fine" only if a detailed x2 upscale is asked (slow).
        """
        if str(quality or "").strip().lower() in _PAROLE_FINE:
            return await self._ingrandimento_fine(
                image_url, scale, __request__, __user__, __event_emitter__, __chat_id__, __message_id__, __metadata__
            )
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
            limite = float(v.megapixel_ingrandimento or 0) * 1_000_000
            if limite > 0 and larghezza0 * altezza0 > limite:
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
                    _, caricamento = await self._carica(sessione, base, radice, alias, inizio, stato, "Ingrandimento", segnaposto)
                except ErroreImmagine as errore:
                    if dalla_valvola:
                        raise ErroreImmagine(
                            f"{errore} — in llama-swap c'è la voce «{alias}»? (valvola modello_ingrandimento)"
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
            await stato(f"Ingrandimento interrotto dopo {_durata(time.monotonic() - inizio)}", finito=True)
            raise
        except Exception as errore:  # imprevisto: all'utente un messaggio, non un traceback
            messaggio = f"Errore imprevisto ({type(errore).__name__}: {errore})"

        await stato(f"Immagine non ingrandita ({nome_modello}): {messaggio}", finito=True)
        return json.dumps({"error": messaggio, "instructions": "Tell the user in their language; do not retry on your own."}, ensure_ascii=False)

    async def _remove_background(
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
                image_url, __request__, utente, __metadata__, __chat_id__, __message_id__, 1, "scontornare"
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
                    await stato(f"Sfondo ({alias}) · avvio del servizio · {_durata(time.monotonic() - avvio)}")
                    done, _ = await asyncio.wait({richiesta}, timeout=2)
                    caricamento = time.monotonic() - avvio
                try:
                    richiesta.result()
                except ErroreImmagine as errore:
                    raise ErroreImmagine(f"{errore} — in llama-swap c'è la voce «{alias}»? (valvola modello_sfondo)") from None
                # 2. Maschera (richiesta sincrona: llama-swap non chiude il servizio mentre risponde)
                await stato(f"Sfondo ({alias}, {larghezza}×{altezza}) · calcolo della maschera · {_durata(time.monotonic() - inizio)}")
                calcolo = time.monotonic()
                try:
                    async with sessione.post(f"{radice}/rimuovi", data=pixel, headers={"Content-Type": "application/octet-stream"}) as risposta:
                        maschera = await risposta.read()
                        if risposta.status >= 400:
                            raise ErroreImmagine(f"il servizio ha risposto HTTP {risposta.status}: {maschera[:200].decode('utf-8', 'replace')}")
                except aiohttp.ClientError as errore:
                    raise ErroreImmagine(f"llama-swap non raggiungibile ({type(errore).__name__}: {errore})") from None
                secondi = time.monotonic() - calcolo
            if len(maschera) != 1024 * 1024:
                raise ErroreImmagine(f"maschera di {len(maschera)} byte invece di {1024 * 1024}")
            png, quota = await asyncio.to_thread(_ritaglia, sorgente, maschera)

            immagini, files = await self._salva(
                __request__, utente, png, {"prompt": "sfondo tolto (BiRefNet)", "width": larghezza, "height": altezza},
                alias, __chat_id__, __message_id__,
            )
            await mostra_file(files)
            totale = time.monotonic() - inizio
            parti = [
                f"{larghezza}×{altezza}, soggetto {quota:.0f}% dell'immagine",
                "servizio già avviato" if caricamento is None else f"avvio {_durata(caricamento)}",
                f"maschera {_durata(secondi)}",
            ]
            await stato(f"Sfondo tolto in {_durata(totale)} · " + " · ".join(parti), finito=True)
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
            await stato(f"Sfondo: interrotto dopo {_durata(time.monotonic() - inizio)}", finito=True)
            raise
        except Exception as errore:  # imprevisto: all'utente un messaggio, non un traceback
            messaggio = f"Errore imprevisto ({type(errore).__name__}: {errore})"
        await stato(f"Sfondo non tolto ({alias}): {messaggio}", finito=True)
        return json.dumps({"error": messaggio, "instructions": "Tell the user in their language; do not retry on your own."}, ensure_ascii=False)

    async def _image_to_svg(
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
                image_url, __request__, utente, __metadata__, __chat_id__, __message_id__, 1, "trasformare in SVG"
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
            async with aiohttp.ClientSession(timeout=tempi_http, headers=intestazioni) as sessione:
                avvio = time.monotonic()
                richiesta = asyncio.ensure_future(self._json(sessione, "GET", f"{radice}/health"))
                caricamento = None
                done, _ = await asyncio.wait({richiesta}, timeout=1.5)
                while richiesta not in done:
                    await stato(f"SVG ({alias}) · caricamento del modello · {_durata(time.monotonic() - avvio)}")
                    done, _ = await asyncio.wait({richiesta}, timeout=2)
                    caricamento = time.monotonic() - avvio
                try:
                    richiesta.result()
                except ErroreImmagine as errore:
                    raise ErroreImmagine(f"{errore} — in llama-swap c'è la voce «{alias}»? (valvola modello_svg)") from None
                calcolo = time.monotonic()

                async def attesa():
                    while True:
                        if not token:
                            await stato(f"SVG ({larghezza}×{altezza}) · lettura dell'immagine · {_durata(time.monotonic() - calcolo)}")
                        else:
                            await stato(f"SVG ({larghezza}×{altezza}) · scrittura del codice · {token} token · {_durata(time.monotonic() - calcolo)}")
                        await asyncio.sleep(max(1.0, float(v.status_interval) / 2))

                avviso = asyncio.ensure_future(attesa())
                try:
                    async with sessione.post(f"{radice}/v1/chat/completions", json=corpo) as risposta:
                        if risposta.status >= 400:
                            raise ErroreImmagine(f"llama-server ha risposto HTTP {risposta.status}: {(await risposta.text())[:200]}")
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
                    raise ErroreImmagine(f"llama-swap non raggiungibile ({type(errore).__name__}: {errore})") from None
                finally:
                    avviso.cancel()
                secondi = time.monotonic() - calcolo
            svg, completo, elementi = await asyncio.to_thread(_svg_pulito, codice, larghezza, altezza)
            if not completo and not fermato:
                fermato = f"the code reached the limit of {corpo['max_tokens']} tokens, the drawing was closed there"
            nome = time.strftime("disegno-%Y%m%d-%H%M%S.svg")
            totale = time.monotonic() - inizio
            parti = [
                f"{elementi} elementi, {token} token",
                "modello già caricato" if caricamento is None else f"caricamento {_durata(caricamento)}",
                f"lettura dell'immagine {_durata(lettura or 0)}",
                f"scrittura {_durata(secondi - (lettura or 0))}",
            ]
            await stato(f"SVG pronto in {_durata(totale)} · " + " · ".join(parti) + ("" if completo else " · ⚠ incompleto"), finito=True)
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
            await stato(f"SVG interrotto dopo {_durata(time.monotonic() - inizio)}", finito=True)
            raise
        except Exception as errore:  # imprevisto: all'utente un messaggio, non un traceback
            messaggio = f"Errore imprevisto ({type(errore).__name__}: {errore})"
        await stato(f"SVG non creato ({alias}): {messaggio}", finito=True)
        return json.dumps({"error": messaggio, "instructions": "Tell the user in their language; do not retry on your own."}, ensure_ascii=False)

    async def _ingrandimento_fine(self, image_url, scale, __request__, __user__, __event_emitter__, __chat_id__, __message_id__, __metadata__) -> str:
        """upscale_image(quality="fine"): ×2 con SeedVR2 3B, lavoro DGL su sd-server seguito come una generazione."""
        v = self.valves
        inizio = time.monotonic()
        alias = str(v.modello_fine or "").strip() or "img-seedvr2"
        stato, mostra_file = self._emettitori(__event_emitter__)
        try:
            file_dgl = [f.strip() for f in str(v.file_seedvr2 or "").split(",") if f.strip()]
            if len(file_dgl) != 2:
                raise ErroreImmagine("la valvola file_seedvr2 deve avere due file (DiT e VAE) separati da una virgola")
            utente = self._utente(__user__)
            base, chiave, _, _ = await self._risolvi_modello(__request__, utente, __metadata__)
            intestazioni = {"Authorization": f"Bearer {chiave}"} if chiave else {}
            radice = f"{base}/upstream/{quote(alias, safe='')}"
            sorgenti, nota_immagini = await self._immagini_di_partenza(
                image_url, __request__, utente, __metadata__, __chat_id__, __message_id__, 1, "ingrandire"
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
            if _numero(scale) not in (0.0, 2.0):
                note.append(f"the fine upscale works at x2 only; x{_numero(scale):g} is not available")
            png_partenza, larghezza1, altezza1 = await asyncio.to_thread(_png, sorgente, esatte, True)
            sorgente_testo = (
                _DGL_SEEDVR2.replace("@DIT@", file_dgl[0]).replace("@VAE@", file_dgl[1]).replace("@SEME@", str(int(time.time()) % 100000))
            )
            corpo = {"source": sorgente_testo, "inputs": {"upload": {"type": "bytes", "value": base64.b64encode(png_partenza).decode("ascii")}}}
            etichetta = f"{larghezza1}×{altezza1} → {larghezza1 * 2}×{altezza1 * 2}"

            scadenza = inizio + max(60, int(v.timeout))
            tempi_http = aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=60)
            async with aiohttp.ClientSession(timeout=tempi_http, headers=intestazioni) as sessione, _Segnaposto(sessione, base, radice) as segnaposto:
                try:
                    _, caricamento = await self._carica(sessione, base, radice, alias, inizio, stato, "Ingrandimento fine", segnaposto)
                except ErroreImmagine as errore:
                    raise ErroreImmagine(f"{errore} — in llama-swap c'è la voce «{alias}»? (valvola modello_fine)") from None
                png, fasi = await self._lavoro_dgl(sessione, radice, corpo, alias, etichetta, inizio, scadenza, stato, "Ingrandimento fine")
            ingrandita = await asyncio.to_thread(_apri_immagine, png)
            larghezza, altezza = ingrandita.size
            immagini, files = await self._salva(
                __request__, utente, png,
                {"prompt": f"ingrandimento fine ×2 (SeedVR2 3B) di un'immagine {larghezza1}×{altezza1}", "width": larghezza, "height": altezza},
                alias, __chat_id__, __message_id__,
            )
            await mostra_file(files)
            totale = time.monotonic() - inizio
            calcolo = sum(fasi.values())
            parti = [
                f"da {larghezza0}×{altezza0}" + (f" (ridotta a {larghezza1}×{altezza1})" if esatte else "") + f" a {larghezza}×{altezza} (×2, SeedVR2 3B)",
                "sd-server già avviato" if caricamento is None else f"avvio di sd-server {_durata(caricamento)}",
                f"calcolo {_durata(calcolo)}",
            ]
            await stato(f"Immagine ingrandita in {_durata(totale)} · " + " · ".join(parti), finito=True)
            return json.dumps(
                {
                    "status": "success",
                    "message": "The upscaled image is already visible in chat, with sizes and times in the status line above it. Reply briefly; do not create links or markdown images.",
                    "images": immagini,
                    "model": alias,
                    "upscaler": "SeedVR2 3B",
                    "scale": 2,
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
            await stato(f"Ingrandimento fine interrotto dopo {_durata(time.monotonic() - inizio)}", finito=True)
            raise
        except Exception as errore:  # imprevisto: all'utente un messaggio, non un traceback
            messaggio = f"Errore imprevisto ({type(errore).__name__}: {errore})"
        await stato(f"Immagine non ingrandita ({alias}): {messaggio}", finito=True)
        return json.dumps({"error": messaggio, "instructions": "Tell the user in their language; do not retry on your own."}, ensure_ascii=False)

    # ------------------------------------------------------------------
    # Generazione e modifica: stesso flusso, la modifica ha in più le immagini di partenza
    # ------------------------------------------------------------------
    async def _crea(
        self, modifica: bool, prompt, size, image_urls, __request__, __user__, __event_emitter__, __chat_id__, __message_id__, __metadata__,
        aspect_ratio="", resolution="", kind="", model="", style="", messaggio=None,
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
            scelta_auto = ""
            if not modifica:
                alias, scelta_auto = await self._scelta_automatica(alias, kind, model, __metadata__)
            alias_chat = alias
            stile, nota_stile = None, ""
            if not modifica:
                # stile chiesto per nome (nel prompt o nel menu «🖌 Stile»): può cambiare il modello
                stile = self._stile_per_nome(style) if str(style or "").strip() else None
                if not stile:
                    stile, prompt = self._stile_chiesto(prompt, __user__, messaggio)
                if stile:
                    alias, nota_stile = self._alias_con_stile(stile, alias, bool(self._modello_chiesto(__metadata__)))
            if modifica:
                alias = self._modello_modifica(alias)
            nome_modello = alias
            intestazioni = {"Authorization": f"Bearer {chiave}"} if chiave else {}
            radice = f"{base}/upstream/{quote(alias, safe='')}"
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
                # proporzioni e livello: prima i parametri della chiamata, poi i menu dell'utente
                # (il formato del menu non vale per le modifiche, che tengono le proporzioni della partenza)
                proporzione = _proporzione(aspect_ratio) or (None if modifica else _proporzione(_valvola_utente(__user__, "formato")))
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
                if stile:
                    etichetta += f" · stile {stile[0]}"
                if nota_stile:
                    await stato(f"⚠ {nota_stile}")
                elif scelta_auto:
                    await stato(scelta_auto)
                if modifica:
                    etichetta += " · 1 immagine di partenza" if len(sorgenti) == 1 else f" · {len(sorgenti)} immagini di partenza"
                soglia = float(v.avviso_megapixel or 0)
                if soglia > 0 and larghezza * altezza > soglia * 1_000_000:
                    volte = larghezza * altezza / (512 * 512)
                    etichetta += f" ⚠ grande, circa {volte:.0f} volte il lavoro di 512×512"

                # 3. Lavoro asincrono
                testo_prompt = str(prompt).strip()
                prefisso = self._prompt_per(alias)
                if stile and stile[3] and stile[3].lower() not in prefisso.lower():
                    prefisso = ", ".join(p for p in (stile[3], prefisso) if p)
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
                lora = self._lora_per(alias)
                if stile:
                    # le LoRA dello stile vincono su quelle con lo stesso file
                    lora = [x for x in lora if x["path"] not in {s["path"] for s in stile[2]}] + list(stile[2])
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
            await stato(
                f"{testi['pronta']} in {_durata(totale)} · " + (f"stile {stile[0]} · " if stile else "") + riepilogo
                + (f" · ⚠ {nota_stile}" if nota_stile else ""),
                finito=True,
            )

            return json.dumps(
                {
                    "status": "success",
                    "message": testi["messaggio"],
                    "images": immagini,
                    "model": alias,
                    "size": f"{larghezza}x{altezza}",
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
            request, png, "image/png", {"model": alias, "prompt": corpo["prompt"], "size": f"{corpo['width']}x{corpo['height']}"}, utente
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
            from open_webui.utils.machines import get_machine_file

            dati = await get_machine_file(request, utente, metadata or {}, url, max_bytes=50 * 1024 * 1024)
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

    _VUOTE = {"stile", "style", "di", "da", "del", "della", "in", "a", "al", "alla", "allo", "con", "e", "the", "of",
              "like", "un", "uno", "una", "il", "lo", "la", "look", "tipo", "come", "image", "immagine"}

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

    # Sinonimi generici, o che possono essere il soggetto dell'immagine: senza la parola «stile» non cambiano la scelta
    # dell'utente. Nella forma di _piatto; da rivedere quando si aggiungono sinonimi (voci_en.SINONIMI_STILI).
    _GENERICI = {
        "fumetto", "comic", "comics", "comic book", "supereroi", "manga", "cartoon", "cartoni animati", "olio", "quadro",
        "ritratto", "portrait", "pixel", "pellicola", "fotogramma", "cinematic", "concept art", "rinascimento",
        "rinascimentale", "raffaello", "tintin", "corto maltese", "impressionismo", "chiaroscuro", "foto vera",
    }

    def _forme(self, stile) -> list:
        """Nome e sinonimi dello stile, nella forma di _piatto."""
        return [f for f in (self._piatto(x) for x in [stile[0]] + self._sinonimi.get(stile[0], [])) if f]

    def _stile_scritto(self, stile, messaggio: str) -> bool:
        """Vero se il nome dello stile o un suo sinonimo non generico è nel messaggio dell'utente, a parole intere."""
        testo = f" {self._piatto(messaggio)} "
        return bool(stile) and any(f not in self._GENERICI and f" {f} " in testo for f in self._forme(stile))

    def _stile_esplicito(self, messaggio: str):
        """Lo stile chiesto nel messaggio con «stile X», «nello stile di X» o «X style» (X anche generico), o None.
        Vince la forma più lunga: «stile fumetto francese» batte «stile fumetto»."""
        testo = self._piatto(messaggio)
        trovati = []
        for stile in self._stili():
            for f in self._forme(stile):
                x = re.escape(f)
                if re.search(
                    r"(?<!\bnon )(?<!\bnon in )(?<!\bnon nello )(?<!\bsenza )\b(?:stile|style) "
                    r"(?:(?:di|da|del|della|dei|un|uno|una|il|lo|la|the|of|a|alla|foto) )*" + x + r"(?= |$)"
                    r"|(?:^| )" + x + r" style\b", testo
                ):
                    trovati.append((len(f), stile))
        return max(trovati, key=lambda t: t[0])[1] if trovati else None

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
                m = re.search(r"(?i)[,;]?\s*\b(?:in\s+)?(?:lo\s+|the\s+)?(?:stile|style)\s*[:«\"']?\s*" + re.escape(forma) + r"\b[»\"']?", testo)
                if not m and forma == nome:
                    m = re.search(r"(?i)[,;]?\s*\b" + re.escape(nome) + r"\b", testo)
                if m:
                    pulito = (testo[: m.start()] + testo[m.end():]).strip(" ,;")
                    return stile, pulito or testo
        return self._stile_preferito(__user__), prompt

    def _alias_con_stile(self, stile, alias_chat: str, scelto: bool):
        """(alias da usare, nota). Il modello della chat se è della famiglia dello stile (o è già lo stile), altrimenti
        l'alias dello stile; la nota (avviso per l'utente) solo se il modello l'aveva scelto l'utente."""
        nome, alias_stile, _, _, famiglia = stile
        attuale = str(alias_chat or "").lower()
        if nome.lower() in attuale:
            return alias_chat, ""
        della_famiglia = any(f.lower() in attuale for f in famiglia)
        altro_stile = any(s[0].lower() in attuale for s in self._stili())
        if della_famiglia and not altro_stile:
            return alias_chat, ""
        if not scelto or della_famiglia:
            return alias_stile, ""
        dove = ", ".join(famiglia) if famiglia else alias_stile
        return alias_stile, f"lo stile «{nome}» funziona solo con {dove}: immagine fatta con «{alias_stile}» invece di «{alias_chat}»"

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
                return str(contenuto or "")
        return ""

    async def _modello_nel_messaggio(self, messaggi) -> str:
        """Nome di un modello del menu «Image» scritto per intero nell'ultimo messaggio dell'utente ('' se non c'è): serve
        quando il modello di chat non riempie il parametro model. Gli stili (🖌) hanno già il loro parametro."""
        piatto = lambda s: " ".join(re.sub(r"[^a-z0-9.]+", " ", s.lower()).split())
        testo = piatto(self._ultimo_messaggio(messaggi))
        trovati = set()
        for voce in await self._nomi_del_menu():
            if "🖌" in voce:
                continue
            nome = piatto(voce.split(" - ")[0].split(" · ")[0])
            if len(nome) >= 5 and re.search(r"(?<![a-z0-9.])" + re.escape(nome) + r"(?![a-z0-9]|\.[0-9])", testo):
                trovati.add(nome)
        return max(trovati, key=len, default="")

    async def _scelta_automatica(self, alias: str, kind: str, model: str, metadata):
        """(alias, nota per la riga di stato). Ordine: nome nel messaggio, voce del menu, tipo, predefinito."""
        nome = str(model or "").strip()
        if nome:
            nomi = self._coppie(self.valves.nomi)
            trovato = nomi.get(nome.lower())
            if not trovato:
                piatto = lambda t: re.sub(r"[^a-z0-9]+", "", t.lower())
                chiave = piatto(nome)
                candidati = [m for m in await self._nomi_del_menu() if chiave and chiave in piatto(m.split(" - ")[0].split(" · ")[0])]
                candidati.sort(key=lambda m: ("✅" not in m, len(m)))
                trovato = candidati[0] if candidati else ""
            if trovato:
                return trovato, f"modello chiesto nel messaggio: {trovato.split(' - ')[0].split(' · ')[0]}"
        if self._modello_chiesto(metadata):
            return alias, ""
        tipo = str(kind or "").strip().lower()
        scelto = self._coppie(self.valves.tipi).get(tipo) if tipo else ""
        if scelto:
            return scelto, f"tipo «{tipo}»: {scelto.split(' - ')[0].split(' · ')[0]}"
        return alias, ""

    @staticmethod
    def _modello_chiesto(metadata) -> str:
        """Il modello di immagini scelto dall'utente nella chat ('' = il predefinito dell'amministratore)."""
        try:
            from open_webui.utils.images.connections import get_requested_image_model

            return str(get_requested_image_model(metadata) or "")
        except Exception:
            return ""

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
                f"lo sd-server di «{alias}» non ha modelli per ingrandire: va avviato con --hires-upscalers-dir "
                "e nella cartella deve esserci un file ESRGAN o MoSR"
            )
        voluto = re.sub(r"\.(pth|pt|safetensors|sft|gguf|ckpt|bin)$", "", str(self.valves.upscaler or "").strip(), flags=re.I)
        if not voluto:
            return next(iter(adatti.items()))
        for nome, percorso in adatti.items():
            if nome.lower() == voluto.lower():
                return nome, percorso
        raise ErroreImmagine(f"il modello di ingrandimento «{voluto}» (valvola upscaler) non c'è su sd-server; ci sono: {', '.join(adatti)}")

    async def _lavoro_dgl(self, sessione, radice: str, corpo: dict, alias: str, etichetta: str, inizio: float, scadenza: float, stato, titolo: str):
        """Manda un programma DGL a sd-server e lo segue. Restituisce (PNG, {fase: secondi})."""
        lavoro = await self._json(sessione, "POST", f"{radice}/sdcpp/v1/dgl/jobs", corpo)
        id_lavoro = str(lavoro.get("id") or "")
        if not id_lavoro:
            raise ErroreImmagine(f"sd-server non ha accettato il lavoro DGL: {json.dumps(lavoro)[:300]}")
        finale, fasi, _ = await self._segui(sessione, radice, id_lavoro, alias, etichetta, inizio, scadenza, stato, None, titolo)
        media = ((finale.get("result") or {}).get("media") or [{}])[0] or {}
        png = base64.b64decode(media.get("b64_json") or "")
        if not png:
            raise ErroreImmagine("sd-server ha finito il lavoro DGL ma non ha restituito l'immagine.")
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
                elif fase == "tiling" and p.get("total"):
                    descrizione += f" · {int(p.get('completed') or 0)} di {p['total']}"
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
