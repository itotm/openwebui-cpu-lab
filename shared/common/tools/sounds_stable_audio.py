"""
title: 🔊 Sounds (Stable Audio, Magenta, MOSS)
description: Instrumental music, exact loops, sound effects and ambiences (no singing) from an English prompt: Stable Audio 3 small/medium (sa3.cpp), Magenta RealTime 3 and MOSS-SoundEffect v2 (audio.cpp), all via llama-swap, played in the chat.
version: 0.6.8
"""

# Tool per Open WebUI (chiamata degli strumenti "Native")

import asyncio
import uuid
import base64
import html
import io
import json
import os
import random
import re
import shutil
import tempfile
import time
import unicodedata
import wave
from urllib.parse import quote

import aiohttp
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

# Una sola generazione alla volta da questo Open WebUI, per tutte e due le varianti: musica ed effetti sono due processi sa3-server che llama-swap
# tiene nello stesso gruppo (uno alla volta), quindi una richiesta di effetti a metà di uno strumentale chiuderebbe il processo che sta lavorando
_QUEUE = asyncio.Lock()

# tipo -> variante di sa3-server (--model), valvola con il nome della voce di llama-swap, testi
_KINDS = {
    "strumentale": {"variant": "small-music", "valve": "instrumental_model", "name": "⟦sounds.instrumental⟧",
                    "title": "⟦sounds.instrumental_piece⟧", "description": "⟦sounds.instrumental_piece_2⟧"},
    "effetto": {"variant": "small-sfx", "valve": "effect_model", "name": "⟦sounds.sound_effect⟧",
                "title": "⟦sounds.sound_effect⟧", "description": "⟦sounds.sound_effect_2⟧"},
    "loop": {"variant": "small-music", "valve": "instrumental_model", "name": "Loop",
             "title": "Loop", "description": "⟦sounds.instrumental_loop⟧"},
}  # fmt: skip

# i modelli. "motore": sa3 (sa3-server, lavoro asincrono a passi) o acpp (audiocpp_server, risposta sincrona)
_TIMES = @@SOUND_TIMES@@   # misurati su questa macchina
_ENGINES = {
    "small": {"engine": "sa3", "name": "Stable Audio 3 small", "kinds": ("strumentale", "loop", "effetto"),
              "max": 120, "estimate": None},
    "medium": {"engine": "sa3", "variant": "medium", "valve": "medium_model", "name": "Stable Audio 3 medium",
               "kinds": ("strumentale", "loop"), "max": 120, "estimate": (1.5, 0.95)},
    "magenta": {"engine": "acpp", "id": "magenta", "valve": "magenta_model", "name": "Magenta RealTime 3",
                "kinds": ("strumentale",), "max": 120, "estimate": _TIMES["estimate magenta"]},
    "moss": {"engine": "acpp", "id": "moss", "valve": "moss_model", "name": "⟦sounds.moss_soundeffect_v2_fast_10_steps⟧",
             "kinds": ("effetto",), "max": 30, "estimate": _TIMES["estimate moss"], "steps": 10},
    "moss-media": {"engine": "acpp", "id": "moss", "valve": "moss_model", "name": "⟦sounds.moss_soundeffect_v2_medium_25_steps⟧",
                   "kinds": ("effetto",), "max": 30, "estimate": _TIMES["estimate moss"], "steps": 25},
    "moss-alta": {"engine": "acpp", "id": "moss", "valve": "moss_model", "name": "⟦sounds.moss_soundeffect_v2_high_50_steps⟧",
                  "kinds": ("effetto",), "max": 30, "estimate": _TIMES["estimate moss"], "steps": 50},
}  # fmt: skip
_MODEL_SYNONYMS = dict(x.split("=") for x in "⟦sounds.stable_audio_small_stable_audio_small⟧".split(";"))   # altri nomi -> modello

# Nomi italiani degli stati di /poll_status
_PHASES = {
    "queued": "⟦sounds.queued_sa3_server⟧",
    "generating": "⟦sounds.generazione⟧",
    "encoding": "⟦sounds.encoding_source_audio⟧",
    "decoding": "⟦sounds.decoding_audio⟧",
    "finalizing": "⟦sounds.rifinitura⟧",
}

# Altri nomi che il modello della chat potrebbe usare per "tipo"
_KIND_SYNONYMS = dict(x.split("=") for x in "⟦sounds.music_strumentale_instrumental_strumentale⟧".split(";"))

# Battute accettate da /generate/loop (valid_loop_bars in tools/sa3-server.cpp)
_BARS = (4, 8, 16, 32)

# Menu a tendina delle preferenze dell'utente (UserValves). Tempi a 8 passi;
# il tempo cresce in proporzione ai passi.
_ADMIN_DEFAULT_ITEM = "⟦sounds.default_chosen_administrator⟧"
_DEFAULTS = "⟦sounds.default_chosen_administrator_2⟧"
_FORMAT_OPTIONS = [
    _ADMIN_DEFAULT_ITEM,
    "⟦sounds.mp3_light_fine_everything⟧",
    "⟦sounds.wav_lossless_only_short_sounds_others⟧",
]
_STEP_OPTIONS = [
    _DEFAULTS,
    "⟦sounds.4_half_time_quality_judged_ear⟧",
    "6",
    f"⟦sounds.8_those_model_distilled_30_s|times=_TIMES['steps 8']⟧",
    "12",
    "⟦sounds.16_twice_time_not_necessarily_better⟧",
    "24",
    "⟦sounds.32_four_times_long⟧",
]
_MUSIC_OPTIONS = [
    _ADMIN_DEFAULT_ITEM,
    f"⟦sounds.small_stable_audio_3_small_fastest|times=_TIMES['small']⟧",
    f"⟦sounds.medium_stable_audio_3_medium_richer|times=_TIMES['medium']⟧",
    f"⟦sounds.magenta_magenta_realtime_3_google_48|times=_TIMES['magenta']⟧",
]
_EFFECT_OPTIONS = [
    _ADMIN_DEFAULT_ITEM,
    "⟦sounds.small_stable_audio_3_small_sfx⟧",
    f"⟦sounds.moss_moss_soundeffect_v2_fast_10|times=_TIMES['moss']⟧",
    f"⟦sounds.moss_medium_moss_soundeffect_v2_25|times=_TIMES['moss-media']⟧",
    f"⟦sounds.moss_high_moss_soundeffect_v2_50|times=_TIMES['moss-alta']⟧",
]
_TAIL_OPTIONS = [
    _ADMIN_DEFAULT_ITEM,
    "⟦sounds.0_closed_ending⟧",
    "2",
    "4",
    "⟦sounds.6_like_stock_sa3_server_piece⟧",
]


def _option_key(value) -> str:
    """Valore di un menu a tendina: il testo prima di "·", senza stella; "" per le voci "predefinit…"."""
    text = str(value or "").replace("⭐", "").split("·")[0].strip()
    return "" if text.lower().startswith("predefinit") else text


# parola di un menu nella lingua scelta -> parola del codice; vuota se sono le stesse
_MENU_ENTRIES = dict(v.split("=") for v in "⟦sounds.default_predefinito_moss_medium_moss_media⟧".split(";") if v)


def _in_code(entry: str) -> str:
    """La voce di un menu con la prima parola come la conosce il codice: «draft · 448×256» -> «bozza · 448×256»."""
    m = re.match(r"\W*([\w-]+)(?= ·| \(|$)", entry)
    return entry[:m.start(1)] + _MENU_ENTRIES[m.group(1)] + entry[m.end(1):] if m and m.group(1) in _MENU_ENTRIES else entry


def _user_valve(__user__, name: str) -> str:
    """Una preferenza dell'utente: Open WebUI passa le UserValves come oggetto o come dizionario."""
    valves = (__user__ or {}).get("valves") if isinstance(__user__, dict) else None
    if isinstance(valves, dict):
        return _in_code(str(valves.get(name) or ""))
    return _in_code(str(getattr(valves, name, "") or ""))
# /generate/loop genera su una tela più lunga di questi secondi e poi taglia (SA3_LOOP_PAD_SECONDS)
_LOOP_MARGIN = 2.0
# La decodifica finale costa circa come due passi di generazione (docs/BENCHMARKS.md di sa3.cpp,
# small-music, 30 s, 8 thread: 1,64 s a passo, 3,27 s di decodifica). Serve solo per la stima.
_DECODING_STEPS = 2.0
# Errori di rete consecutivi tollerati mentre si interroga lo stato del lavoro.
_MAX_POLLING_ERRORS = 5

# Rapporto fra il tempo di generazione misurato e quello della formula, per variante: dopo la
# prima generazione la stima iniziale si corregge da sola (resta in memoria finché Open WebUI
# non viene riavviato o il tool ricaricato).
_MEASURED = {}


#[[include tools/queue_placeholder.py]]


class SoundError(Exception):
    """Errore con un messaggio già pronto per l'utente (in italiano)."""

    def __init__(self, message: str, final: bool = True, http: int = 0, detail: str = ""):
        super().__init__(message)
        # definitivo=False: errore di rete passeggero, durante l'attesa si riprova
        self.final = final
        self.http = http  # codice HTTP della risposta, 0 se non c'è stata risposta
        self.detail = detail  # testo dell'errore così come l'ha scritto il server


def _duration(seconds: float) -> str:
    """'45 s', '1:05', '12:30'."""
    seconds = max(0, int(round(seconds)))
    if seconds < 60:
        return f"{seconds} s"
    return f"{seconds // 60}:{seconds % 60:02d}"


def _number(value, default: float = 0.0) -> float:
    """I modelli della chat mandano i numeri anche come testo ("30", "30.0") o null."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return default
    return number if number == number and abs(number) != float("inf") else default


def _seed(seed) -> int:
    """Seed non negativo da ripetere, oppure -1 (casuale, lo sceglie sa3-server)."""
    if isinstance(seed, bool) or seed is None:
        return -1
    try:
        final_seed = int(seed) if isinstance(seed, int) else int(float(str(seed).strip()))
    except (TypeError, ValueError, OverflowError):
        return -1
    return final_seed if 0 <= final_seed < 2**63 else -1


def _file_name(title: str, extension: str) -> str:
    base = unicodedata.normalize("NFKD", title or "").encode("ascii", "ignore").decode()
    base = re.sub(r"[^A-Za-z0-9]+", "-", base).strip("-").lower()[:60]
    return (base or "⟦sounds.sound⟧") + "." + extension


def _with_bpm(prompt: str, bpm: int) -> str:
    """Stable Audio legge il tempo dal prompt ("... 124 BPM"): lo si aggiunge se manca."""
    if bpm and not re.search(r"\d\s*bpm", prompt, re.IGNORECASE):
        return f"{prompt.rstrip(' .,;')}, {bpm} BPM"
    return prompt


def _base_estimate(v, canvas: float, steps: int, estimate=None) -> float:
    """Secondi di calcolo previsti a modello già caricato, senza la correzione imparata.

    Formula lineare: una parte fissa (lettura del prompt, avvio e chiusura del lavoro) più un
    tanto per ogni secondo di "tela" (durata richiesta + coda), in proporzione ai passi.
    Valori predefiniti misurati.
    """
    correction = max(0.0, float(v.estimate_correction))
    if correction <= 0:
        return 0.0
    if estimate:  # (secondi fissi, secondi per secondo di audio) misurati per quel modello; sa3 a 8 passi
        fixed, rate = estimate
        return (fixed + rate * (max(1, steps) / 8.0 if steps else 1.0) * canvas) * correction
    per_second = max(0.0, float(v.estimate_per_second)) * max(1, steps) / 8.0
    return (max(0.0, float(v.fixed_estimate)) + per_second * canvas) * correction


def _wav_from_audiocpp(reply) -> bytes:
    """Il WAV dalla risposta di POST /v1/tasks/run: base64 in result.audio (o audio / audio_base64, anche come data URI)."""
    candidates = []
    if isinstance(reply, dict):
        result = reply.get("result") if isinstance(reply.get("result"), dict) else {}
        for d in (result, reply):
            for k in ("audio", "audio_base64", "wav", "audio_data"):
                if isinstance(d.get(k), str):
                    candidates.append(d[k])
        for event in reversed(reply.get("events") or []):
            if isinstance(event, dict) and isinstance(event.get("audio"), str):
                candidates.append(event["audio"])
    for text in candidates:
        if text.startswith("data:"):
            text = text.split(",", 1)[-1]
        try:
            data = base64.b64decode(text, validate=False)
        except ValueError:
            continue
        if data[:4] == b"RIFF":
            return data
    return b""


def _read_wav(wav: bytes):
    """(secondi, frequenza, canali, bit) di un WAV PCM; ErroreSuoni se non lo è."""
    try:
        with wave.open(io.BytesIO(wav), "rb") as wave_:
            samples, frequency = wave_.getnframes(), wave_.getframerate()
            channels, bit = wave_.getnchannels(), wave_.getsampwidth() * 8
        if samples <= 0 or frequency <= 0:
            raise ValueError
    except (wave.Error, EOFError, ValueError):
        raise SoundError("⟦sounds.sa3_server_finished_job_but_audio⟧") from None
    return samples / frequency, frequency, channels, bit


def _raise_volume(wav: bytes, db_peak: float = -1.0, db_threshold: float = -3.0) -> bytes:
    """WAV PCM 16 bit con il picco portato a picco_db (solo guadagno, nessuna compressione), se oggi è sotto soglia_db.
    Qualsiasi altro formato, o un WAV che non si legge, torna com'era."""
    try:
        with wave.open(io.BytesIO(wav), "rb") as wave_:
            params = wave_.getparams()
            data = wave_.readframes(wave_.getnframes())
        if params.sampwidth != 2 or not data:
            return wav
        import array, sys
        samples = array.array("h", data)
        if sys.byteorder != "little":
            samples.byteswap()
        peak = max(max(samples), -min(samples))
        if peak <= 0 or peak >= 32767 * 10 ** (db_threshold / 20):
            return wav
        factor = 32767 * 10 ** (db_peak / 20) / peak
        try:
            import numpy
            raised = (numpy.frombuffer(samples.tobytes(), dtype="<i2").astype(numpy.float32) * factor)
            new = numpy.clip(numpy.rint(raised), -32768, 32767).astype("<i2").tobytes()
        except ImportError:
            raised = array.array("h", (max(-32768, min(32767, round(c * factor))) for c in samples))
            if sys.byteorder != "little":
                raised.byteswap()
            new = raised.tobytes()
        output = io.BytesIO()
        with wave.open(output, "wb") as wave_:
            wave_.setparams(params)
            wave_.writeframes(new)
        return output.getvalue()
    except Exception:
        return wav


async def _in_mp3(wav: bytes, kbps: int) -> bytes:
    """Converte il WAV in MP3 con ffmpeg. File temporanei invece delle pipe: così ffmpeg può
    tornare indietro a scrivere l'intestazione con la durata esatta."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise SoundError("⟦sounds.ffmpeg_not_installed⟧")
    with tempfile.TemporaryDirectory(prefix="suoni-sa3-") as folder:
        input_, output = os.path.join(folder, "ingresso.wav"), os.path.join(folder, "uscita.mp3")

        def write():
            with open(input_, "wb") as file:
                file.write(wav)

        def read():
            with open(output, "rb") as file:
                return file.read()

        await asyncio.to_thread(write)
        process = await asyncio.create_subprocess_exec(
            ffmpeg, "-hide_banner", "-loglevel", "error", "-nostdin", "-y", "-i", input_,
            "-vn", "-codec:a", "libmp3lame", "-b:a", f"{int(kbps)}k", output,
            stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.PIPE,
        )  # fmt: skip
        try:
            _, errors = await asyncio.wait_for(process.communicate(), timeout=180)
        except (asyncio.TimeoutError, asyncio.CancelledError):
            try:
                process.kill()
            except ProcessLookupError:
                pass
            raise
        if process.returncode != 0:
            raise SoundError(f"⟦sounds.ffmpeg_exited_error|process=process.returncode|errors=errors.decode('utf-8', 'replace').strip()[-200:]⟧")
        mp3 = await asyncio.to_thread(read)
    # Un MP3 comincia con un tag ID3 oppure con il sync di un frame MPEG.
    if len(mp3) < 256 or not (mp3[:3] == b"ID3" or (mp3[0] == 0xFF and (mp3[1] & 0xE0) == 0xE0)):
        raise SoundError("⟦sounds.ffmpeg_did_not_produce_valid_mp3⟧")
    return mp3


_PAGE = """<!DOCTYPE html>
<html lang="⟦!sounds.en⟧">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<style>
  :root {
    color-scheme: light dark;
    --background: #f6f4f1; --border: #dcd7cf; --text: #1f1d1a; --faint: #6b655c;
    --accent: #8a4b2f; --box: #ffffff;
  }
  @media (prefers-color-scheme: dark) {
    :root {
      --background: #23211f; --border: #3d3935; --text: #f1ede7; --faint: #a9a197;
      --accent: #e5a47f; --box: #2c2a27;
    }
  }
  * { box-sizing: border-box; }
  html, body { margin: 0; padding: 0; background: transparent; }
  body { font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; color: var(--text); }
  .card {
    background: var(--background); border: 1px solid var(--border); border-radius: 14px;
    padding: 16px 18px; line-height: 1.45;
  }
  h1 { font-size: 1.1rem; margin: 0 0 2px; overflow-wrap: anywhere; }
  .meta { font-size: 0.82rem; color: var(--faint); margin: 0 0 12px; }
  audio { width: 100%; display: block; }
  .actions { margin: 10px 0 4px; font-size: 0.9rem; }
  .actions a { color: var(--accent); font-weight: 600; text-decoration: none; }
  .actions a:hover { text-decoration: underline; }
  .notice { display: none; font-size: 0.85rem; color: var(--accent); margin: 8px 0 0; }
  .note { font-size: 0.85rem; color: var(--accent); margin: 8px 0 0; }
  h2 { font-size: 0.78rem; text-transform: uppercase; letter-spacing: 0.06em; color: var(--faint); margin: 14px 0 4px; }
  .prompt { font-size: 0.92rem; margin: 0; overflow-wrap: anywhere; }
  .footer { font-size: 0.78rem; color: var(--faint); margin: 12px 0 0; }
</style>
</head>
<body>
<div class="card">
  <h1>__TITLE__</h1>
  <p class="meta">__META__</p>
  <audio id="player" controls__LOOP__ preload="metadata" src="data:__MIME__;base64,__AUDIO__"></audio>
  <p class="actions"><a id="download" href="#" download="__FILE__">__DOWNLOAD__</a> <span class="meta">(__SIZE__)</span></p>
  <p class="notice" id="notice">⟦!sounds.browser_cannot_play_audio_here_use⟧ "__DOWNLOAD__".</p>
  __NOTE__
  <h2>Prompt</h2>
  <p class="prompt">__PROMPT__</p>
  <p class="footer">__FOOTER__</p>
</div>
<script>
  (function () {
    // Questa pagina vive in un iframe in sandbox senza "allow-same-origin": niente accesso alla
    // pagina di Open WebUI né richieste alle sue API, quindi l'audio sta tutto qui dentro (data URL).
    var player = document.getElementById('player');
    var download = document.getElementById('download');
    var dataUrl = player.getAttribute('src');
    var blobUrl = null;
    // Il link di download usa un Blob: i data URL lunghi non sempre si scaricano.
    try {
      var binary = atob(dataUrl.slice(dataUrl.indexOf(',') + 1));
      var bytes = new Uint8Array(binary.length);
      for (var i = 0; i < binary.length; i++) bytes[i] = binary.charCodeAt(i);
      blobUrl = URL.createObjectURL(new Blob([bytes], { type: '__MIME__' }));
      download.href = blobUrl;
    } catch (e) {
      download.href = dataUrl;
    }
    // Se il data URL non suona, si riprova una volta con il Blob.
    var retried = false;
    player.addEventListener('error', function () {
      if (!retried && blobUrl) {
        retried = true;
        player.src = blobUrl;
        player.load();
      } else {
        document.getElementById('notice').style.display = 'block';
        reportHeight();
      }
    });

    // Comunica l'altezza alla pagina di Open WebUI (iframe in sandbox).
    function reportHeight() {
      var h = Math.ceil(document.body.getBoundingClientRect().height) || document.documentElement.scrollHeight;
      parent.postMessage({ type: 'iframe:height', height: h }, '*');
    }
    window.addEventListener('load', reportHeight);
    new ResizeObserver(reportHeight).observe(document.body);
    reportHeight();
  })();
</script>
</body>
</html>
"""


def _html_page(title: str, meta: str, prompt: str, foot: str, note: str, audio: bytes, format: str, repeat: bool) -> str:
    weight = f"{len(audio) / 1048576:.1f} MB".replace(".", "⟦common.decimal⟧")
    parts = {
        "__TITLE__": html.escape(title),
        "__META__": html.escape(meta),
        "__FILE__": html.escape(_file_name(title, format), quote=True),
        "__DOWNLOAD__": "⟦sounds.download_mp3⟧" if format == "mp3" else "⟦sounds.download_wav⟧",
        "__MIME__": "audio/mpeg" if format == "mp3" else "audio/wav",
        "__LOOP__": " loop" if repeat else "",
        "__SIZE__": weight,
        "__NOTE__": f'<p class="note">{html.escape(note)}</p>' if note else "",
        "__PROMPT__": html.escape(prompt),
        "__FOOTER__": html.escape(foot),
    }
    page = _PAGE
    for placeholder, value in parts.items():
        page = page.replace(placeholder, value)
    # Per ultimo l'audio: è la parte grossa e in base64 non può contenere segnaposto.
    return page.replace("__AUDIO__", base64.b64encode(audio).decode("ascii"))



# le prove con prompt in italiano rendevano male (pioggia, porta, musica lo-fi): il modello vuole l'inglese.
_IT_WORDS = set("⟦sounds.il_lo_gli_le_un_una⟧".split())
_EN_WORDS = set("the a an of and with in on at for to from rain door music sound noise wind sea steps guitar drums slow "
                 "fast happy sad loud soft forest city night background bells birds thunder".split())


def _looks_italian(text) -> bool:
    words = [p.strip(".,;:!?'\"()").lower() for p in str(text or "").replace("'", " ").split()]
    it = sum(p in _IT_WORDS for p in words); en = sum(p in _EN_WORDS for p in words)
    return it >= 2 and it > en

class Tools:
    class Valves(BaseModel):
        llama_swap_url: str = Field(title="⟦sounds.llama_swap_address⟧", 
            default="@@LLAMA_OWUI@@",
            description="⟦sounds.llama_swap_address_seen_open_webui⟧",
        )
        llama_swap_api_key: str = Field(title="⟦sounds.llama_swap_key⟧", 
            default="",
            description="⟦sounds.llama_swap_api_key_empty_one⟧",
        )
        instrumental_model: str = Field(title="⟦sounds.entry_stable_audio_small_music⟧", 
            default="audio-sa3-music",
            description="⟦sounds.llama_swap_entry_starts_sa3_server⟧",
        )
        effect_model: str = Field(title="⟦sounds.entry_stable_audio_small_effects⟧", 
            default="audio-sa3-sfx",
            description="⟦sounds.llama_swap_entry_starts_sa3_server_2⟧",
        )
        medium_model: str = Field(title="⟦sounds.entry_stable_audio_medium⟧", default="audio-sa3-medium", description="⟦sounds.llama_swap_entry_starts_sa3_server_3⟧")
        magenta_model: str = Field(title="⟦sounds.entry_magenta_realtime_3⟧", default="audio-magenta-rt3", description="⟦sounds.llama_swap_entry_audiocpp_server_magenta⟧")
        moss_model: str = Field(title="⟦sounds.entry_moss_soundeffect⟧", default="audio-moss-sfx", description="⟦sounds.llama_swap_entry_audiocpp_server_moss⟧")
        default_music: str = Field(title="⟦sounds.music_default_model⟧", default="small", description="⟦sounds.model_music_when_neither_request_nor⟧")
        default_effects: str = Field(title="⟦sounds.effects_default_model⟧", default="small", description="⟦sounds.model_effects_when_neither_request_nor⟧")
        steps: int = Field(title="⟦sounds.steps⟧", default=8, description="⟦sounds.generation_steps_8_sa3_server_default⟧")
        tail_seconds: float = Field(title="⟦sounds.tail_seconds⟧", 
            default=0.0,
            description="⟦sounds.extra_canvas_seconds_beyond_requested_length⟧",
        )
        keep_model: bool = Field(title="⟦sounds.keep_model_memory⟧", 
            default=True,
            description="⟦sounds.keeps_model_ram_between_generations_keep⟧",
        )
        instrumental_duration: int = Field(title="⟦sounds.length_instrumental⟧", default=30, description="⟦sounds.length_seconds_instrumental_when_chat_model⟧")
        effect_duration: int = Field(title="⟦sounds.length_effect⟧", default=5, description="⟦sounds.length_seconds_effect_when_chat_model⟧")
        max_duration: int = Field(title="⟦sounds.maximum_length⟧", 
            default=120,
            description="⟦sounds.maximum_length_seconds_longer_requests⟧",
        )
        mp3_bitrate: int = Field(title="⟦sounds.mp3_bitrate⟧", 
            default=128,
            description="⟦sounds.mp3_bitrate_kbps_conversion_ffmpeg_audio⟧",
        )
        wav_max_duration: int = Field(title="⟦sounds.maximum_length_wav⟧", 
            default=30,
            description="⟦sounds.up_length_seconds_original_wav_available⟧",
        )
        poll_interval: float = Field(title="⟦sounds.check_interval⟧", default=1.0, description="⟦sounds.how_often_seconds_ask_sa3_server⟧")
        status_interval: float = Field(title="⟦sounds.status_line_interval⟧", default=3.0, description="⟦sounds.how_often_seconds_update_status_line⟧")
        timeout: int = Field(title="⟦sounds.maximum_time⟧", 
            default=900,
            description="⟦sounds.maximum_time_seconds_generation_start⟧",
        )
        loading_timeout: int = Field(title="⟦sounds.maximum_loading_time⟧", 
            default=300,
            description="⟦sounds.maximum_time_seconds_starting_sa3_server⟧",
        )
        http_timeout: int = Field(title="⟦sounds.maximum_time_request⟧", default=30, description="⟦sounds.maximum_time_seconds_single_http_request⟧")
        fixed_estimate: float = Field(title="⟦sounds.estimate_fixed_seconds⟧", 
            default=1.5,
            description="⟦sounds.time_estimate_fixed_seconds_each_generation⟧",
        )
        estimate_per_second: float = Field(title="⟦sounds.estimate_seconds_per_second_audio⟧", 
            default=0.25,
            description="⟦sounds.time_estimate_computing_seconds_each_second⟧",
        )
        estimate_correction: float = Field(title="⟦sounds.estimate_correction⟧", 
            default=@@SOUND_CORRECTION@@,
            description="⟦sounds.multiplies_time_estimate_shown_status_0⟧",
        )

    class UserValves(BaseModel):
        # str con "enum" nello schema (non Literal): Open WebUI mostra il menu a tendina, e un valore
        # salvato con un'etichetta vecchia ("", "wav") resta valido.
        format: str = Field(title="⟦sounds.format⟧", 
            default=_ADMIN_DEFAULT_ITEM,
            description="⟦sounds.audio_format_recommended_loops_up_30⟧",
            json_schema_extra={"enum": _FORMAT_OPTIONS},
        )
        steps: str = Field(title="⟦sounds.steps⟧", 
            default=_DEFAULTS,
            description="⟦sounds.generation_steps_time_grows_proportion⟧",
            json_schema_extra={"enum": _STEP_OPTIONS},
        )
        tail: str = Field(title="⟦sounds.queue⟧", 
            default=_ADMIN_DEFAULT_ITEM,
            description="⟦sounds.seconds_generated_past_end_then_cut⟧",
            json_schema_extra={"enum": _TAIL_OPTIONS},
        )
        music_model: str = Field(title="⟦sounds.music_model⟧", 
            default=_ADMIN_DEFAULT_ITEM,
            description="⟦sounds.model_instrumental_music_if_you_choose⟧",
            json_schema_extra={"enum": _MUSIC_OPTIONS},
        )
        effect_model: str = Field(title="⟦sounds.effects_model⟧", 
            default=_ADMIN_DEFAULT_ITEM,
            description="⟦sounds.model_sound_effects_if_you_choose⟧",
            json_schema_extra={"enum": _EFFECT_OPTIONS},
        )

    def __init__(self):
        self.valves = self.Valves()

    # ------------------------------------------------------------------
    # Metodo esposto al modello della chat
    # ------------------------------------------------------------------
    async def generate_sound(
        self,
        prompt: str,
        kind: str = "strumentale",
        duration: int = 0,
        bpm: int = 0,
        bars: int = 8,
        title: str = "",
        seed: int = -1,
        model: str = "",
        __event_emitter__=None,
        __user__=None,
    ):
        """Audio without singing, played in the chat: instrumental music, a sound effect or ambience, or an exact loop. Call once; on error report it unless the error says to retry; then one short sentence, no links.

        :param prompt: English, only what is heard. Music, 2-3 sentences: genre and era, instruments and how they are played, rhythm and energy, mood. Effects, one sentence: which sounds, what makes them, how near, in what place. No lyrics or artist names.
        :param tipo: ⟦!sounds.instrumental_2⟧, ⟦!sounds.effect⟧ or loop (only if asked; needs bpm).
        :param duration: Seconds, max 120 (0 = default); not for loops.
        :param bpm: 40-300; needed for loops.
        :param bars: Loop: 4, 8, 16 or 32.
        :param title: Short title.
        :param seed: -1 = random; a result's seed redoes it.
        :param model: Only if named: small, medium, magenta (music); small, moss, moss-media, moss-alta (effects).
        """
        if _looks_italian(prompt):
            return {"error": "The prompt is not in English: Stable Audio only understands English. Call generate_sound again once, with the prompt translated into English."}
        t = " ".join(str(kind or "").lower().split())
        t = _KIND_SYNONYMS.get(t, t) or "strumentale"
        if t not in _KINDS:
            return {"error": f'No sound generated: unknown type "{kind}". Use "⟦!sounds.instrumental_2⟧", "⟦!sounds.effect⟧" or "loop".'}
        return await self._run(t, prompt, duration, title, seed, bpm if t != "effetto" else 0, bars if t == "loop" else 0,
                                  __event_emitter__, __user__, model)

    # ------------------------------------------------------------------
    # Lavoro comune ai tipi di suono (i metodi con "_" non sono visibili al modello)
    # ------------------------------------------------------------------
    def _choose_engine(self, kind: str, model, __user__):
        """(chiave di _ENGINES, nota per l'utente). Ordine: menu dell'utente > parametro "model" > valvola dell'amministratore."""
        v = self.valves
        asked = " ".join(str(model or "").lower().split())
        asked = _MODEL_SYNONYMS.get(asked, asked)
        menu = _option_key(_user_valve(__user__, "effect_model" if kind == "effetto" else "music_model")).lower()
        admin = str(v.default_effects if kind == "effetto" else v.default_music).strip().lower()
        for candidate, from_where in ((menu, "preferred"), (asked, "requested"), (admin, "default"), ("small", "")):
            if not candidate:
                continue
            engine = _ENGINES.get(candidate)
            if engine and kind in engine["kinds"]:
                if from_where == "preferred":
                    other = _ENGINES.get(asked) if asked != menu else None
                    return candidate, f"⟦sounds.valves|engine=engine['name']⟧" + (f"⟦sounds.not|other=other['name']⟧" if other else "") + "."
                return candidate, ""
            if engine and from_where == "requested":
                suitable = "⟦sounds.exact_loops⟧" if kind == "loop" else ("⟦sounds.effects⟧" if kind == "effetto" else "⟦sounds.music⟧")
                note = f"⟦sounds.does_not_do|engine=engine['name']|suitable=suitable⟧"
                # si prosegue con la scelta successiva, e la nota dice quale
                for other, _ in ((admin, ""), ("small", "")):
                    if other in _ENGINES and kind in _ENGINES[other]["kinds"]:
                        return other, note + f"⟦sounds.used|motori=_ENGINES[other]['name']⟧"
        return "small", ""

    async def _run(self, kind: str, prompt, duration, title, seed, bpm, bars, __event_emitter__, __user__, model=""):
        v = self.valves
        entry = _KINDS[kind]
        engine_key, engine_note = self._choose_engine(kind, model, __user__)
        engine = dict(_ENGINES[engine_key], key=engine_key)
        if engine_key == "small":
            engine.update(variant=entry["variant"], valve=entry["valve"])
        engine["alias"] = str(getattr(v, engine["valve"]) or "").strip()
        name = entry["name"]
        start = time.monotonic()

        async def status(description: str, finished: bool = False):
            if not __event_emitter__:
                return
            try:
                await __event_emitter__(
                    {"type": "status", "data": {"description": description, "done": finished, "hidden": False}}
                )
            except Exception:
                pass  # uno stato non consegnato non deve fermare la generazione

        try:
            text = " ".join(str(prompt or "").split())[:1000]
            if not text:
                raise SoundError("⟦sounds.description_sound_prompt_missing_sentence⟧")
            final_title = " ".join(str(title or "").split())[:120] or entry["title"]
            final_seed = _seed(seed)
            if engine["engine"] == "acpp" and final_seed < 0:
                # audio.cpp con seed omesso usa 0 (sempre lo stesso suono): il seed casuale lo sceglie il tool
                final_seed = random.randrange(1, 2**31)
            try:
                steps = int(_option_key(_user_valve(__user__, "steps")) or v.steps)
            except (TypeError, ValueError):
                steps = int(v.steps)
            steps = max(1, min(steps, 100))
            max_ = max(1, min(int(v.max_duration), int(engine["max"])))
            beats = int(_number(bpm))
            note = [engine_note] if engine_note else []

            # Formato: MP3 se si può, WAV per i suoni brevi quando serve (loop) o quando l'utente lo chiede.
            preference = _option_key(_user_valve(__user__, "format"))
            wants_wav = preference.lower() == "wav"
            max_wav = max(1, int(v.wav_max_duration))
            mp3_possible = int(v.mp3_bitrate) > 0 and shutil.which("ffmpeg") is not None
            if not mp3_possible:
                # Senza conversione il WAV finisce intero nella chat: la durata ha un tetto.
                max_ = min(max_, max_wav)

            request = {"steps": steps, "seed": final_seed, "keep_models": bool(v.keep_model)}
            if kind == "loop":
                final_bars = int(_number(bars, 8))
                if not 40 <= beats <= 300:
                    raise SoundError("⟦sounds.loop_needs_beats_per_minute_bpm⟧")
                if final_bars not in _BARS:
                    raise SoundError("⟦sounds.bars_loop_can_only_4_8⟧")
                final_duration = final_bars * 240.0 / beats
                canvas = final_duration + _LOOP_MARGIN
                if canvas > max_:
                    reason = "" if mp3_possible else "⟦sounds.mp3_conversion_not_available_so_limit⟧"
                    raise SoundError(
                        f"⟦sounds.bars_bpm_last_too_long_limit|bars=final_bars|beats=beats|duration=_duration(final_duration)|max_=max_|reason=reason⟧"
                    )
                request.update({"prompt": _with_bpm(text, beats), "bpm": beats, "bars": final_bars})
                path = "/generate/loop"
            else:
                min_ = 5 if kind == "strumentale" else 1
                final_duration = int(_number(duration))
                asked = final_duration
                if final_duration <= 0:
                    final_duration = int({"strumentale": v.instrumental_duration, "effetto": v.effect_duration}[kind])
                final_duration = max(min_, min(final_duration, max_))
                if asked > final_duration:
                    reason = f"⟦sounds.maximum|engine=engine['name']⟧" if mp3_possible else "⟦sounds.maximum_without_mp3_conversion⟧"
                    note.append(f"⟦sounds.length_reduced_seconds|asked=asked|duration=final_duration|reason=reason⟧")
                if kind == "strumentale" and not 30 <= beats <= 300:
                    beats = 0
                try:
                    tail = float(_option_key(_user_valve(__user__, "tail")) or v.tail_seconds)
                except (TypeError, ValueError):
                    tail = float(v.tail_seconds)
                tail = max(0.0, min(tail, 30.0))
                canvas = final_duration + tail
                request.update({
                    "prompt": _with_bpm(text, beats) if kind == "strumentale" else text,
                    "duration": final_duration,
                    "duration_padding_sec": tail,
                })  # fmt: skip
                path = "/generate"
            if engine["engine"] == "acpp":
                # audio.cpp: niente coda né passi (tranne MOSS)
                canvas = float(final_duration)
                options = {"duration_sec": final_duration, "seed": final_seed}
                if engine.get("steps"):   # MOSS, i passi del livello scelto (moss 10, moss-media 25, moss-alta 50)
                    options["num_steps"] = int(engine["steps"])
                model_text = request["prompt"]
                request = {"prompt": model_text, "acpp": {"text": model_text, "options": options}, "steps": options.get("num_steps", 0)}
                path = "/v1/tasks/run"
            label = f"{name} ({_duration(final_duration)})"

            if _QUEUE.locked():
                await status(f"⟦sounds.queued_another_sound_generation_running|name=name⟧")
            await _QUEUE.acquire()   # si aspetta il turno senza limite
            try:
                start = time.monotonic()
                if engine["engine"] == "acpp":
                    wav, used_seed, times = await self._generate_acpp(engine, request, canvas, start, status, label)
                else:
                    wav, used_seed, times = await self._generate(kind, request, path, canvas, start, status, label, engine)
            finally:
                _QUEUE.release()

            real_duration, frequency, channels, _ = _read_wav(wav)
            if engine["engine"] == "acpp":
                wav = await asyncio.to_thread(_raise_volume, wav)

            # Conversione: WAV solo per i suoni brevi di cui serve la copia esatta.
            audio, format = wav, "wav"
            holds_wav = (kind == "loop" or wants_wav) and real_duration <= max_wav + 0.5
            mp3_start = time.monotonic()
            if mp3_possible and not holds_wav:
                await status(f"⟦sounds.conversion_mp3|label=label⟧")
                try:
                    audio, format = await _in_mp3(wav, int(v.mp3_bitrate)), "mp3"
                except SoundError as error:
                    note.append(f"⟦sounds.conversion_mp3_failed_original_wav_much|error=error⟧")
                except (asyncio.TimeoutError, OSError) as error:
                    note.append(f"⟦sounds.conversion_mp3_failed_original_wav_much_2|type=type(error).__name__⟧")
            elif not mp3_possible:
                reason = "disattivata (mp3_bitrate = 0)" if int(v.mp3_bitrate) <= 0 else "⟦sounds.not_available_ffmpeg_missing_open_webui⟧"
                note.append(f"⟦sounds.conversion_mp3_original_wav_length_limited|reason=reason|max_=max_wav⟧")
            if kind == "loop" and format == "mp3":
                note.append("⟦sounds.loop_too_long_wav_mp3_adds⟧")
            elif wants_wav and format == "mp3":
                note.append(f"⟦sounds.wav_available_only_up_seconds_mp3|max_=max_wav⟧")
            times["conversion"] = time.monotonic() - mp3_start if format == "mp3" else 0.0

            elapsed = time.monotonic() - start
            per_second = times["⟦sounds.generazione⟧"] / canvas if canvas > 0 else 0.0

            meta = [_duration(real_duration), entry["description"]]
            if kind == "loop":
                meta.append(f"⟦sounds.bars|bars=request['bars']⟧")
            if beats:
                meta.append(f"{beats} BPM")
            meta.append(f"seed {used_seed}")
            meta.append("MP3" if format == "mp3" else f"WAV {frequency / 1000:g} kHz".replace(".", "⟦common.decimal⟧"))

            time_parts = []
            if times["startup"] + times["loading"] >= 1:
                time_parts.append(f"⟦sounds.start_model_loading|duration=_duration(times['startup'] + times['loading'])⟧")
            time_parts.append(
                f"⟦sounds.generation_s_computing_per_second_audio|duration=_duration(times['generazione'])|al=per_second:.1f⟧".replace(".", "⟦common.decimal⟧")
            )
            if times["conversion"] >= 1:
                time_parts.append(f"MP3 {_duration(times['conversione'])}")
            summary = " · ".join(time_parts)

            page = _html_page(
                title=final_title,
                meta=" · ".join(meta),
                prompt=request["prompt"],
                foot=f"⟦sounds.generated|engine=engine['name']⟧"
                + (f"⟦sounds.steps_2|steps=steps⟧" if engine["engine"] == "sa3" else (f"⟦sounds.steps_3|request=request['steps']⟧" if request.get("steps") else ""))
                + f"⟦sounds.in|duration=_duration(elapsed)|summary=summary⟧",
                note=" ".join(note),
                audio=audio,
                format=format,
                repeat=kind == "loop",
            )

            valve = engine_note if engine_note.startswith("⟦sounds.valves_2⟧") else ""
            await status(f"⟦sounds.ready|name=name|duration=_duration(elapsed)|summary=summary⟧" + (f" · d{valve[1:].rstrip('.')}" if valve else ""), finished=True)

            # Il modello della chat riceve solo questo riassunto, non l'HTML.
            context = {
                "status": "ok",
                "message": (
                    "Sound generated. The audio player with its download button is already visible to the user above this reply. "
                    "Reply with one short sentence in the user's language and do not create links."
                ),
                "title": final_title,
                "kind": kind,
                "model": engine["name"],
                "duration_seconds": round(real_duration, 1),
                "bpm": beats or None,
                "bars": request.get("bars"),
                "seed": used_seed,
                "format": format,
                "note": note or None,
                "generation_seconds": round(elapsed),
                "loading_seconds": round(times["startup"] + times["loading"]),
                "computing_seconds": round(times["⟦sounds.generazione⟧"]),
            }
            return HTMLResponse(content=page, headers={"Content-Disposition": "inline"}), context

        except SoundError as error:
            message = str(error)
        except asyncio.CancelledError:
            await status(f"⟦sounds.generation_stopped_after|name=name|duration=_duration(time.monotonic() - start)⟧", finished=True)
            raise
        except Exception as error:  # imprevisto: all'utente un messaggio, non un traceback
            message = f"⟦sounds.unexpected_error_during_generation|type=type(error).__name__|error=error⟧"

        await status(f"⟦sounds.not_generated|name=name|message=message⟧", finished=True)
        # La chiave "error" fa segnare la chiamata come fallita a Open WebUI.
        return {
            "error": message,
            "instructions": "Tell the user this message in their language; do not call the tool again on your own.",
        }

    # ------------------------------------------------------------------
    # Open WebUI (sostituibile nel banco di prova)
    # ------------------------------------------------------------------
    async def _key_from_open_webui(self, base: str) -> str:
        """Chiave della connessione OpenAI di Open WebUI che punta allo stesso llama-swap (di solito <base>/v1)."""
        try:
            from open_webui.models.config import Config

            values = await Config.get_many("openai.api_base_urls", "openai.api_keys")
            addresses = values.get("openai.api_base_urls") or []
            keys = values.get("openai.api_keys") or []
            for address, key in zip(addresses, keys):
                if re.sub(r"/v1$", "", str(address).strip().rstrip("/")) == base:
                    return str(key or "")
        except Exception:
            pass
        return ""

    # ------------------------------------------------------------------
    # Dialogo con llama-swap e sa3-server
    # ------------------------------------------------------------------
    async def _generate(self, kind: str, request: dict, path: str, canvas: float, start: float, status, label: str, engine=None):
        """Restituisce (wav, seed usato, {"startup": s, "loading": s, "generation": s})."""
        v = self.valves
        if engine is None:  # chiamate della 0.3 (banco di prova): Stable Audio small del tipo
            engine = dict(_ENGINES["small"], key="small", variant=_KINDS[kind]["variant"])
            engine["alias"] = str(getattr(v, _KINDS[kind]["valve"]) or "").strip()
        variant = engine["variant"]
        model = engine["alias"]
        base = re.sub(r"/v1$", "", v.llama_swap_url.strip().rstrip("/"))
        if not model or not base:
            raise SoundError("⟦sounds.llama_swap_address_name_entry_use⟧")
        root = f"{base}/upstream/{quote(model, safe='')}"
        key = v.llama_swap_api_key.strip() or await self._key_from_open_webui(base)
        headers = {"Authorization": f"Bearer {key}"} if key else {}
        deadline = start + max(15, int(v.timeout))
        long_wait = max(15, int(v.loading_timeout))
        http_times = aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=max(5, int(v.http_timeout)))

        async with aiohttp.ClientSession(timeout=http_times, headers=headers) as session, _QueuePlaceholder(session, base, root) as placeholder:
            wait = await placeholder.wait_turn(status, label)
            start += wait
            deadline += wait
            # 1. Avvio: la prima richiesta fa partire sa3-server (llama-swap risponde quando /health è pronto).
            await status(f"⟦sounds.starting_sa3_server|label=label|model=model⟧")
            health = await self._with_status(
                self._ask(session, "GET", f"{root}/health", reading=long_wait),
                f"⟦sounds.starting_sa3_server_2|label=label|model=model⟧", status, start,
                tail=(placeholder, f"⟦sounds.queued_waiting_another_generation_finish|label=label⟧"),
            )  # fmt: skip
            if not isinstance(health, dict) or "model" not in health or "loaded" not in health:
                raise SoundError(
                    f"⟦sounds.llama_swap_entry_answered_but_not|model=model⟧"
                )
            if str(health.get("model")) != variant:
                raise SoundError(
                    f"⟦sounds.llama_swap_entry_starts_sa3_server_4|model=model|health=health.get('model')|variant=variant⟧"
                )
            startup_end = time.monotonic()

            # 2. Caricamento: sa3-server legge e controlla i file una volta per processo.
            if not health.get("loaded"):
                try:
                    await self._with_status(
                        self._ask(session, "POST", f"{root}/load", reading=long_wait),
                        f"⟦sounds.loading_model|label=label⟧", status, startup_end,
                    )  # fmt: skip
                except SoundError as error:
                    if error.http == 503:
                        raise SoundError(
                            f"⟦sounds.sa3_server_cannot_load_model|variant=variant|error=error.detail or "⟦sounds.unspecified_error⟧"⟧"
                        ) from None
                    if error.http not in (404, 405, 409):
                        raise
                    # 409 = sa3-server occupato da un altro client; 404/405 = versione senza /load.
                    # In tutti e due i casi il modello viene caricato comunque da /generate.
            loading_end = time.monotonic()

            # 3. Lavoro asincrono
            started = await self._ask(session, "POST", f"{root}{path}", data=request)
            job_id = str(started.get("session_id") or "") if isinstance(started, dict) else ""
            if not job_id:
                raise SoundError(f"⟦sounds.sa3_server_did_not_start_job|json=json.dumps(started)[:200]⟧")
            final_job = await self._follow(
                session, base, root, model, variant, job_id, int(request["steps"]), canvas, start, deadline, status, label,
                engine.get("estimate"),
            )
            end_ = time.monotonic()

        try:
            wav = await asyncio.to_thread(base64.b64decode, str(final_job.get("audio_data") or ""), None, True)
        except ValueError:
            wav = b""
        if not wav:
            raise SoundError("⟦sounds.sa3_server_finished_job_but_did⟧")
        seed = (final_job.get("meta") or {}).get("seed", started.get("seed"))
        times = {
            "startup": startup_end - start,
            "loading": loading_end - startup_end,
            "⟦sounds.generazione⟧": end_ - loading_end,
        }
        # La stima della prossima generazione parte da questa misura.
        expected = _base_estimate(v, canvas, int(request["steps"]), engine.get("estimate"))
        if expected > 0:
            _MEASURED[variant] = min(8.0, max(0.1, times["⟦sounds.generazione⟧"] / expected))
        return wav, seed, times

    async def _generate_acpp(self, engine: dict, request: dict, canvas: float, start: float, status, label: str):
        """audio.cpp (audiocpp_server attraverso llama-swap): (wav, seed, tempi). La risposta arriva a lavoro finito,
        quindi la riga di stato mostra tempo trascorso e stima; tempo scaduto o "Stop" fanno chiudere il processo."""
        v = self.valves
        model = engine["alias"]
        base = re.sub(r"/v1$", "", v.llama_swap_url.strip().rstrip("/"))
        if not model or not base:
            raise SoundError("⟦sounds.llama_swap_address_name_entry_use⟧")
        root = f"{base}/upstream/{quote(model, safe='')}"
        key = v.llama_swap_api_key.strip() or await self._key_from_open_webui(base)
        headers = {"Authorization": f"Bearer {key}"} if key else {}
        deadline = start + max(15, int(v.timeout))
        long_wait = max(15, int(v.loading_timeout))
        http_times = aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=max(5, int(v.http_timeout)))
        body = {"model": engine["id"], "request": request["acpp"]}
        seed = request["acpp"]["options"].get("seed")
        steps = int(request.get("steps") or 0)
        every = max(2.0, float(v.status_interval))

        async with aiohttp.ClientSession(timeout=http_times, headers=headers) as session, _QueuePlaceholder(session, base, root) as placeholder:
            wait = await placeholder.wait_turn(status, label)
            start += wait
            deadline += wait
            await status(f"⟦sounds.starting_audio_cpp|label=label|model=model⟧")
            health = await self._with_status(
                self._ask(session, "GET", f"{root}/health", reading=long_wait),
                f"⟦sounds.starting_audio_cpp_2|label=label|model=model⟧", status, start,
            )  # fmt: skip
            if not isinstance(health, dict) or str(health.get("status")) != "ok":
                raise SoundError(
                    f"⟦sounds.llama_swap_entry_answered_but_not_2|model=model⟧"
                )
            startup_end = time.monotonic()
            estimate = _base_estimate(v, canvas, steps if engine.get("steps") else 0, engine.get("estimate"))
            if engine.get("steps") and engine.get("estimate"):
                # la parte variabile di MOSS dipende dai passi, non dalla durata (la tela del modello è sempre di 30 s)
                fixed, per_step = engine["estimate"]
                estimate = (fixed + per_step * steps) * max(0.0, float(v.estimate_correction))
            estimate *= _MEASURED.get(engine["key"], 1.0)
            task = asyncio.ensure_future(
                self._ask(session, "POST", f"{root}/v1/tasks/run", data=body, reading=max(60, int(deadline - time.monotonic()) + 30))
            )
            try:
                while True:
                    finished, _ = await asyncio.wait({task}, timeout=every)
                    if task in finished:
                        reply = task.result()
                        break
                    now = time.monotonic()
                    if now >= deadline:
                        raise SoundError(f"⟦sounds.generation_exceeded_maximum_time|duration=_duration(deadline - start)⟧")
                    elapsed = now - start
                    end_estimate = (startup_end - start) + estimate if estimate > 0 else 0
                    if end_estimate <= 0:
                        note = ""
                    elif elapsed <= end_estimate + max(3.0, 0.1 * end_estimate):
                        note = f"⟦sounds.total_estimate|duration=_duration(max(end_estimate, elapsed))⟧"
                    else:
                        note = f"⟦sounds.longer_than_estimate_perhaps_first_loading|duration=_duration(end_estimate)⟧"
                    await status(f"⟦sounds.generation_elapsed|label=label|engine=engine['name']|duration=_duration(elapsed)|note=note⟧")
            except (SoundError, asyncio.CancelledError) as error:
                task.cancel()
                stopped = await asyncio.shield(self._stop(session, base, model))
                if isinstance(error, SoundError):
                    follow = (
                        "⟦sounds.i_had_llama_swap_close_audio⟧"
                        if stopped
                        else "⟦sounds.i_could_not_get_llama_swap⟧"
                    )
                    raise SoundError(f"{error} {follow}") from None
                raise
            end_ = time.monotonic()

        wav = await asyncio.to_thread(_wav_from_audiocpp, reply)
        if not wav:
            keys = sorted(reply)[:8] if isinstance(reply, dict) else type(reply).__name__
            raise SoundError(f"⟦sounds.audio_cpp_finished_job_but_i|keys=keys⟧")
        times = {"startup": startup_end - start, "loading": 0.0, "⟦sounds.generazione⟧": end_ - startup_end}
        if estimate > 0:
            _MEASURED[engine["key"]] = min(8.0, max(0.1, times["⟦sounds.generazione⟧"] / (estimate / _MEASURED.get(engine["key"], 1.0))))
        return wav, seed, times

    async def _ask(self, session, method: str, url: str, data=None, reading=None, outcome_only: bool = False):
        """Una richiesta HTTP a llama-swap o, attraverso di lui, a sa3-server: restituisce il JSON della risposta.
        solo_esito=True: basta che la risposta non sia un errore (le API di llama-swap rispondono anche con testo semplice)."""
        options = {}
        if reading:
            options["timeout"] = aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=reading)
        try:
            async with session.request(method, url, json=data, **options) as reply:
                body = await reply.read()
                code_ = reply.status
        except (aiohttp.ClientError, asyncio.TimeoutError, OSError) as error:
            raise SoundError(
                f"⟦sounds.i_cannot_reach_llama_swap_address|valves=self.valves.llama_swap_url|type=type(error).__name__⟧",
                final=False,
            ) from None
        try:
            # Il risultato finale è un JSON di decine di MB: fuori dal ciclo degli eventi.
            datum = await asyncio.to_thread(json.loads, body) if len(body) > 1_000_000 else json.loads(body)
        except ValueError:
            datum = None
        if code_ >= 400:
            # sa3-server: {"error": "..."}; llama-swap: testo semplice oppure {"error": ...}
            detail = datum.get("error") if isinstance(datum, dict) else None
            if isinstance(detail, dict):
                detail = detail.get("message")
            detail = str(detail or body[:200].decode("utf-8", "replace")).strip()
            if code_ == 401:
                message = "⟦sounds.llama_swap_refused_api_key_http⟧"
            else:
                message = f"⟦sounds.request_refused_http|code_=code_|detail=detail or "⟦sounds.no_details⟧"⟧"
            raise SoundError(message, http=code_, detail=detail)
        if datum is None and not outcome_only:
            raise SoundError("⟦sounds.answer_i_cannot_read_not_json⟧")
        return datum

    async def _with_status(self, request, description: str, status, start_phase: float, tail=None):
        """Aspetta una richiesta lunga (avvio, caricamento) aggiornando la riga di stato.
        coda = (segnaposto, testo): finché la richiesta aspetta in llama-swap un altro lavoro si mostra il testo."""
        every = max(2.0, float(self.valves.status_interval))
        task = asyncio.ensure_future(request)
        try:
            while True:
                finished, _ = await asyncio.wait({task}, timeout=every)
                if task in finished:
                    return task.result()
                text = description
                if tail is not None and await tail[0].is_waiting():
                    text = tail[1]
                await status(f"{text} · {_duration(time.monotonic() - start_phase)}")
        except asyncio.CancelledError:
            task.cancel()
            raise

    async def _stop(self, session, base: str, model: str) -> bool:
        """Fa chiudere sa3-server a llama-swap: è l'unico modo di fermare un lavoro in corso."""
        try:
            await self._ask(session, "POST", f"{base}/api/models/unload/{quote(model, safe='')}", reading=20, outcome_only=True)
            return True
        except Exception:
            return False

    async def _follow(self, session, base, root, model, variant, job_id, steps, canvas, start, deadline, status, label, estimate=None):
        """Segue il lavoro fino alla fine aggiornando la riga di stato. Restituisce la risposta finale di /poll_status."""
        v = self.valves
        pause = max(0.3, float(v.poll_interval))
        every = max(2.0, float(v.status_interval))
        job_startup = time.monotonic()
        calculation_estimate = _base_estimate(v, canvas, steps, estimate) * _MEASURED.get(variant, 1.0)
        first_step, when_first = 0, None  # primo passo visto concluso e quando
        last_step, when_last = 0, None
        last_text, next_status = "", 0.0
        errors = 0
        in_progress = True  # c'è un lavoro che consuma CPU su sa3-server
        try:
            while True:
                now = time.monotonic()
                if now >= deadline:
                    raise SoundError(
                        f"⟦sounds.generation_exceeded_maximum_time|duration=_duration(deadline - start)⟧"
                    )
                try:
                    job = await self._ask(session, "GET", f"{root}/poll_status/{job_id}", reading=120)
                    errors = 0
                except SoundError as error:
                    if error.http == 404:
                        in_progress = False
                        raise SoundError(
                            "⟦sounds.sa3_server_was_closed_middle_job⟧"
                        ) from None
                    errors += 1
                    if error.final or errors >= _MAX_POLLING_ERRORS:
                        raise
                    await asyncio.sleep(pause)
                    continue

                condition = str(job.get("status") or "")
                if condition == "completed":
                    in_progress = False
                    return job
                if condition == "failed":
                    in_progress = False
                    raise SoundError(f"⟦sounds.sa3_server_reported_error|job=job.get('error') or "⟦sounds.no_details⟧"⟧")

                # Passi conclusi: valgono solo durante la generazione (nelle altre fasi "step" conta altro).
                done, total = int(_number(job.get("step"))), int(_number(job.get("total_steps")))
                now = time.monotonic()
                if condition == "generating" and done > last_step:
                    if when_first is None:
                        first_step, when_first = done, now
                    last_step, when_last = done, now

                description = _PHASES.get(condition, condition or "⟦sounds.running⟧")
                if condition == "generating":
                    if done <= 0:
                        description = "⟦sounds.preparation_model_prompt⟧"
                    elif total > 0:
                        description += f"⟦sounds.step|min=min(done + 1, total)|total=total⟧"
                percent = int(_number(job.get("progress")))
                if percent > 0:
                    description += f" · {min(percent, 100)}%"

                # Stima della fine: dal secondo passo concluso in poi dal ritmo misurato, prima dalla formula.
                if when_first is not None and last_step > first_step:
                    per_step = (when_last - when_first) / (last_step - first_step)
                    missing = max(0, steps - last_step) if condition == "generating" else 0
                    end_estimate = (when_last - start) + per_step * (missing + _DECODING_STEPS)
                elif calculation_estimate > 0:
                    end_estimate = (job_startup - start) + calculation_estimate
                else:
                    end_estimate = 0.0
                elapsed = now - start
                if end_estimate <= 0:
                    note = ""
                elif elapsed <= end_estimate + max(3.0, 0.1 * end_estimate):
                    note = f"⟦sounds.total_estimate|duration=_duration(max(end_estimate, elapsed))⟧"
                else:
                    # Oltre la stima: CPU occupata da altro (chat, immagini) o valori delle Valves da correggere.
                    note = f"⟦sounds.longer_than_estimate|duration=_duration(end_estimate)⟧"

                if description != last_text or now >= next_status:
                    await status(f"⟦sounds.trascorsi|label=label|description=description|duration=_duration(elapsed)|note=note⟧")
                    last_text, next_status = description, now + every
                await asyncio.sleep(pause)
        except (SoundError, asyncio.CancelledError) as error:
            # Tempo scaduto, rete caduta o "Stop" nella chat: non lasciare il lavoro a consumare CPU.
            if in_progress:
                stopped = await asyncio.shield(self._stop(session, base, model))
                if isinstance(error, SoundError):
                    follow = (
                        "⟦sounds.i_had_llama_swap_close_sa3⟧"
                        if stopped
                        else "⟦sounds.i_could_not_get_llama_swap_2⟧"
                    )
                    raise SoundError(f"{error} {follow}") from None
            raise
