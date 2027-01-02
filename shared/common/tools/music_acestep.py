"""
#[[if remix]]
title: 🎛️ Remix (ACE-Step)
description: Reworks a song of the chat or an attached audio file with ACE-Step: remix in a new style, cover, repaint or extend a part, and separates vocals and instruments (Demucs); played in the chat. Same source as the Music tool.
#[[else]]
title: 🎵 Music (ACE-Step)
description: Songs with vocals and music from a text prompt and lyrics, made with ACE-Step 1.5 (acestep.cpp ace-server@@ACE_WHERE@@) and played in the chat (remix, cover, repaint, extend and track separation: 🎛️ Remix tool).
#[[end]]
version: 0.12.1
"""

# Tool per Open WebUI (chiamata degli strumenti "Native")

import asyncio
import contextlib
import uuid
import base64
import tempfile
import html
import json
import re
import time
import os
import unicodedata

import aiohttp
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

# Una sola generazione alla volta da questo Open WebUI: ace-server lavora
# comunque un job per volta, così chi aspetta vede "in coda" invece di un
# conteggio che non avanza.
_QUEUE = asyncio.Lock()

# Varianti della parte musicale (DiT) installate
_VARIANTS = {
    # "lampo": nessun modello linguistico (vedi _WITHOUT_LM). POST /synth senza codici audio: la DiT lavora
    # dal silenzio, guidata solo da stile, testo e metadati. È la più rapida perché manca tutta la
    # composizione; la qualità (struttura, voce in italiano) è da giudicare a orecchio: nessuna misura.
    "lampo": ("acestep-v15-turbo-Q4_K_M.gguf", 8, 3.0, 1.0, "⟦music.turbo_2b_without_language_model_single⟧"),
    # "bozza": come "veloce" ma con il modello linguistico piccolo (valvola draft_lm_model, 1.7B invece di 4B):
    # composizione circa 20 s più rapida su 30 s di musica, un po' meno curata ().
    # Il CFG 1.0 nella fase 2 dell'LM era stato provato: sulla CPU fa risparmiare solo 2-3 s.
    "bozza": ("acestep-v15-turbo-Q4_K_M.gguf", 8, 3.0, 1.0, "⟦music.turbo_2b_small_language_model_try⟧"),
    # In ordine di qualità crescente. Punteggi: test indipendente su 4 modelli (inglese, GPU);
    # le due versioni "plus" (fusioni sftturbo50 della community) non sono misurate: si dichiarano
    # un po' più ricche della turbo corrispondente, allo stesso costo.
    "veloce": ("acestep-v15-turbo-Q4_K_M.gguf", 8, 3.0, 1.0, "⟦music.turbo_2b_fastest_score_4_07⟧"),
    "veloce-plus": ("@@FAST_PLUS_FILE@@", 8, 3.0, 1.0, "⟦music.sftturbo50_2b_fast_more_detail⟧"),
    "alta": ("acestep-v15-xl-turbo-Q4_K_M.gguf", 8, 3.0, 2.7, "⟦music.xl_turbo_best_quality_time_ratio⟧"),
    "alta-plus": ("acestep-v15-xl-sftturbo50-Q4_K_M.gguf", 8, 3.0, 2.7, "⟦music.xl_sftturbo50_like_high_richer_timbre⟧"),
    "finale": ("acestep-v15-sft-Q4_K_M.gguf", 50, 1.0, 6.25, "⟦music.sft_2b_steps_4_80_50⟧"),
    "massima": ("acestep-v15-xl-sft-Q4_K_M.gguf", 50, 1.0, 17.0, "⟦music.xl_sft_steps_best_slowest_4⟧"),
    # DiT base: non nel menu; le usano le LoRA addestrate sulla base e i modi aggiungi/estrai/completa.
    # Costo stimato come le SFT (stessa architettura, 50 passi): da misurare.
    "base": ("acestep-v15-base-Q4_K_M.gguf", 50, 1.0, 6.25, "⟦music.base_2b_steps⟧"),
    "base-xl": ("acestep-v15-xl-base-Q4_K_M.gguf", 50, 1.0, 17.0, "⟦music.base_xl_steps⟧"),
}
# DCW (correzione degli errori di passo, costo nullo): solo sui modelli turbo, come gli autori di ACE-Step.
# Chiave: c'è la composizione? (valori ufficiali della sola sintesi: 0.05 e 0.02)
_DCW = {True: (0.02, 0.06), False: (0.05, 0.02)}
# Varianti senza la fase di composizione: niente POST /lm, una sola fase
_WITHOUT_LM = {"lampo"}
# Varianti che usano il modello linguistico piccolo (valvole draft_lm_model e draft_lm_cost);
# le altre usano lm_model e lm_cost
_DRAFT_LM = {"bozza"}
# Menu a tendina delle preferenze dell'utente. Tempi per 60 s di canzone con tutti i metadati,
# a 150 W dove c'è un numero preciso, altrimenti stimati.
_ADMIN_DEFAULT = "⟦music.default_chosen_administrator⟧"
_ADMIN_DEFAULT_ITEM = "⟦music.default_chosen_administrator_2⟧"
_DEFAULTS = "⟦music.default_chosen_administrator_3⟧"
_TIMES = @@MUSIC_TIMES@@   # per 60 s di canzone, misurati su questa macchina
_VARIANT_OPTIONS = [
    _ADMIN_DEFAULT,
    f"⟦music.sketch_60_s_turbo_2b_without|times=_TIMES['lampo']⟧",
    f"⟦music.draft_60_s_turbo_2b_small|times=_TIMES['bozza']⟧",
    f"⟦music.fast_60_s_turbo_2b_full|times=_TIMES['veloce']⟧",
    f"⟦music.fast_plus_60_s_sftturbo50_2b|times=_TIMES['veloce-plus']⟧",
    f"⟦music.high_60_s_xl_turbo_4b|times=_TIMES['alta']⟧",
    f"⟦music.high_plus_60_s_xl_sftturbo50|times=_TIMES['alta-plus']⟧",
    f"⟦music.final_60_s_sft_2b_32|times=_TIMES['finale']⟧",
    f"⟦music.maximum_60_s_xl_sft_32|times=_TIMES['massima']⟧",
]
# modello linguistico: etichetta -> (file, tempo della composizione rispetto al 4B Q8_0, misurato)
# restano solo 4B Q6_K e 1.7B Q8_0
_LM_FILE = {
    "4B Q6_K": ("acestep-5Hz-lm-4B-Q6_K.gguf", 0.8),
    "1.7B Q8_0": ("acestep-5Hz-lm-1.7B-Q8_0.gguf", 0.48),
}
_LM_DESCRIPTION = {
    "4B Q6_K": f"⟦music.most_faithful_60_s|times=_TIMES['4B']⟧",
    "1.7B Q8_0": f"⟦music.small_fast_60_s|times=_TIMES['1.7B']⟧",
}


def _lm_options(suggested: set) -> list:
    return [_ADMIN_DEFAULT_ITEM] + [
        ("⭐ " if name in suggested else "") + f"{name} · {_LM_DESCRIPTION[name]}" for name in _LM_FILE
    ]


_LM_OPTIONS = _lm_options({"4B Q6_K"})
_DRAFT_LM_OPTIONS = _lm_options({"1.7B Q8_0"})
_STEP_OPTIONS = [
    _DEFAULTS,
    "⟦music.20_fastest_quality_judged_ear⟧",
    "24",
    f"⟦music.32_chosen_final_60_s|times=_TIMES['steps 32']⟧",
    "40",
    f"⟦music.50_reference_value_final_60_s|times=_TIMES['steps 50']⟧",
    "64",
    "80",
    "⟦music.100_maximum_ace_server⟧",
]


def _option_key(value) -> str:
    """Valore di un menu a tendina: il testo prima di "·", senza stella; "" per le voci "predefinit…"."""
    text = str(value or "").replace("⭐", "").split("·")[0].strip()
    return "" if text.lower().startswith("predefinit") else text


# parola di un menu nella lingua scelta -> parola del codice; vuota se sono le stesse
_MENU_ENTRIES = dict(v.split("=") for v in "⟦music.default_predefinito_none_nessuno_sketch⟧".split(";") if v)


def _in_code(entry: str) -> str:
    """La voce di un menu con la prima parola come la conosce il codice: «draft · 448×256» -> «bozza · 448×256»."""
    m = re.match(r"\W*([\w-]+)(?= ·| \(|$)", entry)
    return entry[:m.start(1)] + _MENU_ENTRIES[m.group(1)] + entry[m.end(1):] if m and m.group(1) in _MENU_ENTRIES else entry


def _in_menu(word: str) -> str:
    """Una parola del codice come sta nel menu: «bozza» -> «draft»."""
    return next((a for a, b in _MENU_ENTRIES.items() if b == word), word)


def _user_valve(__user__, name: str) -> str:
    """Una preferenza dell'utente: Open WebUI passa le UserValves come oggetto o come dizionario."""
    valves = (__user__ or {}).get("valves") if isinstance(__user__, dict) else None
    if isinstance(valves, dict):
        return _in_code(str(valves.get(name) or ""))
    return _in_code(str(getattr(valves, name, "") or ""))


# Varianti i cui passi vengono dalla valvola final_steps (le SFT; le turbo sono distillate per 8 passi)
_STEPS_FROM_VALVE = {"finale", "massima", "base", "base-xl"}
_SYNONYMS = dict(x.split("=") for x in "⟦music.turbo_veloce_quick_veloce_try_bozza⟧".split(";"))   # altri nomi -> variante


def _variant(name: str) -> str:
    n = "-".join(str(name or "").strip().lower().replace("_", " ").split())
    n = _MENU_ENTRIES.get(n, n)
    n = _SYNONYMS.get(n, n)
    return n if n in _VARIANTS else ""


# Errori di rete consecutivi tollerati mentre si interroga lo stato del job.
_MAX_POLLING_ERRORS = 5

_DEFAULT_BOUNDARY = "ace-batch-boundary"

_LANGUAGES = {
    "italiano": "it", "italian": "it", "ita": "it",
    "inglese": "en", "english": "en", "eng": "en",
    "francese": "fr", "french": "fr", "français": "fr",
    "spagnolo": "es", "spanish": "es", "español": "es",
    "tedesco": "de", "german": "de", "deutsch": "de",
    "ceco": "cs", "czech": "cs", "čeština": "cs",
    "portoghese": "pt", "portuguese": "pt",
    "giapponese": "ja", "japanese": "ja",
}  # fmt: skip

# Valori che ace-server conosce (src/metadata-fsm.h di acestep.cpp, uguali a constants.py di ACE-Step).
# Lingue: 50 codici, più "unknown" che ace-server mette da sé per i brani strumentali.
_VALID_LANGUAGES = frozenset(
    "ar az bg bn ca cs da de el en es fa fi fr he hi hr ht hu id is it ja ko la lt ms ne nl no "
    "pa pl pt ro ru sa sk sr sv sw ta te th tl tr uk ur vi yue zh".split()
)
# Tempo della battuta: solo il numeratore, come stringa
_VALID_TIMES = ("2", "3", "4", "6")
# Tonalità: nota da A a G, alterazione "#" o "b" facoltativa, spazio, "major" o "minor"
_SUNG_NOTE = dict(x.split("=") for x in "⟦music.note⟧".split(";"))
_ACCIDENTALS = dict(x.split("=") for x in "⟦music.accidentals⟧".split(";"))
_KEY_SIGNATURE = re.compile(
    "⟦music.do_re_mi_fa_sol_la⟧",
    re.IGNORECASE,
)


def _estimate(
    duration: float,
    variant: str,
    correction: float = 1.0,
    steps: int = 0,
    lm_cost: float = 1.0,
    complete_metadata: bool = False,
    from_audio: bool = False,
):
    """Stima (composizione, sintesi) in secondi a macchina libera, build con GGML_LLAMAFILE.

    Composizione: una parte fissa (il modello linguistico scrive metadati e testo) più i codici
    audio, 5 al secondo; costo_lm è il tempo del modello linguistico in uso rispetto al 4B Q8_0
    (valvole lm_cost e draft_lm_cost). Le varianti senza modello linguistico hanno composizione 0.
    Sintesi: caricamenti e parte fissa, più DiT e decodifica VAE che crescono con la durata; il costo
    della DiT è proporzionale ai passi (passi > 0: passi veri, se diversi da quelli della tabella).
    Ricavata dalle misure:
    30 s "veloce" = 38-59 s + 47-61 s; 15 s "alta" = 82 s + 89 s; 60 s "alta" sintesi circa 175 s.
    Composizione rimisurata con use_cot_caption=false (4B Q8_0):
    metadati completi 27 s per 30 s e 52 s per 60 s, metadati mancanti 34 s per 30 s, quindi circa
    0,83 s per secondo di musica più 2 s (completi) o 9 s (mancanti). Rapporti misurati fra gli LM:
    Q6_K 0,8, Q5_K_M 0,76, 1.7B 0,48, 0.6B 0,24. Sintesi misurata lo stesso giorno: 60 s turbo 94-96 s,
    SFT 2B 370 s a 50 passi e 245 s a 32 (il costo segue i passi).
    Rimisurata con la CPU a 150 W: composizione 25 s per 30 s e 48 s per
    60 s con metadati completi, 31 s per 30 s senza → 0,77 s per secondo più 2 s (completi) o 8 s (mancanti);
    sintesi 30 s turbo 32 s, 60 s turbo 66-67 s, SFT 2B 246 s a 50 passi e 162 s a 32.
    """
    _, table_steps, _, dit_cost, _ = _VARIANTS.get(variant, _VARIANTS["veloce"])
    if steps > 0:
        dit_cost *= steps / table_steps
    fixed = 2.0 if complete_metadata else 8.0
    composition = 0.0 if variant in _WITHOUT_LM else (fixed + 0.77 * duration) * lm_cost
    synthesis = 5.0 + duration * (0.45 + 0.57 * dit_cost)
    if from_audio:      # reading and encoding the source: +35 s for 30 s of music, +55 s for 60 s (remix and repaint, 20 threads)
        synthesis += 17.5 + 0.85 * duration
    return composition * correction, synthesis * correction


#[[include tools/queue_placeholder.py]]


class MusicError(Exception):
    """Errore con un messaggio già pronto per l'utente (in italiano)."""

    def __init__(self, message: str, final: bool = True):
        super().__init__(message)
        # definitivo=False: errore di rete passeggero, durante l'attesa si riprova
        self.final = final


def _mmss(seconds: float) -> str:
    seconds = max(0, int(round(seconds)))
    return f"{seconds // 60}:{seconds % 60:02d}"


def _last_message(messages) -> str:
    """Il testo dell'ultimo messaggio dell'utente ('' se non c'è)."""
    for m in reversed(messages or []):
        if isinstance(m, dict) and m.get("role") == "user":
            content = m.get("content")
            if isinstance(content, list):
                content = " ".join(str(x.get("text") or "") for x in content
                                     if isinstance(x, dict) and x.get("type") == "text")
            return str(content or "")
    return ""


_NUMBERS = {a: int(b) for a, b in (x.split("=") for x in "⟦music.numbers⟧".split(";"))}
_N = r"(?<!half )(\d+(?:[.,]\d+)?|" + "|".join(sorted(_NUMBERS, key=len, reverse=True)) + r")"
_MIN = "⟦music.minutes_minute_mins_min_b⟧"
_SEC = "⟦music.seconds_second_secs_sec_s_b⟧"


def _number(s: str) -> float:
    s = s.lower()
    return float(_NUMBERS[s]) if s in _NUMBERS else float(s.replace(",", "."))


def _duration_in_message(text: str) -> int:
    """Durata chiesta nel messaggio dell'utente, in secondi (0 se non c'è): «2 minuti e 30 secondi», «2 min 30»,
    «2m30s», «da 2:30», «2:30 minuti», «un minuto e mezzo», «mezzo minuto», «90 secondi», «2,5 minuti»."""
    t = " ".join((text or "").lower().split())
    total = 0.0
    m = re.search(r"\b(\d+)m(?:(\d{1,2})s)?\b", t)                                   # 2m30s, 3m
    if m:
        total = int(m.group(1)) * 60 + int(m.group(2) or 0)
    if not total:                                                                     # da 2:30, 2:30 minuti
        for m in re.finditer(r"\b(\d{1,2}):([0-5]\d)\b", t):
            before, after = t[max(0, m.start() - 14):m.start()], t[m.end():m.end() + 6]
            if re.search("⟦music.bof_bfor_duration_length_lasting_lasts⟧", before) or after.strip().startswith("min"):
                total = int(m.group(1)) * 60 + int(m.group(2))
                break
    if not total:
        m = re.search(rf"\b{_N}\s*{_MIN}(?:\s*(?:⟦!music.and⟧|,)?\s*(?:(⟦!music.half⟧)\b|{_N}\s*{_SEC}|"
                      rf"(\d{{1,2}})(?=\s*(?:$|[,.;:!?)]))))?", t)
        if m:
            total = _number(m.group(1)) * 60 + (30 if m.group(2) else 0)
            if m.group(3):
                total += _number(m.group(3))
            elif m.group(4):
                total += int(m.group(4))
    if not total and re.search("⟦music.bhalf_minute_b⟧", t):
        total = 30
    if not total:
        m = re.search(rf"\b{_N}\s*{_SEC}", t)
        if m:
            total = _number(m.group(1))
    return int(round(total)) if 5 <= total <= 7200 else 0


def _duration_from_text(text: str) -> int:
    """Durata stimata dalle righe cantate (circa 4 righe ogni 15 s), a decine di secondi; 0 per i brani strumentali."""
    if not text or text == "[Instrumental]":
        return 0
    lines = [r for r in text.splitlines() if r.strip() and not re.fullmatch(r"\s*[\[(].*[\])]\s*", r)]
    return max(30, int(round(len(lines) * 3.75 / 10.0)) * 10) if lines else 0


def _clean_text(lyrics: str) -> str:
    text = (lyrics or "").replace("\r\n", "\n").replace("\r", "\n")
    # Alcuni modelli mandano "\n" letterali invece degli a capo veri.
    if "\n" not in text and "\\n" in text:
        text = text.replace("\\n", "\n")
    text = text.strip()
    if text.lower().strip("[]() .") in ("instrumental", "strumentale"):
        return "[Instrumental]"
    return text


def _language_code(language: str) -> str:
    final_language = str(language or "").strip().lower()
    final_language = _LANGUAGES.get(final_language, final_language)
    # Di "pt-br" o "zh_cn" conta la prima parte. Fuori dall'elenco di ace-server: vuoto, e la lingua
    # la riconosce il modello linguistico (senza modello linguistico la sintesi riceve "unknown").
    final_language = re.split(r"[-_]", final_language)[0]
    return final_language if final_language in _VALID_LANGUAGES else ""


def _key_signature(keyscale) -> str:
    """Tonalità nella forma che ace-server conosce ("C major", "F# minor", "Bb major"); vuoto se non si capisce."""
    text = " ".join(str(keyscale or "").replace("♯", "#").replace("♭", "b").split())
    found = _KEY_SIGNATURE.fullmatch(text)
    if not found:
        return ""
    note, accidental, mode = found.groups()
    note = _SUNG_NOTE.get(note.lower(), note.upper())
    accidental = _ACCIDENTALS.get((accidental or "").lower(), "")
    # "Am" è minore, "AM" maggiore; senza modo si intende maggiore.
    minor = mode == "m" or (mode or "").lower() in "⟦music.minor⟧".split()
    return f"{note}{accidental} {'minor' if minor else 'major'}"


def _time(timesignature) -> str:
    """Numeratore del tempo come lo vuole ace-server ("2", "3", "4" o "6"; "3/4" diventa "3"); vuoto se diverso."""
    if isinstance(timesignature, (int, float)) and not isinstance(timesignature, bool):
        timesignature = int(timesignature)
    found = re.fullmatch(r"\s*(\d{1,2})\s*(?:/\s*\d{1,2})?\s*", str(timesignature or ""))
    return found.group(1) if found and found.group(1) in _VALID_TIMES else ""


def _file_name(title: str) -> str:
    base = unicodedata.normalize("NFKD", title or "").encode("ascii", "ignore").decode()
    base = re.sub(r"[^A-Za-z0-9]+", "-", base).strip("-").lower()[:60]
    return (base or "canzone") + ".mp3"


def _extract_audio(body: bytes, content_kind: str) -> bytes:
    """Toglie l'involucro multipart di /synth e restituisce solo i byte MP3."""
    kind = (content_kind or "").lower()
    audio = body
    if kind.startswith("multipart/") or body.startswith(b"--" + _DEFAULT_BOUNDARY.encode()):
        found = re.search(r'boundary="?([^";]+)"?', content_kind or "")
        boundary = (found.group(1) if found else _DEFAULT_BOUNDARY).encode()
        delimiter = b"--" + boundary
        audio = b""
        position = body.find(delimiter)
        while position != -1:
            start_headers = position + len(delimiter)
            if body[start_headers : start_headers + 2] == b"--":
                break  # delimitatore di chiusura
            headers_end = body.find(b"\r\n\r\n", start_headers)
            if headers_end == -1:
                break
            headers = body[start_headers:headers_end].decode("latin-1").lower()
            start_data = headers_end + 4
            data_end = body.find(b"\r\n" + delimiter, start_data)
            if data_end == -1:
                data_end = len(body)
            if "content-type: audio/" in headers:
                audio = body[start_data:data_end]
                break
            position = body.find(delimiter, data_end)
    # Un MP3 comincia con un tag ID3 oppure con il sync di un frame MPEG.
    if len(audio) < 1024 or not (audio[:3] == b"ID3" or (audio[0] == 0xFF and (audio[1] & 0xE0) == 0xE0)):
        raise MusicError("⟦music.ace_server_answered_but_result_does⟧")
    return audio


_PAGE = """<!DOCTYPE html>
<html lang="⟦!music.en⟧">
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
  h2 { font-size: 0.78rem; text-transform: uppercase; letter-spacing: 0.06em; color: var(--faint); margin: 14px 0 4px; }
  .song-style { font-size: 0.92rem; margin: 0; overflow-wrap: anywhere; }
  details { margin-top: 12px; }
  summary { cursor: pointer; font-size: 0.92rem; font-weight: 600; }
  .text {
    white-space: pre-wrap; overflow-wrap: anywhere; font-size: 0.92rem; margin: 8px 0 0;
    padding: 12px 14px; background: var(--box); border: 1px solid var(--border); border-radius: 10px;
  }
  .footer { font-size: 0.78rem; color: var(--faint); margin: 12px 0 0; }
</style>
</head>
<body>
<div class="card">
  <h1>__TITLE__</h1>
  <p class="meta">__META__</p>
  <audio id="player" controls preload="metadata" src="data:audio/mpeg;base64,__AUDIO__"></audio>
  <p class="actions"><a id="download" href="#" download="__FILE__">⟦!music.download_mp3⟧</a> <span class="meta">(__SIZE__)</span></p>
  <p class="notice" id="notice">⟦!music.browser_cannot_play_audio_here_use⟧ "⟦!music.download_mp3⟧".</p>
  <h2>⟦!music.style⟧</h2>
  <p class="song-style">__STYLE__</p>
  <details>
    <summary>⟦!music.lyrics⟧</summary>
    <div class="text">__LYRICS__</div>
  </details>
  <p class="footer">__FOOTER__</p>
</div>
<script>
  (function () {
    var player = document.getElementById('player');
    var download = document.getElementById('download');
    var dataUrl = player.getAttribute('src');
    var blobUrl = null;
    // Il link di download usa un Blob: i data URL lunghi non sempre si scaricano.
    try {
      var binary = atob(dataUrl.slice(dataUrl.indexOf(',') + 1));
      var bytes = new Uint8Array(binary.length);
      for (var i = 0; i < binary.length; i++) bytes[i] = binary.charCodeAt(i);
      blobUrl = URL.createObjectURL(new Blob([bytes], { type: 'audio/mpeg' }));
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


def _html_page(title: str, meta: str, style: str, text: str, foot: str, mp3: bytes) -> str:
    weight = f"{len(mp3) / 1048576:.1f} MB".replace(".", "⟦common.decimal⟧")
    parts = {
        "__TITLE__": html.escape(title),
        "__META__": html.escape(meta),
        "__FILE__": html.escape(_file_name(title), quote=True),
        "__SIZE__": weight,
        "__STYLE__": html.escape(style),
        "__LYRICS__": html.escape(text),
        "__FOOTER__": html.escape(foot),
    }
    page = _PAGE
    for placeholder, value in parts.items():
        page = page.replace(placeholder, value)
    # Per ultimo l'audio: è la parte grossa e in base64 non può contenere segnaposto.
    return page.replace("__AUDIO__", base64.b64encode(mp3).decode("ascii"))


# Stili (LoRA di ACE-Step): "Nome=file dell'adapter:forza|famiglia|parole in testa allo stile", separati da ";"
_DEFAULT_STYLES = (
    "⟦!music_styles.genre⟧ · ⟦!music_styles.acoustic⟧=roti-acoustic-2b:1.0|2b|roti-4custic;"
    "⟦!music_styles.genre⟧ · ⟦!music_styles.acoustic⟧=roti-acoustic-xl:1.0|xl|roti-4custic;"
    "⟦!music_styles.genre⟧ · Alternative=roti-alternative-2b:1.0|2b|roti-4ltrntv;"
    "⟦!music_styles.genre⟧ · Alternative=roti-alternative-xl:1.0|xl|roti-4ltrntv;"
    "⟦!music_styles.genre⟧ · Alternative rock=roti-alternative-rock-2b:1.0|2b|roti-4lt-r0kk;"
    "⟦!music_styles.genre⟧ · Alternative rock=roti-alternative-rock-xl:1.0|xl|roti-4lt-r0kk;"
    "⟦!music_styles.genre⟧ · Ambient=roti-ambient-2b:0.7|2b|roti-4mbnt;"
    "⟦!music_styles.genre⟧ · Ambient=roti-ambient-xl:1.0|xl|roti-4mbnt;"
    "⟦!music_styles.genre⟧ · Blues=blues-2b-base.safetensors:1.1|2b-base|blues;"
    "⟦!music_styles.genre⟧ · Country=||Traditional Nashville country song, 1970s honky-tonk style, banjo picking, crying pedal steel guitar, fiddle fills, "
    "acoustic guitar boom-chicka strumming, upright bass, brushed train-beat drums, Southern twang, storytelling;"
    "⟦!music_styles.genre⟧ · Deep house=roti-deep-house-2b:1.0|2b|roti-d33ph0us;"
    "⟦!music_styles.genre⟧ · Deep house=roti-deep-house-xl:1.0|xl|roti-d33ph0us;"
    "⟦!music_styles.genre⟧ · Dream pop=roti-dream-pop-2b:1.0|2b|roti-drmp0p;"
    "⟦!music_styles.genre⟧ · Dream pop=roti-dream-pop-xl:1.0|xl|roti-drmp0p;"
    "⟦!music_styles.genre⟧ · Dubstep=roti-dubstep-2b:0.7|2b|roti-dubst3pp;"
    "⟦!music_styles.genre⟧ · Dubstep=roti-dubstep-xl:1.0|xl|roti-dubst3pp;"
    "⟦!music_styles.genre⟧ · EDM=roti-edm-2b:1.0|2b|roti-3dmm;"
    "⟦!music_styles.genre⟧ · EDM=roti-edm-xl:1.0|xl|roti-3dmm;"
    "⟦!music_styles.genre⟧ · ⟦!music_styles.electronic⟧=roti-electronic-2b:1.0|2b|roti-3l3ktr0n;"
    "⟦!music_styles.genre⟧ · ⟦!music_styles.electronic⟧=roti-electronic-xl:1.0|xl|roti-3l3ktr0n;"
    "⟦!music_styles.genre⟧ · Electropop=roti-electropop-2b:1.0|2b|roti-3l3ktrp0p;"
    "⟦!music_styles.genre⟧ · Electropop=roti-electropop-xl:1.0|xl|roti-3l3ktrp0p;"
    "⟦!music_styles.genre⟧ · Emo=roti-emo-2b:0.5|2b|roti-em00;"
    "⟦!music_styles.genre⟧ · Emo=roti-emo-xl:1.0|xl|roti-em00;"
    "⟦!music_styles.genre⟧ · ⟦!music_styles.experimental⟧=roti-experimental-2b:1.0|2b|roti-3xpr1mtl;"
    "⟦!music_styles.genre⟧ · ⟦!music_styles.experimental⟧=roti-experimental-xl:1.0|xl|roti-3xpr1mtl;"
    "⟦!music_styles.genre⟧ · Folk=roti-folk-2b:1.0|2b|roti-f0lkk;"
    "⟦!music_styles.genre⟧ · Folk=roti-folk-xl:1.0|xl|roti-f0lkk;"
    "⟦!music_styles.genre⟧ · Funk=roti-funk-2b:1.0|2b|roti-funkk;"
    "⟦!music_styles.genre⟧ · Funk=roti-funk-xl:1.0|xl|roti-funkk;"
    "⟦!music_styles.genre⟧ · Future bass=roti-future-bass-2b:0.7|2b|roti-fbass;"
    "⟦!music_styles.genre⟧ · Future bass=roti-future-bass-xl:1.0|xl|roti-fbass;"
    "⟦!music_styles.genre⟧ · Grunge=roti-grunge-2b:1.0|2b|roti-grungg;"
    "⟦!music_styles.genre⟧ · Grunge=roti-grunge-xl:1.0|xl|roti-grungg;"
    "⟦!music_styles.genre⟧ · Hip hop=roti-hip-hop-2b:1.0|2b|roti-h1php0p;"
    "⟦!music_styles.genre⟧ · Hip hop=roti-hip-hop-xl:1.0|xl|roti-h1php0p;"
    "⟦!music_styles.genre⟧ · House=roti-house-2b:1.0|2b|roti-h0us3;"
    "⟦!music_styles.genre⟧ · House=roti-house-xl:1.0|xl|roti-h0us3;"
    "⟦!music_styles.genre⟧ · Indie=roti-indie-2b:1.0|2b|roti-1nd33;"
    "⟦!music_styles.genre⟧ · Indie=roti-indie-xl:1.0|xl|roti-1nd33;"
    "⟦!music_styles.genre⟧ · Indie rock=roti-indie-rock-2b:0.7|2b|roti-1ndr0k;"
    "⟦!music_styles.genre⟧ · Indie rock=roti-indie-rock-xl:1.0|xl|roti-1ndr0k;"
    "⟦!music_styles.genre⟧ · Industrial=roti-industrial-2b:1.0|2b|roti-1ndstrl;"
    "⟦!music_styles.genre⟧ · Industrial=roti-industrial-xl:1.0|xl|roti-1ndstrl;"
    "⟦!music_styles.genre⟧ · Jazz=roti-jazz-2b:1.0|2b|roti-j4zzz;"
    "⟦!music_styles.genre⟧ · Jazz=roti-jazz-xl:1.0|xl|roti-j4zzz;"
    "⟦!music_styles.genre⟧ · J-pop=roti-j-pop-2b:1.0|2b|roti-jp0pp;"
    "⟦!music_styles.genre⟧ · J-pop=roti-j-pop-xl:1.0|xl|roti-jp0pp;"
    "⟦!music_styles.genre⟧ · Lo-fi=roti-lo-fi-2b:1.0|2b|roti-l0f1y;"
    "⟦!music_styles.genre⟧ · Lo-fi=roti-lo-fi-xl:1.0|xl|roti-l0f1y;"
    "⟦!music_styles.genre⟧ · Metal=roti-metal-2b:1.0|2b|roti-m3t4al;"
    "⟦!music_styles.genre⟧ · Metal=roti-metal-xl:1.0|xl|roti-m3t4al;"
    "⟦!music_styles.genre⟧ · Metalcore=roti-metalcore-2b:1.0|2b|roti-mtcrr;"
    "⟦!music_styles.genre⟧ · Metalcore=roti-metalcore-xl:1.0|xl|roti-mtcrr;"
    "⟦!music_styles.genre⟧ · Phonk=roti-phonk-2b:1.0|2b|roti-ph0nkk;"
    "⟦!music_styles.genre⟧ · Phonk=roti-phonk-xl:1.0|xl|roti-ph0nkk;"
    "⟦!music_styles.genre⟧ · Pop=roti-pop-2b:1.0|2b|roti-p0pp4;"
    "⟦!music_styles.genre⟧ · Pop=roti-pop-xl:1.0|xl|roti-p0pp4;"
    "⟦!music_styles.genre⟧ · Post-punk=roti-post-punk-2b:1.0|2b|roti-p0stpnk;"
    "⟦!music_styles.genre⟧ · Post-punk=roti-post-punk-xl:1.0|xl|roti-p0stpnk;"
    "⟦!music_styles.genre⟧ · Prog rock=roti-progressive-rock-2b:1.0|2b|roti-prgr0k;"
    "⟦!music_styles.genre⟧ · Prog rock=roti-progressive-rock-xl:1.0|xl|roti-prgr0k;"
    "⟦!music_styles.genre⟧ · ⟦!music_styles.rock_psychedelic⟧=roti-psychedelic-rock-2b:1.0|2b|roti-psych-r0kk;"
    "⟦!music_styles.genre⟧ · ⟦!music_styles.rock_psychedelic⟧=roti-psychedelic-rock-xl:1.0|xl|roti-psych-r0kk;"
    "⟦!music_styles.genre⟧ · Punk=roti-punk-2b:0.5|2b|roti-punkkk;"
    "⟦!music_styles.genre⟧ · Punk=roti-punk-xl:1.0|xl|roti-punkkk;"
    "⟦!music_styles.genre⟧ · Rap=roti-rap-2b:1.0|2b|roti-r4pz;"
    "⟦!music_styles.genre⟧ · Rap=roti-rap-xl:1.0|xl|roti-r4pz;"
    "⟦!music_styles.genre⟧ · R&B=roti-r-b-2b:1.0|2b|roti-rrnbb;"
    "⟦!music_styles.genre⟧ · R&B=roti-r-b-xl:1.0|xl|roti-rrnbb;"
    "⟦!music_styles.genre⟧ · Reggae=reggae-2b-base.safetensors:1.0|2b-base|reggae;"
    "⟦!music_styles.genre⟧ · Rock=roti-rock-2b:1.0|2b|roti-r0kkk;"
    "⟦!music_styles.genre⟧ · Rock=roti-rock-xl:1.0|xl|roti-r0kkk;"
    "⟦!music_styles.genre⟧ · Shoegaze=roti-shoegaze-2b:1.0|2b|roti-sh0gz;"
    "⟦!music_styles.genre⟧ · Shoegaze=roti-shoegaze-xl:1.0|xl|roti-sh0gz;"
    "⟦!music_styles.genre⟧ · Synth pop=roti-synth-pop-2b:0.3|2b|roti-s1nthp0p;"
    "⟦!music_styles.genre⟧ · Synth pop=roti-synth-pop-xl:1.0|xl|roti-s1nthp0p;"
    "⟦!music_styles.genre⟧ · Synthwave=roti-synthwave-2b:1.0|2b|roti-s1nthwv;"
    "⟦!music_styles.genre⟧ · Synthwave=roti-synthwave-xl:1.0|xl|roti-s1nthwv;"
    "⟦!music_styles.genre⟧ · Techno=roti-techno-2b:1.0|2b|roti-t3kn0;"
    "⟦!music_styles.genre⟧ · Techno=roti-techno-xl:1.0|xl|roti-t3kn0;"
    "⟦!music_styles.genre⟧ · Trap=roti-trap-2b:1.0|2b|roti-tr4ph0p;"
    "⟦!music_styles.genre⟧ · Trap=roti-trap-xl:1.0|xl|roti-tr4ph0p;"
    "⟦!music_styles.genre⟧ · Eurobeat=eurobeat-2b:1.0|2b|Eurobeats;"
    "⟦!music_styles.genre⟧ · Eurobeat=eurobeat-xl.safetensors:0.8|xl|in1tial_dl0r4;"
    "⟦!music_styles.genre⟧ · Minimal techno=minimal-techno-xl:0.85|xl|;"
    "⟦!music_styles.genre⟧ · ⟦!music_styles.naija_afrobeat⟧=naija-2b:1.0|2b-base|afroNaijaOldaStyle;"
    "⟦!music_styles.genre⟧ · ⟦!music_styles.new_year_chinese⟧=capodanno-cinese-2b:1.0|2b|;"
)
# nome dell'adapter qui sopra -> nome della sua cartella su questa macchina, se è diverso
_ADAPTERS = @@ADAPTERS@@
_DEFAULT_STYLES = re.sub(r"=([^:|;]+):", lambda m: f"={_ADAPTERS.get(m[1], m[1])}:", _DEFAULT_STYLES)
_NO_STYLE = "⟦music.none_basic_sound_ace_step⟧"


def _style_options(value: str) -> list:
    names = [v.split("=", 1)[0].strip() for v in str(value or "").split(";") if "=" in v]
    return [_NO_STYLE] + list(dict.fromkeys(names))


# Varianti equivalenti tra le due famiglie (per gli stili, che valgono per una sola)
_TOWARDS_2B = {"alta": "veloce", "alta-plus": "veloce-plus", "massima": "finale"}
_TOWARDS_XL = {"veloce": "alta", "veloce-plus": "alta-plus", "finale": "massima", "lampo": "alta", "bozza": "alta"}
_AUDIO_EXTENSIONS = (".mp3", ".wav", ".flac", ".ogg", ".oga", ".opus", ".m4a", ".aac", ".webm")
_REDO_MODES = {
    "remix": "⟦music.remix_same_song_structure_melody_timbre⟧",
    "cover": "⟦music.cover_free_reinterpretation_new_style⟧",
    "repaint": "⟦music.repaint_redoes_only_given_seconds⟧",
    "extend": "⟦music.extend_adds_music_end⟧",
    "lego": "⟦music.add_new_instrument_over_backing_track⟧",
    "extract": "⟦music.extract_single_track_song_dit_base⟧",
    "complete": "⟦music.complete_arrangement_around_isolated_track⟧",
}
_ACE_TRACKS = ("vocals", "backing_vocals", "drums", "bass", "guitar", "keyboard", "percussion", "strings", "synth", "fx", "brass", "woodwinds")
_ACE_SYNONYMS = {"voce": "vocals", "cori": "backing_vocals", "batteria": "drums", "basso": "bass", "chitarra": "guitar", "tastiere": "keyboard",
                 "plan": "keyboard", "pianoforte": "keyboard", "percussioni": "percussion", "archi": "strings", "synth": "synth",
                 "sintetizzatore": "synth", "effetti": "fx", "ottoni": "brass", "fiati": "woodwinds", "legni": "woodwinds"}
_TRACKS = {  # parametro -> (modello Demucs, two_stems, descrizione)
    "voice": ("htdemucs", "vocals", "⟦music.vocals_backing_track⟧"),
    "4": ("htdemucs", "", "⟦music.vocals_drums_bass_other⟧"),
    "6": ("htdemucs_6s", "", "⟦music.vocals_drums_bass_guitar_piano_other⟧"),
    "best": ("htdemucs_ft", "", "⟦music.4_tracks_better_quality_about_4⟧"),
}
_TRACK_NAMES = {"vocals": "⟦music.voice⟧", "no_vocals": "⟦music.backing_track_no_vocals⟧", "drums": "⟦music.batteria⟧", "bass": "⟦music.low⟧",
                "other": "⟦music.other⟧", "guitar": "⟦music.chitarra⟧", "plan": "Piano"}
_TRACK_SYNONYMS = {"voce": "voice", "karaoke": "voice", "vocals": "voice", "2": "voice", "quattro": "4", "sei": "6",
                    "best": "best", "ft": "best", "fine": "best"}


async def _audio_duration(data: bytes) -> float:
    """Durata in secondi con ffprobe (c'è nell'immagine di Open WebUI); 0 se non si capisce. Su file temporaneo:
    da pipe ffprobe non può cercare e per molti mp3 risponde N/A."""
    import tempfile
    try:
        with tempfile.NamedTemporaryFile(suffix=".audio") as f:
            f.write(data); f.flush()
            process = await asyncio.create_subprocess_exec(
                "ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f.name,
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
            output, _ = await asyncio.wait_for(process.communicate(), timeout=60)
        return float(output.decode().strip() or 0)
    except Exception:
        return 0.0


_TRACK_PAGE = """<!DOCTYPE html>
<html lang="⟦!music.en⟧"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<style>
  :root { color-scheme: light dark; --background: #f6f4f1; --border: #dcd7cf; --text: #1f1d1a; --faint: #6b655c; --accent: #8a4b2f; }
  @media (prefers-color-scheme: dark) { :root { --background: #23211f; --border: #3d3935; --text: #f1ede7; --faint: #a9a197; --accent: #e5a47f; } }
  html, body { margin: 0; padding: 0; background: transparent; }
  body { font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; color: var(--text); }
  .card { background: var(--background); border: 1px solid var(--border); border-radius: 14px; padding: 16px 18px; line-height: 1.45; }
  h1 { font-size: 1.1rem; margin: 0 0 2px; } .meta { font-size: 0.82rem; color: var(--faint); margin: 0 0 10px; }
  .track { margin: 10px 0 0; } .name { font-weight: 600; font-size: 0.92rem; }
  .name a { color: var(--accent); font-weight: 600; text-decoration: none; margin-left: 8px; font-size: 0.85rem; }
  audio { width: 100%; display: block; margin-top: 3px; } .footer { font-size: 0.78rem; color: var(--faint); margin: 12px 0 0; }
</style></head><body><div class="card"><h1>__TITLE__</h1><p class="meta">__META__</p>__TRACKS__<p class="footer">__FOOTER__</p></div>
<script>
(function () {
  document.querySelectorAll('audio').forEach(function (player) {
    var link = document.getElementById('d-' + player.id), data = player.getAttribute('src'), kind = player.dataset.kind;
    try {
      var b = atob(data.slice(data.indexOf(',') + 1)), u = new Uint8Array(b.length);
      for (var i = 0; i < b.length; i++) u[i] = b.charCodeAt(i);
      var url = URL.createObjectURL(new Blob([u], { type: kind })); link.href = url;
      player.addEventListener('error', function () { if (player.src !== url) { player.src = url; player.load(); } });
    } catch (e) { link.href = data; }
  });
  function h() { parent.postMessage({ type: 'iframe:height', height: Math.ceil(document.body.getBoundingClientRect().height) }, '*'); }
  window.addEventListener('load', h); new ResizeObserver(h).observe(document.body); h();
})();
</script></body></html>
"""


def _track_page(title: str, meta: str, tracks: list, foot: str) -> str:
    """tracce: [(nome mostrato, nome file, mime, byte)]."""
    blocks, data = [], {}
    for n, (name, file, mime, content) in enumerate(tracks):
        placeholder = f"__AUDIO{n}__"
        data[placeholder] = f"data:{mime};base64," + base64.b64encode(content).decode("ascii")
        weight = f"{len(content) / 1048576:.1f} MB".replace(".", "⟦common.decimal⟧")
        blocks.append(f"<div class=\"track\"><div class=\"name\">{html.escape(name)}<a id=\"d-t{n}\" href=\"#\" download=\"{html.escape(file, quote=True)}\">⟦!music.download⟧ ({weight})</a></div><audio id=\"t{n}\" controls preload=\"metadata\" data-kind=\"{mime}\" src=\"{placeholder}\"></audio></div>")
    page = (_TRACK_PAGE.replace("__TITLE__", html.escape(title)).replace("__META__", html.escape(meta))
              .replace("__FOOTER__", html.escape(foot)).replace("__TRACKS__", "".join(blocks)))
    for placeholder, value in data.items():
        page = page.replace(placeholder, value)
    return page


class Tools:
    class Valves(BaseModel):
        ace_server_url: str = Field(title="⟦music.ace_server_address⟧", 
            default="http://@@LLAMA_IP@@:8085",
            description="⟦music.ace_server_address_acestep_cpp_seen⟧",
        )
        lm_model: str = Field(title="⟦music.language_model⟧", 
            default="acestep-5Hz-lm-4B-Q6_K.gguf",
            description="⟦music.file_ace_step_language_model_lm⟧",
        )
        lm_cost: float = Field(title="⟦music.estimate_cost_language_model⟧", 
            default=0.8,
            description="⟦music.time_estimate_length_composition_lm_model⟧",
        )
        # 1.7B: 31-38 s contro i 51-59 s del 4B su 30 s di musica
        draft_lm_model: str = Field(title="⟦music.language_model_draft⟧", 
            default="acestep-5Hz-lm-1.7B-Q8_0.gguf",
            description="⟦music.file_language_model_draft_variant_empty⟧",
        )
        draft_lm_cost: float = Field(title="⟦music.estimate_cost_draft_model⟧", 
            default=0.5,
            description="⟦music.time_estimate_length_composition_lm_model_2⟧",
        )
        final_steps: int = Field(title="⟦music.steps_final_maximum⟧", 
            default=32,
            description="⟦music.dit_steps_final_maximum_variants_sft⟧",
        )
        default_variant: str = Field(title="⟦music.default_variant⟧", 
            default="alta-plus",
            description="⟦music.variant_used_when_neither_chat_nor⟧",
        )
        redo_variant: str = Field(title="⟦music.variant_rifai_canzone⟧",
            default="veloce",
            description="⟦music.variant_remix_cover_extension_tracks_when⟧",
        )
        guidance_scale: float = Field(title="🧭 Guidance scale", default=1.0, description="⟦music.guidance_scale_synthesis_1_0_cfg⟧")
        dcw: bool = Field(title="⟦music.dcw⟧", default=True, description="⟦music.corrects_small_errors_each_synthesis_step⟧")
        default_duration: int = Field(title="⟦music.default_length⟧", 
            default=60,
            description="⟦music.length_seconds_when_chat_model_does⟧",
        )
        max_duration: int = Field(title="⟦music.maximum_length⟧", 
            default=600,
            description="⟦music.maximum_length_seconds_up_600_limit⟧",
        )
        mp3_bitrate: int = Field(title="⟦music.mp3_bitrate⟧", 
            default=128,
            description="⟦music.mp3_bitrate_kbps_audio_saved_inside⟧",
        )
        poll_interval: float = Field(title="⟦music.check_interval⟧", 
            default=2.0,
            description="⟦music.how_often_seconds_ask_ace_server⟧",
        )
        status_interval: float = Field(title="⟦music.status_line_interval⟧", 
            default=5.0,
            description="⟦music.how_often_seconds_update_status_line⟧",
        )
        timeout: int = Field(title="⟦music.maximum_time⟧", 
            default=1800,
            description="⟦music.maximum_time_seconds_generation_beyond_job⟧",
        )
        time_margin: float = Field(title="⟦music.margin_estimate⟧",
            default=1.5,
            description="⟦music.maximum_time_generation_least_multiple⟧",
        )
        http_timeout: int = Field(title="⟦music.maximum_time_request⟧", 
            default=30,
            description="⟦music.maximum_time_seconds_single_http_request⟧",
        )
        llama_swap_url: str = Field(title="⟦music.llama_swap_address⟧",
            default="@@LLAMA_OWUI@@",
            description="⟦music.llama_swap_address_without_v1_separa⟧",
        )
        llama_swap_api_key: str = Field(title="⟦music.llama_swap_key⟧",
            default="",
            description="⟦music.llama_swap_api_key_empty_one⟧",
        )
        track_model: str = Field(title="⟦music.entry_separates_tracks⟧",
            default="audio-tracks",
            description="⟦music.llama_swap_entry_utility_service_tracks⟧",
        )
        remix_force: float = Field(title="⟦music.remix_strength⟧",
            default=0.3,
            description="⟦music.audio_cover_strength_remix_cover_nofsq⟧",
        )
        cover_force: float = Field(title="⟦music.cover_strength⟧",
            default=0.5,
            description="⟦music.audio_cover_strength_cover_fsq_compression⟧",
        )
        styles: str = Field(title="⟦music.styles⟧",
            default=_DEFAULT_STYLES,
            description="⟦music.styles_ace_step_loras_name_adapter⟧",
        )
        estimate_correction: float = Field(title="⟦music.estimate_correction⟧", 
            default=@@MUSIC_ESTIMATE@@,
            description="⟦music.multiplies_time_estimate_shown_status_1⟧",
        )

    class UserValves(BaseModel):
        # str con "enum" nello schema (non Literal): Open WebUI mostra il menu a tendina, e un valore
        # salvato con un'etichetta vecchia non fa fallire la validazione (si ricade sul predefinito).
        variant: str = Field(title="⟦music.variant_4⟧", 
            default=_ADMIN_DEFAULT,
            description="⟦music.your_variant_order_quality_recommended_if⟧",
            json_schema_extra={"enum": _VARIANT_OPTIONS},
        )
        language_model: str = Field(title="⟦music.language_model⟧", 
            default=_ADMIN_DEFAULT_ITEM,
            description="⟦music.language_model_composes_song_all_variants⟧",
            json_schema_extra={"enum": _LM_OPTIONS},
        )
        draft_language_model: str = Field(title="⟦music.language_model_draft⟧", 
            default=_ADMIN_DEFAULT_ITEM,
            description="⟦music.language_model_draft_variant_recommended⟧",
            json_schema_extra={"enum": _DRAFT_LM_OPTIONS},
        )
        final_steps: str = Field(title="⟦music.steps_final_maximum⟧", 
            default=_DEFAULTS,
            description="⟦music.synthesis_steps_final_maximum_variants_fewer⟧",
            json_schema_extra={"enum": _STEP_OPTIONS},
        )
        style: str = Field(title="⟦music.style_2⟧",
            default=_NO_STYLE,
            description="⟦music.style_songs_ace_step_lora_if⟧",
            json_schema_extra={"enum": _style_options(_DEFAULT_STYLES)},
        )

    def __init__(self):
        self.valves = self.Valves()

    # ------------------------------------------------------------------
    # Metodo esposto al modello della chat
    # ------------------------------------------------------------------
#[[if remix]]
    async def _generate_song(
#[[else]]
    async def generate_song(
#[[end]]
        self,
        caption: str,
        lyrics: str,
        language: str = "it",
        duration: int = 0,
        bpm: int = 0,
        title: str = "",
        variant: str = "",
        keyscale: str = "",
        timesignature: str = "",
        style: str = "",
        __event_emitter__=None,
        __user__=None,
        __request__=None,
        __chat_id__=None,
        __message_id__=None,
        __messages__=None,
    ):
        """Song with sung vocals, played in the chat (~@@SONG_MINUTES@@ min per 60 s). Call once; on error report it, no retry; then one short sentence, no lyrics or links.

        :param caption: English, 3-4 sentences, 40-60 words, only what is heard: genre and era; main instruments and how they are played; rhythm and energy, and how the song grows from verse to chorus; the voice (gender, timbre, delivery); mood; sound of the recording. No lyrics, bpm, key or artist names.
        :param lyrics: Full lyrics in the sung language, sections [Verse 1], [Chorus], [Bridge] split by a blank line, ~4 short lines per 15 s; "[Instrumental]" = no vocals.
        :param language: it, en, fr, es, de or cs.
        :param duration: Seconds 10-600 (0 = from the lyrics).
        :param bpm: Always: 30-300.
        :param title: Short title.
        :param variante: Only if asked for speed or quality, fastest to best: ⟦!music.variants⟧.
        :param keyscale: Always, e.g. "F# minor".
        :param timesignature: Always: "2", "3", "4" or "6".
        :param style: Only if the user names a music style.
        """
        v = self.valves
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
            final_style = " ".join((caption or "").split())
            if not final_style:
                raise MusicError(
                    "⟦music.description_style_caption_missing_sentence⟧"
                )
            text = _clean_text(lyrics)
            final_language = _language_code(language)
            final_title = " ".join((title or "").split())[:120] or "⟦music.song⟧"

            try:
                final_duration = int(float(duration or 0))
            except (TypeError, ValueError):
                final_duration = 0
            max_ = max(10, int(v.max_duration))
            # la durata scritta dall'utente vince; senza durata, stima dal testo, poi il predefinito
            in_message = _duration_in_message(_last_message(__messages__))
            if in_message:
                final_duration = in_message
            elif final_duration <= 0:
                final_duration = _duration_from_text(text) or int(v.default_duration)
            duration_note = (f"⟦music.minutes_requested_but_models_reach_most|mmss=_mmss(final_duration)|mmss2=_mmss(max_)⟧" if final_duration > max_ else "")
            final_duration = max(10, min(final_duration, max_))

            try:
                beats = int(float(bpm or 0))
            except (TypeError, ValueError):
                beats = 0
            if not 30 <= beats <= 300:
                beats = 0

            # Preferenze dell'utente (UserValves, menu a tendina)
            user = _option_key(_user_valve(__user__, "variant"))
            fixed = _variant(user)   # la valvola prima del messaggio
            choice = fixed or _variant(variant) or _variant(v.default_variant) or "veloce"
            valve_style = self._style(_user_valve(__user__, "style"), choice)
            lora_style, style_note = valve_style or self._written_style(style, __messages__, choice), ""
            removed = ""
            if lora_style:
                new, style_note = self._variant_by_style(choice, lora_style)
                if fixed and new != choice and not valve_style:   # la variante della valvola non si cambia per uno stile del messaggio
                    removed = f"⟦music.style_not_used_needs_variant_but|style=lora_style['name']|new=_in_menu(new)|choice=_in_menu(choice)⟧"
                    lora_style, style_note = None, ""
                else:
                    choice = new
            if lora_style:
                if lora_style["words"] and not final_style.lower().startswith(lora_style["words"].lower()):
                    final_style = f"{lora_style['words']}, {final_style}"
            valves = self._from_valves(fixed, valve_style, variant, style, choice)
            file_dit, steps, shift, _, description = _VARIANTS[choice]
            without_lm = choice in _WITHOUT_LM
            if choice in _STEPS_FROM_VALVE:
                user_steps = _option_key(_user_valve(__user__, "final_steps"))
                try:
                    steps = int(user_steps or v.final_steps)
                except (TypeError, ValueError):
                    steps = 0
                # ace-server si ferma a 100 passi; con 0 sceglierebbe lui (50 per le SFT)
                if not 1 <= steps <= 100:
                    steps = 50
            description = description.format(steps=steps)

            asked_key_signature = _key_signature(keyscale)
            asked_time = _time(timesignature)
            notices = [removed] if removed else []  # aggiunti alla prima riga di stato
            if without_lm and not text:
                # Senza modello linguistico nessuno scrive il testo: "[Instrumental]" è la condizione
                # "senza voce" con cui la DiT è stata addestrata.
                text = "[Instrumental]"
                notices.append("⟦music.no_lyrics_instrumental_piece⟧")
            if text == "[Instrumental]":
                final_language = "unknown"  # ace-server lo impone comunque per i brani strumentali

            # Nomi e tipi dei campi come li legge request.cpp di acestep.cpp: bpm e duration numeri,
            # keyscale, timesignature e vocal_language stringhe (un numero in timesignature verrebbe ignorato).
            request = {
                "synth_model": file_dit,
                "caption": final_style,
                "lyrics": text,
                "vocal_language": final_language,
                "duration": final_duration,
                "inference_steps": int(steps),
                "guidance_scale": float(v.guidance_scale),
                "shift": float(shift),
            }
            request.update(self._dcw(shift, not without_lm))
            if lora_style:
                if lora_style["file"]:
                    request["adapter"], request["adapter_scale"] = lora_style["file"], lora_style["force"]
                notices.append(f"⟦music.style_3|style=lora_style['name']⟧" + (f" ({style_note})" if style_note else ""))
            if beats:
                request["bpm"] = beats
            if asked_key_signature:
                request["keyscale"] = asked_key_signature
            if asked_time:
                request["timesignature"] = asked_time

            if without_lm:
                lm_cost = 0.0
                # A /synth bastano stile e durata: i metadati mancanti arrivano alla DiT come "N/A"
                # (pipeline-synth-ops.cpp), quindi non si inventano valori: lo si dice e basta.
                missing = [
                    name
                    for name, value in (("BPM", beats), ("⟦music.key_signature⟧", asked_key_signature), ("tempo", asked_time))
                    if not value
                ]
                if missing:
                    notices.append(f"⟦music.without_synthesis_decides_them|join=', '.join(missing)⟧")
            else:
                file_lm, lm_cost = str(v.lm_model or "").strip(), v.lm_cost
                if choice in _DRAFT_LM and str(v.draft_lm_model or "").strip():
                    file_lm, lm_cost = str(v.draft_lm_model).strip(), v.draft_lm_cost
                user_lm = _option_key(
                    _user_valve(__user__, "draft_language_model" if choice in _DRAFT_LM else "language_model")
                )
                if user_lm in _LM_FILE:
                    file_lm, lm_cost = _LM_FILE[user_lm]
                # Senza "lm_model" ace-server usa il suo predefinito (il primo LM in ordine alfabetico).
                if file_lm:
                    request["lm_model"] = file_lm
                # La descrizione dello stile resta quella scritta dalla chat, non viene riscritta dall'LM.
                # Con testo, bpm, durata, tonalità e tempo tutti presenti l'LM salta del tutto il
                # ragionamento (pipeline-lm.cpp, has_all_metas) e genera subito i codici audio.
                request["use_cot_caption"] = False
            try:
                lm_cost = max(0.0, float(lm_cost))
            except (TypeError, ValueError):
                lm_cost = 1.0
            # stessa condizione di has_all_metas in pipeline-lm.cpp
            complete = bool(text.strip() and beats and final_duration and asked_key_signature and asked_time)
            estimates = _estimate(final_duration, choice, max(0.0, float(v.estimate_correction)), int(steps), lm_cost, complete)

            if _QUEUE.locked():
                await status("⟦music.song_queued_another_generation_running⟧")
            await _QUEUE.acquire()   # si aspetta il turno senza limite
            try:
                async with self._ace_turn(status, "⟦music.song⟧"):
                    start = time.monotonic()
                    await status(f"⟦music.variant|choice=_in_menu(choice)|description=description⟧" + "".join(f" · {notice}" for notice in notices))
                    composed, mp3, phase_times = await self._generate(request, start, status, estimates, without_lm)
            finally:
                _QUEUE.release()

            elapsed = time.monotonic() - start

            def number(key):
                try:
                    return float(composed.get(key) or 0)
                except (TypeError, ValueError):
                    return 0.0

            real_duration = number("duration") or float(final_duration)
            real_bpm = int(number("bpm"))
            key_signature = str(composed.get("keyscale") or "").strip()
            real_language = str(composed.get("vocal_language") or final_language or "").strip()
            real_text = str(composed.get("lyrics") or text or "").strip() or "[Instrumental]"
            instrumental = real_text.lower() == "[instrumental]"

            meta = [f"{_mmss(real_duration)} min"]
            if real_bpm:
                meta.append(f"{real_bpm} BPM")
            if key_signature:
                meta.append(key_signature)
            if real_language and real_language != "unknown" and not instrumental:
                meta.append(f"⟦music.language|language=real_language⟧")

            variant_name = _in_menu(choice) + (f"⟦music.steps|steps=steps⟧" if choice in _STEPS_FROM_VALVE else "")
            if without_lm:
                # Una sola fase: il tempo totale è quello della sintesi.
                foot = (
                    f"⟦music.generated_ace_step_1_5_variant|name=variant_name|mmss=_mmss(elapsed)⟧"
                )
                ready = f"⟦music.song_ready_min_single_phase_synthesis|mmss=_mmss(elapsed)⟧"
            else:
                foot = (
                    f"⟦music.generated_ace_step_1_5_variant_2|name=variant_name|mmss=_mmss(elapsed)|mmss2=_mmss(phase_times['composition'])|mmss3=_mmss(phase_times['synthesis'])⟧"
                )
                ready = (
                    f"⟦music.song_ready_min_composition_synthesis|mmss=_mmss(elapsed)|mmss2=_mmss(phase_times['composition'])|mmss3=_mmss(phase_times['synthesis'])⟧"
                )

            page = _html_page(
                title=final_title,
                meta=" · ".join(meta),
                style=final_style,
                text="⟦music.instrumental_piece_without_lyrics⟧" if instrumental else real_text,
                foot=foot,
                mp3=mp3,
            )

            await status(ready + (f" · {valves}" if valves else "") + (f" · {removed}" if removed else ""), finished=True)
            address = await self._save_audio(__request__, __user__, mp3, "audio/mpeg", _file_name(final_title), __chat_id__, __message_id__)

            # Il modello della chat riceve solo questo riassunto, non l'HTML.
            context = {
                "status": "ok",
                "message": (
                    "Song generated. The audio player with its download button is already visible to the user above this reply. "
                    "Reply with one short sentence in the user\'s language: do not repeat the lyrics and do not create links."
                ),
                "title": final_title,
                "duration_seconds": round(real_duration),
                "bpm": real_bpm or None,
                "key_signature": key_signature or None,
                "language": real_language or None,
                "generation_seconds": round(elapsed),
                "composition_seconds": None if without_lm else round(phase_times["composition"]),
                "synthesis_seconds": round(phase_times["synthesis"]),
                "variant": _in_menu(choice),
                "synthesis_steps": int(steps),
                **({"style": lora_style["name"]} if lora_style else {}),
                **({"duration_note": duration_note} if duration_note else {}),
                **({"valves": f"⟦music.user_choices_they_apply_instead_those|valves=valves or "⟦music.variant_valves⟧"⟧" + (f"; {removed}" if removed else "")} if valves or removed else {}),
                **({"audio_url": address} if address else {}),
            }
            return HTMLResponse(content=page, headers={"Content-Disposition": "inline"}), context

        except MusicError as error:
            message = str(error)
        except asyncio.CancelledError:
            await status("⟦music.song_generation_stopped⟧", finished=True)
            raise
        except Exception as error:  # imprevisto: all'utente un messaggio, non un traceback
            message = f"⟦music.unexpected_error_during_song_generation|type=type(error).__name__|error=error⟧"

        await status(f"⟦music.song_not_generated|message=message⟧", finished=True)
        # La chiave "error" fa segnare la chiamata come fallita a Open WebUI.
        return {
            "error": message,
            "instructions": "Tell the user this message in their language; do not call the tool again on your own.",
        }

#[[if remix]]
    async def redo_song(
#[[else]]
    async def _redo_song(
#[[end]]
        self,
        mode: str,
        caption: str,
        lyrics: str = "",
        audio_url: str = "",
        start: float = 0,
        end: float = 0,
        seconds: int = 0,
        title: str = "",
        variant: str = "",
        style: str = "",
        track: str = "",
        __event_emitter__=None,
        __user__=None,
        __request__=None,
        __chat_id__=None,
        __message_id__=None,
        __metadata__=None,
        __messages__=None,
    ):
        """Rework a song or audio of the chat (as long as a new song). Call once, then one short sentence.

        :param mode: remix (same melody and voice, new style), cover (free), repaint (redo start-end), extend, lego (add a track), extract (isolate a track) or complete (arrange around a stem).
        :param caption: Target style in English, 2-3 sentences: genre, instruments and how they are played, rhythm, voice, mood, sound of the recording.
        :param lyrics: With [Verse]/[Chorus] tags to keep the vocals; "[Instrumental]" = none; empty if unknown.
        :param audio_url: "audio_url" of an earlier song or an audio url of the chat; empty = the latest.
        :param start: repaint: first second.
        :param end: repaint: last second.
        :param seconds: extend: 5-120.
        :param title: Short title.
#[[if remix]]
        :param variante: Only if asked for speed or quality, fastest to best: ⟦!music.variants⟧.
        :param style: Only if the user names a music style.
#[[else]]
        :param variante: As in generate_song.
        :param style: As in generate_song.
#[[end]]
        :param track: lego/extract/complete: vocals, backing_vocals, drums, bass, guitar, keyboard, percussion, strings, synth, fx, brass or woodwinds; complete: e.g. "drums | bass".
        """
        v = self.valves
        final_start = time.monotonic()
        status = self._status(__event_emitter__)
        try:
            final_mode = str(mode or "").strip().lower()
            final_mode = {"rifai": "remix", "reinterpreta": "cover", "ridipingi": "repaint", "prolunga": "extend", "allunga": "extend",
                    "continua": "extend", "outpaint": "extend", "inpaint": "repaint", "aggiungi": "lego", "estrai": "extract",
                    "isola": "extract", "completa": "complete", "arrangia": "complete"}.get(final_mode, final_mode)
            if final_mode not in _REDO_MODES:
                raise MusicError(f"⟦music.unknown_mode_use_remix_cover_repaint|mode=mode⟧")
            ace_tracks = ""
            if final_mode in ("lego", "extract", "complete"):
                parts = [_ACE_SYNONYMS.get(t.strip().lower(), t.strip().lower()) for t in str(track or "").replace(",", "|").split("|") if t.strip()]
                if not parts or (final_mode != "complete" and len(parts) > 1):
                    raise MusicError(f"⟦music.needs_track|mode=final_mode|join=', '.join(_ACE_TRACKS)⟧")
                ace_tracks = " | ".join(p.upper() for p in parts) if final_mode == "complete" and len(parts) > 1 else parts[0]
            final_style = " ".join((caption or "").split())
            if not final_style:
                raise MusicError("⟦music.style_caption_english_missing⟧")
            data, name, audio_note = await self._source_audio(audio_url, __request__, __user__, __chat_id__, __message_id__, __metadata__)
            duration = await _audio_duration(data)
            max_ = max(10, int(v.max_duration))
            if duration and duration > max_ + 1 and final_mode != "repaint":
                raise MusicError(f"⟦music.audio_lasts_min_over_maximum_length|mmss=_mmss(duration)|mmss2=_mmss(max_)⟧")
            user = _option_key(_user_valve(__user__, "variant"))
            fixed = _variant(user)   # la valvola prima del messaggio
            removed = ""
            choice = fixed or _variant(variant) or _variant(v.redo_variant) or "veloce"
            if choice in _WITHOUT_LM or choice in _DRAFT_LM:
                choice = "veloce"  # qui il modello linguistico non serve: lampo e bozza sono la turbo
            valve_style = self._style(_user_valve(__user__, "style"), choice)
            lora_style, style_note = valve_style or self._written_style(style, __messages__, choice), ""
            if lora_style:
                new, style_note = self._variant_by_style(choice, lora_style)
                if fixed and new != choice and not valve_style:
                    removed = f"⟦music.style_not_used_needs_variant_but|style=lora_style['name']|new=_in_menu(new)|choice=_in_menu(choice)⟧"
                    lora_style, style_note = None, ""
                else:
                    choice = new
            if lora_style:
                if lora_style["words"]:
                    final_style = f"{lora_style['words']}, {final_style}"
            if final_mode in ("lego", "extract", "complete") and choice not in ("base", "base-xl"):
                xl = "-xl" in _VARIANTS[choice][0]
                if lora_style and lora_style["family"] in ("2b", "xl"):
                    lora_style, style_note = None, "⟦music.style_removed_add_extract_complete_use⟧"
                choice = "base-xl" if xl else "base"
            valves = self._from_valves(fixed, valve_style, variant, style, choice)
            file_dit, steps, shift, _, _ = _VARIANTS[choice]
            if choice in _STEPS_FROM_VALVE:
                try:
                    steps = int(_option_key(_user_valve(__user__, "final_steps")) or v.final_steps)
                except (TypeError, ValueError):
                    steps = 50
                steps = steps if 1 <= steps <= 100 else 50
            text = _clean_text(lyrics) if str(lyrics or "").strip() else ""
            request = {"synth_model": file_dit, "caption": final_style, "lyrics": text, "inference_steps": int(steps),
                         "guidance_scale": float(v.guidance_scale), "shift": float(shift), "output_format": "mp3",
                         "mp3_bitrate": int(v.mp3_bitrate)}
            request.update(self._dcw(shift, False))
            if text == "[Instrumental]":
                request["vocal_language"] = "unknown"
            if lora_style and lora_style["file"]:
                request["adapter"], request["adapter_scale"] = lora_style["file"], lora_style["force"]
            reference = False
            if final_mode == "remix":
                request["task_type"], request["audio_cover_strength"] = "cover-nofsq", float(v.remix_force)
                reference = True  # ref_audio = src_audio, come consiglia acestep.cpp
                new_duration = duration
            elif final_mode == "cover":
                request["task_type"], request["audio_cover_strength"] = "cover", float(v.cover_force)
                new_duration = duration
            elif final_mode == "repaint":
                a, b = float(start or 0), float(end or 0)
                if b <= a:
                    raise MusicError("⟦music.repaint_needs_start_end_seconds_end⟧")
                request.update(task_type="repaint", repainting_start=max(0.0, a), repainting_end=b)
                new_duration = max(duration, b)
            elif final_mode in ("lego", "extract", "complete"):
                request.update(task_type=final_mode, track=ace_tracks)
                if final_mode == "extract":
                    request["caption"] = final_style or f"{ace_tracks} only"
                new_duration = duration
            else:
                if not duration:
                    raise MusicError("⟦music.i_cannot_read_length_audio_so⟧")
                addition = max(5, min(120, int(float(seconds or 0) or 30)))
                if duration + addition > max_ + 60:
                    addition = max(5, int(max_ + 60 - duration))
                request.update(task_type="repaint", repainting_start=round(duration, 2), repainting_end=round(duration + addition, 2))
                new_duration = duration + addition
            final_title = " ".join((title or "").split())[:120] or f"⟦music.of|mode=final_mode.capitalize()|name=os.path.splitext(name)[0] or "⟦music.song_2⟧"⟧"
            estimate = _estimate(int(new_duration or 60), choice, max(0.0, float(v.estimate_correction)), int(steps), 0.0, True, from_audio=True)[1]

            if _QUEUE.locked():
                await status("⟦music.queued_another_generation_running_waiting⟧")
            await _QUEUE.acquire()   # si aspetta il turno senza limite
            try:
                async with self._ace_turn(status, "⟦music.song⟧"):
                    final_start = time.monotonic()
                    await status(f"⟦music.variant_2|mode=_REDO_MODES[final_mode]|choice=_in_menu(choice)⟧" + (f"⟦music.style_4|style=lora_style['name']⟧" if lora_style else "")
                                + (f" ({style_note})" if style_note else "") + (f" · {removed}" if removed else ""))
                    mp3 = await self._synthesis_with_audio(request, data, name, reference, final_start, estimate, status)
            finally:
                _QUEUE.release()
            elapsed = time.monotonic() - final_start
            real_duration = await _audio_duration(mp3) or new_duration
            detail = {"repaint": f"⟦music.seconds|request=request.get('repainting_start', 0):g|richiesta2=request.get('repainting_end', 0):g⟧",
                         "extend": f" (+{new_duration - duration:.0f} s)"}.get(final_mode, "")
            foot = f"⟦music.ace_step_1_5_variant_min|modes=_REDO_MODES[final_mode]|detail=detail|choice=_in_menu(choice)|mmss=_mmss(elapsed)|name=name⟧"
            page = _html_page(title=final_title, meta=f"{_mmss(real_duration)} min · {final_mode}", style=final_style,
                                  text=text or "⟦music.lyrics_not_given⟧", foot=foot, mp3=mp3)
            await status(f"⟦music.ready_min|mode=final_mode.capitalize()|mmss=_mmss(elapsed)⟧" + (f" · {valves}" if valves else "")
                        + (f" · {removed}" if removed else ""), finished=True)
            address = await self._save_audio(__request__, __user__, mp3, "audio/mpeg", _file_name(final_title), __chat_id__, __message_id__)
            context = {
                "status": "ok",
                "message": "The player is already visible to the user above this reply. Reply with one short sentence in the user's language, without links.",
                "mode": final_mode, "title": final_title, "duration_seconds": round(real_duration), "variant": _in_menu(choice),
                "generation_seconds": round(elapsed),
                **({"audio_note": audio_note} if audio_note else {}),
                **({"style": lora_style["name"]} if lora_style else {}),
                **({"valves": f"⟦music.user_choices_they_apply_instead_those|valves=valves or "⟦music.variant_valves⟧"⟧" + (f"; {removed}" if removed else "")} if valves or removed else {}),
                **({"audio_url": address} if address else {}),
            }
            return HTMLResponse(content=page, headers={"Content-Disposition": "inline"}), context
        except MusicError as error:
            message = str(error)
        except asyncio.CancelledError:
            await status("⟦music.work_song_stopped⟧", finished=True)
            raise
        except Exception as error:
            message = f"⟦music.unexpected_error|type=type(error).__name__|error=error⟧"
        await status(f"⟦music.song_not_redone|message=message⟧", finished=True)
        return {"error": message, "instructions": "Tell the user this message in their language; do not call the tool again on your own."}

#[[if remix]]
    async def separate_tracks(
#[[else]]
    async def _separate_tracks(
#[[end]]
        self,
        tracks: str = "voice",
        audio_url: str = "",
        __event_emitter__=None,
        __user__=None,
        __request__=None,
        __chat_id__=None,
        __message_id__=None,
        __metadata__=None,
    ):
        """Split a song of the chat into tracks (Demucs, 1-2 min). Call once, then answer briefly.

        :param tracks: "voice" (vocals vs backing, karaoke), "4" (vocals, drums, bass, other), "6" (+ guitar, piano) or "best" (4, slower).
        :param audio_url: As in redo_song.
        """
        v = self.valves
        start = time.monotonic()
        status = self._status(__event_emitter__)
        try:
            track_key = str(tracks or "voice").strip().lower()
            track_key = _TRACK_SYNONYMS.get(track_key, track_key)
            if track_key not in _TRACKS:
                track_key = "voice"
            model, two, description = _TRACKS[track_key]
            data, name, audio_note = await self._source_audio(audio_url, __request__, __user__, __chat_id__, __message_id__, __metadata__)
            duration = await _audio_duration(data)
            base = str(v.llama_swap_url or "").strip().rstrip("/")
            key = str(v.llama_swap_api_key or "").strip() or await self._key_from_open_webui(base)
            entry = str(v.track_model or "audio-tracks").strip()
            root = f"{base}/upstream/{entry}"
            headers = {"Authorization": f"Bearer {key}"} if key else {}
            deadline = start + max(60, int(v.timeout))
            times = aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=max(60, int(v.http_timeout)))
            async with aiohttp.ClientSession(timeout=times, headers=headers) as session, _QueuePlaceholder(session, base, root) as placeholder:
                wait = await placeholder.wait_turn(status, f"⟦music.separazione|description=description⟧")
                start += wait
                deadline += wait
                async def request(method, path, body=None, reading=None):
                    options = {"timeout": aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=reading)} if reading else {}
                    try:
                        async with session.request(method, root + path, json=body, **options) as reply:
                            text = await reply.text()
                            if reply.status >= 400:
                                raise MusicError(f"servizio tracce: HTTP {reply.status} {text[:200]}")
                            return json.loads(text or "{}")
                    except (aiohttp.ClientError, asyncio.TimeoutError) as error:
                        raise MusicError(f"⟦music.llama_swap_unreachable|type=type(error).__name__⟧", final=False) from None

                await status(f"⟦music.separation_starting_service|description=description⟧")
                await request("GET", "/health", reading=600)
                job = await request("POST", "/jobs", {"audio": base64.b64encode(data).decode("ascii"), "name": name, "model": model,
                                                         "two_stems": two, "format": "mp3", "bitrate": int(v.mp3_bitrate)}, reading=300)
                job_id, errors = str(job.get("id") or ""), 0
                if not job_id:
                    raise MusicError("⟦music.track_service_did_not_accept_job⟧")
                startup = time.monotonic()
                try:
                    while True:
                        if time.monotonic() >= deadline:
                            raise MusicError("⟦music.maximum_time_exceeded_during_separation⟧")
                        await asyncio.sleep(max(0.5, float(v.poll_interval)))
                        try:
                            s = await request("GET", f"/jobs/{job_id}", reading=300)
                            errors = 0
                        except MusicError as error:
                            errors += 1
                            if errors >= _MAX_POLLING_ERRORS:
                                raise error
                            continue
                        if s.get("status") == "completed":
                            break
                        if s.get("status") in ("failed", "cancelled"):
                            raise MusicError(f"⟦music.separation_failed|s=(s.get('error') or {}).get('message', s.get('status'))⟧")
                        await status(f"⟦music.separation_min|what=description|phase="⟦music.queued⟧" if s.get('status') == 'queued' else "⟦music.calculation⟧"|time_=_mmss(time.monotonic() - start)⟧")
                except (MusicError, asyncio.CancelledError):
                    try:
                        await asyncio.shield(request("POST", f"/jobs/{job_id}/cancel", {}, reading=5))
                    except Exception:
                        pass
                    raise
            seconds = time.monotonic() - startup
            name_root = os.path.splitext(name)[0] or "canzone"
            final_tracks, addresses = [], {}
            for track in (s.get("result") or {}).get("tracks") or []:
                content = base64.b64decode(track.get("b64") or "")
                file = f"{name_root}-{track['name']}.{track.get('format', 'mp3')}"
                mime = "audio/mpeg" if track.get("format", "mp3") == "mp3" else "audio/wav"
                final_tracks.append((_TRACK_NAMES.get(track["name"], track["name"]), file, mime, content))
                address = await self._save_audio(__request__, __user__, content, mime, file, __chat_id__, __message_id__)
                if address:
                    addresses[track["name"]] = address
            if not final_tracks:
                raise MusicError("⟦music.service_finished_but_returned_no_tracks⟧")
            total = time.monotonic() - start
            page = _track_page(f"⟦music.tracks|root=name_root⟧", f"{description} · {_mmss(duration)} min" if duration else description, final_tracks,
                                    f"⟦music.separated_demucs_min_total|model=model|mmss=_mmss(seconds)|mmss2=_mmss(total)⟧")
            await status(f"⟦music.tracks_separated_min_tracks|mmss=_mmss(total)|tracks=len(final_tracks)⟧", finished=True)
            context = {"status": "ok", "message": "The tracks are already visible to the user with their download buttons. Reply with one short sentence in the user's language, without links.",
                        "tracks": list(addresses) or [t[0] for t in final_tracks], "audio_url_per_track": addresses,
                        "seconds": round(total), **({"audio_note": audio_note} if audio_note else {})}
            return HTMLResponse(content=page, headers={"Content-Disposition": "inline"}), context
        except MusicError as error:
            message = str(error)
        except asyncio.CancelledError:
            await status("⟦music.separation_stopped⟧", finished=True)
            raise
        except Exception as error:
            message = f"⟦music.unexpected_error|type=type(error).__name__|error=error⟧"
        await status(f"⟦music.tracks_not_separated|message=message⟧", finished=True)
        return {"error": message, "instructions": "Tell the user this message in their language; do not call the tool again on your own."}

    # ------------------------------------------------------------------
    # Stili, audio della conversazione, file di Open WebUI
    # ------------------------------------------------------------------
    @staticmethod
    def _status(__event_emitter__):
        async def status(description: str, finished: bool = False):
            if not __event_emitter__:
                return
            try:
                await __event_emitter__({"type": "status", "data": {"description": description, "done": finished, "hidden": False}})
            except Exception:
                pass
        return status

    def _style(self, requested: str, choice: str = ""):
        """Lo stile chiesto (nome esatto, anche senza il gruppo, o parte del nome se un solo nome corrisponde): {"nome", "file", "forza", "famiglia", "parole"}.
        Se il nome esiste per 2B e per XL si prende quello della famiglia della variante scelta."""
        requested = str(requested or "").strip()
        if not requested or requested == _NO_STYLE or requested.lower().startswith("nessuno"):
            return None
        entries = []
        for entry in str(self.valves.styles or "").split(";"):
            if "=" not in entry:
                continue
            name, rest = entry.split("=", 1)
            parts = (rest.split("|") + ["", ""])[:3]
            file, _, force = parts[0].strip().rpartition(":")
            try:
                force = float(force)
            except ValueError:
                file, force = parts[0].strip(), 1.0
            family = parts[1].strip().lower() if file.strip() else "tutte"
            entries.append({"name": name.strip(), "file": file.strip(), "force": force,
                         "family": family if family in ("xl", "2b-base", "xl-base", "tutte") else "2b", "words": parts[2].strip().strip(",").strip()})
        r = requested.lower()
        exact = [s for s in entries if r in (s["name"].lower(), s["name"].split("·")[-1].strip().lower())]
        if not exact:  # parte del nome, senza il gruppo («jazz», «eurobeat», «a cappella»)
            similar = [s for s in entries if r in s["name"].lower()]
            if len({s["name"] for s in similar}) == 1:
                exact = similar
        if not exact:
            return None
        xl = "-xl" in _VARIANTS.get(choice, ("",))[0]
        return next((s for s in exact if s["family"].startswith("xl") == xl), exact[0])

    def _written_style(self, style: str, messages, choice: str):
        """Lo stile passato dal modello di chat, solo se l'utente l'ha scritto; senza messaggi (chiamate dall'API) vale com'è."""
        final_style, text = self._style(style, choice), _last_message(messages).lower()
        if not final_style or not text:
            return final_style
        words = lambda x: {p for p in re.findall(r"[a-zà-ù0-9]{3,}", x.lower()) if p not in "⟦music.genre_style_music⟧".split()}
        name = final_style["name"].split("·")[-1]
        return final_style if (words(style) | words(name)) & words(text) else None

    def _from_valves(self, fixed: str, valve_style, variant: str, style: str, choice: str) -> str:
        """«dalle valvole: variante finale (non lampo), stile Jazz» per la riga finale; "" se le valvole sono predefinite."""
        things = []
        if fixed:
            other = _variant(variant)
            things.append(f"⟦music.variant_3|fixed=_in_menu(fixed)⟧" + (f"⟦music.not|other=_in_menu(other)⟧" if other and other != fixed else "") + (f"⟦music.here|choice=_in_menu(choice)⟧" if choice != fixed else ""))
        if valve_style:
            second_one = self._style(style, choice)
            things.append(f"⟦music.style_3|style=valve_style['name']⟧" + (f"⟦music.not_2|other=second_one['name']⟧" if second_one and second_one["name"] != valve_style["name"] else ""))
        return "⟦music.valves⟧" + ", ".join(things) if things else ""

    @staticmethod
    def _variant_by_style(choice: str, style: dict):
        """Variante della famiglia dello stile (una LoRA del 2B non va sull'XL e viceversa): (variante, nota)."""
        xl = "-xl-" in _VARIANTS[choice][0]
        if style["family"] in ("2b-base", "xl-base"):
            new = "base" if style["family"] == "2b-base" else "base-xl"
            if new == choice:
                return choice, ""
            return new, f"⟦music.variant_instead_style_trained_dit_base|new=_in_menu(new)|choice=_in_menu(choice)⟧"
        if style["family"] == "xl" and not xl:
            new = _TOWARDS_XL.get(choice, "alta")
        elif style["family"] == "2b" and xl:
            new = _TOWARDS_2B.get(choice, "veloce")
        else:
            return choice, ""
        return new, f"⟦music.variant_instead_style_ace_step|new=_in_menu(new)|choice=_in_menu(choice)|style=style['family'].upper()⟧"

    def _dcw(self, shift, composed: bool) -> dict:
        if not self.valves.dcw or float(shift) != 3.0:   # shift 3 = modelli turbo
            return {}
        low, high = _DCW[composed]
        return {"dcw_mode": "double", "dcw_scaler": low, "dcw_high_scaler": high}

    async def _key_from_open_webui(self, base: str) -> str:
        """Chiave della connessione OpenAI di Open WebUI che punta allo stesso llama-swap (come lo strumento Sounds)."""
        try:
            from open_webui.models.config import Config

            values = await Config.get_many("openai.api_base_urls", "openai.api_keys")
            for address, key in zip(values.get("openai.api_base_urls") or [], values.get("openai.api_keys") or []):
                if re.sub(r"/v1$", "", str(address).strip().rstrip("/")) == base:
                    return str(key or "")
        except Exception:
            pass
        return ""

    @staticmethod
    def _owui_user(__user__):
        from open_webui.models.users import UserModel

        if not __user__:
            raise MusicError("⟦music.open_webui_user_not_available⟧")
        return UserModel(**{k: val for k, val in dict(__user__).items() if k != "valves"})  # come lo strumento Images

    async def _save_audio(self, request, __user__, data: bytes, mime: str, name: str, chat_id, message_id) -> str:
        """Salva l'audio come file di Open WebUI legato al messaggio (tabella dei file della chat, senza allegato visibile).
        Restituisce l'indirizzo "/api/v1/files/<id>/content", o "" se non si può (chat temporanea, errore)."""
        try:
            from open_webui.routers.images import upload_image
            from open_webui.utils.chat_id import is_saved_chat_id

            if request is None or not message_id or not is_saved_chat_id(chat_id):
                return ""
            root = os.path.splitext(name)[0] or "audio"
            _, file = await upload_image(request, data, mime, {"chat_id": chat_id, "message_id": message_id, "name": name},
                                         self._owui_user(__user__), name=root)
            return str(file.get("url") or "")
        except Exception:
            return ""

    async def _read_file(self, id_file: str, __user__):
        """(byte, nome, mime) di un file di Open WebUI, se l'utente può leggerlo e se è audio; None altrimenti."""
        from open_webui.models.files import Files
        from open_webui.storage.provider import Storage

        file = await Files.get_file_by_id(id_file)
        if not file:
            return None
        user = self._owui_user(__user__)
        if file.user_id != user.id and getattr(user, "role", "") != "admin":
            return None
        meta = file.meta or {}
        name = str(meta.get("name") or file.filename or "audio")
        mime = str(meta.get("content_type") or "")
        if not (mime.startswith("audio/") or mime == "video/webm" or name.lower().endswith(_AUDIO_EXTENSIONS)):
            return None
        path = await asyncio.to_thread(Storage.get_file, file.path)
        return await asyncio.to_thread(lambda: open(path, "rb").read()), name, mime

    async def _source_audio(self, audio_url, request, __user__, chat_id, message_id, metadata):
        """(byte, nome, nota). Prima l'indirizzo indicato dalla chat ("/api/v1/files/<id>/content" o id), poi l'audio più
        recente della conversazione: allegati dei messaggi e file prodotti dagli strumenti (tabella dei file della chat)."""
        given = str(audio_url or "").strip()
        note = ""
        if given:
            found = re.search(r"files/([A-Za-z0-9_-]+)", given) or re.fullmatch(r"([A-Za-z0-9_-]{8,})", given)
            if found:
                was_read = await self._read_file(found.group(1), __user__)
                if was_read:
                    return was_read[0], was_read[1], ""
            note = "the given audio_url could not be read: used the latest audio of the conversation instead"
        try:
            from open_webui.models.chats import Chats
            from open_webui.utils.chat_id import is_saved_chat_id
            from open_webui.utils.misc import get_message_list

            if is_saved_chat_id(chat_id):
                map_ = await Chats.get_messages_map_by_chat_id(chat_id) or {}
                messages = []
                for final_message_id in (message_id, (metadata or {}).get("user_message_id")):
                    messages = get_message_list(map_, final_message_id) if final_message_id and final_message_id in map_ else []
                    if messages:
                        break
                for message in reversed(messages):
                    candidates = []
                    for f in message.get("files") or []:
                        candidates.append(str(f.get("id") or (f.get("file") or {}).get("id") or ""))
                    try:
                        for cf in await Chats.get_chat_files_by_chat_id_and_message_id(chat_id, message.get("id")):
                            candidates.append(cf.file_id)
                    except Exception:
                        pass
                    for id_file in reversed([c for c in candidates if c]):
                        was_read = await self._read_file(id_file, __user__)
                        if was_read:
                            return was_read[0], was_read[1], note
        except MusicError:
            raise
        except Exception:
            pass
        raise MusicError("⟦music.i_find_no_audio_conversation_generate⟧")

    @contextlib.asynccontextmanager
    async def _ace_turn(self, status, title: str):
        """ace-server non passa da llama-swap: prende il turno nella coda unica con /queue/turn/ace-server (senza la coda: niente)."""
        v = self.valves
        base = re.sub(r"/v1$", "", str(v.llama_swap_url or "").strip().rstrip("/"))
        key = str(v.llama_swap_api_key or "").strip() or await self._key_from_open_webui(base)
        async with aiohttp.ClientSession(headers={"Authorization": f"Bearer {key}"} if key else {}) as session, \
                _QueuePlaceholder(session, base, f"{base}/queue/turn/ace-server", "") as placeholder:
            await placeholder.wait_turn(status, title)
            yield

    async def _synthesis_with_audio(self, request: dict, data: bytes, name: str, reference: bool, start: float, estimate: float, status) -> bytes:
        """POST /synth multipart (request + audio [+ ref_audio]), attesa, MP3 del risultato."""
        v = self.valves
        deadline = self._deadline(start, estimate)
        times = aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=max(5, int(v.http_timeout)))
        base = v.ace_server_url.strip().rstrip("/")
        async with aiohttp.ClientSession(timeout=times) as session:
            await self._check_models(session, "", request.get("synth_model", ""))
            module = aiohttp.FormData()
            module.add_field("request", json.dumps(request), content_type="application/json")
            module.add_field("audio", data, filename=name or "audio.mp3", content_type="application/octet-stream")
            if reference:
                module.add_field("ref_audio", data, filename=name or "audio.mp3", content_type="application/octet-stream")
            try:
                async with session.post(base + "/synth", data=module, timeout=aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=300)) as reply:
                    body = await reply.read()
                    if reply.status >= 400:
                        try:
                            detail = str(json.loads(body).get("error") or "")
                        except Exception:
                            detail = body[:200].decode("utf-8", "replace")
                        raise MusicError(f"⟦music.ace_server_refused_synth_request_http|reply=reply.status|detail=detail⟧")
                    id_synth = str(json.loads(body)["id"])
            except MusicError:
                raise
            except (aiohttp.ClientError, asyncio.TimeoutError, OSError, ValueError, KeyError) as error:
                raise MusicError(f"⟦music.i_cannot_send_audio_ace_server|type=type(error).__name__⟧", final=False) from None
            await self._wait(session, id_synth, "⟦music.audio_synthesis⟧", estimate, start, deadline, status)
            kind, body = await self._ask(session, "GET", "/job", params={"id": id_synth, "result": "1"}, reading=120)
            return _extract_audio(body, kind)

    # ------------------------------------------------------------------
    # Dialogo con ace-server (i metodi con "_" non sono visibili al modello)
    # ------------------------------------------------------------------
    def _deadline(self, start: float, estimate: float, min_: int = 30) -> float:
        """fine del tempo concesso, il più alto fra la valvola timeout e time_margin × stima."""
        v = self.valves
        try:
            dynamic = max(0.0, float(v.time_margin)) * max(0.0, float(estimate))
        except (TypeError, ValueError):
            dynamic = 0.0
        return start + max(min_, int(v.timeout), dynamic)

    async def _generate(self, request: dict, start: float, status, estimates, without_lm: bool = False):
        """Restituisce (composizione, mp3, {"composition": s, "synthesis": s}).

        stime è la coppia di _estimate(). Con senza_lm la "composizione" è la richiesta stessa
        e dura 0: si fa solo la sintesi.
        """
        v = self.valves
        lm_estimate, synth_estimate = estimates
        deadline = self._deadline(start, lm_estimate + synth_estimate)
        times = aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=max(5, int(v.http_timeout)))

        async with aiohttp.ClientSession(timeout=times) as session:
            await self._check_models(session, request.get("lm_model", ""), request.get("synth_model", ""))

            if without_lm:
                # Fase unica: POST /synth senza "audio_codes". ace-server usa l'istruzione "text2music"
                # e un contesto di silenzio (pipeline-synth.cpp, run_text2music): la durata viene da
                # "duration" (senza varrebbe 30 s), i metadati mancanti diventano "N/A".
                composed = dict(request)
                composed["output_format"] = "mp3"
                composed["mp3_bitrate"] = int(v.mp3_bitrate)
                id_synth = await self._start(session, "/synth", composed)
                await self._wait(
                    session, id_synth, "⟦music.song_single_phase_audio_synthesis⟧", synth_estimate, start, deadline, status
                )
                kind, body = await self._ask(
                    session, "GET", "/job", params={"id": id_synth, "result": "1"}, reading=120
                )
                phase_times = {"composition": 0.0, "synthesis": time.monotonic() - start}
                return composed, _extract_audio(body, kind), phase_times

            # Fase 1: il modello linguistico compone metadati e codici audio.
            id_lm = await self._start(session, "/lm", request)
            await self._wait(
                session, id_lm, "⟦music.song_phase_1_2_composition⟧", lm_estimate + synth_estimate, start, deadline, status
            )
            _, body = await self._ask(session, "GET", "/job", params={"id": id_lm, "result": "1"})
            try:
                composed = json.loads(body)[0]
                if not isinstance(composed, dict):
                    raise ValueError
            except (ValueError, IndexError, KeyError, TypeError):
                raise MusicError("⟦music.ace_server_returned_composition_i_cannot⟧") from None
            if not composed.get("audio_codes"):
                raise MusicError("⟦music.ace_server_did_not_produce_audio⟧")

            fine_lm = time.monotonic()
            lm_duration = fine_lm - start
            # Se la composizione è andata più lenta o più veloce del previsto, la sintesi probabilmente
            # farà in parte lo stesso (CPU occupata da altro sì, modello letto dal disco a freddo no):
            # correzione smorzata con la radice. Prova: composizione 122 s su 54 stimati
            # (LM a freddo), sintesi 92 s: con la radice la stima è 95 s, senza sarebbe stata 142.
            if lm_estimate > 0:
                synth_estimate *= min(1.8, max(0.75, (lm_duration / lm_estimate) ** 0.5))

            # Fase 2: sintesi dell'audio e codifica MP3 (lo stile, LoRA della DiT, resta quello chiesto)
            for key in ("adapter", "adapter_scale"):
                if key in request:
                    composed[key] = request[key]
            composed["output_format"] = "mp3"
            composed["mp3_bitrate"] = int(v.mp3_bitrate)
            id_synth = await self._start(session, "/synth", composed)
            await self._wait(
                session, id_synth, "⟦music.song_phase_2_2_audio_synthesis⟧", lm_duration + synth_estimate, start, deadline, status
            )
            kind, body = await self._ask(
                session, "GET", "/job", params={"id": id_synth, "result": "1"}, reading=120
            )
            phase_times = {"composition": lm_duration, "synthesis": time.monotonic() - fine_lm}
            return composed, _extract_audio(body, kind), phase_times

    async def _check_models(self, session, file_lm: str, file_dit: str):
        """Controlla su GET /props che ace-server abbia i file chiesti (li elenca all'avvio).

        Un nome sbagliato in una valvola altrimenti dà solo un job "failed", con il motivo nel log
        di ace-server. Se /props non risponde come previsto si prosegue e decide ace-server.
        """
        try:
            _, body = await self._ask(session, "GET", "/props")
            models = json.loads(body).get("models")
        except MusicError as error:
            if not error.final:
                raise  # ace-server non raggiungibile: inutile proseguire
            return
        except (ValueError, AttributeError):
            return
        if not isinstance(models, dict):
            return
        for key, file, what in (
            ("lm", file_lm, "⟦music.language_model_valves_lm_model_lm⟧"),
            ("dit", file_dit, "⟦music.model_chosen_variant⟧"),
        ):
            present = models.get(key)
            if file and isinstance(present, list) and present and file not in present:
                raise MusicError(
                    f"⟦music.ace_server_does_not_have_file|file=file|what=what|join=', '.join(str(name) for name in present)⟧"
                )

    async def _ask(self, session, method: str, path: str, params=None, data=None, reading=None):
        """Una richiesta HTTP ad ace-server: restituisce (Content-Type, corpo)."""
        base = self.valves.ace_server_url.strip().rstrip("/")
        options = {}
        if reading:
            options["timeout"] = aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=reading)
        try:
            async with session.request(method, base + path, params=params, json=data, **options) as reply:
                body = await reply.read()
                if reply.status >= 400:
                    try:
                        detail = str(json.loads(body).get("error") or "")
                    except Exception:
                        detail = ""
                    detail = detail or body[:200].decode("utf-8", "replace").strip()
                    raise MusicError(
                        f"⟦music.ace_server_refused_request_http|path=path|reply=reply.status|detail=detail⟧"
                    )
                return reply.headers.get("Content-Type", ""), body
        except MusicError:
            raise
        except (aiohttp.ClientError, asyncio.TimeoutError, OSError, ValueError) as error:
            raise MusicError(
                f"⟦music.i_cannot_reach_ace_server_address|base=base|type=type(error).__name__⟧",
                final=False,
            ) from None

    async def _start(self, session, path: str, request: dict) -> str:
        _, body = await self._ask(session, "POST", path, data=request)
        try:
            id_job = str(json.loads(body)["id"])
        except Exception:
            raise MusicError(f"⟦music.ace_server_did_not_start_job|path=path⟧") from None
        return id_job

    async def _cancel(self, session, id_job: str):
        """Chiede ad ace-server di fermare il job, senza insistere."""
        try:
            await self._ask(session, "POST", "/job", params={"id": id_job, "cancel": "1"}, reading=5)
        except Exception:
            pass

    async def _wait(self, session, id_job: str, phase: str, estimate: float, start: float, deadline: float, status):
        """Aspetta la fine del job aggiornando la riga di stato nella chat."""
        v = self.valves
        pause = max(0.5, float(v.poll_interval))
        every = max(2.0, float(v.status_interval))
        next_status = 0.0
        errors = 0
        try:
            while True:
                now = time.monotonic()
                if now >= deadline:
                    raise MusicError(
                        f"⟦music.generation_exceeded_maximum_time_min_was|mmss=_mmss(deadline - start)|phase=phase.split(': ')[-1]⟧"
                    )
                if now >= next_status:
                    elapsed = now - start
                    if estimate <= 0:
                        note = ""
                    elif elapsed <= estimate:
                        note = f"⟦music.total_estimate|mmss=_mmss(estimate)⟧"
                    else:
                        # Oltre la stima: CPU occupata da altro (chat, immagini) o variante più lenta del previsto.
                        note = f"⟦music.longer_than_estimate|mmss=_mmss(estimate)⟧"
                    await status(f"⟦music.min_elapsed|phase=phase|mmss=_mmss(elapsed)|note=note⟧")
                    next_status = now + every
                try:
                    _, body = await self._ask(session, "GET", "/job", params={"id": id_job})
                    condition = str(json.loads(body).get("status") or "")
                    errors = 0
                except MusicError as error:
                    # HTTP 404 = job sparito (ace-server riavviato): inutile insistere.
                    errors += 1
                    if error.final or errors >= _MAX_POLLING_ERRORS:
                        raise
                    condition = ""
                except ValueError:
                    condition = ""
                if condition == "done":
                    return
                if condition == "failed":
                    raise MusicError(
                        f"⟦music.ace_server_reported_error_details_ace|phase=phase.split(', ')[-1]⟧"
                    )
                if condition == "cancelled":
                    raise MusicError("⟦music.generation_was_cancelled_ace_server⟧")
                await asyncio.sleep(pause)
        except (MusicError, asyncio.CancelledError):
            # Tempo scaduto, errore o "Stop" nella chat: non lasciare il job a consumare CPU.
            await self._cancel(session, id_job)
            raise
