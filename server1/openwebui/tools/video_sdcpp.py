"""
title: 🎬 Video (sd.cpp)
description: Short videos (with audio when the model supports it) from text, from a start (and end) image or with reference people and objects, made with stable-diffusion.cpp sd-server via llama-swap; progress, preview and timings in the chat.
version: 0.4.1
"""


# Tool per Open WebUI (scritto sulla 0.13.4, chiamata degli strumenti "Native").
#
# Flusso (API asincrona di sd-server, vista attraverso llama-swap /upstream/<voce>):
#   1. GET  /sdcpp/v1/capabilities -> llama-swap avvia sd-server con il modello video (se serve);
#      intanto si legge il log di llama-swap per mostrare la percentuale di caricamento
#   2. POST /sdcpp/v1/vid_gen      -> {"id": ...}; immagine iniziale/finale in "init_image"/"end_image",
#      persone/oggetti di riferimento (solo MiniMax-H3 Ref2VA) in "ref_images"
#   3. GET  /sdcpp/v1/jobs/{id}    -> progress.stage / completed / total + anteprima, fino a "completed"
#   4. il risultato è un AVI (MJPG + audio PCM): sd-server mette l'audio solo nell'AVI, il WebM lo
#      rifiuta (examples/server/api.md, "Encoded DGL results"). ffmpeg (nell'immagine di Open WebUI)
#      lo converte in MP4 H.264 + AAC, che ogni browser riproduce
#   5. per i modelli muti (Wan) l'audio si può aggiungere con Stable Audio 3 (sa3-server,
#      voce audio-sa3-sfx di llama-swap, già usata dal tool «Suoni Stable Audio»)
#   6. il video viene mostrato con un riproduttore dentro la chat (HTMLResponse, come la musica)
#
#
#
# Nota sull'intestazione: la riga "requirements" manca di proposito (aiohttp, pydantic e Pillow
# sono già nell'immagine di Open WebUI; ffmpeg anche, tranne che nella variante "slim").

import asyncio
import uuid
import base64
import html
import io
import json
import math
import os
import re
import shutil
import tempfile
import time
from urllib.parse import quote

import aiohttp
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

# ----------------------------------------------------------------------------------------------
# Catalogo dei modelli (una voce di llama-swap ciascuno, gruppo "video")
#
#   voce        ID in llama-swap
#   fps         fotogrammi al secondo del modello (H3 è fisso a 24: sd-server ignora altri valori)
#   griglia     (passo, scarto): sd-server porta il numero di fotogrammi al primo n*passo+scarto
#               uguale o superiore (Wan/LingBot 4n+1, LTX 8n+1, H3 17n+5)
#   multiplo    larghezza e altezza multiple di questo valore
#   audio       il modello genera anche l'audio insieme al video
#   inizio/fine accetta l'immagine iniziale / anche quella finale
#   riferimenti accetta persone/oggetti di riferimento (<Picture 1>, <Picture 2>...)
#   passi       passi della voce di llama-swap (None = fissi, non si cambiano dalla chat)
#   negativo    prompt negativo di serie (None = il modello non lo usa: CFG 1)
#   json        LingBot vuole il prompt come JSON strutturato (docs/models/lingbot_video.md)
# ----------------------------------------------------------------------------------------------
_NEGATIVO_WAN = (
    "色调艳丽，过曝，静态，细节模糊不清，字幕，风格，作品，画作，画面，静止，整体发灰，最差质量，低质量，JPEG压缩残留，"
    "丑陋的，残缺的，多余的手指，画得不好的手部，画得不好的脸部，畸形的，毁容的，形态畸形的肢体，手指融合，静止不动的画面，"
    "杂乱的背景，三条腿，背景人很多，倒着走"
)
_NEGATIVO_LINGBOT = json.dumps(
    {
        "universal_negative": {
            "visual_quality": ["low quality", "worst quality", "blurry", "pixelated", "jpeg artifacts", "low resolution",
                               "unstable color", "color flicker", "underexposed", "overexposed"],
            "composition_and_content": ["text", "watermark", "signature", "logo", "subtitles"],
            "temporal_and_motion_stability": ["flickering", "jittery", "temporal inconsistency", "warping", "morphing",
                                              "incoherent motion", "unnatural movement", "frame-to-frame inconsistency"],
        }
    },
    ensure_ascii=False,
)  # fmt: skip

_MODELLI = {
    "h3-flash": {
        "voce": "vid-h3-flash", "nome": "MiniMax-H3 HyperFlow Flash", "fps": 24, "griglia": (17, 5), "multiplo": 32,
        "audio": True, "inizio": True, "fine": True, "riferimenti": False, "passi": None, "negativo": None,
    },
    "h3-ref": {
        "voce": "vid-h3-flash-ref", "nome": "MiniMax-H3 HyperFlow Flash Ref", "fps": 24, "griglia": (17, 5), "multiplo": 32,
        "audio": True, "inizio": False, "fine": False, "riferimenti": True, "passi": None, "negativo": None,
    },
    "h3": {
        "voce": "vid-h3-pruned", "nome": "MiniMax-H3 pruned", "fps": 24, "griglia": (17, 5), "multiplo": 32,
        "audio": True, "inizio": True, "fine": True, "riferimenti": False, "passi": 8, "negativo": None,
    },
    "ltx": {
        "voce": "vid-ltx25-distilled", "nome": "LTX-2.5 distilled", "fps": 24, "griglia": (8, 1), "multiplo": 32,
        "audio": True, "inizio": True, "fine": True, "riferimenti": False, "passi": 8, "negativo": None,
        "ricette": {   # scelta dei passi -> (sample_params, LoRA)
            "": ({"sample_steps": 8, "custom_sigmas": [1.0, 0.99375, 0.9875, 0.98125, 0.975, 0.909375, 0.725, 0.421875, 0.0]}, []),
            "meno": ({"sample_steps": 2, "sample_method": "euler_a", "custom_sigmas": [1.0, 0.909375, 0.0]},
                     [{"path": "ltx25_fase1_2passi_comfyui.safetensors", "multiplier": 1.0}]),
        },
    },
}  # fmt: skip

# Menu a tendina (UserValves). Il valore è il testo prima di "·"; ⭐ = consigliati.
_PREDEFINITO = "predefinito · decide l'amministratore"
_OPZIONI_MODELLO = [
    _PREDEFINITO,
    "⭐ automatico · con persone/oggetti di riferimento H3 Flash Ref, altrimenti il predefinito",
    "h3-flash · MiniMax-H3 Flash 14B, 6 passi, con audio, testo o immagine iniziale/finale · ~6 min per 1 s in bozza",
    "h3-ref · MiniMax-H3 Flash Ref, con audio, mantiene persone e oggetti delle immagini di riferimento · ~8 min per 1 s",
    "h3 · MiniMax-H3 pruned 20B, 8 passi, con audio, il più lento della famiglia · ~10 min per 1 s",
    "ltx · LTX-2.5 distilled 22B, 8 passi (2 con «meno»), con audio, testo o immagine iniziale/finale · ~6 min per 2 s (352×352), 2 min 40 con «meno»",
]
_OPZIONI_DURATA = [_PREDEFINITO, "1 · secondo, per provare", "⭐ 2 · secondi", "3 · secondi", "5 · secondi, lungo su CPU", "8 · secondi, molto lungo su CPU"]
_OPZIONI_QUALITA = [
    _PREDEFINITO,
    "bozza · 448×256, il più rapido",
    "⭐ normale · 576×320",
    "alta · 768×448, circa il doppio del tempo",
    "piena · 1024×576, circa 4 volte il tempo",
]
_OPZIONI_FORMATO = [_PREDEFINITO, "⭐ orizzontale · 16:9", "verticale · 9:16", "quadrato · 1:1", "come-immagine · proporzioni dell'immagine iniziale"]
_OPZIONI_PASSI = [
    _PREDEFINITO,
    "meno · circa due terzi dei passi, più rapido e meno pulito",
    "⭐ normali · quelli del modello",
    "più · circa una volta e mezza, più lento",
]
_OPZIONI_AUDIO = [
    _PREDEFINITO,
    "⭐ automatico · quello del modello se lo genera, altrimenti Stable Audio",
    "modello · solo quello generato dal modello",
    "stable-audio · sempre Stable Audio, anche sui modelli con audio proprio",
    "nessuno · video muto",
]

# Aree per qualità (larghezza×altezza in 16:9; le altre proporzioni tengono la stessa area)
_QUALITA = {"bozza": (448, 256), "normale": (576, 320), "alta": (768, 448), "piena": (1024, 576)}
_FORMATI = {"orizzontale": 16 / 9, "verticale": 9 / 16, "quadrato": 1.0}

_FASI = {
    "queued": "in coda",
    "waiting": "in attesa che finisca un altro lavoro",
    "preparing": "preparazione",
    "conditioning": "lettura del prompt",
    "sampling": "disegno",
    "vae_encode": "codifica delle immagini",
    "vae_decode": "decodifica dei fotogrammi",
    "audio_decode": "decodifica dell'audio",
    "upscaling": "ingrandimento",
    "encoding": "montaggio del file",
}
_RIEPILOGO = [
    ("conditioning", "prompt"),
    ("vae_encode", "codifica immagini"),
    ("sampling", "disegno"),
    ("vae_decode", "fotogrammi"),
    ("audio_decode", "audio"),
    ("encoding", "file"),
]
_TERMINALI = ("completed", "failed", "cancelled")
_BARRA = re.compile(r"\|[#=> .-]*\|\s*(\d+)/(\d+)")
_MAX_ERRORI_POLLING = 5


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
            await stato(f"{titolo} · in coda, {davanti} davanti · ora lavora {lavora.get('modello', '?')} · {secondi // 60}:{secondi % 60:02d}")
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


class ErroreVideo(Exception):
    pass


def _durata(secondi: float) -> str:
    """'45 s', '1:05', '1:02:30'."""
    secondi = max(0, int(round(secondi)))
    if secondi < 60:
        return f"{secondi} s"
    if secondi < 3600:
        return f"{secondi // 60}:{secondi % 60:02d}"
    return f"{secondi // 3600}:{secondi % 3600 // 60:02d}:{secondi % 60:02d}"


def _chiave_opzione(valore) -> str:
    """Valore di un menu a tendina: il testo prima di "·", senza stella; "" per le voci "predefinit…"."""
    testo = str(valore or "").replace("⭐", "").split("·")[0].strip()
    return "" if testo.lower().startswith("predefinit") else testo


def _valvola_utente(__user__, nome: str) -> str:
    """Una preferenza dell'utente: Open WebUI passa le UserValves come oggetto o come dizionario."""
    valvole = (__user__ or {}).get("valves") if isinstance(__user__, dict) else None
    if isinstance(valvole, dict):
        return str(valvole.get(nome) or "")
    return str(getattr(valvole, nome, "") or "")


def _numero(valore) -> float:
    m = re.search(r"\d+(?:[.,]\d+)?", str(valore if valore is not None else ""))
    return float(m.group(0).replace(",", ".")) if m else 0.0


def _lista_url(valore) -> list:
    """Elenco di URL come arriva dal modello della chat: lista, stringa singola o lista scritta come testo JSON."""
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
            valore = [testo] if testo else []
    if not isinstance(valore, (list, tuple)):
        valore = [valore]
    return [str(voce).strip() for voce in valore if isinstance(voce, (str, int)) and str(voce).strip()]


def _modello_da_testo(testo: str) -> str:
    """Chiave del catalogo da quello che scrive il modello della chat o l'utente ("Wan", "ltx-2.3", "h3 ref"...)."""
    t = re.sub(r"[^a-z0-9]+", " ", str(testo or "").lower()).strip()
    if not t:
        return ""
    if t in _MODELLI:
        return t
    t2 = t.replace(" ", "-")
    if t2 in _MODELLI:
        return t2
    if "ref" in t and ("h3" in t or "minimax" in t or "hyperflow" in t):
        return "h3-ref"
    if "flash" in t or "hyperflow" in t:
        return "h3-flash"
    if "h3" in t or "minimax" in t:
        return "h3"
    if "ltx" in t:
        return "ltx"
    for chiave, info in _MODELLI.items():
        if t in info["voce"] or t in info["nome"].lower():
            return chiave
    return ""


def _fotogrammi(secondi: float, fps: int, griglia) -> int:
    """Fotogrammi per la durata chiesta, portati alla griglia del modello come fa sd-server (per eccesso)."""
    passo, scarto = griglia
    voluti = max(scarto, int(math.ceil(secondi * fps)))
    n = max(0, int(math.ceil((voluti - scarto) / passo)))
    return n * passo + scarto


def _dimensioni(qualita: str, proporzione: float, multiplo: int):
    """(larghezza, altezza) con l'area della qualità scelta e la proporzione data, a multipli del modello."""
    l16, a16 = _QUALITA.get(qualita, _QUALITA["normale"])
    area = l16 * a16
    larghezza = math.sqrt(area * proporzione)
    altezza = larghezza / proporzione
    arrotonda = lambda x: max(multiplo, int(round(x / multiplo)) * multiplo)  # noqa: E731
    return arrotonda(larghezza), arrotonda(altezza)


def _apri_immagine(dati: bytes):
    from PIL import Image, ImageOps

    immagine = Image.open(io.BytesIO(dati))
    immagine.seek(0)
    immagine = ImageOps.exif_transpose(immagine)
    if immagine.mode in ("RGBA", "LA", "PA") or "transparency" in immagine.info:
        sfondo = Image.new("RGB", immagine.size, (255, 255, 255))
        rgba = immagine.convert("RGBA")
        sfondo.paste(rgba, mask=rgba.getchannel("A"))
        return sfondo
    return immagine.convert("RGB")


def _png_ritagliato(immagine, larghezza: int, altezza: int) -> bytes:
    """L'immagine portata esattamente a larghezza×altezza: ritaglio centrato alle stesse proporzioni, poi Lanczos."""
    from PIL import Image

    l0, a0 = immagine.size
    voluta = larghezza / altezza
    if l0 / a0 > voluta:
        nuova = int(round(a0 * voluta))
        immagine = immagine.crop(((l0 - nuova) // 2, 0, (l0 - nuova) // 2 + nuova, a0))
    elif l0 / a0 < voluta:
        nuova = int(round(l0 / voluta))
        immagine = immagine.crop((0, (a0 - nuova) // 2, l0, (a0 - nuova) // 2 + nuova))
    if immagine.size != (larghezza, altezza):
        immagine = immagine.resize((larghezza, altezza), Image.LANCZOS)
    uscita = io.BytesIO()
    immagine.save(uscita, format="PNG")
    return uscita.getvalue()


def _png_ridotto(immagine, lato_max: int = 1024) -> bytes:
    """PNG con il lato più lungo al massimo lato_max (le immagini di riferimento: sd-server le riduce comunque)."""
    from PIL import Image

    if max(immagine.size) > lato_max:
        scala = lato_max / max(immagine.size)
        immagine = immagine.resize((max(1, round(immagine.width * scala)), max(1, round(immagine.height * scala))), Image.LANCZOS)
    uscita = io.BytesIO()
    immagine.save(uscita, format="PNG")
    return uscita.getvalue()


def _prompt_lingbot(prompt: str) -> str:
    """LingBot vuole una didascalia JSON: se il prompt non lo è già, lo si mette in comprehensive_description."""
    testo = str(prompt or "").strip()
    if testo.startswith("{"):
        try:
            json.loads(testo)
            return testo
        except ValueError:
            pass
    return json.dumps({"caption": {"comprehensive_description": testo}}, ensure_ascii=False)


async def _ffmpeg(argomenti: list, timeout: int = 600) -> None:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise ErroreVideo("ffmpeg non è installato nel container di Open WebUI (serve l'immagine completa, non la «slim»)")
    processo = await asyncio.create_subprocess_exec(
        ffmpeg, "-hide_banner", "-loglevel", "error", "-nostdin", "-y", *argomenti,
        stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.PIPE,
    )  # fmt: skip
    try:
        _, errori = await asyncio.wait_for(processo.communicate(), timeout=timeout)
    except (asyncio.TimeoutError, asyncio.CancelledError):
        try:
            processo.kill()
        except ProcessLookupError:
            pass
        raise
    if processo.returncode != 0:
        raise ErroreVideo(f"ffmpeg: {(errori or b'').decode('utf-8', 'replace').strip()[-300:]}")


# Codifiche provate in ordine: H.264/AAC in MP4 (tutti i browser), poi VP9/Opus e VP8/Vorbis in WebM
_CODIFICHE = [
    ("mp4", "video/mp4", ["-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p"], ["-c:a", "aac", "-b:a", "160k"], ["-movflags", "+faststart"]),
    ("webm", "video/webm", ["-c:v", "libvpx-vp9", "-crf", "32", "-b:v", "0", "-pix_fmt", "yuv420p"], ["-c:a", "libopus", "-b:a", "128k"], []),
    ("webm", "video/webm", ["-c:v", "libvpx", "-crf", "10", "-b:v", "2M"], ["-c:a", "libvorbis", "-q:a", "5"], []),
]  # fmt: skip


async def _converti(avi: bytes, wav_esterno: bytes = None, muto: bool = False, durata: float = 0.0):
    """AVI di sd-server (ed eventualmente un WAV da aggiungere) -> (byte, estensione, mime) riproducibile nel browser."""
    with tempfile.TemporaryDirectory(prefix="video-sdcpp-") as cartella:
        ingresso = os.path.join(cartella, "ingresso.avi")
        audio = os.path.join(cartella, "audio.wav")

        def scrivi():
            with open(ingresso, "wb") as f:
                f.write(avi)
            if wav_esterno:
                with open(audio, "wb") as f:
                    f.write(wav_esterno)

        await asyncio.to_thread(scrivi)
        ultimo = None
        for estensione, mime, video, codec_audio, extra in _CODIFICHE:
            uscita = os.path.join(cartella, f"uscita.{estensione}")
            argomenti = ["-i", ingresso]
            if wav_esterno and not muto:
                argomenti += ["-i", audio, "-map", "0:v:0", "-map", "1:a:0"] + video + codec_audio
                if durata > 0:
                    argomenti += ["-t", f"{durata:.3f}"]
                argomenti += ["-shortest"]
            elif muto:
                argomenti += ["-map", "0:v:0", "-an"] + video
            else:
                argomenti += ["-map", "0:v:0", "-map", "0:a?"] + video + codec_audio
            argomenti += extra + [uscita]
            try:
                await _ffmpeg(argomenti)
            except ErroreVideo as errore:
                ultimo = errore
                continue

            def leggi():
                with open(uscita, "rb") as f:
                    return f.read()

            return await asyncio.to_thread(leggi), estensione, mime
        raise ultimo or ErroreVideo("nessuna codifica video disponibile in ffmpeg")


def _nome_file(prompt: str, estensione: str) -> str:
    base = re.sub(r"[^\w\s-]", "", str(prompt or "video"), flags=re.UNICODE).strip().lower()
    base = re.sub(r"[\s_-]+", "-", base)[:48].strip("-") or "video"
    return f"{base}.{estensione}"


_PAGINA = """<!DOCTYPE html>
<html lang="it">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
  :root {
    color-scheme: light dark;
    --sfondo: #f6f4f1; --bordo: #dcd7cf; --testo: #1f1d1a; --tenue: #6b655c; --accento: #8a4b2f;
  }
  @media (prefers-color-scheme: dark) {
    :root { --sfondo: #23211f; --bordo: #3d3935; --testo: #f1ede7; --tenue: #a9a197; --accento: #e5a47f; }
  }
  * { box-sizing: border-box; }
  html, body { margin: 0; padding: 0; background: transparent; }
  body { font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; color: var(--testo); }
  .scheda { background: var(--sfondo); border: 1px solid var(--bordo); border-radius: 14px; padding: 14px 16px; line-height: 1.45; }
  video { width: 100%; max-height: 70vh; display: block; border-radius: 10px; background: #000; }
  .meta { font-size: 0.82rem; color: var(--tenue); margin: 8px 0 0; }
  .azioni { margin: 8px 0 0; font-size: 0.9rem; }
  .azioni a { color: var(--accento); font-weight: 600; text-decoration: none; }
  .azioni a:hover { text-decoration: underline; }
  .avviso { display: none; font-size: 0.85rem; color: var(--accento); margin: 8px 0 0; }
  details { margin-top: 8px; font-size: 0.88rem; }
  summary { cursor: pointer; font-weight: 600; }
  .prompt { white-space: pre-wrap; overflow-wrap: anywhere; margin: 6px 0 0; }
</style>
</head>
<body>
<div class="scheda">
  <video id="player" controls playsinline preload="metadata" src="data:__MIME__;base64,__VIDEO__"></video>
  <p class="azioni"><a id="scarica" href="#" download="__FILE__">Scarica il video</a> <span class="meta">(__PESO__)</span></p>
  <p class="avviso" id="avviso">Il browser non riesce a riprodurre il video qui dentro: usa "Scarica il video".</p>
  <p class="meta">__META__</p>
  <details><summary>Prompt</summary><p class="prompt">__PROMPT__</p></details>
</div>
<script>
  (function () {
    var player = document.getElementById('player');
    var scarica = document.getElementById('scarica');
    var datiUrl = player.getAttribute('src');
    var blobUrl = null;
    try {
      var binario = atob(datiUrl.slice(datiUrl.indexOf(',') + 1));
      var byte = new Uint8Array(binario.length);
      for (var i = 0; i < binario.length; i++) byte[i] = binario.charCodeAt(i);
      blobUrl = URL.createObjectURL(new Blob([byte], { type: '__MIME__' }));
      scarica.href = blobUrl;
    } catch (e) { scarica.href = datiUrl; }
    var riprovato = false;
    player.addEventListener('error', function () {
      if (!riprovato && blobUrl) { riprovato = true; player.src = blobUrl; player.load(); }
      else { document.getElementById('avviso').style.display = 'block'; reportHeight(); }
    });
    function reportHeight() {
      var h = document.documentElement.scrollHeight;
      try { parent.postMessage({ type: 'iframe:height', height: h }, '*'); } catch (e) {}
    }
    player.addEventListener('loadedmetadata', reportHeight);
    window.addEventListener('load', reportHeight);
    window.addEventListener('resize', reportHeight);
    setTimeout(reportHeight, 300);
  })();
</script>
</body>
</html>
"""


def _pagina(video: bytes, mime: str, nome_file: str, meta: str, prompt: str) -> str:
    peso = len(video)
    peso_testo = f"{peso / 1_000_000:.1f} MB".replace(".", ",") if peso >= 100_000 else f"{peso // 1000} kB"
    pagina = (
        _PAGINA.replace("__FILE__", html.escape(nome_file, quote=True))
        .replace("__PESO__", peso_testo)
        .replace("__META__", html.escape(meta))
        .replace("__PROMPT__", html.escape(prompt))
        .replace("__MIME__", mime)
    )
    return pagina.replace("__VIDEO__", base64.b64encode(video).decode("ascii"))


class Tools:
    class Valves(BaseModel):
        llama_swap_url: str = Field(title="🔌 Indirizzo di llama-swap", 
            default="http://ai-host:8080",
            description="Indirizzo di llama-swap come lo vede il container di Open WebUI (senza /v1).",
        )
        llama_swap_api_key: str = Field(title="🔑 Chiave di llama-swap", 
            default="",
            description="Chiave API di llama-swap. Vuoto = quella della connessione OpenAI di Open WebUI che ha lo stesso indirizzo.",
        )
        modello_predefinito: str = Field(title="🎬 Modello predefinito", 
            default="h3-flash",
            description="Modello usato quando né la chat né l'utente ne scelgono uno: h3-flash, h3, ltx (h3-ref si usa da solo quando ci sono immagini di riferimento).",
        )
        voci: str = Field(title="🗂️ Voci di llama-swap", 
            default="",
            description="ID diversi delle voci di llama-swap, se cambiano: 'chiave=voce' separati da virgole (es. 'ltx=vid-ltx25-distilled'). Vuoto = quelle del catalogo del tool.",
        )
        durata_predefinita: float = Field(title="🕒 Durata predefinita", default=2.0, description="Secondi di video quando né la chat né l'utente li indicano.")
        durata_massima: float = Field(title="🕒 Durata massima", default=8.0, description="Le richieste più lunghe vengono accorciate (secondi).")
        qualita_predefinita: str = Field(title="🖼️ Qualità predefinita", default="normale", description="bozza (448×256), normale (576×320), alta (768×448), piena (1024×576); le altre proporzioni tengono la stessa area.")
        voce_audio: str = Field(title="🔊 Voce per l'audio", 
            default="audio-sa3-sfx",
            description="Voce di llama-swap di Stable Audio 3 (sa3-server) per l'audio dei modelli muti. Vuoto = niente audio aggiunto.",
        )
        passi_audio: int = Field(title="👣 Passi dell'audio", default=8, description="Passi di Stable Audio per l'audio aggiunto.")
        anteprima: str = Field(title="👀 Anteprima", default="proj", description="Anteprima durante il disegno: 'proj' (quasi gratis, sfocata) o 'none'.")
        larghezza_anteprima: int = Field(title="📏 Larghezza dell'anteprima", default=512, description="Larghezza in pixel a cui ingrandire l'anteprima mostrata nella chat (0 = com'è).")
        max_riferimenti: int = Field(title="🔢 Immagini di riferimento, massimo", default=4, description="Numero massimo di immagini di riferimento per H3 Ref (ognuna allunga il lavoro).")
        poll_interval: float = Field(title="🔁 Intervallo di controllo", default=2.0, description="Ogni quanti secondi chiedere a sd-server lo stato del lavoro.")
        status_interval: float = Field(title="📣 Intervallo della riga di stato", default=10.0, description="Ogni quanti secondi aggiornare la riga di stato anche se la fase non cambia.")
        timeout: int = Field(title="⏳ Tempo massimo", default=4 * 3600, description="Tempo massimo in secondi per un video (caricamento compreso); oltre, il lavoro viene annullato.")
        timeout_caricamento: int = Field(title="⏳ Tempo massimo di caricamento", default=1800, description="Tempo massimo in secondi per il caricamento del modello video.")

    class UserValves(BaseModel):
        # str con "enum" nello schema (non Literal): Open WebUI mostra il menu a tendina, e un valore
        modello: str = Field(title="🎬 Modello", 
            default=_PREDEFINITO,
            description="Modello video preferito (⭐ = consigliato). Se nel messaggio chiedi un modello, vale quello.",
            json_schema_extra={"enum": _OPZIONI_MODELLO},
        )
        durata: str = Field(title="🕒 Durata", 
            default=_PREDEFINITO,
            description="Durata del video in secondi, se nel messaggio non la indichi. Su CPU ogni secondo costa molto.",
            json_schema_extra={"enum": _OPZIONI_DURATA},
        )
        qualita: str = Field(title="🖼️ Qualità", 
            default=_PREDEFINITO,
            description="Risoluzione: più è alta, più tempo serve (⭐ = consigliata).",
            json_schema_extra={"enum": _OPZIONI_QUALITA},
        )
        formato: str = Field(title="📐 Formato", 
            default=_PREDEFINITO,
            description="Proporzioni del video, se nel messaggio non le indichi. Con un'immagine iniziale «come-immagine» tiene le sue.",
            json_schema_extra={"enum": _OPZIONI_FORMATO},
        )
        passi: str = Field(title="👣 Passi", 
            default=_PREDEFINITO,
            description="Passi di disegno (non vale per H3 Flash, che ne ha 6 fissi).",
            json_schema_extra={"enum": _OPZIONI_PASSI},
        )
        audio: str = Field(title="🔊 Audio", 
            default=_PREDEFINITO,
            description="Audio del video (⭐ = consigliato).",
            json_schema_extra={"enum": _OPZIONI_AUDIO},
        )

    def __init__(self):
        self.valves = self.Valves()

    # ------------------------------------------------------------------
    # Metodo esposto al modello della chat
    # ------------------------------------------------------------------
    async def generate_video(
        self,
        prompt: str,
        duration_seconds: float = 0,
        start_image_url: str = "",
        end_image_url: str = "",
        reference_image_urls: list[str] = None,
        aspect_ratio: str = "",
        sound_description: str = "",
        model: str = "",
        __request__=None,
        __user__=None,
        __event_emitter__=None,
        __chat_id__=None,
        __message_id__=None,
        __metadata__=None,
    ):
        """Short video clip, shown in the chat (tens of minutes for a few seconds). Only when asked for a video; call once, never in parallel.

        :param prompt: English scene, motion, camera, sounds; reference images as <Picture 1>, <Picture 2>...
        :param duration_seconds: e.g. 2; 0 = default.
        :param start_image_url: First frame: chat image url or "latest".
        :param end_image_url: Last frame (with start_image_url).
        :param reference_image_urls: Images of people/objects to keep (not with start/end).
        :param aspect_ratio: "16:9", "9:16" or "1:1".
        :param sound_description: English sounds or music, for silent models.
        :param model: Only if named: h3-flash, h3-ref, h3 or ltx.
        """
        v = self.valves
        inizio = time.monotonic()
        stato, mostra_file = self._emettitori(__event_emitter__)
        nome_modello = "video"
        file_esistenti, anteprima_mostrata = [], False

        try:
            if not str(prompt or "").strip():
                raise ErroreVideo("manca la descrizione del video (prompt)")
            utente = self._utente(__user__)

            # 1. Immagini (prima di avviare il modello: se mancano, inutile scomodare llama-swap)
            riferimenti_url = _lista_url(reference_image_urls)
            inizio_url, fine_url = str(start_image_url or "").strip(), str(end_image_url or "").strip()
            immagine_inizio = immagine_fine = None
            riferimenti, note = [], []
            if riferimenti_url:
                riferimenti, nota = await self._immagini(riferimenti_url, __request__, utente, __metadata__, __chat_id__, __message_id__, max(1, int(v.max_riferimenti)))
                note += [nota] if nota else []
                if inizio_url or fine_url:
                    note.append("start/end images are ignored when reference images are given (H3 Ref2VA cannot combine them)")
                    inizio_url = fine_url = ""
            if inizio_url:
                immagini, nota = await self._immagini([] if inizio_url.lower() in ("latest", "ultima", "last") else [inizio_url], __request__, utente, __metadata__, __chat_id__, __message_id__, 1)
                immagine_inizio = immagini[0]
                note += [nota] if nota else []
            if fine_url and immagine_inizio is not None:
                # Niente ripiego sull'ultima immagine: sarebbe di solito la stessa di partenza
                try:
                    immagine_fine = await self._immagine_da_url(__request__, utente, __metadata__, fine_url)
                except Exception:
                    note.append("the end image could not be read and was ignored")

            # 2. Modello
            chiave, nota_modello = self._scegli_modello(model, __user__, bool(riferimenti), immagine_inizio is not None, immagine_fine is not None)
            if nota_modello:
                note.append(nota_modello)
            info = _MODELLI[chiave]
            voce = self._voce(chiave)
            nome_modello = info["nome"]
            if immagine_fine is not None and not info["fine"]:
                note.append(f"{info['nome']} cannot use an end image: it was ignored")
                immagine_fine = None
            if immagine_inizio is not None and not info["inizio"]:
                note.append(f"{info['nome']} cannot start from an image: it was ignored")
                immagine_inizio = None

            # 3. Durata, dimensioni, passi, audio
            secondi = _numero(duration_seconds) or _numero(_chiave_opzione(_valvola_utente(__user__, "durata"))) or float(v.durata_predefinita)
            secondi = max(0.2, min(float(v.durata_massima), secondi))
            fotogrammi = _fotogrammi(secondi, info["fps"], info["griglia"])
            durata_reale = fotogrammi / info["fps"]

            qualita = _chiave_opzione(_valvola_utente(__user__, "qualita")) or str(v.qualita_predefinita or "normale")
            qualita = qualita if qualita in _QUALITA else "normale"
            proporzione, nota_formato = self._proporzione(aspect_ratio, __user__, immagine_inizio)
            if nota_formato:
                note.append(nota_formato)
            larghezza, altezza = _dimensioni(qualita, proporzione, info["multiplo"])

            passi = None
            scelta_passi = _chiave_opzione(_valvola_utente(__user__, "passi"))
            if info["passi"] and scelta_passi in ("meno", "più", "piu"):
                passi = max(2, round(info["passi"] * (2 / 3 if scelta_passi == "meno" else 1.5)))

            scelta_audio = _chiave_opzione(_valvola_utente(__user__, "audio")) or "automatico"
            muto = scelta_audio == "nessuno"
            audio_aggiunto = bool(str(v.voce_audio or "").strip()) and (
                scelta_audio == "stable-audio" or (scelta_audio == "automatico" and not info["audio"])
            )

            # 4. Corpo della richiesta
            testo = str(prompt).strip()
            if info["audio"] and str(sound_description or "").strip() and not audio_aggiunto:
                testo += f" Audio: {str(sound_description).strip()}"
            corpo = {
                "prompt": _prompt_lingbot(testo) if info.get("json") else testo,
                "width": larghezza,
                "height": altezza,
                "seed": -1,
                "video_frames": fotogrammi,
                "fps": info["fps"],
                "output_format": "avi",
                "output_compression": 95,
            }
            if info["negativo"]:
                corpo["negative_prompt"] = info["negativo"]
            if passi:
                corpo["sample_params"] = {"sample_steps": passi}
            if info.get("ricette"):
                parametri, lora = info["ricette"].get(scelta_passi) or info["ricette"][""]
                corpo["sample_params"] = dict(parametri)
                if lora:
                    corpo["lora"] = lora
            if immagine_inizio is not None:
                corpo["init_image"] = base64.b64encode(await asyncio.to_thread(_png_ritagliato, immagine_inizio, larghezza, altezza)).decode("ascii")
            if immagine_fine is not None:
                corpo["end_image"] = base64.b64encode(await asyncio.to_thread(_png_ritagliato, immagine_fine, larghezza, altezza)).decode("ascii")
            if riferimenti:
                corpo["ref_images"] = [base64.b64encode(await asyncio.to_thread(_png_ridotto, r)).decode("ascii") for r in riferimenti]

            anteprime = "proj" if str(v.anteprima or "").strip().lower() == "proj" else "none"
            if not self._chat_salvata(__chat_id__) or not __message_id__:
                anteprime = "none"
            corpo["preview"] = anteprime
            corpo["preview_interval"] = 1
            if anteprime != "none":
                file_esistenti = await self._file_del_messaggio(__chat_id__, __message_id__)

            etichetta = f"{larghezza}×{altezza}, {durata_reale:.1f} s".replace(".", ",")
            if riferimenti:
                etichetta += f", {len(riferimenti)} riferiment{'o' if len(riferimenti) == 1 else 'i'}"
            elif immagine_inizio is not None:
                etichetta += ", da immagine" + (" a immagine" if immagine_fine is not None else "")

            # 5. llama-swap e sd-server
            base, intestazioni = await self._llama_swap()
            radice = f"{base}/upstream/{quote(voce, safe='')}"
            scadenza = inizio + max(300, int(v.timeout))
            tempi_http = aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=120)
            async with aiohttp.ClientSession(timeout=tempi_http, headers=intestazioni) as sessione, _Segnaposto(sessione, base, radice) as segnaposto:
                attesa = await segnaposto.turno(stato, nome_modello)
                inizio += attesa
                scadenza += attesa
                try:
                    _, caricamento = await self._carica(sessione, base, radice, voce, inizio, stato, nome_modello, segnaposto)
                except ErroreVideo as errore:
                    raise ErroreVideo(f"{errore} — in llama-swap c'è la voce «{voce}»?") from None

                lavoro = await self._json(sessione, "POST", f"{radice}/sdcpp/v1/vid_gen", corpo)
                id_lavoro = str(lavoro.get("id") or "")
                if not id_lavoro:
                    raise ErroreVideo(f"sd-server non ha accettato il lavoro: {json.dumps(lavoro)[:300]}")

                async def nuova_anteprima(png_b64: str, passo: int, totale: int):
                    nonlocal anteprima_mostrata
                    url = self._anteprima_data_url(png_b64)
                    if url:
                        anteprima_mostrata = True
                        await mostra_file(file_esistenti + [{"type": "image", "url": url, "name": f"anteprima {passo}/{totale}", "content_type": "image/png"}])

                finale, fasi, passi_fatti = await self._segui(
                    sessione, radice, id_lavoro, nome_modello, etichetta, inizio, scadenza, stato,
                    nuova_anteprima if anteprime != "none" else None,
                )  # fmt: skip

                risultato = finale.get("result") or {}
                avi = await asyncio.to_thread(base64.b64decode, str(risultato.get("b64_json") or ""))
                if not avi:
                    raise ErroreVideo("sd-server ha finito il lavoro ma non ha restituito il video")
                fotogrammi_reali = int(risultato.get("frame_count") or fotogrammi)
                fps_reali = int(risultato.get("fps") or info["fps"])
                durata_reale = fotogrammi_reali / max(1, fps_reali)

                # Video finito: si lascia il modello video, così la voce dell'audio può prendere il suo posto
                # (tenerlo occupato qui la farebbe aspettare in coda per sempre).
                # Con la coda unica il turno resta di questo lavoro: l'audio usa lo stesso codice e non si rimette in fila.
                if not segnaposto.coda:
                    await segnaposto.chiudi()

                # 6. Audio aggiunto con Stable Audio (dopo il video: la CPU è una sola)
                wav, secondi_audio = None, 0.0
                if audio_aggiunto and not muto:
                    descrizione = str(sound_description or "").strip() or str(prompt).strip()
                    try:
                        wav, secondi_audio = await self._audio_stable(sessione, base, descrizione, durata_reale, inizio, scadenza, stato)
                    except ErroreVideo as errore:
                        note.append(f"the soundtrack could not be added ({errore}); the video is silent")
                        wav = None

            if anteprima_mostrata:
                await mostra_file(file_esistenti)
                anteprima_mostrata = False

            # 7. Conversione per il browser
            await stato(f"Video ({nome_modello}, {etichetta}) · conversione per il browser · {_durata(time.monotonic() - inizio)}")
            inizio_conv = time.monotonic()
            video, estensione, mime = await _converti(avi, wav, muto or (not info["audio"] and wav is None), durata_reale)
            secondi_conv = time.monotonic() - inizio_conv

            totale = time.monotonic() - inizio
            riepilogo, tempi = self._riepilogo(totale, caricamento, fasi, passi_fatti)
            if wav is not None:
                riepilogo += f" · audio Stable Audio {_durata(secondi_audio)}"
                tempi["added_audio"] = round(secondi_audio, 1)
            tempi["conversion"] = round(secondi_conv, 1)
            await stato(f"Video pronto in {_durata(totale)} · {riepilogo}", finito=True)

            ha_audio = (info["audio"] and not muto and not audio_aggiunto) or wav is not None
            meta = (
                f"{nome_modello} · {larghezza}×{altezza} · {durata_reale:.1f} s a {fps_reali} fps".replace(".", ",")
                + (" · con audio" if ha_audio else " · muto")
                + f" · generato in {_durata(totale)}"
            )
            pagina = _pagina(video, mime, _nome_file(prompt, estensione), meta, str(prompt).strip())
            contesto = {
                "status": "success",
                "message": (
                    "The video is already visible in chat with a player and a download link, with the generation times in the "
                    "status line above it. Reply briefly; do not create links or markdown."
                ),
                "model": chiave,
                "size": f"{larghezza}x{altezza}",
                "duration_seconds": round(durata_reale, 2),
                "frames": fotogrammi_reali,
                "fps": fps_reali,
                "audio": "model" if (info["audio"] and not muto and not audio_aggiunto) else ("stable-audio" if wav is not None else "none"),
                "times_seconds": tempi,
                **({"notes": "; ".join(note)} if note else {}),
            }
            return HTMLResponse(content=pagina, headers={"Content-Disposition": "inline"}), contesto

        except ErroreVideo as errore:
            messaggio = str(errore)
        except asyncio.CancelledError:
            if anteprima_mostrata:
                await mostra_file(file_esistenti)
            await stato(f"Video interrotto dopo {_durata(time.monotonic() - inizio)}", finito=True)
            raise
        except Exception as errore:  # imprevisto: all'utente un messaggio, non un traceback
            messaggio = f"errore imprevisto ({type(errore).__name__}: {errore})"

        if anteprima_mostrata:
            await mostra_file(file_esistenti)
        await stato(f"Video non generato ({nome_modello}): {messaggio}", finito=True)
        return json.dumps({"error": messaggio, "instructions": "Tell the user in their language; do not retry on your own."}, ensure_ascii=False)

    # ------------------------------------------------------------------
    def _voce(self, chiave: str) -> str:
        for coppia in str(self.valves.voci or "").split(","):
            if "=" in coppia:
                k, val = coppia.split("=", 1)
                if _modello_da_testo(k) == chiave and val.strip():
                    return val.strip()
        return _MODELLI[chiave]["voce"]

    def _scegli_modello(self, chiesto, __user__, riferimenti: bool, inizio: bool, fine: bool):
        """(chiave del catalogo, nota per il modello della chat)."""
        nota = ""
        dalla_chat = _modello_da_testo(chiesto)
        if str(chiesto or "").strip() and not dalla_chat:
            nota = f"unknown model {chiesto!r}: the user's/default model was used"
        preferenza = _chiave_opzione(_valvola_utente(__user__, "modello"))
        predefinito = _modello_da_testo(self.valves.modello_predefinito) or "h3-flash"
        if preferenza == "automatico":
            preferenza = ""
        scelto = dalla_chat or _modello_da_testo(preferenza) or predefinito
        if riferimenti and not _MODELLI[scelto]["riferimenti"]:
            if dalla_chat and dalla_chat != "h3-ref":
                nota = f"{_MODELLI[dalla_chat]['nome']} cannot use reference images: H3 Flash Ref was used"
            scelto = "h3-ref"
        if not riferimenti and scelto == "h3-ref":
            scelto = "h3-flash"
        if (inizio or fine) and not _MODELLI[scelto]["inizio"]:
            scelto = predefinito if _MODELLI[predefinito]["inizio"] else "h3-flash"
        return scelto, nota

    def _proporzione(self, aspect_ratio, __user__, immagine_inizio):
        """(larghezza/altezza, nota)."""
        testo = str(aspect_ratio or "").strip().lower()
        m = re.match(r"^\s*(\d+(?:[.,]\d+)?)\s*[:x/×]\s*(\d+(?:[.,]\d+)?)\s*$", testo)
        if m:
            a, b = float(m.group(1).replace(",", ".")), float(m.group(2).replace(",", "."))
            if a > 0 and b > 0:
                return min(2.4, max(1 / 2.4, a / b)), ""
        for nome, valore in _FORMATI.items():
            if nome in testo:
                return valore, ""
        preferenza = _chiave_opzione(_valvola_utente(__user__, "formato"))
        if immagine_inizio is not None and preferenza in ("", "come-immagine"):
            l0, a0 = immagine_inizio.size
            return min(2.4, max(1 / 2.4, l0 / a0)), ""
        if preferenza in _FORMATI:
            return _FORMATI[preferenza], ""
        return 16 / 9, ""

    # ------------------------------------------------------------------
    # Open WebUI (sostituibili nel banco di prova)
    # ------------------------------------------------------------------
    @staticmethod
    def _emettitori(__event_emitter__):
        async def stato(descrizione: str, finito: bool = False):
            if not __event_emitter__:
                return
            try:
                await __event_emitter__({"type": "status", "data": {"description": descrizione, "done": finito, "hidden": False}})
            except Exception:
                pass

        async def mostra_file(files):
            if not __event_emitter__:
                return
            try:
                await __event_emitter__({"type": "chat:message:files", "data": {"files": files}})
            except Exception:
                pass

        return stato, mostra_file

    @staticmethod
    def _utente(__user__):
        if not __user__:
            return None
        from open_webui.models.users import UserModel

        return UserModel(**{k: val for k, val in dict(__user__).items() if k != "valves"})

    async def _chiave_da_open_webui(self, base: str) -> str:
        try:
            from open_webui.models.config import Config

            valori = await Config.get_many("openai.api_base_urls", "openai.api_keys")
            for indirizzo, chiave in zip(valori.get("openai.api_base_urls") or [], valori.get("openai.api_keys") or []):
                if re.sub(r"/v1$", "", str(indirizzo).strip().rstrip("/")) == base:
                    return str(chiave or "")
        except Exception:
            pass
        return ""

    async def _llama_swap(self):
        base = re.sub(r"/v1$", "", str(self.valves.llama_swap_url or "").strip().rstrip("/"))
        if not base:
            raise ErroreVideo("nelle Valves del tool manca l'indirizzo di llama-swap")
        chiave = str(self.valves.llama_swap_api_key or "").strip() or await self._chiave_da_open_webui(base)
        return base, ({"Authorization": f"Bearer {chiave}"} if chiave else {})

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

    async def _immagine_da_url(self, request, utente, metadata, url: str):
        """Un'immagine della conversazione, trovata come fa edit_image di serie (vedi il tool Immagini sd.cpp)."""
        from open_webui.routers.images import load_url_image

        scritto_male = re.search(r"api/v1/files/([A-Za-z0-9_-]+)", url)
        if scritto_male and not url.startswith(("http://", "https://", "data:", "/api/v1/files/")):
            url = f"/api/v1/files/{scritto_male.group(1)}/content"
        if url.startswith("/") and not url.startswith("/api/v1/files/"):
            from open_webui.utils.machines import get_machine_file

            dati = await get_machine_file(request, utente, metadata or {}, url, max_bytes=50 * 1024 * 1024)
        else:
            risolto = await load_url_image(url, utente)
            if not isinstance(risolto, str) or not risolto.startswith("data:") or "," not in risolto:
                raise ValueError("nessuna immagine a questo indirizzo")
            dati = base64.b64decode(risolto.split(",", 1)[1])
        return await asyncio.to_thread(_apri_immagine, bytes(dati))

    @staticmethod
    async def _immagini_della_conversazione(chat_id, message_id, metadata) -> list:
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

    async def _immagini(self, urls, request, utente, metadata, chat_id, message_id, massimo: int):
        """Immagini Pillow (RGB) dagli URL indicati; senza URL validi, quelle del messaggio più recente che ne ha."""
        immagini, note = [], []
        for url in urls:
            try:
                immagini.append(await self._immagine_da_url(request, utente, metadata, url))
            except Exception:
                pass
        if urls and 0 < len(immagini) < len(urls):
            note.append(f"{len(urls) - len(immagini)} of the {len(urls)} image URLs could not be read and were ignored")
        if not immagini:
            for gruppo in await self._immagini_della_conversazione(chat_id, message_id, metadata):
                for url in (gruppo[-1:] if massimo == 1 else gruppo):
                    try:
                        immagini.append(await self._immagine_da_url(request, utente, metadata, str(url)))
                    except Exception:
                        pass
                if immagini:
                    break
            if immagini and urls:
                note.append("the given image URL could not be read: the most recent image of the conversation was used instead")
        if not immagini:
            raise ErroreVideo("non trovo l'immagine indicata né altre immagini in questa conversazione: allegane una o generane una prima")
        if len(immagini) > massimo:
            note.append(f"only the first {massimo} of {len(immagini)} images were used")
            immagini = immagini[:massimo]
        return immagini, "; ".join(note)

    # ------------------------------------------------------------------
    # sd-server, sa3-server e llama-swap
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
                    if risposta.status == 401:
                        dettaglio = "chiave API rifiutata (llama_swap_api_key nelle Valves del tool)"
                    raise ErroreVideo(f"sd-server/llama-swap ha risposto HTTP {risposta.status}: {dettaglio}")
                return json.loads(testo) if testo.strip() else {}
        except aiohttp.ClientError as errore:
            raise ErroreVideo(f"llama-swap non raggiungibile ({type(errore).__name__}: {errore})") from None
        except asyncio.TimeoutError:
            raise ErroreVideo("llama-swap non ha risposto in tempo") from None

    @staticmethod
    async def _leggi_barre(sessione, base: str, percentuale: dict):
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

    async def _carica(self, sessione, base: str, radice: str, voce: str, inizio: float, stato, nome: str, segnaposto=None):
        v = self.valves
        avvio = time.monotonic()
        richiesta = asyncio.ensure_future(self._json(sessione, "GET", f"{radice}/sdcpp/v1/capabilities", lettura=max(60, int(v.timeout_caricamento))))
        done, _ = await asyncio.wait({richiesta}, timeout=1.5)
        if richiesta in done:
            return richiesta.result(), None
        percentuale = {"valore": None}
        lettore = asyncio.ensure_future(self._leggi_barre(sessione, base, percentuale))
        try:
            while True:
                quanto = f" {percentuale['valore']}%" if percentuale["valore"] is not None else ""
                if segnaposto is not None and await segnaposto.in_coda():
                    await stato(f"Video ({nome}) · in coda, aspetto che finisca un'altra generazione · {_durata(time.monotonic() - avvio)}")
                else:
                    await stato(f"Video ({nome}) · caricamento del modello{quanto} · {_durata(time.monotonic() - avvio)}")
                done, _ = await asyncio.wait({richiesta}, timeout=max(1.0, float(v.status_interval) / 2))
                if richiesta in done:
                    return richiesta.result(), time.monotonic() - avvio
        except asyncio.CancelledError:
            richiesta.cancel()
            raise
        finally:
            lettore.cancel()

    async def _segui(self, sessione, radice, id_lavoro, nome, etichetta, inizio, scadenza, stato, nuova_anteprima):
        """Segue il lavoro fino alla fine. Restituisce (job finale, {fase: secondi}, (passi, secondi di disegno))."""
        v = self.valves
        pausa = max(0.5, float(v.poll_interval))
        ogni = max(2.0, float(v.status_interval))
        fasi = {}
        fase_attuale, inizio_fase = None, 0.0
        ultimo_testo, prossimo = "", 0.0
        ultima_anteprima = None
        passi_totali, passo_visto, fine_ultimo_passo = 0, 0, None
        errori = 0
        try:
            while True:
                if time.monotonic() >= scadenza:
                    raise ErroreVideo(f"tempo massimo di {_durata(scadenza - inizio)} superato, lavoro annullato")
                try:
                    lavoro = await self._json(sessione, "GET", f"{radice}/sdcpp/v1/jobs/{id_lavoro}")
                    errori = 0
                except ErroreVideo as errore:
                    if "HTTP 404" in str(errore) or "HTTP 410" in str(errore):
                        raise ErroreVideo(
                            "sd-server è stato chiuso a metà lavoro: il modello è stato scaricato da llama-swap (a mano o con un riavvio)"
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
                        raise ErroreVideo(f"sd-server ha segnalato un errore: {errore.get('message') or errore}")
                    if condizione == "cancelled":
                        raise ErroreVideo("il lavoro è stato annullato su sd-server")
                    return lavoro, fasi, (passi_totali, fasi.get("sampling", 0.0))

                anteprima = lavoro.get("preview") or {}
                if nuova_anteprima and anteprima.get("b64_json"):
                    chiave = (anteprima.get("pass"), anteprima.get("step"))
                    if chiave != ultima_anteprima:
                        ultima_anteprima = chiave
                        await nuova_anteprima(anteprima["b64_json"], int(anteprima.get("step") or 0), int(anteprima.get("total_steps") or 0))

                descrizione = _FASI.get(fase, fase or "in corso")
                if fase == "sampling" and p.get("total"):
                    fatti, totale = int(p.get("completed") or 0), int(p["total"])
                    descrizione += f" · passo {min(fatti + 1, totale)} di {totale}"
                    if fatti > 0 and fine_ultimo_passo is not None and fatti == passo_visto:
                        al_passo = (fine_ultimo_passo - inizio_questa) / fatti
                        descrizione += f" ({_durata(al_passo)} a passo, disegno finito fra circa {_durata(al_passo * (totale - fatti))})"
                elif fase == "queued" and lavoro.get("queue_position"):
                    descrizione += f" (posizione {lavoro['queue_position']})"
                adesso = time.monotonic()
                if descrizione != ultimo_testo or adesso >= prossimo:
                    await stato(f"Video ({nome}, {etichetta}) · {descrizione} · {_durata(adesso - inizio)}")
                    ultimo_testo, prossimo = descrizione, adesso + ogni
                await asyncio.sleep(pausa)
        except (ErroreVideo, asyncio.CancelledError):
            try:
                await asyncio.shield(self._json(sessione, "POST", f"{radice}/sdcpp/v1/jobs/{id_lavoro}/cancel", {}, lettura=5))
            except Exception:
                pass
            raise

    async def _audio_stable(self, sessione, base: str, descrizione: str, secondi: float, inizio: float, scadenza: float, stato):
        """Effetto sonoro di Stable Audio 3 lungo quanto il video. Restituisce (WAV, secondi impiegati)."""
        v = self.valves
        voce = str(v.voce_audio or "").strip()
        radice = f"{base}/upstream/{quote(voce, safe='')}"
        avvio = time.monotonic()
        await stato(f"Video · audio con Stable Audio · avvio · {_durata(avvio - inizio)}")
        salute = await self._json(sessione, "GET", f"{radice}/health", lettura=600)
        if isinstance(salute, dict) and salute.get("loaded") is False:
            try:
                await self._json(sessione, "POST", f"{radice}/load", {}, lettura=600)
            except ErroreVideo as errore:
                if not re.search(r"HTTP (404|405|409)", str(errore)):
                    raise
        richiesta = {
            "prompt": descrizione,
            "duration": max(1, int(math.ceil(secondi))),
            "duration_padding_sec": 0,
            "steps": max(1, int(v.passi_audio)),
            "seed": -1,
            "keep_models": True,
        }
        avviato = await self._json(sessione, "POST", f"{radice}/generate", richiesta)
        sessione_id = str((avviato or {}).get("session_id") or "")
        if not sessione_id:
            raise ErroreVideo("sa3-server non ha avviato il lavoro")
        while True:
            if time.monotonic() >= scadenza:
                raise ErroreVideo("tempo massimo superato durante l'audio")
            risposta = await self._json(sessione, "GET", f"{radice}/poll_status/{sessione_id}")
            condizione = str(risposta.get("status") or "")
            if condizione == "completed":
                wav = await asyncio.to_thread(base64.b64decode, str(risposta.get("audio_data") or ""))
                if not wav:
                    raise ErroreVideo("sa3-server non ha restituito l'audio")
                return wav, time.monotonic() - avvio
            if condizione == "failed":
                raise ErroreVideo(f"sa3-server: {risposta.get('error') or 'errore'}")
            await stato(f"Video · audio con Stable Audio · {int(risposta.get('progress') or 0)}% · {_durata(time.monotonic() - inizio)}")
            await asyncio.sleep(1.0)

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
            immagine.convert("RGB").save(uscita, format="JPEG", quality=80)
            return "data:image/jpeg;base64," + base64.b64encode(uscita.getvalue()).decode("ascii")
        except Exception:
            return f"data:image/png;base64,{png_b64}"

    @staticmethod
    def _riepilogo(totale: float, caricamento, fasi: dict, passi):
        parti = ["modello già in memoria" if caricamento is None else f"caricamento modello {_durata(caricamento)}"]
        tempi = {"total": round(totale, 1), "model_load": round(caricamento, 1) if caricamento is not None else 0.0}
        attesa = fasi.get("queued", 0.0) + fasi.get("waiting", 0.0)
        if attesa >= 1:
            parti.append(f"attesa {_durata(attesa)}")
            tempi["queue"] = round(attesa, 1)
        n_passi, _ = passi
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
