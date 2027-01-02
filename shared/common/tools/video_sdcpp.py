"""
title: 🎬 Video (sd.cpp)
description: Short videos (with audio when the model supports it) from text, from a start (and end) image or with reference people and objects, made with stable-diffusion.cpp sd-server via llama-swap; progress, preview and timings in the chat.
version: 0.4.4
"""

# Tool per Open WebUI (chiamata degli strumenti "Native")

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

# ---- catalogo dei modelli ----
_WAN_NEGATIVE = (
    "色调艳丽，过曝，静态，细节模糊不清，字幕，风格，作品，画作，画面，静止，整体发灰，最差质量，低质量，JPEG压缩残留，"
    "丑陋的，残缺的，多余的手指，画得不好的手部，画得不好的脸部，畸形的，毁容的，形态畸形的肢体，手指融合，静止不动的画面，"
    "杂乱的背景，三条腿，背景人很多，倒着走"
)
_LINGBOT_NEGATIVE = json.dumps(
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

_MODELS = {
    "h3-flash": {
        "entry": "vid-h3-flash", "name": "MiniMax-H3 HyperFlow Flash", "fps": 24, "griglia": (17, 5), "multiple": 32,
        "audio": True, "start": True, "end": True, "references": False, "steps": None, "negative": None,
    },
    "h3-ref": {
        "entry": "vid-h3-flash-ref", "name": "MiniMax-H3 HyperFlow Flash Ref", "fps": 24, "griglia": (17, 5), "multiple": 32,
        "audio": True, "start": False, "end": False, "references": True, "steps": None, "negative": None,
    },
    "h3": {
        "entry": "vid-h3-pruned", "name": "MiniMax-H3 pruned", "fps": 24, "griglia": (17, 5), "multiple": 32,
        "audio": True, "start": True, "end": True, "references": False, "steps": 8, "negative": None,
    },
    "ltx": {
        "entry": "vid-ltx25-distilled", "name": "LTX-2.5 distilled", "fps": 24, "griglia": (8, 1), "multiple": 32,
        "audio": True, "start": True, "end": True, "references": False, "steps": 8, "negative": None,
        "ricette": {   # scelta dei passi -> (sample_params, LoRA)
            "": ({"sample_steps": 8, "custom_sigmas": [1.0, 0.99375, 0.9875, 0.98125, 0.975, 0.909375, 0.725, 0.421875, 0.0]}, []),
            "meno": ({"sample_steps": 2, "sample_method": "euler_a", "custom_sigmas": [1.0, 0.909375, 0.0]},
                     [{"path": "ltx25_fase1_2passi_comfyui.safetensors", "multiplier": 1.0}]),
        },
    },
    # "wan" (vid-wan22-5b) tolto: 33 minuti per 1 s a 768×448
}  # fmt: skip

# Menu a tendina (UserValves). Il valore è il testo prima di "·"; ⭐ = consigliati.
# Tempi a 150 W, per 1 s di video in qualità bozza.
_ADMIN_DEFAULT_ITEM = "⟦video.default_administrator_decides⟧"
_MODEL_OPTIONS = [
    _ADMIN_DEFAULT_ITEM,
    "⟦video.automatic_reference_people_objects_h3_flash⟧",
    "⟦video.h3_flash_minimax_h3_flash_14b⟧",
    "⟦video.h3_ref_minimax_h3_flash_ref⟧",
    "⟦video.h3_minimax_h3_pruned_20b_8⟧",
    "⟦video.ltx_ltx_2_5_distilled_22b⟧",
]
_DURATION_OPTIONS = [_ADMIN_DEFAULT_ITEM, "⟦video.1_second_try⟧", "⟦video.2_seconds⟧", "⟦video.3_seconds⟧", "⟦video.5_seconds_long_cpu⟧", "⟦video.8_seconds_very_long_cpu⟧"]
_QUALITY_OPTIONS = [
    _ADMIN_DEFAULT_ITEM,
    "⟦video.draft_448256_fastest⟧",
    "⟦video.normal⟧",
    "⟦video.high_768448_about_twice_time⟧",
    "⟦video.full_1024576_about_4_times_time⟧",
]
_FORMAT_OPTIONS = [_ADMIN_DEFAULT_ITEM, "⟦video.orizzontale⟧", "⟦video.verticale⟧", "⟦video.quadrato⟧", "⟦video.like_image_proportions_first_image⟧"]
_STEP_OPTIONS = [
    _ADMIN_DEFAULT_ITEM,
    "⟦video.fewer_about_two_thirds_steps_faster⟧",
    "⟦video.standard_those_model⟧",
    "⟦video.more_about_one_half_times_slower⟧",
]
_AUDIO_OPTIONS = [
    _ADMIN_DEFAULT_ITEM,
    "⟦video.automatic_model_own_if_generates_otherwise⟧",
    "⟦video.model_only_one_generated_model⟧",
    "⟦video.stable_audio_always_stable_audio_even⟧",
    "⟦video.none_silent_video⟧",
]

# Aree per qualità (larghezza×altezza in 16:9; le altre proporzioni tengono la stessa area)
_QUALITY = {"bozza": (448, 256), "normale": (576, 320), "alta": (768, 448), "piena": (1024, 576)}
_FORMATS = {"orizzontale": 16 / 9, "verticale": 9 / 16, "quadrato": 1.0}

_PHASES = {
    "queued": "⟦video.queued⟧",
    "waiting": "⟦video.waiting_another_job_finish⟧",
    "preparing": "⟦video.preparazione⟧",
    "conditioning": "⟦video.reading_prompt⟧",
    "sampling": "⟦video.drawing⟧",
    "vae_encode": "⟦video.encoding_images⟧",
    "vae_decode": "⟦video.decoding_frames⟧",
    "audio_decode": "⟦video.decoding_audio⟧",
    "upscaling": "⟦video.upscale⟧",
    "encoding": "⟦video.assembling_file⟧",
}
_SUMMARY = [
    ("conditioning", "prompt"),
    ("vae_encode", "⟦video.image_encoding⟧"),
    ("sampling", "⟦video.drawing⟧"),
    ("vae_decode", "⟦video.frames⟧"),
    ("audio_decode", "audio"),
    ("encoding", "⟦video.file⟧"),
]
_TERMINALS = ("completed", "failed", "cancelled")
_BAR = re.compile(r"\|[#=> .-]*\|\s*(\d+)/(\d+)")
_MAX_POLLING_ERRORS = 5


#[[include tools/queue_placeholder.py]]


class VideoError(Exception):
    pass


def _duration(seconds: float) -> str:
    """'45 s', '1:05', '1:02:30'."""
    seconds = max(0, int(round(seconds)))
    if seconds < 60:
        return f"{seconds} s"
    if seconds < 3600:
        return f"{seconds // 60}:{seconds % 60:02d}"
    return f"{seconds // 3600}:{seconds % 3600 // 60:02d}:{seconds % 60:02d}"


def _option_key(value) -> str:
    """Valore di un menu a tendina: il testo prima di "·", senza stella; "" per le voci "predefinit…"."""
    text = str(value or "").replace("⭐", "").split("·")[0].strip()
    return "" if text.lower().startswith("predefinit") else text


# parola di un menu nella lingua scelta -> parola del codice; vuota se sono le stesse
_MENU_ENTRIES = dict(v.split("=") for v in "⟦video.default_predefinito_automatic_automatico⟧".split(";") if v)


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


def _number(value) -> float:
    m = re.search(r"\d+(?:[.,]\d+)?", str(value if value is not None else ""))
    return float(m.group(0).replace(",", ".")) if m else 0.0


def _url_list(value) -> list:
    """Elenco di URL come arriva dal modello della chat: lista, stringa singola o lista scritta come testo JSON."""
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
            value = [text] if text else []
    if not isinstance(value, (list, tuple)):
        value = [value]
    return [str(entry).strip() for entry in value if isinstance(entry, (str, int)) and str(entry).strip()]


def _model_from_text(text: str) -> str:
    """Chiave del catalogo da quello che scrive il modello della chat o l'utente ("Wan", "ltx-2.3", "h3 ref"...)."""
    t = re.sub(r"[^a-z0-9]+", " ", str(text or "").lower()).strip()
    if not t:
        return ""
    if t in _MODELS:
        return t
    t2 = t.replace(" ", "-")
    if t2 in _MODELS:
        return t2
    if "ref" in t and ("h3" in t or "minimax" in t or "hyperflow" in t):
        return "h3-ref"
    if "flash" in t or "hyperflow" in t:
        return "h3-flash"
    if "h3" in t or "minimax" in t:
        return "h3"
    if "ltx" in t:
        return "ltx"
    for key, info in _MODELS.items():
        if t in info["entry"] or t in info["name"].lower():
            return key
    return ""


def _frames(seconds: float, fps: int, grid) -> int:
    """Fotogrammi per la durata chiesta, portati alla griglia del modello come fa sd-server (per eccesso)."""
    step, offset = grid
    wanted = max(offset, int(math.ceil(seconds * fps)))
    n = max(0, int(math.ceil((wanted - offset) / step)))
    return n * step + offset


def _sizes(quality: str, ratio: float, multiple: int):
    """(larghezza, altezza) con l'area della qualità scelta e la proporzione data, a multipli del modello."""
    l16, a16 = _QUALITY.get(quality, _QUALITY["normale"])
    area = l16 * a16
    width = math.sqrt(area * ratio)
    height = width / ratio
    round_ = lambda x: max(multiple, int(round(x / multiple)) * multiple)  # noqa: E731
    return round_(width), round_(height)


def _open_image(data: bytes):
    from PIL import Image, ImageOps

    image = Image.open(io.BytesIO(data))
    image.seek(0)
    image = ImageOps.exif_transpose(image)
    if image.mode in ("RGBA", "LA", "PA") or "transparency" in image.info:
        background = Image.new("RGB", image.size, (255, 255, 255))
        rgba = image.convert("RGBA")
        background.paste(rgba, mask=rgba.getchannel("A"))
        return background
    return image.convert("RGB")


def _cropped_png(image, width: int, height: int) -> bytes:
    """L'immagine portata esattamente a larghezza×altezza: ritaglio centrato alle stesse proporzioni, poi Lanczos."""
    from PIL import Image

    l0, a0 = image.size
    wanted = width / height
    if l0 / a0 > wanted:
        new = int(round(a0 * wanted))
        image = image.crop(((l0 - new) // 2, 0, (l0 - new) // 2 + new, a0))
    elif l0 / a0 < wanted:
        new = int(round(l0 / wanted))
        image = image.crop((0, (a0 - new) // 2, l0, (a0 - new) // 2 + new))
    if image.size != (width, height):
        image = image.resize((width, height), Image.LANCZOS)
    output = io.BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


def _reduced_png(image, max_side: int = 1024) -> bytes:
    """PNG con il lato più lungo al massimo lato_max (le immagini di riferimento: sd-server le riduce comunque)."""
    from PIL import Image

    if max(image.size) > max_side:
        scale = max_side / max(image.size)
        image = image.resize((max(1, round(image.width * scale)), max(1, round(image.height * scale))), Image.LANCZOS)
    output = io.BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


def _prompt_lingbot(prompt: str) -> str:
    """LingBot vuole una didascalia JSON: se il prompt non lo è già, lo si mette in comprehensive_description."""
    text = str(prompt or "").strip()
    if text.startswith("{"):
        try:
            json.loads(text)
            return text
        except ValueError:
            pass
    return json.dumps({"caption": {"comprehensive_description": text}}, ensure_ascii=False)


async def _ffmpeg(args: list, timeout: int = 600) -> None:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise VideoError("⟦video.ffmpeg_not_installed_open_webui_container⟧")
    process = await asyncio.create_subprocess_exec(
        ffmpeg, "-hide_banner", "-loglevel", "error", "-nostdin", "-y", *args,
        stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.PIPE,
    )  # fmt: skip
    try:
        _, errors = await asyncio.wait_for(process.communicate(), timeout=timeout)
    except (asyncio.TimeoutError, asyncio.CancelledError):
        try:
            process.kill()
        except ProcessLookupError:
            pass
        raise
    if process.returncode != 0:
        raise VideoError(f"ffmpeg: {(errors or b'').decode('utf-8', 'replace').strip()[-300:]}")


# Codifiche provate in ordine: H.264/AAC in MP4 (tutti i browser), poi VP9/Opus e VP8/Vorbis in WebM
_ENCODINGS = [
    ("mp4", "video/mp4", ["-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p"], ["-c:a", "aac", "-b:a", "160k"], ["-movflags", "+faststart"]),
    ("webm", "video/webm", ["-c:v", "libvpx-vp9", "-crf", "32", "-b:v", "0", "-pix_fmt", "yuv420p"], ["-c:a", "libopus", "-b:a", "128k"], []),
    ("webm", "video/webm", ["-c:v", "libvpx", "-crf", "10", "-b:v", "2M"], ["-c:a", "libvorbis", "-q:a", "5"], []),
]  # fmt: skip


async def _convert(avi: bytes, external_wav: bytes = None, silent: bool = False, duration: float = 0.0):
    """AVI di sd-server (ed eventualmente un WAV da aggiungere) -> (byte, estensione, mime) riproducibile nel browser."""
    with tempfile.TemporaryDirectory(prefix="video-sdcpp-") as folder:
        input_ = os.path.join(folder, "ingresso.avi")
        audio = os.path.join(folder, "audio.wav")

        def write():
            with open(input_, "wb") as f:
                f.write(avi)
            if external_wav:
                with open(audio, "wb") as f:
                    f.write(external_wav)

        await asyncio.to_thread(write)
        last = None
        for extension, mime, video, codec_audio, extra in _ENCODINGS:
            output = os.path.join(folder, f"uscita.{extension}")
            args = ["-i", input_]
            if external_wav and not silent:
                args += ["-i", audio, "-map", "0:v:0", "-map", "1:a:0"] + video + codec_audio
                if duration > 0:
                    args += ["-t", f"{duration:.3f}"]
                args += ["-shortest"]
            elif silent:
                args += ["-map", "0:v:0", "-an"] + video
            else:
                args += ["-map", "0:v:0", "-map", "0:a?"] + video + codec_audio
            args += extra + [output]
            try:
                await _ffmpeg(args)
            except VideoError as error:
                last = error
                continue

            def read():
                with open(output, "rb") as f:
                    return f.read()

            return await asyncio.to_thread(read), extension, mime
        raise last or VideoError("⟦video.no_video_encoder_available_ffmpeg⟧")


def _file_name(prompt: str, extension: str) -> str:
    base = re.sub(r"[^\w\s-]", "", str(prompt or "video"), flags=re.UNICODE).strip().lower()
    base = re.sub(r"[\s_-]+", "-", base)[:48].strip("-") or "video"
    return f"{base}.{extension}"


_PAGE = """<!DOCTYPE html>
<html lang="⟦!video.en⟧">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
  :root {
    color-scheme: light dark;
    --background: #f6f4f1; --border: #dcd7cf; --text: #1f1d1a; --faint: #6b655c; --accent: #8a4b2f;
  }
  @media (prefers-color-scheme: dark) {
    :root { --background: #23211f; --border: #3d3935; --text: #f1ede7; --faint: #a9a197; --accent: #e5a47f; }
  }
  * { box-sizing: border-box; }
  html, body { margin: 0; padding: 0; background: transparent; }
  body { font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; color: var(--text); }
  .card { background: var(--background); border: 1px solid var(--border); border-radius: 14px; padding: 14px 16px; line-height: 1.45; }
  video { width: 100%; max-height: 70vh; display: block; border-radius: 10px; background: #000; }
  .meta { font-size: 0.82rem; color: var(--faint); margin: 8px 0 0; }
  .actions { margin: 8px 0 0; font-size: 0.9rem; }
  .actions a { color: var(--accent); font-weight: 600; text-decoration: none; }
  .actions a:hover { text-decoration: underline; }
  .notice { display: none; font-size: 0.85rem; color: var(--accent); margin: 8px 0 0; }
  details { margin-top: 8px; font-size: 0.88rem; }
  summary { cursor: pointer; font-weight: 600; }
  .prompt { white-space: pre-wrap; overflow-wrap: anywhere; margin: 6px 0 0; }
</style>
</head>
<body>
<div class="card">
  <video id="player" controls playsinline preload="metadata" src="data:__MIME__;base64,__VIDEO__"></video>
  <p class="actions"><a id="download" href="#" download="__FILE__">⟦!video.download_video⟧</a> <span class="meta">(__SIZE__)</span></p>
  <p class="notice" id="notice">⟦!video.browser_cannot_play_video_here_use⟧ "⟦!video.download_video⟧".</p>
  <p class="meta">__META__</p>
  <details><summary>Prompt</summary><p class="prompt">__PROMPT__</p></details>
</div>
<script>
  (function () {
    var player = document.getElementById('player');
    var download = document.getElementById('download');
    var dataUrl = player.getAttribute('src');
    var blobUrl = null;
    try {
      var binary = atob(dataUrl.slice(dataUrl.indexOf(',') + 1));
      var bytes = new Uint8Array(binary.length);
      for (var i = 0; i < binary.length; i++) bytes[i] = binary.charCodeAt(i);
      blobUrl = URL.createObjectURL(new Blob([bytes], { type: '__MIME__' }));
      download.href = blobUrl;
    } catch (e) { download.href = dataUrl; }
    var retried = false;
    player.addEventListener('error', function () {
      if (!retried && blobUrl) { retried = true; player.src = blobUrl; player.load(); }
      else { document.getElementById('notice').style.display = 'block'; reportHeight(); }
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


def _page(video: bytes, mime: str, file_name: str, meta: str, prompt: str) -> str:
    weight = len(video)
    text_weight = f"{weight / 1_000_000:.1f} MB".replace(".", "⟦common.decimal⟧") if weight >= 100_000 else f"{weight // 1000} kB"
    page = (
        _PAGE.replace("__FILE__", html.escape(file_name, quote=True))
        .replace("__SIZE__", text_weight)
        .replace("__META__", html.escape(meta))
        .replace("__PROMPT__", html.escape(prompt))
        .replace("__MIME__", mime)
    )
    return page.replace("__VIDEO__", base64.b64encode(video).decode("ascii"))


class Tools:
    class Valves(BaseModel):
        llama_swap_url: str = Field(title="⟦video.llama_swap_address⟧", 
            default="@@LLAMA_OWUI@@",
            description="⟦video.llama_swap_address_seen_open_webui⟧",
        )
        llama_swap_api_key: str = Field(title="⟦video.llama_swap_key⟧", 
            default="",
            description="⟦video.llama_swap_api_key_empty_one⟧",
        )
        default_model: str = Field(title="⟦video.default_model⟧", 
            default="h3-flash",
            description="⟦video.model_used_when_neither_chat_nor⟧",
        )
        entries: str = Field(title="⟦video.llama_swap_entries⟧", 
            default="",
            description="⟦video.different_ids_llama_swap_entries_if⟧",
        )
        default_duration: float = Field(title="⟦video.default_length⟧", default=2.0, description="⟦video.seconds_video_when_neither_chat_nor⟧")
        max_duration: float = Field(title="⟦video.maximum_length⟧", default=8.0, description="⟦video.longer_requests_shortened_seconds⟧")
        default_quality: str = Field(title="⟦video.default_quality⟧", default="⟦video.normal_2⟧", description="⟦video.draft_448256_normal_576320_high_768448⟧")
        audio_voice: str = Field(title="⟦video.entry_audio⟧", 
            default="audio-sa3-sfx",
            description="⟦video.llama_swap_entry_stable_audio_3⟧",
        )
        audio_steps: int = Field(title="⟦video.audio_steps⟧", default=8, description="⟦video.stable_audio_steps_added_audio⟧")
        preview: str = Field(title="⟦video.preview⟧", default="proj", description="⟦video.preview_while_drawing_proj_almost_free⟧")
        preview_width: int = Field(title="⟦video.preview_width⟧", default=512, description="⟦video.width_pixels_which_preview_shown_chat⟧")
        max_references: int = Field(title="⟦video.reference_images_maximum⟧", default=4, description="⟦video.maximum_number_reference_images_h3_ref⟧")
        poll_interval: float = Field(title="⟦video.check_interval⟧", default=2.0, description="⟦video.how_often_seconds_ask_sd_server⟧")
        status_interval: float = Field(title="⟦video.status_line_interval⟧", default=10.0, description="⟦video.how_often_seconds_update_status_line⟧")
        timeout: int = Field(title="⟦video.maximum_time⟧", default=4 * 3600, description="⟦video.maximum_time_seconds_video_loading_included⟧")
        loading_timeout: int = Field(title="⟦video.maximum_loading_time⟧", default=1800, description="⟦video.maximum_time_seconds_loading_video_model⟧")

    class UserValves(BaseModel):
        # str con "enum" nello schema (non Literal): Open WebUI mostra il menu a tendina, e un valore
        # salvato con un'etichetta vecchia non fa fallire la validazione (si ricade sul predefinito).
        model: str = Field(title="⟦video.model⟧", 
            default=_ADMIN_DEFAULT_ITEM,
            description="⟦video.video_model_recommended_if_you_choose⟧",
            json_schema_extra={"enum": _MODEL_OPTIONS},
        )
        duration: str = Field(title="⟦video.duration⟧", 
            default=_ADMIN_DEFAULT_ITEM,
            description="⟦video.length_video_seconds_if_you_choose⟧",
            json_schema_extra={"enum": _DURATION_OPTIONS},
        )
        quality: str = Field(title="⟦video.quality⟧", 
            default=_ADMIN_DEFAULT_ITEM,
            description="⟦video.resolution_higher_more_time_takes⟧",
            json_schema_extra={"enum": _QUALITY_OPTIONS},
        )
        format: str = Field(title="⟦video.format⟧", 
            default=_ADMIN_DEFAULT_ITEM,
            description="⟦video.proportions_video_if_you_choose_them⟧",
            json_schema_extra={"enum": _FORMAT_OPTIONS},
        )
        steps: str = Field(title="⟦video.steps_2⟧", 
            default=_ADMIN_DEFAULT_ITEM,
            description="⟦video.drawing_steps_not_h3_flash_which⟧",
            json_schema_extra={"enum": _STEP_OPTIONS},
        )
        audio: str = Field(title="🔊 Audio", 
            default=_ADMIN_DEFAULT_ITEM,
            description="⟦video.audio_video_recommended⟧",
            json_schema_extra={"enum": _AUDIO_OPTIONS},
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
        start = time.monotonic()
        status, show_file = self._emitters(__event_emitter__)
        model_name = "video"
        existing_file, shown_preview = [], False

        try:
            if not str(prompt or "").strip():
                raise VideoError("⟦video.description_video_prompt_missing⟧")
            user = self._user(__user__)

            # 1. Immagini (prima di avviare il modello: se mancano, inutile scomodare llama-swap)
            url_references = _url_list(reference_image_urls)
            url_start, end_url = str(start_image_url or "").strip(), str(end_image_url or "").strip()
            start_image = end_image = None
            references, note = [], []
            if url_references:
                references, final_note = await self._images(url_references, __request__, user, __metadata__, __chat_id__, __message_id__, max(1, int(v.max_references)))
                note += [final_note] if final_note else []
                if url_start or end_url:
                    note.append("start/end images are ignored when reference images are given (H3 Ref2VA cannot combine them)")
                    url_start = end_url = ""
            if url_start:
                images, final_note = await self._images([] if url_start.lower() in ("latest", "ultima", "last") else [url_start], __request__, user, __metadata__, __chat_id__, __message_id__, 1)
                start_image = images[0]
                note += [final_note] if final_note else []
            if end_url and start_image is not None:
                # Niente ripiego sull'ultima immagine: sarebbe di solito la stessa di partenza
                try:
                    end_image = await self._image_from_url(__request__, user, __metadata__, end_url)
                except Exception:
                    note.append("the end image could not be read and was ignored")

            # 2. Modello
            key, model_note = self._choose_model(model, __user__, bool(references), start_image is not None, end_image is not None)
            if model_note:
                note.append(model_note)
            info = _MODELS[key]
            entry = self._voice(key)
            model_name = info["name"]
            if end_image is not None and not info["end"]:
                note.append(f"{info['name']} cannot use an end image: it was ignored")
                end_image = None
            if start_image is not None and not info["start"]:
                note.append(f"{info['name']} cannot start from an image: it was ignored")
                start_image = None

            # 3. Durata, dimensioni, passi, audio
            asked_for = _number(duration_seconds)
            seconds = _number(_option_key(_user_valve(__user__, "duration"))) or asked_for or float(v.default_duration)   # la valvola prima
            seconds = max(0.2, min(float(v.max_duration), seconds))
            frames = _frames(seconds, info["fps"], info["griglia"])
            real_duration = frames / info["fps"]

            quality = _option_key(_user_valve(__user__, "quality")) or _in_code(str(v.default_quality or "normale"))
            quality = quality if quality in _QUALITY else "normale"
            ratio, format_note = self._ratio(aspect_ratio, __user__, start_image)
            if format_note:
                note.append(format_note)
            width, height = _sizes(quality, ratio, info["multiple"])

            steps = None
            step_choice = _option_key(_user_valve(__user__, "steps"))
            if info["steps"] and step_choice in ("meno", "più", "more"):
                steps = max(2, round(info["steps"] * (2 / 3 if step_choice == "meno" else 1.5)))

            audio_choice = _option_key(_user_valve(__user__, "audio")) or "automatico"
            silent = audio_choice == "nessuno"
            added_audio = bool(str(v.audio_voice or "").strip()) and (
                audio_choice == "stable-audio" or (audio_choice == "automatico" and not info["audio"])
            )

            valves = self._from_valves(__user__, key, model, asked_for, aspect_ratio, start_image)
            if valves:
                note.append(f"{valves}: chosen in the user's Valves, they win over the message")

            # 4. Corpo della richiesta
            text = str(prompt).strip()
            if info["audio"] and str(sound_description or "").strip() and not added_audio:
                text += f" Audio: {str(sound_description).strip()}"
            body = {
                "prompt": _prompt_lingbot(text) if info.get("json") else text,
                "width": width,
                "height": height,
                "seed": -1,
                "video_frames": frames,
                "fps": info["fps"],
                "output_format": "avi",
                "output_compression": 95,
            }
            if info["negative"]:
                body["negative_prompt"] = info["negative"]
            if steps:
                body["sample_params"] = {"sample_steps": steps}
            if info.get("ricette"):
                params, lora = info["ricette"].get(step_choice) or info["ricette"][""]
                body["sample_params"] = dict(params)
                if lora:
                    body["lora"] = lora
            if start_image is not None:
                body["init_image"] = base64.b64encode(await asyncio.to_thread(_cropped_png, start_image, width, height)).decode("ascii")
            if end_image is not None:
                body["end_image"] = base64.b64encode(await asyncio.to_thread(_cropped_png, end_image, width, height)).decode("ascii")
            if references:
                body["ref_images"] = [base64.b64encode(await asyncio.to_thread(_reduced_png, r)).decode("ascii") for r in references]

            previews = "proj" if str(v.preview or "").strip().lower() == "proj" else "none"
            if not self._saved_chat(__chat_id__) or not __message_id__:
                previews = "none"
            body["preview"] = previews
            body["preview_interval"] = 1
            if previews != "none":
                existing_file = await self._message_file(__chat_id__, __message_id__)

            label = f"{width}×{height}, {real_duration:.1f} s".replace(".", "⟦common.decimal⟧")
            if references:
                label += f", {len(references)} " + ("⟦video.reference⟧" if len(references) == 1 else "⟦video.references⟧")
            elif start_image is not None:
                label += "⟦video.image⟧" + ("⟦video.image_2⟧" if end_image is not None else "")

            # 5. llama-swap e sd-server
            base, headers = await self._llama_swap()
            root = f"{base}/upstream/{quote(entry, safe='')}"
            deadline = start + max(300, int(v.timeout))
            http_times = aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=120)
            async with aiohttp.ClientSession(timeout=http_times, headers=headers) as session, _QueuePlaceholder(session, base, root) as placeholder:
                wait = await placeholder.wait_turn(status, model_name)
                start += wait
                deadline += wait
                try:
                    _, loading = await self._load(session, base, root, entry, start, status, model_name, placeholder)
                except VideoError as error:
                    raise VideoError(f"⟦video.does_llama_swap_have_entry|error=error|entry=entry⟧") from None

                # the native path of llama-swap (from v287): it follows the job by its id and keeps the model loaded until the result is read
                job = await self._json(session, "POST", f"{base}/sdcpp/v1/vid_gen", {"model": entry, **body})
                job_id = str(job.get("id") or "")
                if not job_id:
                    raise VideoError(f"⟦video.sd_server_did_not_accept_job|json=json.dumps(job)[:300]⟧")

                async def new_preview(png_b64: str, step: int, total: int):
                    nonlocal shown_preview
                    url = self._preview_data_url(png_b64)
                    if url:
                        shown_preview = True
                        await show_file(existing_file + [{"type": "image", "url": url, "name": f"⟦video.preview_2|step=step|total=total⟧", "content_type": "image/png"}])

                final_job, phases, done_steps = await self._follow(
                    session, base, job_id, model_name, label, start, deadline, status,
                    new_preview if previews != "none" else None,
                )  # fmt: skip

                result = final_job.get("result") or {}
                avi = await asyncio.to_thread(base64.b64decode, str(result.get("b64_json") or ""))
                if not avi:
                    raise VideoError("⟦video.sd_server_finished_job_but_did⟧")
                real_frames = int(result.get("frame_count") or frames)
                real_fps = int(result.get("fps") or info["fps"])
                real_duration = real_frames / max(1, real_fps)

                # Video finito: si lascia il modello video, così la voce dell'audio può prendere il suo posto
                # (tenerlo occupato qui la farebbe aspettare in coda per sempre).
                # Con la coda unica il turno resta di questo lavoro: l'audio usa lo stesso codice e non si rimette in fila.
                if not placeholder.queue_present:
                    await placeholder.close("completed")

                # 6. Audio aggiunto con Stable Audio (dopo il video: la CPU è una sola)
                wav, audio_seconds = None, 0.0
                if added_audio and not silent:
                    description = str(sound_description or "").strip() or str(prompt).strip()
                    try:
                        wav, audio_seconds = await self._audio_stable(session, base, description, real_duration, start, deadline, status)
                    except VideoError as error:
                        note.append(f"the soundtrack could not be added ({error}); the video is silent")
                        wav = None

            if shown_preview:
                await show_file(existing_file)
                shown_preview = False

            # 7. Conversione per il browser
            await status(f"⟦video.video_conversion_browser|name=model_name|label=label|duration=_duration(time.monotonic() - start)⟧")
            start_conv = time.monotonic()
            video, extension, mime = await _convert(avi, wav, silent or (not info["audio"] and wav is None), real_duration)
            conv_seconds = time.monotonic() - start_conv

            total = time.monotonic() - start
            summary, times = self._summary(total, loading, phases, done_steps)
            if wav is not None:
                summary += f" · audio Stable Audio {_duration(audio_seconds)}"
                times["added_audio"] = round(audio_seconds, 1)
            times["conversion"] = round(conv_seconds, 1)
            await status(f"⟦video.video_ready|duration=_duration(total)|summary=summary⟧" + (f" · {valves}" if valves else ""), finished=True)

            ha_audio = (info["audio"] and not silent and not added_audio) or wav is not None
            meta = (
                f"⟦video.s_fps|name=model_name|width=width|height=height|duration=real_duration:.1f|fps=real_fps⟧".replace(".", "⟦common.decimal⟧")
                + ("⟦video.audio⟧" if ha_audio else "⟦video.silent⟧")
                + f"⟦video.generated|duration=_duration(total)⟧"
            )
            page = _page(video, mime, _file_name(prompt, extension), meta, str(prompt).strip())
            context = {
                "status": "success",
                "message": (
                    "The video is already visible in chat with a player and a download link, with the generation times in the "
                    "status line above it. Reply briefly; do not create links or markdown."
                ),
                "model": key,
                "size": f"{width}x{height}",
                "duration_seconds": round(real_duration, 2),
                "frames": real_frames,
                "fps": real_fps,
                "audio": "model" if (info["audio"] and not silent and not added_audio) else ("stable-audio" if wav is not None else "none"),
                "times_seconds": times,
                **({"notes": "; ".join(note)} if note else {}),
            }
            return HTMLResponse(content=page, headers={"Content-Disposition": "inline"}), context

        except VideoError as error:
            message = str(error)
        except asyncio.CancelledError:
            if shown_preview:
                await show_file(existing_file)
            await status(f"⟦video.video_stopped_after|duration=_duration(time.monotonic() - start)⟧", finished=True)
            raise
        except Exception as error:  # imprevisto: all'utente un messaggio, non un traceback
            message = f"⟦video.unexpected_error|type=type(error).__name__|error=error⟧"

        if shown_preview:
            await show_file(existing_file)
        await status(f"⟦video.video_not_generated|name=model_name|message=message⟧", finished=True)
        return json.dumps({"error": message, "instructions": "Tell the user in their language; do not retry on your own."}, ensure_ascii=False)

    # ------------------------------------------------------------------
    # Scelte
    # ------------------------------------------------------------------
    def _voice(self, key: str) -> str:
        for pair in str(self.valves.entries or "").split(","):
            if "=" in pair:
                k, val = pair.split("=", 1)
                if _model_from_text(k) == key and val.strip():
                    return val.strip()
        return _MODELS[key]["entry"]

    def _choose_model(self, asked, __user__, references: bool, start: bool, end_: bool):
        """(chiave del catalogo, nota per il modello della chat)."""
        note = ""
        from_chat = _model_from_text(asked)
        if str(asked or "").strip() and not from_chat:
            note = f"unknown model {asked!r}: the user's/default model was used"
        preference = _option_key(_user_valve(__user__, "model"))
        default = _model_from_text(self.valves.default_model) or "h3-flash"
        if preference == "automatico":
            preference = ""
        from_valve = _model_from_text(preference)   # prima la valvola, poi il messaggio
        chosen = from_valve or from_chat or default
        if references and not _MODELS[chosen]["references"]:
            if (from_valve or from_chat) and chosen != "h3-ref":
                note = f"{_MODELS[chosen]['name']} cannot use reference images: H3 Flash Ref was used"
            chosen = "h3-ref"
        if not references and chosen == "h3-ref":
            chosen = "h3-flash"
        if (start or end_) and not _MODELS[chosen]["start"]:
            chosen = default if _MODELS[default]["start"] else "h3-flash"
        return chosen, note

    def _ratio(self, aspect_ratio, __user__, start_image):
        """(larghezza/altezza, nota). prima la valvola, poi il messaggio, poi l'immagine iniziale."""
        preference = _option_key(_user_valve(__user__, "format"))
        if preference in _FORMATS:
            return _FORMATS[preference], ""
        if preference == "come-immagine" and start_image is not None:
            l0, a0 = start_image.size
            return min(2.4, max(1 / 2.4, l0 / a0)), ""
        text = str(aspect_ratio or "").strip().lower()
        m = re.match(r"^\s*(\d+(?:[.,]\d+)?)\s*[:x/×]\s*(\d+(?:[.,]\d+)?)\s*$", text)
        if m:
            a, b = float(m.group(1).replace(",", ".")), float(m.group(2).replace(",", "."))
            if a > 0 and b > 0:
                return min(2.4, max(1 / 2.4, a / b)), ""
        for name, value in _FORMATS.items():
            if name in text:
                return value, ""
        if start_image is not None:
            l0, a0 = start_image.size
            return min(2.4, max(1 / 2.4, l0 / a0)), ""
        return 16 / 9, ""

    def _from_valves(self, __user__, key: str, model, asked_for: float, aspect_ratio, start_image) -> str:
        """«dalle valvole: H3 Flash, 2 s, verticale» per la riga finale; "" se le valvole sono predefinite."""
        o = lambda n: _option_key(_user_valve(__user__, n))
        things = []
        m = _model_from_text("" if o("model") == "automatico" else o("model"))
        if m:
            things.append(_MODELS[m]["name"] + (f"⟦video.here|models=_MODELS[key]['name']⟧" if m != key else ""))
        if _number(o("duration")):
            things.append(f"{_number(o('duration')):g} s")
        if o("format") in _FORMATS or (o("format") == "come-immagine" and start_image is not None):
            things.append(_in_menu(o("format")))
        for n in ("quality", "steps", "audio"):
            if o(n):
                things.append({"quality": "⟦video.quality_2⟧", "steps": "⟦video.steps⟧", "audio": "audio "}[n] + _in_menu(o(n)))
        return "⟦video.valves⟧" + ", ".join(things) if things else ""

    # ------------------------------------------------------------------
    # Open WebUI (sostituibili nel banco di prova)
    # ------------------------------------------------------------------
    @staticmethod
    def _emitters(__event_emitter__):
        async def status(description: str, finished: bool = False):
            if not __event_emitter__:
                return
            try:
                await __event_emitter__({"type": "status", "data": {"description": description, "done": finished, "hidden": False}})
            except Exception:
                pass

        async def show_file(files):
            if not __event_emitter__:
                return
            try:
                await __event_emitter__({"type": "chat:message:files", "data": {"files": files}})
            except Exception:
                pass

        return status, show_file

    @staticmethod
    def _user(__user__):
        if not __user__:
            return None
        from open_webui.models.users import UserModel

        return UserModel(**{k: val for k, val in dict(__user__).items() if k != "valves"})

    async def _key_from_open_webui(self, base: str) -> str:
        try:
            from open_webui.models.config import Config

            values = await Config.get_many("openai.api_base_urls", "openai.api_keys")
            for address, key in zip(values.get("openai.api_base_urls") or [], values.get("openai.api_keys") or []):
                if re.sub(r"/v1$", "", str(address).strip().rstrip("/")) == base:
                    return str(key or "")
        except Exception:
            pass
        return ""

    async def _llama_swap(self):
        base = re.sub(r"/v1$", "", str(self.valves.llama_swap_url or "").strip().rstrip("/"))
        if not base:
            raise VideoError("⟦video.llama_swap_address_missing_tool_valves⟧")
        key = str(self.valves.llama_swap_api_key or "").strip() or await self._key_from_open_webui(base)
        return base, ({"Authorization": f"Bearer {key}"} if key else {})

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

    async def _image_from_url(self, request, user, metadata, url: str):
        """Un'immagine della conversazione, trovata come fa edit_image di serie (vedi il tool Immagini sd.cpp)."""
        from open_webui.routers.images import load_url_image

        bad_written = re.search(r"api/v1/files/([A-Za-z0-9_-]+)", url)
        if bad_written and not url.startswith(("http://", "https://", "data:", "/api/v1/files/")):
            url = f"/api/v1/files/{bad_written.group(1)}/content"
        if url.startswith("/") and not url.startswith("/api/v1/files/"):
            from open_webui.utils.machines import get_machine_file

            data = await get_machine_file(request, user, metadata or {}, url, max_bytes=50 * 1024 * 1024)
        else:
            resolved = await load_url_image(url, user)
            if not isinstance(resolved, str) or not resolved.startswith("data:") or "," not in resolved:
                raise ValueError("⟦video.no_image_address⟧")
            data = base64.b64decode(resolved.split(",", 1)[1])
        return await asyncio.to_thread(_open_image, bytes(data))

    @staticmethod
    async def _conversation_images(chat_id, message_id, metadata) -> list:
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
                    return [[url for url in group if url] for group in get_images_from_messages(messages)]
        except Exception:
            pass
        return []

    async def _images(self, urls, request, user, metadata, chat_id, message_id, max_: int):
        """Immagini Pillow (RGB) dagli URL indicati; senza URL validi, quelle del messaggio più recente che ne ha."""
        images, note = [], []
        for url in urls:
            try:
                images.append(await self._image_from_url(request, user, metadata, url))
            except Exception:
                pass
        if urls and 0 < len(images) < len(urls):
            note.append(f"{len(urls) - len(images)} of the {len(urls)} image URLs could not be read and were ignored")
        if not images:
            for group in await self._conversation_images(chat_id, message_id, metadata):
                for url in (group[-1:] if max_ == 1 else group):
                    try:
                        images.append(await self._image_from_url(request, user, metadata, str(url)))
                    except Exception:
                        pass
                if images:
                    break
            if images and urls:
                note.append("the given image URL could not be read: the most recent image of the conversation was used instead")
        if not images:
            raise VideoError("⟦video.i_find_neither_given_image_nor⟧")
        if len(images) > max_:
            note.append(f"only the first {max_} of {len(images)} images were used")
            images = images[:max_]
        return images, "; ".join(note)

    # ------------------------------------------------------------------
    # sd-server, sa3-server e llama-swap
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
                    if reply.status == 401:
                        detail = "⟦video.api_key_refused_llama_swap_api⟧"
                    raise VideoError(f"⟦video.sd_server_llama_swap_answered_http|reply=reply.status|detail=detail⟧")
                return json.loads(text) if text.strip() else {}
        except aiohttp.ClientError as error:
            raise VideoError(f"⟦video.llama_swap_unreachable|type=type(error).__name__|error=error⟧") from None
        except asyncio.TimeoutError:
            raise VideoError("⟦video.llama_swap_did_not_answer_time⟧") from None

    @staticmethod
    async def _read_bars(session, base: str, percentage: dict):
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

    async def _load(self, session, base: str, root: str, entry: str, start: float, status, name: str, placeholder=None):
        v = self.valves
        startup = time.monotonic()
        request = asyncio.ensure_future(self._json(session, "GET", f"{root}/sdcpp/v1/capabilities", reading=max(60, int(v.loading_timeout))))
        done, _ = await asyncio.wait({request}, timeout=1.5)
        if request in done:
            return request.result(), None
        percentage = {"value": None}
        reader = asyncio.ensure_future(self._read_bars(session, base, percentage))
        try:
            while True:
                amount = f" {percentage['value']}%" if percentage["value"] is not None else ""
                if placeholder is not None and await placeholder.is_waiting():
                    await status(f"⟦video.video_queued_waiting_another_generation|name=name|duration=_duration(time.monotonic() - startup)⟧")
                else:
                    await status(f"⟦video.video_loading_model|name=name|amount=amount|duration=_duration(time.monotonic() - startup)⟧")
                done, _ = await asyncio.wait({request}, timeout=max(1.0, float(v.status_interval) / 2))
                if request in done:
                    return request.result(), time.monotonic() - startup
        except asyncio.CancelledError:
            request.cancel()
            raise
        finally:
            reader.cancel()

    async def _follow(self, session, root, job_id, name, label, start, deadline, status, new_preview):
        """Segue il lavoro fino alla fine. Restituisce (job finale, {fase: secondi}, (passi, secondi di disegno))."""
        v = self.valves
        pause = max(0.5, float(v.poll_interval))
        every = max(2.0, float(v.status_interval))
        phases = {}
        current_phase, start_phase = None, 0.0
        last_text, next_ = "", 0.0
        last_preview = None
        total_steps, seen_step, last_step_end = 0, 0, None
        errors = 0
        try:
            while True:
                if time.monotonic() >= deadline:
                    raise VideoError(f"⟦video.maximum_time_exceeded_job_cancelled|duration=_duration(deadline - start)⟧")
                try:
                    job = await self._json(session, "GET", f"{root}/sdcpp/v1/jobs/{job_id}")
                    errors = 0
                except VideoError as error:
                    if "HTTP 404" in str(error) or "HTTP 410" in str(error):
                        raise VideoError(
                            "⟦video.sd_server_was_closed_middle_job⟧"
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
                        raise VideoError(f"⟦video.sd_server_reported_error|error=error.get('message') or error⟧")
                    if condition == "cancelled":
                        raise VideoError("⟦video.job_was_cancelled_sd_server⟧")
                    return job, phases, (total_steps, phases.get("sampling", 0.0))

                preview = job.get("preview") or {}
                if new_preview and preview.get("b64_json"):
                    key = (preview.get("pass"), preview.get("step"))
                    if key != last_preview:
                        last_preview = key
                        await new_preview(preview["b64_json"], int(preview.get("step") or 0), int(preview.get("total_steps") or 0))

                description = _PHASES.get(phase, phase or "⟦video.running⟧")
                if phase == "sampling" and p.get("total"):
                    done, total = int(p.get("completed") or 0), int(p["total"])
                    description += f"⟦video.step|min=min(done + 1, total)|total=total⟧"
                    if done > 0 and last_step_end is not None and done == seen_step:
                        per_step = (last_step_end - this_start) / done
                        description += f"⟦video.per_step_drawing_finished_about|duration=_duration(per_step)|durata2=_duration(per_step * (total - done))⟧"
                elif phase == "queued" and job.get("queue_position"):
                    description += f"⟦video.position|n=job['queue_position']⟧"
                now = time.monotonic()
                if description != last_text or now >= next_:
                    await status(f"Video ({name}, {label}) · {description} · {_duration(now - start)}")
                    last_text, next_ = description, now + every
                await asyncio.sleep(pause)
        except (VideoError, asyncio.CancelledError):
            try:
                await asyncio.shield(self._json(session, "POST", f"{root}/sdcpp/v1/jobs/{job_id}/cancel", {}, reading=5))
            except Exception:
                pass
            raise

    async def _audio_stable(self, session, base: str, description: str, seconds: float, start: float, deadline: float, status):
        """Effetto sonoro di Stable Audio 3 lungo quanto il video. Restituisce (WAV, secondi impiegati)."""
        v = self.valves
        entry = str(v.audio_voice or "").strip()
        root = f"{base}/upstream/{quote(entry, safe='')}"
        startup = time.monotonic()
        await status(f"⟦video.video_audio_stable_audio_start|duration=_duration(startup - start)⟧")
        health = await self._json(session, "GET", f"{root}/health", reading=600)
        if isinstance(health, dict) and health.get("loaded") is False:
            try:
                await self._json(session, "POST", f"{root}/load", {}, reading=600)
            except VideoError as error:
                if not re.search(r"HTTP (404|405|409)", str(error)):
                    raise
        request = {
            "prompt": description,
            "duration": max(1, int(math.ceil(seconds))),
            "duration_padding_sec": 0,
            "steps": max(1, int(v.audio_steps)),
            "seed": -1,
            "keep_models": True,
        }
        started = await self._json(session, "POST", f"{root}/generate", request)
        session_id = str((started or {}).get("session_id") or "")
        if not session_id:
            raise VideoError("⟦video.sa3_server_did_not_start_job⟧")
        while True:
            if time.monotonic() >= deadline:
                raise VideoError("⟦video.maximum_time_exceeded_during_audio⟧")
            reply = await self._json(session, "GET", f"{root}/poll_status/{session_id}")
            condition = str(reply.get("status") or "")
            if condition == "completed":
                wav = await asyncio.to_thread(base64.b64decode, str(reply.get("audio_data") or ""))
                if not wav:
                    raise VideoError("⟦video.sa3_server_did_not_return_audio⟧")
                return wav, time.monotonic() - startup
            if condition == "failed":
                raise VideoError(f"sa3-server: {reply.get('error') or "⟦video.error⟧"}")
            await status(f"⟦video.video_audio_stable_audio|reply=int(reply.get('progress') or 0)|duration=_duration(time.monotonic() - start)⟧")
            await asyncio.sleep(1.0)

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
            image.convert("RGB").save(output, format="JPEG", quality=80)
            return "data:image/jpeg;base64," + base64.b64encode(output.getvalue()).decode("ascii")
        except Exception:
            return f"data:image/png;base64,{png_b64}"

    @staticmethod
    def _summary(total: float, loading, phases: dict, steps):
        parts = ["⟦video.model_already_memory⟧" if loading is None else f"⟦video.model_loading|duration=_duration(loading)⟧"]
        times = {"total": round(total, 1), "model_load": round(loading, 1) if loading is not None else 0.0}
        wait = phases.get("queued", 0.0) + phases.get("waiting", 0.0)
        if wait >= 1:
            parts.append(f"⟦video.wait|duration=_duration(wait)⟧")
            times["queue"] = round(wait, 1)
        n_steps, _ = steps
        known = set()
        for phase, label in _SUMMARY:
            if phase not in phases:
                continue
            known.add(phase)
            seconds = phases[phase]
            if phase == "sampling" and n_steps:
                parts.append(f"⟦video.steps_per_step|n=n_steps|duration=_duration(seconds)|durata2=_duration(seconds / n_steps)⟧")
                times["steps"] = n_steps
            elif seconds >= 0.5:
                parts.append(f"{label} {_duration(seconds)}")
            times[phase] = round(seconds, 1)
        other = sum(s for f, s in phases.items() if f not in known and f not in ("queued", "waiting"))
        if other >= 1:
            parts.append(f"⟦video.other|duration=_duration(other)⟧")
        return " · ".join(parts), times
