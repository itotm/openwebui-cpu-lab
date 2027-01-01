"""
title: 🔊 Sounds (Stable Audio, Magenta, MOSS)
description: Instrumental music, exact loops, sound effects and ambiences (no singing) from an English prompt: Stable Audio 3 small/medium (sa3.cpp), Magenta RealTime 3 and MOSS-SoundEffect v2 (audio.cpp), all via llama-swap, played in the chat.
version: 0.6.7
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
_CODA = asyncio.Lock()

# tipo -> variante di sa3-server (--model), valvola con il nome della voce di llama-swap, testi
_TIPI = {
    "strumentale": {"variante": "small-music", "valvola": "modello_strumentale", "nome": "⟦suoni.strumentale⟧",
                    "titolo": "⟦suoni.brano_strumentale⟧", "descrizione": "⟦suoni.brano_strumentale_2⟧"},
    "effetto": {"variante": "small-sfx", "valvola": "modello_effetti", "nome": "⟦suoni.effetto_sonoro⟧",
                "titolo": "⟦suoni.effetto_sonoro⟧", "descrizione": "⟦suoni.effetto_sonoro_2⟧"},
    "loop": {"variante": "small-music", "valvola": "modello_strumentale", "nome": "Loop",
             "titolo": "Loop", "descrizione": "⟦suoni.loop_strumentale⟧"},
}  # fmt: skip

# i modelli. "motore": sa3 (sa3-server, lavoro asincrono a passi) o acpp (audiocpp_server, risposta sincrona)
_TEMPI = @@TEMPI_SUONI@@   # misurati su questa macchina
_MOTORI = {
    "small": {"motore": "sa3", "nome": "Stable Audio 3 small", "tipi": ("strumentale", "loop", "effetto"),
              "massimo": 120, "stima": None},
    "medium": {"motore": "sa3", "variante": "medium", "valvola": "modello_medium", "nome": "Stable Audio 3 medium",
               "tipi": ("strumentale", "loop"), "massimo": 120, "stima": (1.5, 0.95)},
    "magenta": {"motore": "acpp", "id": "magenta", "valvola": "modello_magenta", "nome": "Magenta RealTime 3",
                "tipi": ("strumentale",), "massimo": 120, "stima": _TEMPI["stima magenta"]},
    "moss": {"motore": "acpp", "id": "moss", "valvola": "modello_moss", "nome": "⟦suoni.moss_soundeffect_v2_veloce_10⟧",
             "tipi": ("effetto",), "massimo": 30, "stima": _TEMPI["stima moss"], "passi": 10},
    "moss-media": {"motore": "acpp", "id": "moss", "valvola": "modello_moss", "nome": "⟦suoni.moss_soundeffect_v2_media_25⟧",
                   "tipi": ("effetto",), "massimo": 30, "stima": _TEMPI["stima moss"], "passi": 25},
    "moss-alta": {"motore": "acpp", "id": "moss", "valvola": "modello_moss", "nome": "⟦suoni.moss_soundeffect_v2_alta_50⟧",
                  "tipi": ("effetto",), "massimo": 30, "stima": _TEMPI["stima moss"], "passi": 50},
}  # fmt: skip
_SINONIMI_MODELLO = dict(x.split("=") for x in "⟦suoni.sinonimi_modello⟧".split(";"))   # altri nomi -> modello

# Nomi italiani degli stati di /poll_status
_FASI = {
    "queued": "⟦suoni.in_coda_su_sa3_server⟧",
    "generating": "⟦suoni.generazione⟧",
    "encoding": "⟦suoni.codifica_dell_audio_di_partenza⟧",
    "decoding": "⟦suoni.decodifica_dell_audio⟧",
    "finalizing": "⟦suoni.rifinitura⟧",
}

# Altri nomi che il modello della chat potrebbe usare per "tipo"
_SINONIMI_TIPO = dict(x.split("=") for x in "⟦suoni.sinonimi_tipo⟧".split(";"))

# Battute accettate da /generate/loop (valid_loop_bars in tools/sa3-server.cpp)
_BATTUTE = (4, 8, 16, 32)

# Menu a tendina delle preferenze dell'utente (UserValves). Tempi a 8 passi;
# il tempo cresce in proporzione ai passi.
_PREDEFINITO = "⟦suoni.predefinito_scelto_dall_amministratore⟧"
_PREDEFINITI = "⟦suoni.predefiniti_scelti_dall_amministratore⟧"
_OPZIONI_FORMATO = [
    _PREDEFINITO,
    "⟦suoni.mp3_leggero_va_bene_per⟧",
    "⟦suoni.wav_senza_perdita_solo_per⟧",
]
_OPZIONI_PASSI = [
    _PREDEFINITI,
    "⟦suoni.4_meta_tempo_qualita_da⟧",
    "6",
    f"⟦suoni.8_quelli_per_cui_il|tempi=_TEMPI['passi 8']⟧",
    "12",
    "⟦suoni.16_tempo_doppio_non_e⟧",
    "24",
    "⟦suoni.32_tempo_quadruplo⟧",
]
_OPZIONI_MUSICA = [
    _PREDEFINITO,
    f"⟦suoni.small_stable_audio_3_small|tempi=_TEMPI['small']⟧",
    f"⟦suoni.medium_stable_audio_3_medium|tempi=_TEMPI['medium']⟧",
    f"⟦suoni.magenta_magenta_realtime_3_google|tempi=_TEMPI['magenta']⟧",
]
_OPZIONI_EFFETTI = [
    _PREDEFINITO,
    "⟦suoni.small_stable_audio_3_small_2⟧",
    f"⟦suoni.moss_moss_soundeffect_v2_veloce|tempi=_TEMPI['moss']⟧",
    f"⟦suoni.moss_media_moss_soundeffect_v2|tempi=_TEMPI['moss-media']⟧",
    f"⟦suoni.moss_alta_moss_soundeffect_v2|tempi=_TEMPI['moss-alta']⟧",
]
_OPZIONI_CODA = [
    _PREDEFINITO,
    "⟦suoni.0_finale_chiuso⟧",
    "2",
    "4",
    "⟦suoni.6_come_sa3_server_di⟧",
]


def _chiave_opzione(valore) -> str:
    """Valore di un menu a tendina: il testo prima di "·", senza stella; "" per le voci "predefinit…"."""
    testo = str(valore or "").replace("⭐", "").split("·")[0].strip()
    return "" if testo.lower().startswith("predefinit") else testo


# parola di un menu nella lingua scelta -> parola del codice; vuota se sono le stesse
_VOCI_MENU = dict(v.split("=") for v in "⟦suoni.voci_menu⟧".split(";") if v)


def _in_codice(voce: str) -> str:
    """La voce di un menu con la prima parola come la conosce il codice: «draft · 448×256» -> «bozza · 448×256»."""
    m = re.match(r"\W*([\w-]+)(?= ·| \(|$)", voce)
    return voce[:m.start(1)] + _VOCI_MENU[m.group(1)] + voce[m.end(1):] if m and m.group(1) in _VOCI_MENU else voce


def _valvola_utente(__user__, nome: str) -> str:
    """Una preferenza dell'utente: Open WebUI passa le UserValves come oggetto o come dizionario."""
    valvole = (__user__ or {}).get("valves") if isinstance(__user__, dict) else None
    if isinstance(valvole, dict):
        return _in_codice(str(valvole.get(nome) or ""))
    return _in_codice(str(getattr(valvole, nome, "") or ""))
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
    restano in coda (scheduler FIFO, verificato nel sorgente della v278). I lavori di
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
            await stato(f"⟦suoni.in_coda_davanti_ora_lavora|titolo=titolo|davanti=davanti|lavora=lavora.get('modello', '?')|secondi=secondi // 60|secondi2=secondi % 60:02d⟧")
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
    return (base or "⟦suoni.suono⟧") + "." + estensione


def _con_bpm(prompt: str, bpm: int) -> str:
    """Stable Audio legge il tempo dal prompt ("... 124 BPM"): lo si aggiunge se manca."""
    if bpm and not re.search(r"\d\s*bpm", prompt, re.IGNORECASE):
        return f"{prompt.rstrip(' .,;')}, {bpm} BPM"
    return prompt


def _stima_base(v, tela: float, passi: int, stima=None) -> float:
    """Secondi di calcolo previsti a modello già caricato, senza la correzione imparata.

    Formula lineare: una parte fissa (lettura del prompt, avvio e chiusura del lavoro) più un
    tanto per ogni secondo di "tela" (durata richiesta + coda), in proporzione ai passi.
    Valori predefiniti misurati.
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


def _leggi_wav(wav: bytes):
    """(secondi, frequenza, canali, bit) di un WAV PCM; ErroreSuoni se non lo è."""
    try:
        with wave.open(io.BytesIO(wav), "rb") as onda:
            campioni, frequenza = onda.getnframes(), onda.getframerate()
            canali, bit = onda.getnchannels(), onda.getsampwidth() * 8
        if campioni <= 0 or frequenza <= 0:
            raise ValueError
    except (wave.Error, EOFError, ValueError):
        raise ErroreSuoni("⟦suoni.sa3_server_ha_finito_il⟧") from None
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
        raise ErroreSuoni("⟦suoni.ffmpeg_non_e_installato⟧")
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
            raise ErroreSuoni(f"⟦suoni.ffmpeg_e_uscito_con_errore|processo=processo.returncode|errori=errori.decode('utf-8', 'replace').strip()[-200:]⟧")
        mp3 = await asyncio.to_thread(leggi)
    # Un MP3 comincia con un tag ID3 oppure con il sync di un frame MPEG.
    if len(mp3) < 256 or not (mp3[:3] == b"ID3" or (mp3[0] == 0xFF and (mp3[1] & 0xE0) == 0xE0)):
        raise ErroreSuoni("⟦suoni.ffmpeg_non_ha_prodotto_un⟧")
    return mp3


_PAGINA = """<!DOCTYPE html>
<html lang="⟦!suoni.codice_lingua⟧">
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
  <p class="avviso" id="avviso">⟦!suoni.il_browser_non_riesce⟧ "__SCARICA__".</p>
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
    peso = f"{len(audio) / 1048576:.1f} MB".replace(".", "⟦comuni.decimale⟧")
    parti = {
        "__TITOLO__": html.escape(titolo),
        "__META__": html.escape(meta),
        "__FILE__": html.escape(_nome_file(titolo, formato), quote=True),
        "__SCARICA__": "⟦suoni.scarica_l_mp3⟧" if formato == "mp3" else "⟦suoni.scarica_il_wav⟧",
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



# le prove con prompt in italiano rendevano male (pioggia, porta, musica lo-fi): il modello vuole l'inglese.
_PAROLE_IT = set("⟦suoni.italiano_nei_prompt⟧".split())
_PAROLE_EN = set("the a an of and with in on at for to from rain door music sound noise wind sea steps guitar drums slow "
                 "fast happy sad loud soft forest city night background bells birds thunder".split())


def _sembra_italiano(testo) -> bool:
    parole = [p.strip(".,;:!?'\"()").lower() for p in str(testo or "").replace("'", " ").split()]
    it = sum(p in _PAROLE_IT for p in parole); en = sum(p in _PAROLE_EN for p in parole)
    return it >= 2 and it > en

class Tools:
    class Valves(BaseModel):
        llama_swap_url: str = Field(title="⟦suoni.indirizzo_di_llama_swap⟧", 
            default="@@LLAMA_OWUI@@",
            description="⟦suoni.indirizzo_di_llama_swap_come⟧",
        )
        llama_swap_api_key: str = Field(title="⟦suoni.chiave_di_llama_swap⟧", 
            default="",
            description="⟦suoni.chiave_api_di_llama_swap⟧",
        )
        modello_strumentale: str = Field(title="⟦suoni.voce_stable_audio_small_musica⟧", 
            default="audio-sa3-music",
            description="⟦suoni.voce_di_llama_swap_che⟧",
        )
        modello_effetti: str = Field(title="⟦suoni.voce_stable_audio_small_effetti⟧", 
            default="audio-sa3-sfx",
            description="⟦suoni.voce_di_llama_swap_che_2⟧",
        )
        modello_medium: str = Field(title="⟦suoni.voce_stable_audio_medium⟧", default="audio-sa3-medium", description="⟦suoni.voce_di_llama_swap_che_3⟧")
        modello_magenta: str = Field(title="⟦suoni.voce_magenta_realtime_3⟧", default="audio-magenta-rt3", description="⟦suoni.voce_di_llama_swap_con⟧")
        modello_moss: str = Field(title="⟦suoni.voce_moss_soundeffect⟧", default="audio-moss-sfx", description="⟦suoni.voce_di_llama_swap_con_2⟧")
        musica_predefinita: str = Field(title="⟦suoni.musica_modello_predefinito⟧", default="small", description="⟦suoni.modello_per_la_musica_quando⟧")
        effetti_predefiniti: str = Field(title="⟦suoni.effetti_modello_predefinito⟧", default="small", description="⟦suoni.modello_per_gli_effetti_quando⟧")
        passi: int = Field(title="⟦suoni.passi⟧", default=8, description="⟦suoni.passi_di_generazione_steps_8⟧")
        coda_secondi: float = Field(title="⟦suoni.coda_in_secondi⟧", 
            default=0.0,
            description="⟦suoni.secondi_di_tela_in_piu⟧",
        )
        tieni_modello: bool = Field(title="⟦suoni.tieni_il_modello_in_memoria⟧", 
            default=True,
            description="⟦suoni.tiene_il_modello_in_ram⟧",
        )
        durata_strumentale: int = Field(title="⟦suoni.durata_di_uno_strumentale⟧", default=30, description="⟦suoni.durata_in_secondi_di_uno⟧")
        durata_effetto: int = Field(title="⟦suoni.durata_di_un_effetto⟧", default=5, description="⟦suoni.durata_in_secondi_di_un⟧")
        max_duration: int = Field(title="⟦suoni.durata_massima⟧", 
            default=120,
            description="⟦suoni.durata_massima_in_secondi_le⟧",
        )
        mp3_bitrate: int = Field(title="⟦suoni.bitrate_dell_mp3⟧", 
            default=128,
            description="⟦suoni.bitrate_dell_mp3_in_kbps⟧",
        )
        durata_massima_wav: int = Field(title="⟦suoni.durata_massima_del_wav⟧", 
            default=30,
            description="⟦suoni.fino_a_questa_durata_in⟧",
        )
        poll_interval: float = Field(title="⟦suoni.intervallo_di_controllo⟧", default=1.0, description="⟦suoni.ogni_quanti_secondi_chiedere_a⟧")
        status_interval: float = Field(title="⟦suoni.intervallo_della_riga_di_stato⟧", default=3.0, description="⟦suoni.ogni_quanti_secondi_aggiornare_la⟧")
        timeout: int = Field(title="⟦suoni.tempo_massimo⟧", 
            default=900,
            description="⟦suoni.tempo_massimo_in_secondi_per⟧",
        )
        timeout_caricamento: int = Field(title="⟦suoni.tempo_massimo_di_caricamento⟧", 
            default=300,
            description="⟦suoni.tempo_massimo_in_secondi_per_2⟧",
        )
        http_timeout: int = Field(title="⟦suoni.tempo_massimo_di_una_richiesta⟧", default=30, description="⟦suoni.tempo_massimo_in_secondi_per_3⟧")
        stima_fissa: float = Field(title="⟦suoni.stima_secondi_fissi⟧", 
            default=1.5,
            description="⟦suoni.stima_dei_tempi_secondi_fissi⟧",
        )
        stima_per_secondo: float = Field(title="⟦suoni.stima_secondi_per_secondo_di⟧", 
            default=0.25,
            description="⟦suoni.stima_dei_tempi_secondi_di⟧",
        )
        correzione_stima: float = Field(title="⟦suoni.correzione_della_stima⟧", 
            default=@@CORREZIONE_SUONI@@,
            description="⟦suoni.moltiplica_la_stima_dei_tempi⟧",
        )

    class UserValves(BaseModel):
        # str con "enum" nello schema (non Literal): Open WebUI mostra il menu a tendina, e un valore
        # salvato con un'etichetta vecchia ("", "wav") resta valido.
        formato: str = Field(title="⟦suoni.formato⟧", 
            default=_PREDEFINITO,
            description="⟦suoni.formato_dell_audio_consigliato_i⟧",
            json_schema_extra={"enum": _OPZIONI_FORMATO},
        )
        passi: str = Field(title="⟦suoni.passi⟧", 
            default=_PREDEFINITI,
            description="⟦suoni.passi_della_generazione_il_tempo⟧",
            json_schema_extra={"enum": _OPZIONI_PASSI},
        )
        coda: str = Field(title="⟦suoni.coda⟧", 
            default=_PREDEFINITO,
            description="⟦suoni.secondi_generati_oltre_la_fine⟧",
            json_schema_extra={"enum": _OPZIONI_CODA},
        )
        modello_musica: str = Field(title="⟦suoni.modello_per_la_musica⟧", 
            default=_PREDEFINITO,
            description="⟦suoni.modello_per_la_musica_strumentale⟧",
            json_schema_extra={"enum": _OPZIONI_MUSICA},
        )
        modello_effetti: str = Field(title="⟦suoni.modello_per_gli_effetti⟧", 
            default=_PREDEFINITO,
            description="⟦suoni.modello_per_gli_effetti_sonori⟧",
            json_schema_extra={"enum": _OPZIONI_EFFETTI},
        )

    def __init__(self):
        self.valves = self.Valves()

    # ------------------------------------------------------------------
    # Metodo esposto al modello della chat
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
        """Audio without singing, played in the chat: instrumental music, a sound effect or ambience, or an exact loop. Call once; on error report it unless the error says to retry; then one short sentence, no links.

        :param prompt: English, only what is heard. Music, 2-3 sentences: genre and era, instruments and how they are played, rhythm and energy, mood. Effects, one sentence: which sounds, what makes them, how near, in what place. No lyrics or artist names.
        :param tipo: ⟦!suoni.tipo_strumentale⟧, ⟦!suoni.tipo_effetto⟧ or loop (only if asked; needs bpm).
        :param duration: Seconds, max 120 (0 = default); not for loops.
        :param bpm: 40-300; needed for loops.
        :param bars: Loop: 4, 8, 16 or 32.
        :param title: Short title.
        :param seed: -1 = random; a result's seed redoes it.
        :param model: Only if named: small, medium, magenta (music); small, moss, moss-media, moss-alta (effects).
        """
        if _sembra_italiano(prompt):
            return {"error": "The prompt is not in English: Stable Audio only understands English. Call genera_suono again once, with the prompt translated into English."}
        t = " ".join(str(tipo or "").lower().split())
        t = _SINONIMI_TIPO.get(t, t) or "strumentale"
        if t not in _TIPI:
            return {"error": f'No sound generated: unknown type "{tipo}". Use "⟦!suoni.tipo_strumentale⟧", "⟦!suoni.tipo_effetto⟧" or "loop".'}
        return await self._esegui(t, prompt, duration, title, seed, bpm if t != "effetto" else 0, bars if t == "loop" else 0,
                                  __event_emitter__, __user__, model)

    # ------------------------------------------------------------------
    # Lavoro comune ai tipi di suono (i metodi con "_" non sono visibili al modello)
    # ------------------------------------------------------------------
    def _scegli_motore(self, tipo: str, model, __user__):
        """(chiave di _MOTORI, nota per l'utente). Ordine: menu dell'utente > parametro "model" > valvola dell'amministratore."""
        v = self.valves
        chiesto = " ".join(str(model or "").lower().split())
        chiesto = _SINONIMI_MODELLO.get(chiesto, chiesto)
        menu = _chiave_opzione(_valvola_utente(__user__, "modello_effetti" if tipo == "effetto" else "modello_musica")).lower()
        amministratore = str(v.effetti_predefiniti if tipo == "effetto" else v.musica_predefinita).strip().lower()
        for candidato, da_dove in ((menu, "preferito"), (chiesto, "richiesto"), (amministratore, "predefinito"), ("small", "")):
            if not candidato:
                continue
            motore = _MOTORI.get(candidato)
            if motore and tipo in motore["tipi"]:
                if da_dove == "preferito":
                    altro = _MOTORI.get(chiesto) if chiesto != menu else None
                    return candidato, f"⟦suoni.dalle_valvole|motore=motore['nome']⟧" + (f"⟦suoni.non|altro=altro['nome']⟧" if altro else "") + "."
                return candidato, ""
            if motore and da_dove == "richiesto":
                adatto = "⟦suoni.loop_esatti⟧" if tipo == "loop" else ("⟦suoni.effetti⟧" if tipo == "effetto" else "⟦suoni.musica_minuscolo⟧")
                nota = f"⟦suoni.non_fa|motore=motore['nome']|adatto=adatto⟧"
                # si prosegue con la scelta successiva, e la nota dice quale
                for altro, _ in ((amministratore, ""), ("small", "")):
                    if altro in _MOTORI and tipo in _MOTORI[altro]["tipi"]:
                        return altro, nota + f"⟦suoni.usato|motori=_MOTORI[altro]['nome']⟧"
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
                raise ErroreSuoni("⟦suoni.manca_la_descrizione_del_suono⟧")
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
                    raise ErroreSuoni("⟦suoni.per_un_loop_servono_i⟧")
                if battute not in _BATTUTE:
                    raise ErroreSuoni("⟦suoni.le_battute_di_un_loop⟧")
                durata = battute * 240.0 / battiti
                tela = durata + _MARGINE_LOOP
                if tela > massimo:
                    motivo = "" if mp3_possibile else "⟦suoni.la_conversione_in_mp3_non⟧"
                    raise ErroreSuoni(
                        f"⟦suoni.battute_a_bpm_durano_troppo|battute=battute|battiti=battiti|durata=_durata(durata)|massimo=massimo|motivo=motivo⟧"
                    )
                richiesta.update({"prompt": _con_bpm(testo, battiti), "bpm": battiti, "bars": battute})
                percorso = "/generate/loop"
            else:
                minimo = 5 if tipo == "strumentale" else 1
                durata = int(_numero(duration))
                chiesta = durata
                if durata <= 0:
                    durata = int({"strumentale": v.durata_strumentale, "effetto": v.durata_effetto}[tipo])
                durata = max(minimo, min(durata, massimo))
                if chiesta > durata:
                    motivo = f"⟦suoni.il_massimo_di|motore=motore['nome']⟧" if mp3_possibile else "⟦suoni.il_massimo_senza_conversione_in⟧"
                    note.append(f"⟦suoni.durata_ridotta_da_a_secondi|chiesta=chiesta|durata=durata|motivo=motivo⟧")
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
                # audio.cpp: niente coda né passi (tranne MOSS)
                tela = float(durata)
                opzioni = {"duration_sec": durata, "seed": seme}
                if motore.get("passi"):   # MOSS, i passi del livello scelto (moss 10, moss-media 25, moss-alta 50)
                    opzioni["num_steps"] = int(motore["passi"])
                testo_modello = richiesta["prompt"]
                richiesta = {"prompt": testo_modello, "acpp": {"text": testo_modello, "options": opzioni}, "steps": opzioni.get("num_steps", 0)}
                percorso = "/v1/tasks/run"
            etichetta = f"{nome} ({_durata(durata)})"

            if _CODA.locked():
                await stato(f"⟦suoni.in_coda_un_altra_generazione|nome=nome⟧")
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
                await stato(f"⟦suoni.conversione_in_mp3|etichetta=etichetta⟧")
                try:
                    audio, formato = await _in_mp3(wav, int(v.mp3_bitrate)), "mp3"
                except ErroreSuoni as errore:
                    note.append(f"⟦suoni.conversione_in_mp3_non_riuscita|errore=errore⟧")
                except (asyncio.TimeoutError, OSError) as errore:
                    note.append(f"⟦suoni.conversione_in_mp3_non_riuscita_2|type=type(errore).__name__⟧")
            elif not mp3_possibile:
                motivo = "disattivata (mp3_bitrate = 0)" if int(v.mp3_bitrate) <= 0 else "⟦suoni.non_disponibile_manca_ffmpeg_nel⟧"
                note.append(f"⟦suoni.conversione_in_mp3_questo_e|motivo=motivo|massimo=massimo_wav⟧")
            if tipo == "loop" and formato == "mp3":
                note.append("⟦suoni.loop_troppo_lungo_per_il⟧")
            elif vuole_wav and formato == "mp3":
                note.append(f"⟦suoni.il_wav_e_previsto_solo|massimo=massimo_wav⟧")
            tempi["conversione"] = time.monotonic() - inizio_mp3 if formato == "mp3" else 0.0

            trascorso = time.monotonic() - inizio
            al_secondo = tempi["⟦suoni.generazione⟧"] / tela if tela > 0 else 0.0

            meta = [_durata(durata_reale), voce["descrizione"]]
            if tipo == "loop":
                meta.append(f"⟦suoni.battute|battute=richiesta['bars']⟧")
            if battiti:
                meta.append(f"{battiti} BPM")
            meta.append(f"seed {seme_usato}")
            meta.append("MP3" if formato == "mp3" else f"WAV {frequenza / 1000:g} kHz".replace(".", "⟦comuni.decimale⟧"))

            parti_tempo = []
            if tempi["avvio"] + tempi["caricamento"] >= 1:
                parti_tempo.append(f"⟦suoni.avvio_e_caricamento_del_modello|durata=_durata(tempi['avvio'] + tempi['caricamento'])⟧")
            parti_tempo.append(
                f"⟦suoni.generazione_s_di_calcolo_per|durata=_durata(tempi['generazione'])|al=al_secondo:.1f⟧".replace(".", "⟦comuni.decimale⟧")
            )
            if tempi["conversione"] >= 1:
                parti_tempo.append(f"MP3 {_durata(tempi['conversione'])}")
            riepilogo = " · ".join(parti_tempo)

            pagina = _pagina_html(
                titolo=titolo,
                meta=" · ".join(meta),
                prompt=richiesta["prompt"],
                piede=f"⟦suoni.generato_con|motore=motore['nome']⟧"
                + (f"⟦suoni.passi_2|passi=passi⟧" if motore["motore"] == "sa3" else (f"⟦suoni.passi_3|richiesta=richiesta['steps']⟧" if richiesta.get("steps") else ""))
                + f"⟦suoni.in|durata=_durata(trascorso)|riepilogo=riepilogo⟧",
                nota=" ".join(note),
                audio=audio,
                formato=formato,
                ripeti=tipo == "loop",
            )

            valvola = nota_motore if nota_motore.startswith("⟦suoni.dalle_valvole_inizio⟧") else ""
            await stato(f"⟦suoni.pronto_in|nome=nome|durata=_durata(trascorso)|riepilogo=riepilogo⟧" + (f" · d{valvola[1:].rstrip('.')}" if valvola else ""), finito=True)

            # Il modello della chat riceve solo questo riassunto, non l'HTML.
            contesto = {
                "stato": "ok",
                "messaggio": (
                    "Sound generated. The audio player with its download button is already visible to the user above this reply. "
                    "Reply with one short sentence in the user's language and do not create links."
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
                "tempo_calcolo_secondi": round(tempi["⟦suoni.generazione⟧"]),
            }
            return HTMLResponse(content=pagina, headers={"Content-Disposition": "inline"}), contesto

        except ErroreSuoni as errore:
            messaggio = str(errore)
        except asyncio.CancelledError:
            await stato(f"⟦suoni.generazione_interrotta_dopo|nome=nome|durata=_durata(time.monotonic() - inizio)⟧", finito=True)
            raise
        except Exception as errore:  # imprevisto: all'utente un messaggio, non un traceback
            messaggio = f"⟦suoni.errore_imprevisto_durante_la_generazione|type=type(errore).__name__|errore=errore⟧"

        await stato(f"⟦suoni.non_generato|nome=nome|messaggio=messaggio⟧", finito=True)
        # La chiave "error" fa segnare la chiamata come fallita a Open WebUI.
        return {
            "error": messaggio,
            "istruzioni": "Tell the user this message in their language; do not call the tool again on your own.",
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
            raise ErroreSuoni("⟦suoni.nelle_valves_del_tool_mancano⟧")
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
            await stato(f"⟦suoni.avvio_di_sa3_server|etichetta=etichetta|modello=modello⟧")
            salute = await self._con_stato(
                self._chiedi(sessione, "GET", f"{radice}/health", lettura=attesa_lunga),
                f"⟦suoni.avvio_di_sa3_server_2|etichetta=etichetta|modello=modello⟧", stato, inizio,
                coda=(segnaposto, f"⟦suoni.in_coda_aspetto_che_finisca|etichetta=etichetta⟧"),
            )  # fmt: skip
            if not isinstance(salute, dict) or "model" not in salute or "loaded" not in salute:
                raise ErroreSuoni(
                    f"⟦suoni.la_voce_di_llama_swap|modello=modello⟧"
                )
            if str(salute.get("model")) != variante:
                raise ErroreSuoni(
                    f"⟦suoni.la_voce_di_llama_swap_2|modello=modello|salute=salute.get('model')|variante=variante⟧"
                )
            fine_avvio = time.monotonic()

            # 2. Caricamento: sa3-server legge e controlla i file una volta per processo.
            if not salute.get("loaded"):
                try:
                    await self._con_stato(
                        self._chiedi(sessione, "POST", f"{radice}/load", lettura=attesa_lunga),
                        f"⟦suoni.caricamento_del_modello|etichetta=etichetta⟧", stato, fine_avvio,
                    )  # fmt: skip
                except ErroreSuoni as errore:
                    if errore.http == 503:
                        raise ErroreSuoni(
                            f"⟦suoni.sa3_server_non_riesce_a|variante=variante|errore=errore.dettaglio or "⟦suoni.errore_non_precisato⟧"⟧"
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
                raise ErroreSuoni(f"⟦suoni.sa3_server_non_ha_avviato|json=json.dumps(avviato)[:200]⟧")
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
            raise ErroreSuoni("⟦suoni.sa3_server_ha_finito_il_2⟧")
        seme = (finale.get("meta") or {}).get("seed", avviato.get("seed"))
        tempi = {
            "avvio": fine_avvio - inizio,
            "caricamento": fine_caricamento - fine_avvio,
            "⟦suoni.generazione⟧": fine - fine_caricamento,
        }
        # La stima della prossima generazione parte da questa misura.
        prevista = _stima_base(v, tela, int(richiesta["steps"]), motore.get("stima"))
        if prevista > 0:
            _MISURATO[variante] = min(8.0, max(0.1, tempi["⟦suoni.generazione⟧"] / prevista))
        return wav, seme, tempi

    async def _genera_acpp(self, motore: dict, richiesta: dict, tela: float, inizio: float, stato, etichetta: str):
        """audio.cpp (audiocpp_server attraverso llama-swap): (wav, seed, tempi). La risposta arriva a lavoro finito,
        quindi la riga di stato mostra tempo trascorso e stima; tempo scaduto o "Stop" fanno chiudere il processo."""
        v = self.valves
        modello = motore["alias"]
        base = re.sub(r"/v1$", "", v.llama_swap_url.strip().rstrip("/"))
        if not modello or not base:
            raise ErroreSuoni("⟦suoni.nelle_valves_del_tool_mancano⟧")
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
            await stato(f"⟦suoni.avvio_di_audio_cpp|etichetta=etichetta|modello=modello⟧")
            salute = await self._con_stato(
                self._chiedi(sessione, "GET", f"{radice}/health", lettura=attesa_lunga),
                f"⟦suoni.avvio_di_audio_cpp_2|etichetta=etichetta|modello=modello⟧", stato, inizio,
            )  # fmt: skip
            if not isinstance(salute, dict) or str(salute.get("status")) != "ok":
                raise ErroreSuoni(
                    f"⟦suoni.la_voce_di_llama_swap_3|modello=modello⟧"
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
                        raise ErroreSuoni(f"⟦suoni.la_generazione_ha_superato_il|durata=_durata(scadenza - inizio)⟧")
                    trascorso = adesso - inizio
                    stima_fine = (fine_avvio - inizio) + stima if stima > 0 else 0
                    if stima_fine <= 0:
                        nota = ""
                    elif trascorso <= stima_fine + max(3.0, 0.1 * stima_fine):
                        nota = f"⟦suoni.stima_totale|durata=_durata(max(stima_fine, trascorso))⟧"
                    else:
                        nota = f"⟦suoni.piu_lunga_della_stima_di|durata=_durata(stima_fine)⟧"
                    await stato(f"⟦suoni.generazione_con_trascorsi|etichetta=etichetta|motore=motore['nome']|durata=_durata(trascorso)|nota=nota⟧")
            except (ErroreSuoni, asyncio.CancelledError) as errore:
                compito.cancel()
                fermato = await asyncio.shield(self._ferma(sessione, base, modello))
                if isinstance(errore, ErroreSuoni):
                    seguito = (
                        "⟦suoni.ho_fatto_chiudere_audio_cpp⟧"
                        if fermato
                        else "⟦suoni.non_sono_riuscito_a_far⟧"
                    )
                    raise ErroreSuoni(f"{errore} {seguito}") from None
                raise
            fine = time.monotonic()

        wav = await asyncio.to_thread(_wav_da_audiocpp, risposta)
        if not wav:
            chiavi = sorted(risposta)[:8] if isinstance(risposta, dict) else type(risposta).__name__
            raise ErroreSuoni(f"⟦suoni.audio_cpp_ha_finito_il|chiavi=chiavi⟧")
        tempi = {"avvio": fine_avvio - inizio, "caricamento": 0.0, "⟦suoni.generazione⟧": fine - fine_avvio}
        if stima > 0:
            _MISURATO[motore["chiave"]] = min(8.0, max(0.1, tempi["⟦suoni.generazione⟧"] / (stima / _MISURATO.get(motore["chiave"], 1.0))))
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
                f"⟦suoni.non_riesco_a_raggiungere_llama|valves=self.valves.llama_swap_url|type=type(errore).__name__⟧",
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
                messaggio = "⟦suoni.llama_swap_ha_rifiutato_la⟧"
            else:
                messaggio = f"⟦suoni.richiesta_rifiutata|codice=codice|dettaglio=dettaglio or "⟦suoni.nessun_dettaglio⟧"⟧"
            raise ErroreSuoni(messaggio, http=codice, dettaglio=dettaglio)
        if dato is None and not solo_esito:
            raise ErroreSuoni("⟦suoni.risposta_che_non_riesco_a⟧")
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
                        f"⟦suoni.la_generazione_ha_superato_il|durata=_durata(scadenza - inizio)⟧"
                    )
                try:
                    lavoro = await self._chiedi(sessione, "GET", f"{radice}/poll_status/{id_lavoro}", lettura=120)
                    errori = 0
                except ErroreSuoni as errore:
                    if errore.http == 404:
                        in_corso = False
                        raise ErroreSuoni(
                            "⟦suoni.sa3_server_e_stato_chiuso⟧"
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
                    raise ErroreSuoni(f"⟦suoni.sa3_server_ha_segnalato_un|lavoro=lavoro.get('error') or "⟦suoni.nessun_dettaglio⟧"⟧")

                # Passi conclusi: valgono solo durante la generazione (nelle altre fasi "step" conta altro).
                fatti, totale = int(_numero(lavoro.get("step"))), int(_numero(lavoro.get("total_steps")))
                adesso = time.monotonic()
                if condizione == "generating" and fatti > ultimo_passo:
                    if quando_primo is None:
                        primo_passo, quando_primo = fatti, adesso
                    ultimo_passo, quando_ultimo = fatti, adesso

                descrizione = _FASI.get(condizione, condizione or "⟦suoni.in_corso⟧")
                if condizione == "generating":
                    if fatti <= 0:
                        descrizione = "⟦suoni.preparazione_modello_e_prompt⟧"
                    elif totale > 0:
                        descrizione += f"⟦suoni.passo_di|min=min(fatti + 1, totale)|totale=totale⟧"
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
                    nota = f"⟦suoni.stima_totale|durata=_durata(max(stima_fine, trascorso))⟧"
                else:
                    # Oltre la stima: CPU occupata da altro (chat, immagini) o valori delle Valves da correggere.
                    nota = f"⟦suoni.piu_lunga_della_stima_di_2|durata=_durata(stima_fine)⟧"

                if descrizione != ultimo_testo or adesso >= prossimo_stato:
                    await stato(f"⟦suoni.trascorsi|etichetta=etichetta|descrizione=descrizione|durata=_durata(trascorso)|nota=nota⟧")
                    ultimo_testo, prossimo_stato = descrizione, adesso + ogni
                await asyncio.sleep(pausa)
        except (ErroreSuoni, asyncio.CancelledError) as errore:
            # Tempo scaduto, rete caduta o "Stop" nella chat: non lasciare il lavoro a consumare CPU.
            if in_corso:
                fermato = await asyncio.shield(self._ferma(sessione, base, modello))
                if isinstance(errore, ErroreSuoni):
                    seguito = (
                        "⟦suoni.ho_fatto_chiudere_sa3_server⟧"
                        if fermato
                        else "⟦suoni.non_sono_riuscito_a_far_2⟧"
                    )
                    raise ErroreSuoni(f"{errore} {seguito}") from None
            raise
