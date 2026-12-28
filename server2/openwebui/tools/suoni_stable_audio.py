"""
title: 🔊 Sounds (Stable Audio, Magenta, MOSS, MiDashengLM)
description: Instrumental music, exact loops, sound effects and mixed audio scenes (no singing) from an English prompt: Stable Audio 3 small/medium (sa3.cpp), Magenta RealTime 3, MOSS-SoundEffect v2 and MiDashengLM-Gen (audio.cpp), all via llama-swap, played in the chat.
version: 0.6.1
"""




# Tool per Open WebUI (scritto per la 0.13.4, chiamata degli strumenti "Native").
# Preferenze dell'utente come menu a tendina
# (formato, passi, coda); la stella segna le scelte consigliate, il testo prima di "·" è il valore.
#
# Richiesta segnaposto (_Segnaposto) per tutta la durata del lavoro: llama-swap non chiude
# il modello finché il lavoro non è finito e le richieste che lo chiuderebbero (un altro modello, una chat che
# non ci sta in memoria) aspettano in coda; la riga di stato dice "in coda" finché tocca a un altro lavoro.
#
# L'audio di audio.cpp (Magenta, MOSS, MiDashengLM) esce molto più basso di Stable Audio (picchi fra
# -23 e -2 dB, Stable Audio -0,3): si alza il volume fino a un picco di -1 dB, senza comprimere, se il picco è sotto -3 dB.
# Modelli scelti con il parametro "model" (solo se l'utente
# ne nomina uno) o con due menu a tendina personali (modello per la musica, modello per gli effetti):
#   musica:  small = Stable Audio 3 small (il più rapido) · medium = Stable Audio 3 medium (1,5B, più ricco) ·
#            magenta = Magenta RealTime 3 (Google DeepMind, 48 kHz stereo; niente loop esatti)
#   effetti: small = Stable Audio 3 small sfx · moss = MOSS-SoundEffect v2 (48 kHz mono, fino a 30 s)
#   tipo "scena": MiDashengLM-Gen, una scena che mescola una breve frase parlata in inglese, musica, effetti e ambiente
#   (16 kHz mono, fino a 30 s).
# I modelli di audio.cpp (audiocpp_server, una voce di llama-swap per modello) rispondono in modo sincrono a
# POST /v1/tasks/run {"model": <id>, "request": {"text": ..., "options": {...}}}: niente avanzamento a passi, quindi la
# riga di stato mostra il tempo trascorso e la stima; "Stop" o tempo scaduto fanno chiudere il processo a llama-swap.
#
# Nota sull'intestazione: la riga "requirements" manca di proposito. aiohttp,
# pydantic e fastapi sono già nell'immagine di Open WebUI, e ogni pacchetto
# elencato lì fa partire un "pip install" a ogni caricamento del tool.
#
# Flusso di sa3-server (sa3.cpp, commit 2af7f67), visto attraverso llama-swap,
# che avvia un processo per variante (/upstream/<voce>/...):
#   1. GET  /health          -> llama-swap avvia sa3-server se serve; {"model": "small-music", "loaded": false, ...}
#   2. POST /load            -> legge e controlla i file del modello (solo se "loaded" è false)
#   3. POST /generate        -> {"success": true, "session_id": "...", "seed": N} subito
#      POST /generate/loop   -> lo stesso, con "bpm" e "bars": loop di lunghezza esatta
#   4. GET  /poll_status/<session_id> -> {"status": "queued" | "generating" | "encoding" | "decoding" |
#      "finalizing" | "completed" | "failed", "progress": 0..100, "step", "total_steps"};
#      con "completed" anche "audio_data" (WAV in base64) e "meta": {"seed": N, ...}
#   sa3-server NON ha un modo per annullare un lavoro: per fermarlo (tempo scaduto, "Stop" nella
#   chat) si chiede a llama-swap di chiudere il processo, POST /api/models/unload/<voce>.
#
# Formato: sa3-server restituisce solo WAV (16 bit, stereo, 44,1 kHz = 176 kB al secondo:
# 5,3 MB per 30 s, 10,6 MB per 60 s, 21,2 MB per 120 s, un terzo in più in base64). L'audio
# resta salvato dentro la chat, quindi qui il WAV viene convertito in MP3 con il programma
# ffmpeg, che fa parte dell'immagine standard di Open WebUI (non di quella "slim").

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

# Una sola generazione alla volta da questo Open WebUI, per tutte e due le varianti:
# musica ed effetti sono due processi sa3-server che llama-swap tiene nello stesso gruppo
# (uno alla volta), quindi una richiesta di effetti a metà di uno strumentale chiuderebbe
# il processo che sta lavorando. Chi aspetta vede "in coda".
_CODA = asyncio.Lock()

# tipo -> variante di sa3-server (--model), valvola con il nome della voce di llama-swap, testi
_TIPI = {
    "strumentale": {"variante": "small-music", "valvola": "modello_strumentale", "nome": "Strumentale",
                    "titolo": "Brano strumentale", "descrizione": "brano strumentale"},
    "effetto": {"variante": "small-sfx", "valvola": "modello_effetti", "nome": "Effetto sonoro",
                "titolo": "Effetto sonoro", "descrizione": "effetto sonoro"},
    "loop": {"variante": "small-music", "valvola": "modello_strumentale", "nome": "Loop",
             "titolo": "Loop", "descrizione": "loop strumentale"},
    "scena": {"variante": "", "valvola": "modello_scena", "nome": "Scena sonora",
              "titolo": "Scena sonora", "descrizione": "scena sonora"},
}  # fmt: skip

# I modelli. "motore": sa3 (sa3-server, lavoro asincrono a passi) o acpp (audiocpp_server, risposta sincrona).
# "valvola" = Valve con il nome della voce di llama-swap (per small dipende dal tipo: _TIPI).
# Stime a modello caricato (di riferimento, corrette da correzione_stima): secondi fissi + secondi per secondo di audio;
# per sa3 la parte variabile è a 8 passi e cresce con i passi.
_MOTORI = {
    "small": {"motore": "sa3", "nome": "Stable Audio 3 small", "tipi": ("strumentale", "loop", "effetto"),
              "massimo": 120, "stima": None},
    "medium": {"motore": "sa3", "variante": "medium", "valvola": "modello_medium", "nome": "Stable Audio 3 medium",
               "tipi": ("strumentale", "loop"), "massimo": 120, "stima": (1.5, 0.95)},
    "magenta": {"motore": "acpp", "id": "magenta", "valvola": "modello_magenta", "nome": "Magenta RealTime 3",
                "tipi": ("strumentale",), "massimo": 120, "stima": (5.0, 3.4)},
    "moss": {"motore": "acpp", "id": "moss", "valvola": "modello_moss", "nome": "MOSS-SoundEffect v2 (veloce, 10 passi)",
             "tipi": ("effetto",), "massimo": 30, "stima": (10.0, 19.5), "passi": 10},
    "moss-media": {"motore": "acpp", "id": "moss", "valvola": "modello_moss", "nome": "MOSS-SoundEffect v2 (media, 25 passi)",
                   "tipi": ("effetto",), "massimo": 30, "stima": (10.0, 19.5), "passi": 25},
    "moss-alta": {"motore": "acpp", "id": "moss", "valvola": "modello_moss", "nome": "MOSS-SoundEffect v2 (alta, 50 passi)",
                  "tipi": ("effetto",), "massimo": 30, "stima": (10.0, 19.5), "passi": 50},
    "midasheng": {"motore": "acpp", "id": "midasheng", "valvola": "modello_scena", "nome": "MiDashengLM-Gen",
                  "tipi": ("scena",), "massimo": 30, "stima": (8.0, 4.9)},
}  # fmt: skip
_SINONIMI_MODELLO = {
    "stable audio": "small", "stable-audio": "small", "sa3": "small", "small-music": "small", "small-sfx": "small",
    "stable audio medium": "medium", "sa3 medium": "medium", "stable-audio-medium": "medium",
    "magenta realtime": "magenta", "magenta rt": "magenta", "magenta-rt2": "magenta", "magenta realtime 2": "magenta", "magenta-rt3": "magenta", "magenta realtime 3": "magenta",
    "moss-soundeffect": "moss", "moss soundeffect": "moss", "moss-sfx": "moss", "moss veloce": "moss", "moss-veloce": "moss",
    "moss fast": "moss", "moss media": "moss-media", "moss normale": "moss-media", "moss medium": "moss-media",
    "moss-medium": "moss-media", "moss alta": "moss-alta", "moss high": "moss-alta", "moss-high": "moss-alta",
    "moss alta qualità": "moss-alta", "moss hq": "moss-alta", "moss-hq": "moss-alta", "moss best": "moss-alta",
    "midashenglm": "midasheng", "midashenglm-gen": "midasheng", "dasheng": "midasheng",
}  # fmt: skip

# Nomi italiani degli stati di /poll_status
_FASI = {
    "queued": "in coda su sa3-server",
    "generating": "generazione",
    "encoding": "codifica dell'audio di partenza",
    "decoding": "decodifica dell'audio",
    "finalizing": "rifinitura",
}

# Altri nomi che il modello della chat potrebbe usare per "tipo"
_SINONIMI_TIPO = {
    "musica": "strumentale", "music": "strumentale", "instrumental": "strumentale", "brano": "strumentale", "base": "strumentale",
    "effetti": "effetto", "effect": "effetto", "sfx": "effetto", "sound effect": "effetto", "ambiente": "effetto", "ambience": "effetto",
    "loops": "loop", "giro": "loop",
    "scene": "scena", "scena sonora": "scena", "soundscape": "scena", "audio scene": "scena", "mix": "scena",
}  # fmt: skip

# Battute accettate da /generate/loop (valid_loop_bars in tools/sa3-server.cpp)
_BATTUTE = (4, 8, 16, 32)

# Menu a tendina delle preferenze dell'utente (UserValves). Tempi di riferimento a 8 passi;
# il tempo cresce in proporzione ai passi.
_PREDEFINITO = "predefinito (scelto dall'amministratore)"
_PREDEFINITI = "predefiniti (scelti dall'amministratore)"
_OPZIONI_FORMATO = [
    _PREDEFINITO,
    "⭐ mp3 · leggero, va bene per tutto",
    "wav · senza perdita, solo per i suoni brevi (gli altri restano MP3)",
]
_OPZIONI_PASSI = [
    _PREDEFINITI,
    "4 · metà tempo, qualità da ascoltare",
    "6",
    "⭐ 8 · quelli per cui il modello è distillato · 30 s di musica in ~3 s",
    "12",
    "16 · tempo doppio, non è detto che suoni meglio",
    "24",
    "32 · tempo quadruplo",
]
_OPZIONI_MUSICA = [
    _PREDEFINITO,
    "⭐ small · Stable Audio 3 small: il più rapido, 30 s in circa 3 s",
    "medium · Stable Audio 3 medium: più ricco e vario, 30 s in circa 10 s",
    "magenta · Magenta RealTime 3 (Google): 48 kHz stereo, buono per groove e strumenti acustici, 30 s in circa 1:20; niente loop esatti",
]
_OPZIONI_EFFETTI = [
    _PREDEFINITO,
    "⭐ small · Stable Audio 3 small sfx: rapido, 5 s in circa 2 s",
    "moss · MOSS-SoundEffect v2 veloce (10 passi): effetti più precisi e puliti, 48 kHz, fino a 30 s, circa 1 min 30 s",
    "moss-media · MOSS-SoundEffect v2 a 25 passi: più dettaglio, circa 3 min 30 s",
    "moss-alta · MOSS-SoundEffect v2 a 50 passi: il più curato, circa 7 min",
]
_OPZIONI_CODA = [
    _PREDEFINITO,
    "⭐ 0 · finale chiuso",
    "2",
    "4",
    "6 · come sa3-server di serie: il brano continua oltre la fine, più calcolo",
]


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
# /generate/loop genera su una tela più lunga di questi secondi e poi taglia (SA3_LOOP_PAD_SECONDS)
_MARGINE_LOOP = 2.0
# La decodifica finale costa circa come due passi di generazione (docs/BENCHMARKS.md di sa3.cpp,
# small-music, 30 s, 8 thread: 1,64 s a passo, 3,27 s di decodifica). Serve solo per la stima.
_PASSI_DECODIFICA = 2.0
# Errori di rete consecutivi tollerati mentre si interroga lo stato del lavoro.
_MAX_ERRORI_POLLING = 5

# Rapporto fra il tempo di generazione misurato e quello della formula, per variante: dopo la
# prima generazione la stima iniziale si corregge da sola (resta in memoria finché Open WebUI
# non viene riavviato o il tool ricaricato).
_MISURATO = {}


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


class ErroreSuoni(Exception):
    """Errore con un messaggio già pronto per l'utente (in italiano)."""

    def __init__(self, messaggio: str, definitivo: bool = True, http: int = 0, dettaglio: str = ""):
        super().__init__(messaggio)
        # definitivo=False: errore di rete passeggero, durante l'attesa si riprova
        self.definitivo = definitivo
        self.http = http  # codice HTTP della risposta, 0 se non c'è stata risposta
        self.dettaglio = dettaglio  # testo dell'errore così come l'ha scritto il server


def _durata(secondi: float) -> str:
    """'45 s', '1:05', '12:30'."""
    secondi = max(0, int(round(secondi)))
    if secondi < 60:
        return f"{secondi} s"
    return f"{secondi // 60}:{secondi % 60:02d}"


def _numero(valore, predefinito: float = 0.0) -> float:
    """I modelli della chat mandano i numeri anche come testo ("30", "30.0") o null."""
    try:
        numero = float(valore)
    except (TypeError, ValueError):
        return predefinito
    return numero if numero == numero and abs(numero) != float("inf") else predefinito


def _seme(seed) -> int:
    """Seed non negativo da ripetere, oppure -1 (casuale, lo sceglie sa3-server)."""
    if isinstance(seed, bool) or seed is None:
        return -1
    try:
        seme = int(seed) if isinstance(seed, int) else int(float(str(seed).strip()))
    except (TypeError, ValueError, OverflowError):
        return -1
    return seme if 0 <= seme < 2**63 else -1


def _nome_file(titolo: str, estensione: str) -> str:
    base = unicodedata.normalize("NFKD", titolo or "").encode("ascii", "ignore").decode()
    base = re.sub(r"[^A-Za-z0-9]+", "-", base).strip("-").lower()[:60]
    return (base or "suono") + "." + estensione


def _con_bpm(prompt: str, bpm: int) -> str:
    """Stable Audio legge il tempo dal prompt ("... 124 BPM"): lo si aggiunge se manca."""
    if bpm and not re.search(r"\d\s*bpm", prompt, re.IGNORECASE):
        return f"{prompt.rstrip(' .,;')}, {bpm} BPM"
    return prompt


def _stima_base(v, tela: float, passi: int, stima=None) -> float:
    """Secondi di calcolo previsti a modello già caricato, senza la correzione imparata.

    Formula lineare: una parte fissa (lettura del prompt, avvio e chiusura del lavoro) più un
    tanto per ogni secondo di "tela" (durata richiesta + coda), in proporzione ai passi.
    Valori predefiniti di riferimento: su questo server li riduce la valvola correzione_stima.
    """
    correzione = max(0.0, float(v.correzione_stima))
    if correzione <= 0:
        return 0.0
    if stima:  # (secondi fissi, secondi per secondo di audio) misurati per quel modello; sa3 a 8 passi
        fissa, per_secondo = stima
        return (fissa + per_secondo * (max(1, passi) / 8.0 if passi else 1.0) * tela) * correzione
    al_secondo = max(0.0, float(v.stima_per_secondo)) * max(1, passi) / 8.0
    return (max(0.0, float(v.stima_fissa)) + al_secondo * tela) * correzione


def _wav_da_audiocpp(risposta) -> bytes:
    """Il WAV dalla risposta di POST /v1/tasks/run: base64 in result.audio (o audio / audio_base64, anche come data URI)."""
    candidati = []
    if isinstance(risposta, dict):
        risultato = risposta.get("result") if isinstance(risposta.get("result"), dict) else {}
        for d in (risultato, risposta):
            for k in ("audio", "audio_base64", "wav", "audio_data"):
                if isinstance(d.get(k), str):
                    candidati.append(d[k])
        for evento in reversed(risposta.get("events") or []):
            if isinstance(evento, dict) and isinstance(evento.get("audio"), str):
                candidati.append(evento["audio"])
    for testo in candidati:
        if testo.startswith("data:"):
            testo = testo.split(",", 1)[-1]
        try:
            dati = base64.b64decode(testo, validate=False)
        except ValueError:
            continue
        if dati[:4] == b"RIFF":
            return dati
    return b""


_TAG_SCENA = ("caption", "asr", "speech", "music", "sfx", "env")


def _prompt_scena(testo: str) -> str:
    """Prompt di MiDashengLM-Gen: tutti e sei i tag nell'ordine del modello, <|unknown|> per quelli che mancano.
    Il testo senza tag diventa la descrizione generale (<|caption|>)."""
    parti = re.split(r"<\|\s*(caption|asr|speech|music|sfx|env|unknown)\s*\|>", testo, flags=re.IGNORECASE)
    campi = {"caption": parti[0].strip()} if parti[0].strip() else {}
    for i in range(1, len(parti) - 1, 2):
        etichetta, valore = parti[i].lower(), parti[i + 1].strip()
        if etichetta != "unknown" and valore:
            campi[etichetta] = (campi.get(etichetta, "") + " " + valore).strip()
    return " ".join(f"<|{t}|> {campi.get(t) or '<|unknown|>'}" for t in _TAG_SCENA)


def _leggi_wav(wav: bytes):
    """(secondi, frequenza, canali, bit) di un WAV PCM; ErroreSuoni se non lo è."""
    try:
        with wave.open(io.BytesIO(wav), "rb") as onda:
            campioni, frequenza = onda.getnframes(), onda.getframerate()
            canali, bit = onda.getnchannels(), onda.getsampwidth() * 8
        if campioni <= 0 or frequenza <= 0:
            raise ValueError
    except (wave.Error, EOFError, ValueError):
        raise ErroreSuoni("sa3-server ha finito il lavoro, ma l'audio restituito non è un file WAV valido.") from None
    return campioni / frequenza, frequenza, canali, bit


def _alza_volume(wav: bytes, picco_db: float = -1.0, soglia_db: float = -3.0) -> bytes:
    """WAV PCM 16 bit con il picco portato a picco_db (solo guadagno, nessuna compressione), se oggi è sotto soglia_db.
    Qualsiasi altro formato, o un WAV che non si legge, torna com'era."""
    try:
        with wave.open(io.BytesIO(wav), "rb") as onda:
            parametri = onda.getparams()
            dati = onda.readframes(onda.getnframes())
        if parametri.sampwidth != 2 or not dati:
            return wav
        import array, sys
        campioni = array.array("h", dati)
        if sys.byteorder != "little":
            campioni.byteswap()
        picco = max(max(campioni), -min(campioni))
        if picco <= 0 or picco >= 32767 * 10 ** (soglia_db / 20):
            return wav
        fattore = 32767 * 10 ** (picco_db / 20) / picco
        try:
            import numpy
            alzati = (numpy.frombuffer(campioni.tobytes(), dtype="<i2").astype(numpy.float32) * fattore)
            nuovi = numpy.clip(numpy.rint(alzati), -32768, 32767).astype("<i2").tobytes()
        except ImportError:
            alzati = array.array("h", (max(-32768, min(32767, round(c * fattore))) for c in campioni))
            if sys.byteorder != "little":
                alzati.byteswap()
            nuovi = alzati.tobytes()
        uscita = io.BytesIO()
        with wave.open(uscita, "wb") as onda:
            onda.setparams(parametri)
            onda.writeframes(nuovi)
        return uscita.getvalue()
    except Exception:
        return wav


async def _in_mp3(wav: bytes, kbps: int) -> bytes:
    """Converte il WAV in MP3 con ffmpeg. File temporanei invece delle pipe: così ffmpeg può
    tornare indietro a scrivere l'intestazione con la durata esatta."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise ErroreSuoni("ffmpeg non è installato")
    with tempfile.TemporaryDirectory(prefix="suoni-sa3-") as cartella:
        ingresso, uscita = os.path.join(cartella, "ingresso.wav"), os.path.join(cartella, "uscita.mp3")

        def scrivi():
            with open(ingresso, "wb") as file:
                file.write(wav)

        def leggi():
            with open(uscita, "rb") as file:
                return file.read()

        await asyncio.to_thread(scrivi)
        processo = await asyncio.create_subprocess_exec(
            ffmpeg, "-hide_banner", "-loglevel", "error", "-nostdin", "-y", "-i", ingresso,
            "-vn", "-codec:a", "libmp3lame", "-b:a", f"{int(kbps)}k", uscita,
            stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.PIPE,
        )  # fmt: skip
        try:
            _, errori = await asyncio.wait_for(processo.communicate(), timeout=180)
        except (asyncio.TimeoutError, asyncio.CancelledError):
            try:
                processo.kill()
            except ProcessLookupError:
                pass
            raise
        if processo.returncode != 0:
            raise ErroreSuoni(f"ffmpeg è uscito con errore {processo.returncode}: {errori.decode('utf-8', 'replace').strip()[-200:]}")
        mp3 = await asyncio.to_thread(leggi)
    # Un MP3 comincia con un tag ID3 oppure con il sync di un frame MPEG.
    if len(mp3) < 256 or not (mp3[:3] == b"ID3" or (mp3[0] == 0xFF and (mp3[1] & 0xE0) == 0xE0)):
        raise ErroreSuoni("ffmpeg non ha prodotto un MP3 valido")
    return mp3


_PAGINA = """<!DOCTYPE html>
<html lang="it">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITOLO__</title>
<style>
  :root {
    color-scheme: light dark;
    --sfondo: #f6f4f1; --bordo: #dcd7cf; --testo: #1f1d1a; --tenue: #6b655c;
    --accento: #8a4b2f; --riquadro: #ffffff;
  }
  @media (prefers-color-scheme: dark) {
    :root {
      --sfondo: #23211f; --bordo: #3d3935; --testo: #f1ede7; --tenue: #a9a197;
      --accento: #e5a47f; --riquadro: #2c2a27;
    }
  }
  * { box-sizing: border-box; }
  html, body { margin: 0; padding: 0; background: transparent; }
  body { font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; color: var(--testo); }
  .scheda {
    background: var(--sfondo); border: 1px solid var(--bordo); border-radius: 14px;
    padding: 16px 18px; line-height: 1.45;
  }
  h1 { font-size: 1.1rem; margin: 0 0 2px; overflow-wrap: anywhere; }
  .meta { font-size: 0.82rem; color: var(--tenue); margin: 0 0 12px; }
  audio { width: 100%; display: block; }
  .azioni { margin: 10px 0 4px; font-size: 0.9rem; }
  .azioni a { color: var(--accento); font-weight: 600; text-decoration: none; }
  .azioni a:hover { text-decoration: underline; }
  .avviso { display: none; font-size: 0.85rem; color: var(--accento); margin: 8px 0 0; }
  .nota { font-size: 0.85rem; color: var(--accento); margin: 8px 0 0; }
  h2 { font-size: 0.78rem; text-transform: uppercase; letter-spacing: 0.06em; color: var(--tenue); margin: 14px 0 4px; }
  .prompt { font-size: 0.92rem; margin: 0; overflow-wrap: anywhere; }
  .piede { font-size: 0.78rem; color: var(--tenue); margin: 12px 0 0; }
</style>
</head>
<body>
<div class="scheda">
  <h1>__TITOLO__</h1>
  <p class="meta">__META__</p>
  <audio id="player" controls__RIPETI__ preload="metadata" src="data:__MIME__;base64,__AUDIO__"></audio>
  <p class="azioni"><a id="scarica" href="#" download="__FILE__">__SCARICA__</a> <span class="meta">(__PESO__)</span></p>
  <p class="avviso" id="avviso">Il browser non riesce a riprodurre l'audio qui dentro: usa "__SCARICA__".</p>
  __NOTA__
  <h2>Prompt</h2>
  <p class="prompt">__PROMPT__</p>
  <p class="piede">__PIEDE__</p>
</div>
<script>
  (function () {
    // Questa pagina vive in un iframe in sandbox senza "allow-same-origin": niente accesso alla
    // pagina di Open WebUI né richieste alle sue API, quindi l'audio sta tutto qui dentro (data URL).
    var player = document.getElementById('player');
    var scarica = document.getElementById('scarica');
    var datiUrl = player.getAttribute('src');
    var blobUrl = null;
    // Il link di download usa un Blob: i data URL lunghi non sempre si scaricano.
    try {
      var binario = atob(datiUrl.slice(datiUrl.indexOf(',') + 1));
      var byte = new Uint8Array(binario.length);
      for (var i = 0; i < binario.length; i++) byte[i] = binario.charCodeAt(i);
      blobUrl = URL.createObjectURL(new Blob([byte], { type: '__MIME__' }));
      scarica.href = blobUrl;
    } catch (e) {
      scarica.href = datiUrl;
    }
    // Se il data URL non suona, si riprova una volta con il Blob.
    var riprovato = false;
    player.addEventListener('error', function () {
      if (!riprovato && blobUrl) {
        riprovato = true;
        player.src = blobUrl;
        player.load();
      } else {
        document.getElementById('avviso').style.display = 'block';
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


def _pagina_html(titolo: str, meta: str, prompt: str, piede: str, nota: str, audio: bytes, formato: str, ripeti: bool) -> str:
    peso = f"{len(audio) / 1048576:.1f} MB".replace(".", ",")
    parti = {
        "__TITOLO__": html.escape(titolo),
        "__META__": html.escape(meta),
        "__FILE__": html.escape(_nome_file(titolo, formato), quote=True),
        "__SCARICA__": "Scarica l'MP3" if formato == "mp3" else "Scarica il WAV",
        "__MIME__": "audio/mpeg" if formato == "mp3" else "audio/wav",
        "__RIPETI__": " loop" if ripeti else "",
        "__PESO__": peso,
        "__NOTA__": f'<p class="nota">{html.escape(nota)}</p>' if nota else "",
        "__PROMPT__": html.escape(prompt),
        "__PIEDE__": html.escape(piede),
    }
    pagina = _PAGINA
    for segnaposto, valore in parti.items():
        pagina = pagina.replace(segnaposto, valore)
    # Per ultimo l'audio: è la parte grossa e in base64 non può contenere segnaposto.
    return pagina.replace("__AUDIO__", base64.b64encode(audio).decode("ascii"))



# Le prove con prompt in italiano rendevano male (pioggia, porta, musica lo-fi): il modello vuole l'inglese.
_PAROLE_IT = set("il lo la gli le un una uno di del della dei delle che con per nel nella sul sulla tra fra da e è non più come "
                 "pioggia porta musica suono rumore vento mare passi chitarra batteria lenta lento allegra allegro triste "
                 "forte piano bosco città notte sottofondo campane uccelli tuono".split())
_PAROLE_EN = set("the a an of and with in on at for to from rain door music sound noise wind sea steps guitar drums slow "
                 "fast happy sad loud soft forest city night background bells birds thunder".split())


def _sembra_italiano(testo) -> bool:
    parole = [p.strip(".,;:!?'\"()").lower() for p in str(testo or "").replace("'", " ").split()]
    it = sum(p in _PAROLE_IT for p in parole); en = sum(p in _PAROLE_EN for p in parole)
    return it >= 2 and it > en

class Tools:
    class Valves(BaseModel):
        llama_swap_url: str = Field(title="🔌 Indirizzo di llama-swap", 
            default="http://10.0.0.30:8080",
            description="Indirizzo di llama-swap, come lo vede il container di Open WebUI (senza /v1).",
        )
        llama_swap_api_key: str = Field(title="🔑 Chiave di llama-swap", 
            default="",
            description="Chiave API di llama-swap. Vuoto = quella della connessione OpenAI di Open WebUI che ha lo stesso indirizzo.",
        )
        modello_strumentale: str = Field(title="🎹 Voce: Stable Audio small, musica", 
            default="audio-sa3-music",
            description="Voce di llama-swap che avvia sa3-server con --model small-music (strumentali e loop).",
        )
        modello_effetti: str = Field(title="💥 Modello per gli effetti", 
            default="audio-sa3-sfx",
            description="Voce di llama-swap che avvia sa3-server con --model small-sfx (effetti sonori).",
        )
        modello_medium: str = Field(title="🎹 Voce: Stable Audio medium", default="audio-sa3-medium", description="Voce di llama-swap che avvia sa3-server con --model medium.")
        modello_magenta: str = Field(title="🎷 Voce: Magenta RealTime 3", default="audio-magenta-rt3", description="Voce di llama-swap con audiocpp_server e Magenta RealTime 3 (id «magenta»).")
        modello_moss: str = Field(title="💥 Voce: MOSS-SoundEffect", default="audio-moss-sfx", description="Voce di llama-swap con audiocpp_server e MOSS-SoundEffect v2 (id «moss»).")
        modello_scena: str = Field(title="🎬 Voce: MiDashengLM (scene)", default="audio-midasheng", description="Voce di llama-swap con audiocpp_server e MiDashengLM-Gen (id «midasheng»).")
        musica_predefinita: str = Field(title="🎹 Musica: modello predefinito", default="small", description="Modello per la musica quando né la richiesta né l'utente ne scelgono uno: small, medium o magenta.")
        effetti_predefiniti: str = Field(title="💥 Effetti: modello predefinito", default="small", description="Modello per gli effetti quando né la richiesta né l'utente ne scelgono uno: small, moss, moss-media o moss-alta.")
        passi: int = Field(title="👣 Passi", default=8, description="Passi di generazione (steps). 8 è il valore predefinito di sa3-server.")
        coda_secondi: float = Field(title="🔚 Coda in secondi", 
            default=0.0,
            description="Secondi di tela in più oltre la durata chiesta (duration_padding_sec). 0 = il suono si chiude da solo entro la durata; 6 (predefinito di sa3-server) = finale tronco a piena energia, e più calcolo.",
        )
        tieni_modello: bool = Field(title="📌 Tieni il modello in memoria", 
            default=True,
            description="Tiene il modello in RAM fra una generazione e l'altra (keep_models), finché llama-swap non chiude sa3-server. Spento = sa3-server libera e rilegge i file a ogni generazione.",
        )
        durata_strumentale: int = Field(title="🕒 Durata di uno strumentale", default=30, description="Durata in secondi di uno strumentale quando il modello della chat non la indica.")
        durata_effetto: int = Field(title="🕒 Durata di un effetto", default=5, description="Durata in secondi di un effetto quando il modello della chat non la indica.")
        durata_scena: int = Field(title="🕒 Durata di una scena", default=10, description="Durata in secondi di una scena sonora quando il modello della chat non la indica.")
        max_duration: int = Field(title="🕒 Durata massima", 
            default=120,
            description="Durata massima in secondi: le richieste più lunghe vengono accorciate. I modelli small arrivano a 120 s.",
        )
        mp3_bitrate: int = Field(title="💾 Bitrate dell'MP3", 
            default=128,
            description="Bitrate dell'MP3 in kbps (conversione con ffmpeg). L'audio resta salvato dentro la chat: 128 kbps sono circa 1 MB al minuto, il WAV oltre 10. 0 = nessuna conversione, sempre WAV fino a durata_massima_wav.",
        )
        durata_massima_wav: int = Field(title="💾 Durata massima del WAV", 
            default=30,
            description="Fino a questa durata in secondi si può avere il WAV originale (loop, preferenza dell'utente). È anche il tetto di durata quando la conversione in MP3 non è disponibile. 30 s di WAV sono 5,3 MB.",
        )
        poll_interval: float = Field(title="🔁 Intervallo di controllo", default=1.0, description="Ogni quanti secondi chiedere a sa3-server lo stato del lavoro.")
        status_interval: float = Field(title="📣 Intervallo della riga di stato", default=3.0, description="Ogni quanti secondi aggiornare la riga di stato nella chat.")
        timeout: int = Field(title="⏳ Tempo massimo", 
            default=900,
            description="Tempo massimo in secondi per una generazione (avvio compreso); oltre, si chiede a llama-swap di chiudere sa3-server.",
        )
        timeout_caricamento: int = Field(title="⏳ Tempo massimo di caricamento", 
            default=300,
            description="Tempo massimo in secondi per l'avvio di sa3-server e per il caricamento del modello.",
        )
        http_timeout: int = Field(title="⏳ Tempo massimo di una richiesta", default=30, description="Tempo massimo in secondi per una singola richiesta HTTP.")
        stima_fissa: float = Field(title="🧮 Stima: secondi fissi", 
            default=1.5,
            description="Stima dei tempi: secondi fissi per ogni generazione a modello caricato (valore di riferimento, ridotto da correzione_stima).",
        )
        stima_per_secondo: float = Field(title="🧮 Stima: secondi per secondo di audio", 
            default=0.25,
            description="Stima dei tempi: secondi di calcolo per ogni secondo di audio a 8 passi (valore di riferimento, ridotto da correzione_stima). La riga finale di ogni generazione riporta il valore misurato.",
        )
        correzione_stima: float = Field(title="🧮 Correzione della stima", 
            default=0.4,
            description="Moltiplica la stima dei tempi mostrata nello stato (0 = nessuna stima). Dopo la prima generazione la stima si corregge da sola con il tempo misurato.",
        )

    class UserValves(BaseModel):
        # str con "enum" nello schema (non Literal): Open WebUI mostra il menu a tendina, e un valore
        # salvato come "" o "wav" resta valido.
        formato: str = Field(title="📐 Formato", 
            default=_PREDEFINITO,
            description="Formato dell'audio (⭐ = consigliato). I loop fino a 30 s restano comunque WAV, per ripetersi senza stacco.",
            json_schema_extra={"enum": _OPZIONI_FORMATO},
        )
        passi: str = Field(title="👣 Passi", 
            default=_PREDEFINITI,
            description="Passi della generazione: il tempo cresce in proporzione (⭐ = consigliato).",
            json_schema_extra={"enum": _OPZIONI_PASSI},
        )
        coda: str = Field(title="🔚 Coda", 
            default=_PREDEFINITO,
            description="Secondi generati oltre la fine e poi tagliati, per strumentali ed effetti di Stable Audio (⭐ = consigliato).",
            json_schema_extra={"enum": _OPZIONI_CODA},
        )
        modello_musica: str = Field(title="🎹 Modello per la musica", 
            default=_PREDEFINITO,
            description="Modello per la musica strumentale, se nel messaggio non ne chiedi uno (i loop esatti usano sempre Stable Audio).",
            json_schema_extra={"enum": _OPZIONI_MUSICA},
        )
        modello_effetti: str = Field(title="💥 Modello per gli effetti", 
            default=_PREDEFINITO,
            description="Modello per gli effetti sonori, se nel messaggio non ne chiedi uno.",
            json_schema_extra={"enum": _OPZIONI_EFFETTI},
        )

    def __init__(self):
        self.valves = self.Valves()

    # ------------------------------------------------------------------
    # Metodo esposto al modello della chat (dalla 0.3.0 uno solo, con "tipo")
    # ------------------------------------------------------------------
    async def genera_suono(
        self,
        prompt: str,
        tipo: str = "strumentale",
        duration: int = 0,
        bpm: int = 0,
        bars: int = 8,
        title: str = "",
        seed: int = -1,
        model: str = "",
        __event_emitter__=None,
        __user__=None,
    ):
        """Generate audio without singing and play it in the chat: instrumental music, a sound effect, an exact loop, or a scene (short spoken line, music, effects, ambience). Not for songs with lyrics. Call once; on error report it without retrying unless the error says to; then answer in one short sentence (no links).

        :param prompt: ALWAYS in English (translate): genre, instruments, mood, or which sounds and where. No lyrics or artist names. "scena" may tag layers: <|asr|> spoken words <|speech|> voice <|music|> <|sfx|> <|env|> place.
        :param tipo: "strumentale" (music), "effetto" (sound effect or ambience), "loop" (only if the user asks for a loop; needs bpm) or "scena" (audio scene).
        :param duration: Seconds, up to 120 (effects and scenes: 30 with some models; 0 = default). Not for loops.
        :param bpm: Beats per minute, 40-300; required for loops.
        :param bars: Loop length in bars: 4, 8, 16 or 32.
        :param title: Short title.
        :param seed: -1 = random; a previous result's seed redoes it.
        :param model: Only if the user names one: "small", "medium" or "magenta" for music; "small", "moss", "moss-media" or "moss-alta" for effects.
        """
        if _sembra_italiano(prompt):
            return {"error": "Prompt in italiano: Stable Audio capisce solo l'inglese. Richiama genera_suono una volta con il prompt tradotto in inglese."}
        t = " ".join(str(tipo or "").lower().split())
        t = _SINONIMI_TIPO.get(t, t) or "strumentale"
        if t not in _TIPI:
            return {"error": f'Suono non generato: tipo "{tipo}" sconosciuto. Usa "strumentale", "effetto", "loop" oppure "scena".'}
        return await self._esegui(t, prompt, duration, title, seed, bpm if t != "effetto" else 0, bars if t == "loop" else 0,
                                  __event_emitter__, __user__, model)

    # Funzioni interne (con "_" non sono visibili al modello)
    async def _strumentale(self, prompt, duration=0, title="", seed=-1, bpm=0, __event_emitter__=None, __user__=None):
        return await self._esegui("strumentale", prompt, duration, title, seed, bpm, 0, __event_emitter__, __user__)

    async def _effetto(self, prompt, duration=0, title="", seed=-1, __event_emitter__=None, __user__=None):
        return await self._esegui("effetto", prompt, duration, title, seed, 0, 0, __event_emitter__, __user__)

    async def _loop(self, prompt, bpm, bars=8, title="", seed=-1, __event_emitter__=None, __user__=None):
        return await self._esegui("loop", prompt, 0, title, seed, bpm, bars, __event_emitter__, __user__)

    # ------------------------------------------------------------------
    # Lavoro comune ai tre metodi (i metodi con "_" non sono visibili al modello)
    # ------------------------------------------------------------------
    def _scegli_motore(self, tipo: str, model, __user__):
        """(chiave di _MOTORI, nota per l'utente). Ordine: parametro "model" > menu dell'utente > valvola dell'amministratore."""
        v = self.valves
        if tipo == "scena":
            return "midasheng", ""
        chiesto = " ".join(str(model or "").lower().split())
        chiesto = _SINONIMI_MODELLO.get(chiesto, chiesto)
        menu = _chiave_opzione(_valvola_utente(__user__, "modello_effetti" if tipo == "effetto" else "modello_musica")).lower()
        amministratore = str(v.effetti_predefiniti if tipo == "effetto" else v.musica_predefinita).strip().lower()
        for candidato, da_dove in ((chiesto, "richiesto"), (menu, "preferito"), (amministratore, "predefinito"), ("small", "")):
            if not candidato:
                continue
            motore = _MOTORI.get(candidato)
            if motore and tipo in motore["tipi"]:
                return candidato, ""
            if motore and da_dove == "richiesto":
                adatto = "loop esatti" if tipo == "loop" else ("effetti" if tipo == "effetto" else "musica")
                nota = f"{motore['nome']} non fa {adatto}: "
                # si prosegue con la scelta successiva, e la nota dice quale
                for altro, _ in ((menu, ""), (amministratore, ""), ("small", "")):
                    if altro in _MOTORI and tipo in _MOTORI[altro]["tipi"]:
                        return altro, nota + f"usato {_MOTORI[altro]['nome']}."
        return "small", ""

    async def _esegui(self, tipo: str, prompt, duration, title, seed, bpm, bars, __event_emitter__, __user__, model=""):
        v = self.valves
        voce = _TIPI[tipo]
        chiave_motore, nota_motore = self._scegli_motore(tipo, model, __user__)
        motore = dict(_MOTORI[chiave_motore], chiave=chiave_motore)
        if chiave_motore == "small":
            motore.update(variante=voce["variante"], valvola=voce["valvola"])
        motore["alias"] = str(getattr(v, motore["valvola"]) or "").strip()
        nome = voce["nome"]
        inizio = time.monotonic()

        async def stato(descrizione: str, finito: bool = False):
            if not __event_emitter__:
                return
            try:
                await __event_emitter__(
                    {"type": "status", "data": {"description": descrizione, "done": finito, "hidden": False}}
                )
            except Exception:
                pass  # uno stato non consegnato non deve fermare la generazione

        try:
            testo = " ".join(str(prompt or "").split())[:1000]
            if not testo:
                raise ErroreSuoni("Manca la descrizione del suono (prompt): serve una frase in inglese.")
            titolo = " ".join(str(title or "").split())[:120] or voce["titolo"]
            seme = _seme(seed)
            if motore["motore"] == "acpp" and seme < 0:
                # audio.cpp con seed omesso usa 0 (sempre lo stesso suono): il seed casuale lo sceglie il tool
                seme = random.randrange(1, 2**31)
            try:
                passi = int(_chiave_opzione(_valvola_utente(__user__, "passi")) or v.passi)
            except (TypeError, ValueError):
                passi = int(v.passi)
            passi = max(1, min(passi, 100))
            massimo = max(1, min(int(v.max_duration), int(motore["massimo"])))
            battiti = int(_numero(bpm))
            note = [nota_motore] if nota_motore else []

            # Formato: MP3 se si può, WAV per i suoni brevi quando serve (loop) o quando l'utente lo chiede.
            preferenza = _chiave_opzione(_valvola_utente(__user__, "formato"))
            vuole_wav = preferenza.lower() == "wav"
            massimo_wav = max(1, int(v.durata_massima_wav))
            mp3_possibile = int(v.mp3_bitrate) > 0 and shutil.which("ffmpeg") is not None
            if not mp3_possibile:
                # Senza conversione il WAV finisce intero nella chat: la durata ha un tetto.
                massimo = min(massimo, massimo_wav)

            richiesta = {"steps": passi, "seed": seme, "keep_models": bool(v.tieni_modello)}
            if tipo == "loop":
                battute = int(_numero(bars, 8))
                if not 40 <= battiti <= 300:
                    raise ErroreSuoni("Per un loop servono i battiti al minuto (bpm), fra 40 e 300.")
                if battute not in _BATTUTE:
                    raise ErroreSuoni("Le battute di un loop (bars) possono essere solo 4, 8, 16 oppure 32.")
                durata = battute * 240.0 / battiti
                tela = durata + _MARGINE_LOOP
                if tela > massimo:
                    motivo = "" if mp3_possibile else " (la conversione in MP3 non è disponibile, quindi il limite è quello del WAV)"
                    raise ErroreSuoni(
                        f"{battute} battute a {battiti} BPM durano {_durata(durata)}: troppo per il limite di "
                        f"{massimo} secondi{motivo}. Riduci le battute o alza i BPM."
                    )
                richiesta.update({"prompt": _con_bpm(testo, battiti), "bpm": battiti, "bars": battute})
                percorso = "/generate/loop"
            else:
                minimo = 5 if tipo == "strumentale" else 1
                durata = int(_numero(duration))
                chiesta = durata
                if durata <= 0:
                    durata = int({"strumentale": v.durata_strumentale, "effetto": v.durata_effetto, "scena": v.durata_scena}[tipo])
                durata = max(minimo, min(durata, massimo))
                if chiesta > durata:
                    motivo = f"il massimo di {motore['nome']}" if mp3_possibile else "il massimo senza conversione in MP3"
                    note.append(f"Durata ridotta da {chiesta} a {durata} secondi ({motivo}).")
                if tipo == "strumentale" and not 30 <= battiti <= 300:
                    battiti = 0
                try:
                    coda = float(_chiave_opzione(_valvola_utente(__user__, "coda")) or v.coda_secondi)
                except (TypeError, ValueError):
                    coda = float(v.coda_secondi)
                coda = max(0.0, min(coda, 30.0))
                tela = durata + coda
                richiesta.update({
                    "prompt": _con_bpm(testo, battiti) if tipo == "strumentale" else testo,
                    "duration": durata,
                    "duration_padding_sec": coda,
                })  # fmt: skip
                percorso = "/generate"
            if motore["motore"] == "acpp":
                # audio.cpp: niente coda né passi (tranne MOSS); scena = prompt con i tag di MiDashengLM-Gen
                tela = float(durata)
                opzioni = {"duration_sec": durata, "seed": seme}
                if motore.get("passi"):   # MOSS, i passi del livello scelto (moss 10, moss-media 25, moss-alta 50)
                    opzioni["num_steps"] = int(motore["passi"])
                testo_modello = richiesta["prompt"]
                if tipo == "scena":
                    testo_modello = _prompt_scena(testo)
                richiesta = {"prompt": testo_modello, "acpp": {"text": testo_modello, "options": opzioni}, "steps": opzioni.get("num_steps", 0)}
                percorso = "/v1/tasks/run"
            etichetta = f"{nome} ({_durata(durata)})"

            if _CODA.locked():
                await stato(f"{nome} in coda: un'altra generazione di suoni è in corso, attendo che finisca…")
            await _CODA.acquire()   # si aspetta il turno senza limite
            try:
                inizio = time.monotonic()
                if motore["motore"] == "acpp":
                    wav, seme_usato, tempi = await self._genera_acpp(motore, richiesta, tela, inizio, stato, etichetta)
                else:
                    wav, seme_usato, tempi = await self._genera(tipo, richiesta, percorso, tela, inizio, stato, etichetta, motore)
            finally:
                _CODA.release()

            durata_reale, frequenza, canali, _ = _leggi_wav(wav)
            if motore["motore"] == "acpp":
                wav = await asyncio.to_thread(_alza_volume, wav)

            # Conversione: WAV solo per i suoni brevi di cui serve la copia esatta.
            audio, formato = wav, "wav"
            tiene_wav = (tipo == "loop" or vuole_wav) and durata_reale <= massimo_wav + 0.5
            inizio_mp3 = time.monotonic()
            if mp3_possibile and not tiene_wav:
                await stato(f"{etichetta} · conversione in MP3")
                try:
                    audio, formato = await _in_mp3(wav, int(v.mp3_bitrate)), "mp3"
                except ErroreSuoni as errore:
                    note.append(f"Conversione in MP3 non riuscita ({errore}): questo è il WAV originale, molto più pesante.")
                except (asyncio.TimeoutError, OSError) as errore:
                    note.append(f"Conversione in MP3 non riuscita ({type(errore).__name__}): questo è il WAV originale, molto più pesante.")
            elif not mp3_possibile:
                motivo = "disattivata (mp3_bitrate = 0)" if int(v.mp3_bitrate) <= 0 else "non disponibile (manca ffmpeg nel container di Open WebUI)"
                note.append(f"Conversione in MP3 {motivo}: questo è il WAV originale, con durata limitata a {massimo_wav} secondi.")
            if tipo == "loop" and formato == "mp3":
                note.append("Loop troppo lungo per il WAV: l'MP3 aggiunge qualche millisecondo di silenzio all'inizio, quindi la ripetizione non è perfetta.")
            elif vuole_wav and formato == "mp3":
                note.append(f"Il WAV è previsto solo fino a {massimo_wav} secondi: questo è un MP3.")
            tempi["conversione"] = time.monotonic() - inizio_mp3 if formato == "mp3" else 0.0

            trascorso = time.monotonic() - inizio
            al_secondo = tempi["generazione"] / tela if tela > 0 else 0.0

            meta = [_durata(durata_reale), voce["descrizione"]]
            if tipo == "loop":
                meta.append(f"{richiesta['bars']} battute")
            if battiti:
                meta.append(f"{battiti} BPM")
            meta.append(f"seed {seme_usato}")
            meta.append("MP3" if formato == "mp3" else f"WAV {frequenza / 1000:g} kHz".replace(".", ","))

            parti_tempo = []
            if tempi["avvio"] + tempi["caricamento"] >= 1:
                parti_tempo.append(f"avvio e caricamento del modello {_durata(tempi['avvio'] + tempi['caricamento'])}")
            parti_tempo.append(
                f"generazione {_durata(tempi['generazione'])} ({al_secondo:.1f} s di calcolo per secondo di audio)".replace(".", ",")
            )
            if tempi["conversione"] >= 1:
                parti_tempo.append(f"MP3 {_durata(tempi['conversione'])}")
            riepilogo = " · ".join(parti_tempo)

            pagina = _pagina_html(
                titolo=titolo,
                meta=" · ".join(meta),
                prompt=richiesta["prompt"],
                piede=f"Generato con {motore['nome']}"
                + (f" ({passi} passi)" if motore["motore"] == "sa3" else (f" ({richiesta['steps']} passi)" if richiesta.get("steps") else ""))
                + f" in {_durata(trascorso)}: {riepilogo}.",
                nota=" ".join(note),
                audio=audio,
                formato=formato,
                ripeti=tipo == "loop",
            )

            await stato(f"{nome} pronto in {_durata(trascorso)} · {riepilogo}", finito=True)

            # Il modello della chat riceve solo questo riassunto, non l'HTML.
            contesto = {
                "stato": "ok",
                "messaggio": (
                    f"{nome} generato. Il player audio con il pulsante di download è già visibile all'utente "
                    "sopra questa risposta. Rispondi con una frase breve e non creare link."
                ),
                "titolo": titolo,
                "tipo": tipo,
                "modello": motore["nome"],
                "durata_secondi": round(durata_reale, 1),
                "bpm": battiti or None,
                "battute": richiesta.get("bars"),
                "seed": seme_usato,
                "formato": formato,
                "note": note or None,
                "tempo_di_generazione_secondi": round(trascorso),
                "tempo_caricamento_secondi": round(tempi["avvio"] + tempi["caricamento"]),
                "tempo_calcolo_secondi": round(tempi["generazione"]),
            }
            return HTMLResponse(content=pagina, headers={"Content-Disposition": "inline"}), contesto

        except ErroreSuoni as errore:
            messaggio = str(errore)
        except asyncio.CancelledError:
            await stato(f"{nome}: generazione interrotta dopo {_durata(time.monotonic() - inizio)}", finito=True)
            raise
        except Exception as errore:  # imprevisto: all'utente un messaggio, non un traceback
            messaggio = f"Errore imprevisto durante la generazione ({type(errore).__name__}: {errore})."

        await stato(f"{nome} non generato: {messaggio}", finito=True)
        # La chiave "error" fa segnare la chiamata come fallita a Open WebUI.
        return {
            "error": messaggio,
            "istruzioni": "Riferisci questo messaggio all'utente in italiano e non richiamare lo strumento da solo.",
        }

    # ------------------------------------------------------------------
    # Open WebUI (sostituibile nel banco di prova)
    # ------------------------------------------------------------------
    async def _chiave_da_open_webui(self, base: str) -> str:
        """Chiave della connessione OpenAI di Open WebUI che punta allo stesso llama-swap (di solito <base>/v1)."""
        try:
            from open_webui.models.config import Config

            valori = await Config.get_many("openai.api_base_urls", "openai.api_keys")
            indirizzi = valori.get("openai.api_base_urls") or []
            chiavi = valori.get("openai.api_keys") or []
            for indirizzo, chiave in zip(indirizzi, chiavi):
                if re.sub(r"/v1$", "", str(indirizzo).strip().rstrip("/")) == base:
                    return str(chiave or "")
        except Exception:
            pass
        return ""

    # ------------------------------------------------------------------
    # Dialogo con llama-swap e sa3-server
    # ------------------------------------------------------------------
    async def _genera(self, tipo: str, richiesta: dict, percorso: str, tela: float, inizio: float, stato, etichetta: str, motore=None):
        """Restituisce (wav, seed usato, {"avvio": s, "caricamento": s, "generazione": s})."""
        v = self.valves
        if motore is None:  # chiamate della 0.3 (banco di prova): Stable Audio small del tipo
            motore = dict(_MOTORI["small"], chiave="small", variante=_TIPI[tipo]["variante"])
            motore["alias"] = str(getattr(v, _TIPI[tipo]["valvola"]) or "").strip()
        variante = motore["variante"]
        modello = motore["alias"]
        base = re.sub(r"/v1$", "", v.llama_swap_url.strip().rstrip("/"))
        if not modello or not base:
            raise ErroreSuoni("Nelle Valves del tool mancano l'indirizzo di llama-swap o il nome della voce da usare.")
        radice = f"{base}/upstream/{quote(modello, safe='')}"
        chiave = v.llama_swap_api_key.strip() or await self._chiave_da_open_webui(base)
        intestazioni = {"Authorization": f"Bearer {chiave}"} if chiave else {}
        scadenza = inizio + max(15, int(v.timeout))
        attesa_lunga = max(15, int(v.timeout_caricamento))
        tempi_http = aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=max(5, int(v.http_timeout)))

        async with aiohttp.ClientSession(timeout=tempi_http, headers=intestazioni) as sessione, _Segnaposto(sessione, base, radice) as segnaposto:
            attesa = await segnaposto.turno(stato, etichetta)
            inizio += attesa
            scadenza += attesa
            # 1. Avvio: la prima richiesta fa partire sa3-server (llama-swap risponde quando /health è pronto).
            await stato(f"{etichetta} · avvio di sa3-server ({modello})…")
            salute = await self._con_stato(
                self._chiedi(sessione, "GET", f"{radice}/health", lettura=attesa_lunga),
                f"{etichetta} · avvio di sa3-server ({modello})", stato, inizio,
                coda=(segnaposto, f"{etichetta} · in coda, aspetto che finisca un'altra generazione"),
            )  # fmt: skip
            if not isinstance(salute, dict) or "model" not in salute or "loaded" not in salute:
                raise ErroreSuoni(
                    f"La voce «{modello}» di llama-swap ha risposto, ma non come sa3-server (GET /health inatteso): "
                    "controlla il nome della voce nelle Valves e il comando nel config.yaml di llama-swap."
                )
            if str(salute.get("model")) != variante:
                raise ErroreSuoni(
                    f"La voce «{modello}» di llama-swap avvia sa3-server con il modello «{salute.get('model')}», "
                    f"ma per questo suono serve «{variante}»: controlla --model nel config.yaml di llama-swap."
                )
            fine_avvio = time.monotonic()

            # 2. Caricamento: sa3-server legge e controlla i file una volta per processo.
            if not salute.get("loaded"):
                try:
                    await self._con_stato(
                        self._chiedi(sessione, "POST", f"{radice}/load", lettura=attesa_lunga),
                        f"{etichetta} · caricamento del modello", stato, fine_avvio,
                    )  # fmt: skip
                except ErroreSuoni as errore:
                    if errore.http == 503:
                        raise ErroreSuoni(
                            f"sa3-server non riesce a caricare il modello {variante}: {errore.dettaglio or 'errore non precisato'}"
                        ) from None
                    if errore.http not in (404, 405, 409):
                        raise
                    # 409 = sa3-server occupato da un altro client; 404/405 = versione senza /load.
                    # In tutti e due i casi il modello viene caricato comunque da /generate.
            fine_caricamento = time.monotonic()

            # 3. Lavoro asincrono
            avviato = await self._chiedi(sessione, "POST", f"{radice}{percorso}", dati=richiesta)
            id_lavoro = str(avviato.get("session_id") or "") if isinstance(avviato, dict) else ""
            if not id_lavoro:
                raise ErroreSuoni(f"sa3-server non ha avviato il lavoro: risposta inattesa ({json.dumps(avviato)[:200]}).")
            finale = await self._segui(
                sessione, base, radice, modello, variante, id_lavoro, int(richiesta["steps"]), tela, inizio, scadenza, stato, etichetta,
                motore.get("stima"),
            )
            fine = time.monotonic()

        try:
            wav = await asyncio.to_thread(base64.b64decode, str(finale.get("audio_data") or ""), None, True)
        except ValueError:
            wav = b""
        if not wav:
            raise ErroreSuoni("sa3-server ha finito il lavoro ma non ha restituito l'audio.")
        seme = (finale.get("meta") or {}).get("seed", avviato.get("seed"))
        tempi = {
            "avvio": fine_avvio - inizio,
            "caricamento": fine_caricamento - fine_avvio,
            "generazione": fine - fine_caricamento,
        }
        # La stima della prossima generazione parte da questa misura.
        prevista = _stima_base(v, tela, int(richiesta["steps"]), motore.get("stima"))
        if prevista > 0:
            _MISURATO[variante] = min(8.0, max(0.1, tempi["generazione"] / prevista))
        return wav, seme, tempi

    async def _genera_acpp(self, motore: dict, richiesta: dict, tela: float, inizio: float, stato, etichetta: str):
        """audio.cpp (audiocpp_server attraverso llama-swap): (wav, seed, tempi). La risposta arriva a lavoro finito,
        quindi la riga di stato mostra tempo trascorso e stima; tempo scaduto o "Stop" fanno chiudere il processo."""
        v = self.valves
        modello = motore["alias"]
        base = re.sub(r"/v1$", "", v.llama_swap_url.strip().rstrip("/"))
        if not modello or not base:
            raise ErroreSuoni("Nelle Valves del tool mancano l'indirizzo di llama-swap o il nome della voce da usare.")
        radice = f"{base}/upstream/{quote(modello, safe='')}"
        chiave = v.llama_swap_api_key.strip() or await self._chiave_da_open_webui(base)
        intestazioni = {"Authorization": f"Bearer {chiave}"} if chiave else {}
        scadenza = inizio + max(15, int(v.timeout))
        attesa_lunga = max(15, int(v.timeout_caricamento))
        tempi_http = aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=max(5, int(v.http_timeout)))
        corpo = {"model": motore["id"], "request": richiesta["acpp"]}
        seme = richiesta["acpp"]["options"].get("seed")
        passi = int(richiesta.get("steps") or 0)
        ogni = max(2.0, float(v.status_interval))

        async with aiohttp.ClientSession(timeout=tempi_http, headers=intestazioni) as sessione, _Segnaposto(sessione, base, radice) as segnaposto:
            attesa = await segnaposto.turno(stato, etichetta)
            inizio += attesa
            scadenza += attesa
            await stato(f"{etichetta} · avvio di audio.cpp ({modello})…")
            salute = await self._con_stato(
                self._chiedi(sessione, "GET", f"{radice}/health", lettura=attesa_lunga),
                f"{etichetta} · avvio di audio.cpp ({modello})", stato, inizio,
            )  # fmt: skip
            if not isinstance(salute, dict) or str(salute.get("status")) != "ok":
                raise ErroreSuoni(
                    f"La voce «{modello}» di llama-swap ha risposto, ma non come audiocpp_server (GET /health inatteso): "
                    "controlla il nome della voce nelle Valves e il comando nel config.yaml di llama-swap."
                )
            fine_avvio = time.monotonic()
            stima = _stima_base(v, tela, passi if motore.get("passi") else 0, motore.get("stima"))
            if motore.get("passi") and motore.get("stima"):
                # la parte variabile di MOSS dipende dai passi, non dalla durata (la tela del modello è sempre di 30 s)
                fissa, per_passo = motore["stima"]
                stima = (fissa + per_passo * passi) * max(0.0, float(v.correzione_stima))
            stima *= _MISURATO.get(motore["chiave"], 1.0)
            compito = asyncio.ensure_future(
                self._chiedi(sessione, "POST", f"{radice}/v1/tasks/run", dati=corpo, lettura=max(60, int(scadenza - time.monotonic()) + 30))
            )
            try:
                while True:
                    finiti, _ = await asyncio.wait({compito}, timeout=ogni)
                    if compito in finiti:
                        risposta = compito.result()
                        break
                    adesso = time.monotonic()
                    if adesso >= scadenza:
                        raise ErroreSuoni(f"La generazione ha superato il tempo massimo di {_durata(scadenza - inizio)}.")
                    trascorso = adesso - inizio
                    stima_fine = (fine_avvio - inizio) + stima if stima > 0 else 0
                    if stima_fine <= 0:
                        nota = ""
                    elif trascorso <= stima_fine + max(3.0, 0.1 * stima_fine):
                        nota = f" (stima totale ≈ {_durata(max(stima_fine, trascorso))})"
                    else:
                        nota = f" (più lunga della stima di {_durata(stima_fine)}: forse il primo caricamento del modello)"
                    await stato(f"{etichetta} · generazione con {motore['nome']} · {_durata(trascorso)} trascorsi{nota}")
            except (ErroreSuoni, asyncio.CancelledError) as errore:
                compito.cancel()
                fermato = await asyncio.shield(self._ferma(sessione, base, modello))
                if isinstance(errore, ErroreSuoni):
                    seguito = (
                        "Ho fatto chiudere audio.cpp a llama-swap, così non continua a occupare la CPU."
                        if fermato
                        else "Non sono riuscito a far chiudere audio.cpp a llama-swap: il calcolo prosegue fino alla fine."
                    )
                    raise ErroreSuoni(f"{errore} {seguito}") from None
                raise
            fine = time.monotonic()

        wav = await asyncio.to_thread(_wav_da_audiocpp, risposta)
        if not wav:
            chiavi = sorted(risposta)[:8] if isinstance(risposta, dict) else type(risposta).__name__
            raise ErroreSuoni(f"audio.cpp ha finito il lavoro ma non trovo l'audio nella risposta (chiavi: {chiavi}).")
        tempi = {"avvio": fine_avvio - inizio, "caricamento": 0.0, "generazione": fine - fine_avvio}
        if stima > 0:
            _MISURATO[motore["chiave"]] = min(8.0, max(0.1, tempi["generazione"] / (stima / _MISURATO.get(motore["chiave"], 1.0))))
        return wav, seme, tempi

    async def _chiedi(self, sessione, metodo: str, url: str, dati=None, lettura=None, solo_esito: bool = False):
        """Una richiesta HTTP a llama-swap o, attraverso di lui, a sa3-server: restituisce il JSON della risposta.
        solo_esito=True: basta che la risposta non sia un errore (le API di llama-swap rispondono anche con testo semplice)."""
        opzioni = {}
        if lettura:
            opzioni["timeout"] = aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=lettura)
        try:
            async with sessione.request(metodo, url, json=dati, **opzioni) as risposta:
                corpo = await risposta.read()
                codice = risposta.status
        except (aiohttp.ClientError, asyncio.TimeoutError, OSError) as errore:
            raise ErroreSuoni(
                f"Non riesco a raggiungere llama-swap all'indirizzo {self.valves.llama_swap_url} ({type(errore).__name__}). "
                "Controlla che il server sia acceso e l'indirizzo nelle Valves del tool.",
                definitivo=False,
            ) from None
        try:
            # Il risultato finale è un JSON di decine di MB: fuori dal ciclo degli eventi.
            dato = await asyncio.to_thread(json.loads, corpo) if len(corpo) > 1_000_000 else json.loads(corpo)
        except ValueError:
            dato = None
        if codice >= 400:
            # sa3-server: {"error": "..."}; llama-swap: testo semplice oppure {"error": ...}
            dettaglio = dato.get("error") if isinstance(dato, dict) else None
            if isinstance(dettaglio, dict):
                dettaglio = dettaglio.get("message")
            dettaglio = str(dettaglio or corpo[:200].decode("utf-8", "replace")).strip()
            if codice == 401:
                messaggio = "llama-swap ha rifiutato la chiave API (HTTP 401): controlla llama_swap_api_key nelle Valves del tool."
            else:
                messaggio = f"Richiesta rifiutata (HTTP {codice}: {dettaglio or 'nessun dettaglio'})."
            raise ErroreSuoni(messaggio, http=codice, dettaglio=dettaglio)
        if dato is None and not solo_esito:
            raise ErroreSuoni("Risposta che non riesco a leggere (non è JSON): controlla le voci di llama-swap.")
        return dato

    async def _con_stato(self, richiesta, descrizione: str, stato, inizio_fase: float, coda=None):
        """Aspetta una richiesta lunga (avvio, caricamento) aggiornando la riga di stato.
        coda = (segnaposto, testo): finché la richiesta aspetta in llama-swap un altro lavoro si mostra il testo."""
        ogni = max(2.0, float(self.valves.status_interval))
        compito = asyncio.ensure_future(richiesta)
        try:
            while True:
                finiti, _ = await asyncio.wait({compito}, timeout=ogni)
                if compito in finiti:
                    return compito.result()
                testo = descrizione
                if coda is not None and await coda[0].in_coda():
                    testo = coda[1]
                await stato(f"{testo} · {_durata(time.monotonic() - inizio_fase)}")
        except asyncio.CancelledError:
            compito.cancel()
            raise

    async def _ferma(self, sessione, base: str, modello: str) -> bool:
        """Fa chiudere sa3-server a llama-swap: è l'unico modo di fermare un lavoro in corso."""
        try:
            await self._chiedi(sessione, "POST", f"{base}/api/models/unload/{quote(modello, safe='')}", lettura=20, solo_esito=True)
            return True
        except Exception:
            return False

    async def _segui(self, sessione, base, radice, modello, variante, id_lavoro, passi, tela, inizio, scadenza, stato, etichetta, stima=None):
        """Segue il lavoro fino alla fine aggiornando la riga di stato. Restituisce la risposta finale di /poll_status."""
        v = self.valves
        pausa = max(0.3, float(v.poll_interval))
        ogni = max(2.0, float(v.status_interval))
        avvio_lavoro = time.monotonic()
        stima_calcolo = _stima_base(v, tela, passi, stima) * _MISURATO.get(variante, 1.0)
        primo_passo, quando_primo = 0, None  # primo passo visto concluso e quando
        ultimo_passo, quando_ultimo = 0, None
        ultimo_testo, prossimo_stato = "", 0.0
        errori = 0
        in_corso = True  # c'è un lavoro che consuma CPU su sa3-server
        try:
            while True:
                adesso = time.monotonic()
                if adesso >= scadenza:
                    raise ErroreSuoni(
                        f"La generazione ha superato il tempo massimo di {_durata(scadenza - inizio)}."
                    )
                try:
                    lavoro = await self._chiedi(sessione, "GET", f"{radice}/poll_status/{id_lavoro}", lettura=120)
                    errori = 0
                except ErroreSuoni as errore:
                    if errore.http == 404:
                        in_corso = False
                        raise ErroreSuoni(
                            "sa3-server è stato chiuso a metà lavoro: il modello è stato scaricato da llama-swap "
                            "(a mano o con un riavvio)."
                        ) from None
                    errori += 1
                    if errore.definitivo or errori >= _MAX_ERRORI_POLLING:
                        raise
                    await asyncio.sleep(pausa)
                    continue

                condizione = str(lavoro.get("status") or "")
                if condizione == "completed":
                    in_corso = False
                    return lavoro
                if condizione == "failed":
                    in_corso = False
                    raise ErroreSuoni(f"sa3-server ha segnalato un errore: {lavoro.get('error') or 'nessun dettaglio'}")

                # Passi conclusi: valgono solo durante la generazione (nelle altre fasi "step" conta altro).
                fatti, totale = int(_numero(lavoro.get("step"))), int(_numero(lavoro.get("total_steps")))
                adesso = time.monotonic()
                if condizione == "generating" and fatti > ultimo_passo:
                    if quando_primo is None:
                        primo_passo, quando_primo = fatti, adesso
                    ultimo_passo, quando_ultimo = fatti, adesso

                descrizione = _FASI.get(condizione, condizione or "in corso")
                if condizione == "generating":
                    if fatti <= 0:
                        descrizione = "preparazione (modello e prompt)"
                    elif totale > 0:
                        descrizione += f" · passo {min(fatti + 1, totale)} di {totale}"
                percento = int(_numero(lavoro.get("progress")))
                if percento > 0:
                    descrizione += f" · {min(percento, 100)}%"

                # Stima della fine: dal secondo passo concluso in poi dal ritmo misurato, prima dalla formula.
                if quando_primo is not None and ultimo_passo > primo_passo:
                    a_passo = (quando_ultimo - quando_primo) / (ultimo_passo - primo_passo)
                    mancanti = max(0, passi - ultimo_passo) if condizione == "generating" else 0
                    stima_fine = (quando_ultimo - inizio) + a_passo * (mancanti + _PASSI_DECODIFICA)
                elif stima_calcolo > 0:
                    stima_fine = (avvio_lavoro - inizio) + stima_calcolo
                else:
                    stima_fine = 0.0
                trascorso = adesso - inizio
                if stima_fine <= 0:
                    nota = ""
                elif trascorso <= stima_fine + max(3.0, 0.1 * stima_fine):
                    nota = f" (stima totale ≈ {_durata(max(stima_fine, trascorso))})"
                else:
                    # Oltre la stima: CPU occupata da altro (chat, immagini) o valori delle Valves da correggere.
                    nota = f" (più lunga della stima di {_durata(stima_fine)})"

                if descrizione != ultimo_testo or adesso >= prossimo_stato:
                    await stato(f"{etichetta} · {descrizione} · {_durata(trascorso)} trascorsi{nota}")
                    ultimo_testo, prossimo_stato = descrizione, adesso + ogni
                await asyncio.sleep(pausa)
        except (ErroreSuoni, asyncio.CancelledError) as errore:
            # Tempo scaduto, rete caduta o "Stop" nella chat: non lasciare il lavoro a consumare CPU.
            if in_corso:
                fermato = await asyncio.shield(self._ferma(sessione, base, modello))
                if isinstance(errore, ErroreSuoni):
                    seguito = (
                        "Ho fatto chiudere sa3-server a llama-swap, così non continua a occupare la CPU."
                        if fermato
                        else "Non sono riuscito a far chiudere sa3-server a llama-swap: il calcolo prosegue fino alla fine del lavoro."
                    )
                    raise ErroreSuoni(f"{errore} {seguito}") from None
            raise
