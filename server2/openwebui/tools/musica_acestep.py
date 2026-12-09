"""
title: 🎵 Music (ACE-Step)
description: Songs with vocals and music from a text prompt and lyrics, made with ACE-Step 1.5 (acestep.cpp ace-server in the local ai container) and played in the chat; remixes, adds or extracts parts of a song of the conversation.
version: 0.9.0
"""

# Tool per Open WebUI (provato con la 0.13.4, chiamata degli strumenti "Native").
#
# Nota sull'intestazione: la riga "requirements" manca di proposito. aiohttp,
# pydantic e fastapi sono già nell'immagine di Open WebUI, e ogni pacchetto
# elencato lì fa partire un "pip install" a ogni caricamento del tool.
#
# Flusso di ace-server (un job alla volta, tutto asincrono):
#   1. POST /lm      -> {"id": ...}   il modello linguistico compone (metadati + codici audio)
#   2. GET  /job?id= -> {"status": "running" | "done" | "failed" | "cancelled"}
#   3. GET  /job?id=&result=1 -> lista JSON, si usa l'elemento [0]
#   4. POST /synth con quel JSON (+ output_format "mp3") -> id, attesa, risultato
#   Il risultato di /synth è "multipart/mixed" (boundary fisso): una parte
#   audio/mpeg e una parte con i latenti. Qui si tiene solo la parte audio.
#   La variante "lampo" salta i punti 1-3: POST /synth senza "audio_codes"
#   (come examples/dit-only.json di acestep.cpp), la DiT parte dal silenzio.
#
# Rifare una canzone, varianti base e LoRA:
#   - rifai_canzone: rifà una canzone della conversazione (l'ultima fatta qui, presa dal player, o un file audio
#     allegato) in quattro modi: remix (task "cover", nuovo stile), aggiungi (lego: una parte nuova sopra la base),
#     estrai (extract: una parte sola), completa (complete: l'arrangiamento intorno a una parte isolata). Una sola
#     richiesta POST /synth multipart (parti "request" e "audio"): niente composizione, il contesto è l'audio stesso.
#   - varianti base e base-xl (DiT base a 50 passi): aggiungi, estrai e completa le vogliono (turbo e SFT non le
#     sanno fare). Valvole variante_rifai (remix, predefinita veloce) e variante_base (gli altri modi, base).
#   - menu «🎸 Stile» dell'utente con le LoRA di ace-server (valvola stili_musica, 'Nome=famiglia:adapter[:scala]+…|
#     parole chiave'): si prende l'adapter della famiglia della variante scelta; se manca, si passa a una variante
#     che ce l'ha e lo si dice. ace-server legge adapter e DiT solo all'avvio.
#
# Nomi dei campi e valori ammessi letti nei
# sorgenti di acestep.cpp, commit 973517b (request.cpp, pipeline-lm.cpp,
# pipeline-synth-ops.cpp, metadata-fsm.h, ace-server.cpp):
#   - metadati completi: parametri keyscale e timesignature. Con bpm, durata,
#     tonalità e tempo tutti presenti (più il testo) il modello linguistico salta
#     il ragionamento (CoT) e scrive solo i codici audio; use_cot_caption=false:
#     la descrizione dello stile arriva alla sintesi così com'è;
#   - variante "lampo": senza modello linguistico, una sola fase;
#   - valvole lm_model_bozza, lm_costo, lm_costo_bozza (modello linguistico senza
#     toccare il codice) e passi_finale (passi delle varianti SFT);
#   - prima di partire si controlla su GET /props che i file dei modelli ci siano.
#
# Le preferenze dell'utente (UserValves) sono menu a
# tendina (in Open WebUI: lista di valori nello schema, "enum"): variante, modello
# linguistico, modello linguistico della bozza, passi di finale e massima. La stella
# segna le scelte consigliate. Il primo pezzo dell'etichetta (prima di "·") è il valore;
# il resto è solo descrizione, quindi le etichette si possono riscrivere senza toccare il
# codice. "predefinit…" = vale la valvola dell'amministratore.

import asyncio
import base64
import html
import json
import re
import time
import unicodedata

import aiohttp
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

# Una sola generazione alla volta da questo Open WebUI: ace-server lavora
# comunque un job per volta, così chi aspetta vede "in coda" invece di un
# conteggio che non avanza.
_CODA = asyncio.Lock()

# Varianti della parte musicale (DiT).
# nome -> (file, passi, shift, costo della DiT rispetto alla turbo 2B a 8 passi, descrizione per lo stato)
# Il costo serve solo per la stima dei tempi (vedi _stima): XL turbo misurata 2,2 s per secondo di musica
# contro 0,8 della turbo 2B; le SFT fanno 50 passi invece di 8. Per "finale" e "massima"
# i passi veri vengono dalla valvola passi_finale: quelli scritti qui sono il riferimento del costo.
_VARIANTI = {
    # "lampo": nessun modello linguistico (vedi _SENZA_LM). POST /synth senza codici audio: la DiT lavora
    # dal silenzio, guidata solo da stile, testo e metadati. È la più rapida perché manca tutta la
    # composizione; la qualità (struttura, voce in italiano) è da giudicare a orecchio: nessuna misura.
    "lampo": ("acestep-v15-turbo-Q4_K_M.gguf", 8, 3.0, 1.0, "turbo 2B senza modello linguistico, una sola fase"),
    # "bozza": come "veloce" ma con il modello linguistico piccolo (valvola lm_model_bozza, 1.7B invece di 4B):
    # composizione circa 20 s più rapida su 30 s di musica, un po' meno curata.
    # Il CFG 1.0 nella fase 2 dell'LM era stato provato: sulla CPU fa risparmiare solo 2-3 s.
    "bozza": ("acestep-v15-turbo-Q4_K_M.gguf", 8, 3.0, 1.0, "turbo 2B con modello linguistico piccolo, per provare idee"),
    # In ordine di qualità crescente. Punteggi: test indipendente su 4 modelli (inglese, GPU);
    # le due versioni "plus" (fusioni sftturbo50 della community) non sono misurate: si dichiarano
    # un po' più ricche della turbo corrispondente, allo stesso costo.
    "veloce": ("acestep-v15-turbo-Q4_K_M.gguf", 8, 3.0, 1.0, "turbo 2B, la più rapida (punteggio 4,07)"),
    "veloce-plus": ("acestep-v15-sftturbo50-Q8_0.gguf", 8, 3.0, 1.0, "sftturbo50 2B, rapida con più dettaglio"),
    "alta": ("acestep-v15-xl-turbo-Q4_K_M.gguf", 8, 3.0, 2.7, "XL turbo, miglior rapporto qualità/tempo (4,37)"),
    "alta-plus": ("acestep-v15-xl-sftturbo50-Q4_K_M.gguf", 8, 3.0, 2.7, "XL sftturbo50, come alta con timbro più ricco"),
    "finale": ("acestep-v15-sft-Q4_K_M.gguf", 50, 1.0, 6.25, "SFT 2B a {passi} passi (4,80 a 50 passi)"),
    "massima": ("acestep-v15-xl-sft-Q4_K_M.gguf", 50, 1.0, 17.0, "XL SFT a {passi} passi, la migliore e la più lenta (4,90 a 50 passi)"),
    # DiT base (0.9.0): le uniche che sanno aggiungere, estrarre e completare una parte (docs/ARCHITECTURE.md di
    # acestep.cpp); non sono nel menu, le sceglie rifai_canzone (valvola variante_base) o le LoRA addestrate sulla base.
    "base": ("acestep-v15-base-Q4_K_M.gguf", 50, 1.0, 6.25, "base 2B a 50 passi"),
    "base-xl": ("acestep-v15-xl-base-Q4_K_M.gguf", 50, 1.0, 17.0, "XL base a 50 passi"),
}
# Famiglia di ogni variante per le LoRA (un adapter funziona solo sulla DiT su cui è stato addestrato)
_FAMIGLIA = {
    "lampo": "2b", "bozza": "2b", "veloce": "2b", "veloce-plus": "2b", "finale": "2b-sft", "base": "2b-base",
    "alta": "xl", "alta-plus": "xl", "massima": "xl-sft", "base-xl": "xl-base",
}  # fmt: skip
# Variante da usare per ogni famiglia quando lo stile chiede di cambiarla
_VARIANTE_DI = {"2b": "veloce", "xl": "alta", "2b-sft": "finale", "xl-sft": "massima", "2b-base": "base", "xl-base": "base-xl"}
# Menu «🎸 Stile»: l'elenco lo scrive owui/icone.py dalle LoRA presenti (voci_en.py)
_NESSUNO_STILE = "nessuno · senza LoRA"
_OPZIONI_STILE = [_NESSUNO_STILE] + ['Pop · genere', 'Rock · genere', 'Jazz · genere', 'Hip Hop · genere', 'EDM · genere', 'Lo-Fi · genere', 'Metal · genere', 'Folk · genere', 'Funk · genere', 'Synthwave · genere', 'Ambient · genere', 'R&B · genere', 'Più aggressivo · cursore, XL base', 'Più delicato · cursore, XL base', 'Più energico · cursore, XL base', 'Più calmo · cursore, XL base', 'Voce maschile · cursore, XL base', 'Voce femminile · cursore, XL base', 'Coro · cursore, XL base', 'Voce solista · cursore, XL base', 'Voce morbida · cursore, XL base', 'Voce proiettata · cursore, XL base', 'Parlato · cursore, XL base', 'Cantato · cursore, XL base', 'Suono digitale · cursore, XL base', 'Suono acustico · cursore, XL base', 'Suono da studio · cursore, XL base', 'Suono lo-fi · cursore, XL base', 'Stereo largo · cursore, XL base', 'Stereo stretto · cursore, XL base', 'Più allegro · cursore, XL base', 'Più ballabile · cursore, XL base', 'Più veloce · cursore, XL base', 'Più batteria · cursore, XL base', 'Più bassi · cursore, XL base', 'Voce profonda · cursore, XL base', 'Voce più matura · cursore, XL base', 'Voce vicina · cursore, XL base', 'Più riverbero · cursore, XL base', 'Vecchia radio · cursore, XL base']
# rifai_canzone: modo -> (task di ace-server, verbo per lo stato)
_MODI = {
    "remix": ("cover", "remix"), "cover": ("cover", "remix"), "rifai": ("cover", "remix"),
    "add": ("lego", "aggiunta di una parte"), "aggiungi": ("lego", "aggiunta di una parte"), "lego": ("lego", "aggiunta di una parte"),
    "extract": ("extract", "estrazione di una parte"), "estrai": ("extract", "estrazione di una parte"),
    "complete": ("complete", "arrangiamento intorno alla parte"), "completa": ("complete", "arrangiamento intorno alla parte"),
}  # fmt: skip
_TRACCE = {
    "vocals": "vocals", "voce": "vocals", "voci": "vocals", "vocal": "vocals", "canto": "vocals",
    "backing_vocals": "backing_vocals", "backing vocals": "backing_vocals", "cori": "backing_vocals", "coro": "backing_vocals",
    "drums": "drums", "batteria": "drums", "bass": "bass", "basso": "bass", "guitar": "guitar", "chitarra": "guitar",
    "keyboard": "keyboard", "keyboards": "keyboard", "piano": "keyboard", "pianoforte": "keyboard", "tastiere": "keyboard",
    "percussion": "percussion", "percussioni": "percussion", "strings": "strings", "archi": "strings",
    "synth": "synth", "sintetizzatore": "synth", "fx": "fx", "effetti": "fx", "brass": "brass", "ottoni": "brass",
    "woodwinds": "woodwinds", "fiati": "woodwinds", "legni": "woodwinds",
}  # fmt: skip
# Varianti senza la fase di composizione: niente POST /lm, una sola fase
_SENZA_LM = {"lampo"}
# Varianti che usano il modello linguistico piccolo (valvole lm_model_bozza e lm_costo_bozza);
# le altre usano lm_model e lm_costo
_LM_BOZZA = {"bozza"}
# Menu a tendina delle preferenze dell'utente. Tempi per 60 s di canzone con tutti i metadati (di riferimento:
# la valvola correzione_stima li adatta al server).
_PREDEFINITA = "predefinita (scelta dall'amministratore)"
_PREDEFINITO = "predefinito (scelto dall'amministratore)"
_PREDEFINITI = "predefiniti (scelti dall'amministratore)"
_OPZIONI_VARIANTE = [
    _PREDEFINITA,
    "lampo · ~0:30 per 60 s · turbo 2B senza il modello linguistico che compone: per sentire subito un'idea, struttura più semplice",
    "bozza · ~0:35 per 60 s · turbo 2B con il modello linguistico piccolo: provare testo e stile prima della versione buona",
    "veloce · ~0:45 per 60 s · turbo 2B: canzone completa, buona per l'uso di tutti i giorni",
    "veloce-plus · ~0:50 per 60 s · sftturbo50 2B: come veloce, con più dettaglio negli strumenti",
    "⭐ alta · ~0:55 per 60 s · XL turbo (4B): il miglior rapporto qualità/tempo",
    "alta-plus · ~1:05 per 60 s · XL sftturbo50: come alta, timbro più ricco",
    "finale · ~1:10 per 60 s · SFT 2B a 32 passi: più curata, per la versione da tenere",
    "massima · ~1:40 per 60 s · XL SFT a 32 passi: la qualità migliore, la più lenta",
]
# modello linguistico: etichetta -> (file, tempo della composizione rispetto al 4B Q8_0, misurato)
# sul server ci sono solo 4B Q6_K e 1.7B Q8_0
_LM_FILE = {
    "4B Q6_K": ("acestep-5Hz-lm-4B-Q6_K.gguf", 0.8),
    "1.7B Q8_0": ("acestep-5Hz-lm-1.7B-Q8_0.gguf", 0.48),
}
_DESCRIZIONE_LM = {
    "4B Q6_K": "il più fedele · ~20 s per 60 s",
    "1.7B Q8_0": "piccolo e rapido · ~12 s per 60 s",
}


def _opzioni_lm(consigliati: set) -> list:
    return [_PREDEFINITO] + [
        ("⭐ " if nome in consigliati else "") + f"{nome} · {_DESCRIZIONE_LM[nome]}" for nome in _LM_FILE
    ]


_OPZIONI_LM = _opzioni_lm({"4B Q6_K"})
_OPZIONI_LM_BOZZA = _opzioni_lm({"1.7B Q8_0"})
_OPZIONI_PASSI = [
    _PREDEFINITI,
    "20 · il più rapido, qualità da ascoltare",
    "24",
    "⭐ 32 · scelto · finale ~1:10 per 60 s",
    "40",
    "50 · valore di riferimento · finale ~1:35 per 60 s",
    "64",
    "80",
    "100 · il massimo di ace-server",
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


# Varianti i cui passi vengono dalla valvola passi_finale (le SFT; le turbo sono distillate per 8 passi)
_PASSI_DA_VALVOLA = {"finale", "massima"}
_SINONIMI = {"turbo": "veloce", "rapida": "veloce", "prova": "bozza", "draft": "bozza", "ricco": "veloce-plus",
             "xl": "alta", "xl-turbo": "alta", "xl-ricco": "alta-plus", "qualita": "finale", "qualità": "finale",
             "sft": "finale", "xl-sft": "massima", "max": "massima",
             "senza-lm": "lampo", "no-lm": "lampo", "istantanea": "lampo", "istantaneo": "lampo",
             "immediata": "lampo", "flash": "lampo"}


def _variante(nome: str) -> str:
    n = "-".join(str(nome or "").strip().lower().replace("_", " ").split())
    n = _SINONIMI.get(n, n)
    return n if n in _VARIANTI else ""


# Errori di rete consecutivi tollerati mentre si interroga lo stato del job.
_MAX_ERRORI_POLLING = 5

_BOUNDARY_PREDEFINITO = "ace-batch-boundary"

_LINGUE = {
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
_LINGUE_VALIDE = frozenset(
    "ar az bg bn ca cs da de el en es fa fi fr he hi hr ht hu id is it ja ko la lt ms ne nl no "
    "pa pl pt ro ru sa sk sr sv sw ta te th tl tr uk ur vi yue zh".split()
)
# Tempo della battuta: solo il numeratore, come stringa
_TEMPI_VALIDI = ("2", "3", "4", "6")
# Tonalità: nota da A a G, alterazione "#" o "b" facoltativa, spazio, "major" o "minor"
_NOTE_ITALIANE = {"do": "C", "re": "D", "mi": "E", "fa": "F", "sol": "G", "la": "A", "si": "B"}
_ALTERAZIONI = {"#": "#", "sharp": "#", "diesis": "#", "b": "b", "flat": "b", "bemolle": "b"}
_TONALITA = re.compile(
    r"(do|re|mi|fa|sol|la|si|[a-g])[\s-]?(#|b|sharp|flat|diesis|bemolle)?[\s-]?(major|maj|maggiore|minor|min|minore|m)?",
    re.IGNORECASE,
)


def _stima(
    durata: float,
    variante: str,
    correzione: float = 1.0,
    passi: int = 0,
    costo_lm: float = 1.0,
    metadati_completi: bool = False,
):
    """Stima (composizione, sintesi) in secondi a macchina libera, build con GGML_LLAMAFILE.

    Composizione: una parte fissa (il modello linguistico scrive metadati e testo) più i codici
    audio, 5 al secondo; costo_lm è il tempo del modello linguistico in uso rispetto al 4B Q8_0
    (valvole lm_costo e lm_costo_bozza). Le varianti senza modello linguistico hanno composizione 0.
    Sintesi: caricamenti e parte fissa, più DiT e decodifica VAE che crescono con la durata; il costo
    della DiT è proporzionale ai passi (passi > 0: passi veri, se diversi da quelli della tabella).
    Valori della tabella di riferimento; su questo server li riduce la valvola correzione_stima.
    """
    _, passi_tabella, _, costo_dit, _ = _VARIANTI.get(variante, _VARIANTI["veloce"])
    if passi > 0:
        costo_dit *= passi / passi_tabella
    fissa = 2.0 if metadati_completi else 8.0
    composizione = 0.0 if variante in _SENZA_LM else (fissa + 0.77 * durata) * costo_lm
    sintesi = 5.0 + durata * (0.45 + 0.57 * costo_dit)
    return composizione * correzione, sintesi * correzione


class ErroreMusica(Exception):
    """Errore con un messaggio già pronto per l'utente (in italiano)."""

    def __init__(self, messaggio: str, definitivo: bool = True):
        super().__init__(messaggio)
        # definitivo=False: errore di rete passeggero, durante l'attesa si riprova
        self.definitivo = definitivo


def _mmss(secondi: float) -> str:
    secondi = max(0, int(round(secondi)))
    return f"{secondi // 60}:{secondi % 60:02d}"


def _pulisci_testo(lyrics: str) -> str:
    testo = (lyrics or "").replace("\r\n", "\n").replace("\r", "\n")
    # Alcuni modelli mandano "\n" letterali invece degli a capo veri.
    if "\n" not in testo and "\\n" in testo:
        testo = testo.replace("\\n", "\n")
    testo = testo.strip()
    if testo.lower().strip("[]() .") in ("instrumental", "strumentale"):
        return "[Instrumental]"
    return testo


def _codice_lingua(language: str) -> str:
    lingua = str(language or "").strip().lower()
    lingua = _LINGUE.get(lingua, lingua)
    # Di "pt-br" o "zh_cn" conta la prima parte. Fuori dall'elenco di ace-server: vuoto, e la lingua
    # la riconosce il modello linguistico (senza modello linguistico la sintesi riceve "unknown").
    lingua = re.split(r"[-_]", lingua)[0]
    return lingua if lingua in _LINGUE_VALIDE else ""


def _tonalita(keyscale) -> str:
    """Tonalità nella forma che ace-server conosce ("C major", "F# minor", "Bb major"); vuoto se non si capisce."""
    testo = " ".join(str(keyscale or "").replace("♯", "#").replace("♭", "b").split())
    trovato = _TONALITA.fullmatch(testo)
    if not trovato:
        return ""
    nota, alterazione, modo = trovato.groups()
    nota = _NOTE_ITALIANE.get(nota.lower(), nota.upper())
    alterazione = _ALTERAZIONI.get((alterazione or "").lower(), "")
    # "Am" è minore, "AM" maggiore; senza modo si intende maggiore.
    minore = modo == "m" or (modo or "").lower() in ("minor", "min", "minore")
    return f"{nota}{alterazione} {'minor' if minore else 'major'}"


def _tempo(timesignature) -> str:
    """Numeratore del tempo come lo vuole ace-server ("2", "3", "4" o "6"; "3/4" diventa "3"); vuoto se diverso."""
    if isinstance(timesignature, (int, float)) and not isinstance(timesignature, bool):
        timesignature = int(timesignature)
    trovato = re.fullmatch(r"\s*(\d{1,2})\s*(?:/\s*\d{1,2})?\s*", str(timesignature or ""))
    return trovato.group(1) if trovato and trovato.group(1) in _TEMPI_VALIDI else ""


def _nome_file(titolo: str) -> str:
    base = unicodedata.normalize("NFKD", titolo or "").encode("ascii", "ignore").decode()
    base = re.sub(r"[^A-Za-z0-9]+", "-", base).strip("-").lower()[:60]
    return (base or "canzone") + ".mp3"


def _estrai_audio(corpo: bytes, tipo_contenuto: str) -> bytes:
    """Toglie l'involucro multipart di /synth e restituisce solo i byte MP3."""
    tipo = (tipo_contenuto or "").lower()
    audio = corpo
    if tipo.startswith("multipart/") or corpo.startswith(b"--" + _BOUNDARY_PREDEFINITO.encode()):
        trovato = re.search(r'boundary="?([^";]+)"?', tipo_contenuto or "")
        boundary = (trovato.group(1) if trovato else _BOUNDARY_PREDEFINITO).encode()
        delimitatore = b"--" + boundary
        audio = b""
        posizione = corpo.find(delimitatore)
        while posizione != -1:
            inizio_intestazioni = posizione + len(delimitatore)
            if corpo[inizio_intestazioni : inizio_intestazioni + 2] == b"--":
                break  # delimitatore di chiusura
            fine_intestazioni = corpo.find(b"\r\n\r\n", inizio_intestazioni)
            if fine_intestazioni == -1:
                break
            intestazioni = corpo[inizio_intestazioni:fine_intestazioni].decode("latin-1").lower()
            inizio_dati = fine_intestazioni + 4
            fine_dati = corpo.find(b"\r\n" + delimitatore, inizio_dati)
            if fine_dati == -1:
                fine_dati = len(corpo)
            if "content-type: audio/" in intestazioni:
                audio = corpo[inizio_dati:fine_dati]
                break
            posizione = corpo.find(delimitatore, fine_dati)
    # Un MP3 comincia con un tag ID3 oppure con il sync di un frame MPEG.
    if len(audio) < 1024 or not (audio[:3] == b"ID3" or (audio[0] == 0xFF and (audio[1] & 0xE0) == 0xE0)):
        raise ErroreMusica("ace-server ha risposto, ma il risultato non contiene un file MP3 valido.")
    return audio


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
  h2 { font-size: 0.78rem; text-transform: uppercase; letter-spacing: 0.06em; color: var(--tenue); margin: 14px 0 4px; }
  .stile { font-size: 0.92rem; margin: 0; overflow-wrap: anywhere; }
  details { margin-top: 12px; }
  summary { cursor: pointer; font-size: 0.92rem; font-weight: 600; }
  .testo {
    white-space: pre-wrap; overflow-wrap: anywhere; font-size: 0.92rem; margin: 8px 0 0;
    padding: 12px 14px; background: var(--riquadro); border: 1px solid var(--bordo); border-radius: 10px;
  }
  .piede { font-size: 0.78rem; color: var(--tenue); margin: 12px 0 0; }
</style>
</head>
<body>
<div class="scheda">
  <h1>__TITOLO__</h1>
  <p class="meta">__META__</p>
  <audio id="player" controls preload="metadata" src="data:audio/mpeg;base64,__AUDIO__"></audio>
  <p class="azioni"><a id="scarica" href="#" download="__FILE__">Scarica l'MP3</a> <span class="meta">(__PESO__)</span></p>
  <p class="avviso" id="avviso">Il browser non riesce a riprodurre l'audio qui dentro: usa "Scarica l'MP3".</p>
  <h2>Stile</h2>
  <p class="stile">__STILE__</p>
  <details>
    <summary>Testo della canzone</summary>
    <div class="testo">__TESTO__</div>
  </details>
  <p class="piede">__PIEDE__</p>
</div>
<script>
  (function () {
    var player = document.getElementById('player');
    var scarica = document.getElementById('scarica');
    var datiUrl = player.getAttribute('src');
    var blobUrl = null;
    // Il link di download usa un Blob: i data URL lunghi non sempre si scaricano.
    try {
      var binario = atob(datiUrl.slice(datiUrl.indexOf(',') + 1));
      var byte = new Uint8Array(binario.length);
      for (var i = 0; i < binario.length; i++) byte[i] = binario.charCodeAt(i);
      blobUrl = URL.createObjectURL(new Blob([byte], { type: 'audio/mpeg' }));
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


def _pagina_html(titolo: str, meta: str, stile: str, testo: str, piede: str, mp3: bytes) -> str:
    peso = f"{len(mp3) / 1048576:.1f} MB".replace(".", ",")
    parti = {
        "__TITOLO__": html.escape(titolo),
        "__META__": html.escape(meta),
        "__FILE__": html.escape(_nome_file(titolo), quote=True),
        "__PESO__": peso,
        "__STILE__": html.escape(stile),
        "__TESTO__": html.escape(testo),
        "__PIEDE__": html.escape(piede),
    }
    pagina = _PAGINA
    for segnaposto, valore in parti.items():
        pagina = pagina.replace(segnaposto, valore)
    # Per ultimo l'audio: è la parte grossa e in base64 non può contenere segnaposto.
    return pagina.replace("__AUDIO__", base64.b64encode(mp3).decode("ascii"))


class Tools:
    class Valves(BaseModel):
        ace_server_url: str = Field(title="🔌 Indirizzo di ace-server", 
            default="http://10.0.0.30:8085",
            description="Indirizzo di ace-server (acestep.cpp), come lo vede il container di Open WebUI.",
        )
        lm_model: str = Field(title="✍️ Modello linguistico", 
            default="acestep-5Hz-lm-4B-Q6_K.gguf",
            description="File del modello linguistico (LM) di ACE-Step per tutte le varianti tranne bozza e lampo. Sul server ci sono solo acestep-5Hz-lm-4B-Q6_K.gguf e acestep-5Hz-lm-1.7B-Q8_0.gguf. Vuoto = lo sceglie ace-server (il primo LM in ordine alfabetico nella sua cartella dei modelli).",
        )
        lm_costo: float = Field(title="🧮 Stima: costo del modello linguistico", 
            default=0.8,
            description="Per la stima dei tempi: durata della composizione con lm_model rispetto al 4B Q8_0 (Q6_K 0,8, 1.7B 0,48). Da ritoccare quando si cambia lm_model.",
        )
        # 1.7B: 31-38 s contro i 51-59 s del 4B su 30 s di musica
        lm_model_bozza: str = Field(title="📝 Modello linguistico della bozza", 
            default="acestep-5Hz-lm-1.7B-Q8_0.gguf",
            description="File del modello linguistico della variante bozza. Vuoto = lo stesso delle altre varianti (lm_model e lm_costo).",
        )
        lm_costo_bozza: float = Field(title="🧮 Stima: costo del modello della bozza", 
            default=0.5,
            description="Per la stima dei tempi: durata della composizione con lm_model_bozza rispetto al 4B Q8_0 (1.7B Q8_0 = 0,48, 0.6B Q8_0 = 0,24). Da ritoccare quando si cambia lm_model_bozza.",
        )
        passi_finale: int = Field(title="👣 Passi di finale e massima", 
            default=32,
            description="Passi della DiT per le varianti finale e massima (modelli SFT), da 1 a 100. 32 scelto dopo l'ascolto (50 è il riferimento, circa il 30% più lento). La stima dei tempi segue questo valore.",
        )
        variante_predefinita: str = Field(title="🎼 Variante predefinita", 
            default="alta",
            description="Variante usata quando né la chat né l'utente ne indicano una. In ordine di qualità: lampo (senza modello linguistico), bozza, veloce, veloce-plus, alta, alta-plus, finale, massima.",
        )
        variante_rifai: str = Field(title="🔁 Variante del remix", 
            default="veloce",
            description="Variante del remix di rifai_canzone (task cover): di norma una turbo, un remix prende 2-4 minuti. Gli altri modi usano variante_base.",
        )
        variante_base: str = Field(title="🧱 Variante per aggiungere, estrarre, completare", 
            default="base",
            description="Variante per aggiungere, estrarre e completare una parte (rifai_canzone): solo le DiT base lo sanno fare (base = 2B, base-xl = XL, più lenta).",
        )
        stili_musica: str = Field(title="🎸 Stili (LoRA) per famiglia", 
            default="",
            description="LoRA del menu «🎸 Stile»: 'Nome=famiglia:adapter[:scala]+famiglia:adapter[:scala]|parole chiave', voci separate da punto e virgola. Famiglie: 2b (lampo, bozza, veloce, veloce-plus), xl (alta, alta-plus), 2b-sft (finale), xl-sft (massima), 2b-base (base), xl-base (base-xl). Adapter = nome che ace-server elenca in /props.",
        )
        guidance_scale: float = Field(title="🧭 Guidance scale", default=1.0, description="Guidance scale della sintesi (1.0 = CFG spento, il più veloce).")
        default_duration: int = Field(title="🕒 Durata predefinita", 
            default=60,
            description="Durata in secondi quando il modello della chat non la indica.",
        )
        max_duration: int = Field(title="🕒 Durata massima", 
            default=180,
            description="Durata massima in secondi: le richieste più lunghe vengono accorciate.",
        )
        mp3_bitrate: int = Field(title="💾 Bitrate dell'MP3", 
            default=128,
            description="Bitrate dell'MP3 in kbps. L'audio resta salvato dentro la chat: 128 kbps sono circa 1 MB al minuto.",
        )
        poll_interval: float = Field(title="🔁 Intervallo di controllo", 
            default=2.0,
            description="Ogni quanti secondi chiedere ad ace-server lo stato del job.",
        )
        status_interval: float = Field(title="📣 Intervallo della riga di stato", 
            default=5.0,
            description="Ogni quanti secondi aggiornare la riga di stato nella chat.",
        )
        timeout: int = Field(title="⏳ Tempo massimo", 
            default=1800,
            description="Tempo massimo in secondi per una generazione; oltre, il job viene annullato.",
        )
        http_timeout: int = Field(title="⏳ Tempo massimo di una richiesta", 
            default=30,
            description="Tempo massimo in secondi per una singola richiesta HTTP ad ace-server.",
        )
        correzione_stima: float = Field(title="🧮 Correzione della stima", 
            default=0.3,
            description="Moltiplica la stima dei tempi mostrata nello stato (1.0 = tabella di riferimento; 0 = nessuna stima). Dopo la composizione la stima della sintesi si corregge da sola in base a quanto è durata.",
        )

    class UserValves(BaseModel):
        # str con "enum" nello schema (non Literal): Open WebUI mostra il menu a tendina, e un valore
        # salvato che non è fra le scelte non fa fallire la validazione (si ricade sul predefinito).
        variante: str = Field(title="🎼 Variante", 
            default=_PREDEFINITA,
            description="La tua variante preferita, in ordine di qualità (⭐ = consigliate). Se nel messaggio chiedi una variante, vale quella.",
            json_schema_extra={"enum": _OPZIONI_VARIANTE},
        )
        modello_linguistico: str = Field(title="✍️ Modello linguistico", 
            default=_PREDEFINITO,
            description="Modello linguistico che compone la canzone (tutte le varianti tranne bozza e lampo). Pesa poco sul tempo totale (⭐ = consigliati).",
            json_schema_extra={"enum": _OPZIONI_LM},
        )
        modello_linguistico_bozza: str = Field(title="📝 Modello linguistico della bozza", 
            default=_PREDEFINITO,
            description="Modello linguistico della variante bozza (⭐ = consigliati).",
            json_schema_extra={"enum": _OPZIONI_LM_BOZZA},
        )
        passi_finale: str = Field(title="👣 Passi di finale e massima", 
            default=_PREDEFINITI,
            description="Passi della sintesi per le varianti finale e massima: meno passi = più rapida (⭐ = consigliati).",
            json_schema_extra={"enum": _OPZIONI_PASSI},
        )
        stile_musicale: str = Field(title="🎸 Stile", 
            default=_NESSUNO_STILE,
            description="Stile LoRA (genere, voce, suono): si usa la versione per la variante scelta; se per quella variante non c'è, si passa a una che ce l'ha.",
            json_schema_extra={"enum": _OPZIONI_STILE},
        )

    def __init__(self):
        self.valves = self.Valves()

    # ------------------------------------------------------------------
    # Metodo esposto al modello della chat
    # ------------------------------------------------------------------
    async def genera_canzone(
        self,
        caption: str,
        lyrics: str,
        language: str = "it",
        duration: int = 0,
        bpm: int = 0,
        title: str = "",
        variante: str = "",
        keyscale: str = "",
        timesignature: str = "",
        __event_emitter__=None,
        __user__=None,
    ):
        """Compose a real song (music + sung vocals) with ACE-Step and show it in an audio player. Write the full lyrics and the style yourself first; always give bpm, keyscale and timesignature (composition is faster). About 1 min per 60 s of music: call once, if it fails report the error without retrying, then answer in one short sentence (no lyrics, no links).

        :param caption: Style in English, 1-2 sentences: genre, instruments, mood, tempo, voice. No lyrics here.
        :param lyrics: Full lyrics in the sung language; each section starts with a tag line such as [Verse 1], [Chorus], [Bridge]; short lines, a blank line between sections; about 4 lines per 15 s. Instrumental: "[Instrumental]".
        :param language: Sung language: it, en, fr, es, de or cs.
        :param duration: Seconds, 10-180 (0 = 60).
        :param bpm: Beats per minute, 30-300.
        :param title: Short title.
        :param variante: Leave empty unless the user asks for speed or quality. Fastest to best (seconds per 60 s): "lampo" 30, "bozza" 35, "veloce" 45, "veloce-plus" 50, "alta" 55, "alta-plus" 65, "finale" 70, "massima" 100.
        :param keyscale: E.g. "C major", "F# minor".
        :param timesignature: Beats per bar: "2", "3", "4" or "6".
        """
        v = self.valves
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
            stile = " ".join((caption or "").split())
            if not stile:
                raise ErroreMusica(
                    "Manca la descrizione dello stile (caption): serve una frase in inglese con genere, strumenti e voce."
                )
            testo = _pulisci_testo(lyrics)
            lingua = _codice_lingua(language)
            titolo = " ".join((title or "").split())[:120] or "Canzone"

            try:
                durata = int(float(duration or 0))
            except (TypeError, ValueError):
                durata = 0
            massimo = max(10, int(v.max_duration))
            if durata <= 0:
                durata = int(v.default_duration)
            durata = max(10, min(durata, massimo))

            try:
                battiti = int(float(bpm or 0))
            except (TypeError, ValueError):
                battiti = 0
            if not 30 <= battiti <= 300:
                battiti = 0

            # Preferenze dell'utente (UserValves, menu a tendina)
            utente = _chiave_opzione(_valvola_utente(__user__, "variante"))
            scelta = _variante(variante) or _variante(utente) or _variante(v.variante_predefinita) or "veloce"
            scelta, adapter, nota_stile = self._stile_lora(__user__, scelta)
            file_dit, passi, shift, _, descrizione = _VARIANTI[scelta]
            senza_lm = scelta in _SENZA_LM
            if scelta in _PASSI_DA_VALVOLA:
                passi_utente = _chiave_opzione(_valvola_utente(__user__, "passi_finale"))
                try:
                    passi = int(passi_utente or v.passi_finale)
                except (TypeError, ValueError):
                    passi = 0
                # ace-server si ferma a 100 passi; con 0 sceglierebbe lui (50 per le SFT)
                if not 1 <= passi <= 100:
                    passi = 50
            descrizione = descrizione.format(passi=passi)

            tonalita_chiesta = _tonalita(keyscale)
            tempo_chiesto = _tempo(timesignature)
            avvisi = []  # aggiunti alla prima riga di stato
            if senza_lm and not testo:
                # Senza modello linguistico nessuno scrive il testo: "[Instrumental]" è la condizione
                # "senza voce" con cui la DiT è stata addestrata.
                testo = "[Instrumental]"
                avvisi.append("testo assente: brano strumentale")
            if testo == "[Instrumental]":
                lingua = "unknown"  # ace-server lo impone comunque per i brani strumentali

            # Nomi e tipi dei campi come li legge request.cpp di acestep.cpp: bpm e duration numeri,
            # keyscale, timesignature e vocal_language stringhe (un numero in timesignature verrebbe ignorato).
            richiesta = {
                "synth_model": file_dit,
                "caption": stile,
                "lyrics": testo,
                "vocal_language": lingua,
                "duration": durata,
                "inference_steps": int(passi),
                "guidance_scale": float(v.guidance_scale),
                "shift": float(shift),
            }
            self._applica_adapter(richiesta, adapter)
            if nota_stile:
                avvisi.append(nota_stile)
            if battiti:
                richiesta["bpm"] = battiti
            if tonalita_chiesta:
                richiesta["keyscale"] = tonalita_chiesta
            if tempo_chiesto:
                richiesta["timesignature"] = tempo_chiesto

            if senza_lm:
                costo_lm = 0.0
                # A /synth bastano stile e durata: i metadati mancanti arrivano alla DiT come "N/A"
                # (pipeline-synth-ops.cpp), quindi non si inventano valori: lo si dice e basta.
                mancanti = [
                    nome
                    for nome, valore in (("BPM", battiti), ("tonalità", tonalita_chiesta), ("tempo", tempo_chiesto))
                    if not valore
                ]
                if mancanti:
                    avvisi.append(f"senza {', '.join(mancanti)}: li decide la sintesi")
            else:
                file_lm, costo_lm = str(v.lm_model or "").strip(), v.lm_costo
                if scelta in _LM_BOZZA and str(v.lm_model_bozza or "").strip():
                    file_lm, costo_lm = str(v.lm_model_bozza).strip(), v.lm_costo_bozza
                lm_utente = _chiave_opzione(
                    _valvola_utente(__user__, "modello_linguistico_bozza" if scelta in _LM_BOZZA else "modello_linguistico")
                )
                if lm_utente in _LM_FILE:
                    file_lm, costo_lm = _LM_FILE[lm_utente]
                # Senza "lm_model" ace-server usa il suo predefinito (il primo LM in ordine alfabetico).
                if file_lm:
                    richiesta["lm_model"] = file_lm
                # La descrizione dello stile resta quella scritta dalla chat, non viene riscritta dall'LM.
                # Con testo, bpm, durata, tonalità e tempo tutti presenti l'LM salta del tutto il
                # ragionamento (pipeline-lm.cpp, has_all_metas) e genera subito i codici audio.
                richiesta["use_cot_caption"] = False
            try:
                costo_lm = max(0.0, float(costo_lm))
            except (TypeError, ValueError):
                costo_lm = 1.0
            # stessa condizione di has_all_metas in pipeline-lm.cpp
            completi = bool(testo.strip() and battiti and durata and tonalita_chiesta and tempo_chiesto)
            stime = _stima(durata, scelta, max(0.0, float(v.correzione_stima)), int(passi), costo_lm, completi)

            if _CODA.locked():
                await stato("Canzone in coda: un'altra generazione è in corso, attendo che finisca…")
            try:
                await asyncio.wait_for(_CODA.acquire(), timeout=max(30, int(v.timeout)))
            except asyncio.TimeoutError:
                raise ErroreMusica(
                    "Un'altra generazione sta occupando ace-server da troppo tempo: riprova più tardi."
                ) from None
            try:
                inizio = time.monotonic()
                await stato(f"Variante: {scelta} ({descrizione})" + "".join(f" · {avviso}" for avviso in avvisi))
                composto, mp3, tempi_fasi = await self._genera(richiesta, inizio, stato, stime, senza_lm)
            finally:
                _CODA.release()

            trascorso = time.monotonic() - inizio

            def numero(chiave):
                try:
                    return float(composto.get(chiave) or 0)
                except (TypeError, ValueError):
                    return 0.0

            durata_reale = numero("duration") or float(durata)
            bpm_reale = int(numero("bpm"))
            tonalita = str(composto.get("keyscale") or "").strip()
            lingua_reale = str(composto.get("vocal_language") or lingua or "").strip()
            testo_reale = str(composto.get("lyrics") or testo or "").strip() or "[Instrumental]"
            strumentale = testo_reale.lower() == "[instrumental]"

            meta = [f"{_mmss(durata_reale)} min"]
            if bpm_reale:
                meta.append(f"{bpm_reale} BPM")
            if tonalita:
                meta.append(tonalita)
            if lingua_reale and lingua_reale != "unknown" and not strumentale:
                meta.append(f"lingua {lingua_reale}")

            nome_variante = scelta + (f" a {passi} passi" if scelta in _PASSI_DA_VALVOLA else "")
            if senza_lm:
                # Una sola fase: il tempo totale è quello della sintesi.
                piede = (
                    f"Generata con ACE-Step 1.5 (variante {nome_variante}) in {_mmss(trascorso)} min: "
                    "solo sintesi, senza la fase di composizione."
                )
                pronta = f"Canzone pronta in {_mmss(trascorso)} min · una sola fase (sintesi, senza composizione)"
            else:
                piede = (
                    f"Generata con ACE-Step 1.5 (variante {nome_variante}) in {_mmss(trascorso)} min: "
                    f"composizione {_mmss(tempi_fasi['composizione'])}, sintesi {_mmss(tempi_fasi['sintesi'])}."
                )
                pronta = (
                    f"Canzone pronta in {_mmss(trascorso)} min · composizione {_mmss(tempi_fasi['composizione'])}"
                    f" · sintesi {_mmss(tempi_fasi['sintesi'])}"
                )

            pagina = _pagina_html(
                titolo=titolo,
                meta=" · ".join(meta),
                stile=stile,
                testo="Brano strumentale, senza testo." if strumentale else testo_reale,
                piede=piede,
                mp3=mp3,
            )

            await stato(pronta, finito=True)

            # Il modello della chat riceve solo questo riassunto, non l'HTML.
            contesto = {
                "stato": "ok",
                "messaggio": (
                    "Canzone generata. Il player audio con il pulsante di download è già visibile all'utente "
                    "sopra questa risposta. Rispondi con una frase breve: non ripetere il testo e non creare link."
                ),
                "titolo": titolo,
                "durata_secondi": round(durata_reale),
                "bpm": bpm_reale or None,
                "tonalita": tonalita or None,
                "lingua": lingua_reale or None,
                "tempo_di_generazione_secondi": round(trascorso),
                "tempo_composizione_secondi": None if senza_lm else round(tempi_fasi["composizione"]),
                "tempo_sintesi_secondi": round(tempi_fasi["sintesi"]),
                "variante": scelta,
                "passi_sintesi": int(passi),
                **({"stile_lora": adapter[0]} if adapter else {}),
                **({"nota_stile": nota_stile + ". Dillo all'utente."} if nota_stile else {}),
            }
            return HTMLResponse(content=pagina, headers={"Content-Disposition": "inline"}), contesto

        except ErroreMusica as errore:
            messaggio = str(errore)
        except asyncio.CancelledError:
            await stato("Generazione della canzone interrotta", finito=True)
            raise
        except Exception as errore:  # imprevisto: all'utente un messaggio, non un traceback
            messaggio = f"Errore imprevisto durante la generazione della canzone ({type(errore).__name__}: {errore})."

        await stato(f"Canzone non generata: {messaggio}", finito=True)
        # La chiave "error" fa segnare la chiamata come fallita a Open WebUI.
        return {
            "error": messaggio,
            "istruzioni": "Riferisci questo messaggio all'utente in italiano e non richiamare lo strumento da solo.",
        }

    async def rifai_canzone(
        self,
        mode: str = "remix",
        caption: str = "",
        track: str = "",
        lyrics: str = "",
        audio_url: str = "",
        title: str = "",
        variante: str = "",
        __event_emitter__=None,
        __user__=None,
        __request__=None,
        __metadata__=None,
        __chat_id__=None,
        __message_id__=None,
    ):
        """Rework a song of the conversation (the latest song made here, or an attached audio file). Modes: "remix" = same song in a new style; "add" = add one instrument part; "extract" = keep only one part (e.g. vocals); "complete" = build a full arrangement around an isolated part. Takes 2-10 minutes: call once, then answer in one short sentence.

        :param mode: "remix", "add", "extract" or "complete".
        :param caption: New style in English (remix, add, complete), like genera_canzone's caption.
        :param track: add/extract/complete: vocals, backing_vocals, drums, bass, guitar, keyboard, percussion, strings, synth, fx, brass or woodwinds; complete may join several with " | ".
        :param lyrics: Remix of a sung song: the song's lyrics (copy them from the conversation); empty for instrumentals.
        :param audio_url: An audio file "url" from the conversation; empty = the latest song.
        :param title: Short title.
        :param variante: Leave empty.
        """
        v = self.valves
        inizio = time.monotonic()

        async def stato(descrizione: str, finito: bool = False):
            if not __event_emitter__:
                return
            try:
                await __event_emitter__({"type": "status", "data": {"description": descrizione, "done": finito, "hidden": False}})
            except Exception:
                pass

        try:
            chiave_modo = "-".join(str(mode or "remix").strip().lower().split())
            if chiave_modo not in _MODI:
                raise ErroreMusica(f"modo «{mode}» sconosciuto: remix, add, extract o complete.")
            task, verbo = _MODI[chiave_modo]
            tracce = []
            for pezzo in re.split(r"[|,/+]| e | and ", str(track or "")):
                pezzo = " ".join(pezzo.strip().lower().replace("-", " ").split())
                if pezzo:
                    tracce.append(_TRACCE.get(pezzo, _TRACCE.get(pezzo.replace(" ", "_"), pezzo.replace(" ", "_"))))
            if task in ("lego", "extract", "complete") and not tracce:
                raise ErroreMusica("per aggiungere, estrarre o completare serve la parte (track), per esempio drums o vocals.")
            if task in ("lego", "extract") and len(tracce) > 1:
                tracce = tracce[:1]
            stile = " ".join((caption or "").split())
            if task == "cover" and not stile:
                raise ErroreMusica("per il remix serve il nuovo stile (caption), in inglese.")

            audio, nome_audio, tipo_audio, provenienza = await self._audio_di_partenza(
                audio_url, __request__, __user__, __metadata__, __chat_id__, __message_id__
            )
            # durata stimata dal peso (MP3 a 128 kbps; per gli altri formati è solo un'idea)
            durata = max(10.0, min(600.0, len(audio) / 16000.0)) if "mpeg" in tipo_audio or nome_audio.endswith(".mp3") else 60.0

            if task == "cover":
                scelta = _variante(variante) or _variante(v.variante_rifai) or "veloce"
            else:
                scelta = _variante(variante) if _FAMIGLIA.get(_variante(variante), "").endswith("base") else ""
                scelta = scelta or (_variante(v.variante_base) if _FAMIGLIA.get(_variante(v.variante_base), "").endswith("base") else "") or "base"
            scelta, adapter, nota_stile = self._stile_lora(__user__, scelta, solo_base=task != "cover")
            file_dit, passi, shift, _, descrizione = _VARIANTI[scelta]
            if scelta in _PASSI_DA_VALVOLA:
                passi = max(1, min(100, int(v.passi_finale or 50)))
            descrizione = descrizione.format(passi=passi)

            testo = _pulisci_testo(lyrics) if task == "cover" else ""
            if task == "lego" and tracce[0] not in ("vocals", "backing_vocals"):
                testo = "[Instrumental]"
            richiesta = {
                "synth_model": file_dit,
                "task_type": task,
                "caption": stile,
                "lyrics": testo,
                "inference_steps": int(passi),
                "guidance_scale": float(v.guidance_scale),
                "shift": float(shift),
                "output_format": "mp3",
                "mp3_bitrate": int(v.mp3_bitrate),
            }
            if tracce:
                richiesta["track"] = " | ".join(tracce) if task == "complete" else tracce[0]
            self._applica_adapter(richiesta, adapter)
            _, stima = _stima(durata, scelta, max(0.0, float(v.correzione_stima)), int(passi), 0.0, True)

            if _CODA.locked():
                await stato("Canzone in coda: un'altra generazione è in corso, attendo che finisca…")
            try:
                await asyncio.wait_for(_CODA.acquire(), timeout=max(30, int(v.timeout)))
            except asyncio.TimeoutError:
                raise ErroreMusica("Un'altra generazione sta occupando ace-server da troppo tempo: riprova più tardi.") from None
            try:
                inizio = time.monotonic()
                cosa = verbo + (f" ({richiesta['track']})" if tracce else "")
                await stato(f"Canzone, {cosa} · variante {scelta} ({descrizione}) · {provenienza}" + (f" · {nota_stile}" if nota_stile else ""))
                scadenza = inizio + max(30, int(v.timeout))
                tempi = aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=max(5, int(v.http_timeout)))
                async with aiohttp.ClientSession(timeout=tempi) as sessione:
                    await self._controlla_modelli(sessione, "", file_dit, adapter[1] if adapter else "")
                    modulo = aiohttp.FormData()
                    modulo.add_field("request", json.dumps(richiesta), content_type="application/json")
                    modulo.add_field("audio", audio, filename=nome_audio, content_type=tipo_audio)
                    _, corpo = await self._chiedi(sessione, "POST", "/synth", modulo=modulo, lettura=120)
                    try:
                        id_synth = str(json.loads(corpo)["id"])
                    except Exception:
                        raise ErroreMusica("ace-server non ha avviato il job /synth: risposta inattesa.") from None
                    await self._attendi(sessione, id_synth, f"Canzone, {cosa}", stima, inizio, scadenza, stato)
                    tipo, corpo = await self._chiedi(sessione, "GET", "/job", parametri={"id": id_synth, "result": "1"}, lettura=120)
                mp3 = _estrai_audio(corpo, tipo)
            finally:
                _CODA.release()

            trascorso = time.monotonic() - inizio
            titoli = {"cover": "Remix", "lego": "Con una parte in più", "extract": "Parte estratta", "complete": "Arrangiamento completo"}
            titolo = " ".join((title or "").split())[:120] or titoli[task]
            durata_reale = len(mp3) * 8 / (int(v.mp3_bitrate) * 1000)
            meta = [f"{_mmss(durata_reale)} min", cosa]
            piede = f"Fatta con ACE-Step 1.5 (variante {scelta}{', LoRA ' + adapter[0] if adapter else ''}) in {_mmss(trascorso)} min da {provenienza}."
            pagina = _pagina_html(
                titolo=titolo, meta=" · ".join(meta), stile=stile or cosa,
                testo=testo if testo and testo != "[Instrumental]" else "", piede=piede, mp3=mp3,
            )
            await stato(f"Canzone pronta in {_mmss(trascorso)} min · {cosa} · variante {scelta}", finito=True)
            contesto = {
                "stato": "ok",
                "messaggio": (
                    "Canzone rifatta. Il player audio con il pulsante di download è già visibile all'utente sopra questa "
                    "risposta. Rispondi con una frase breve: non ripetere il testo e non creare link."
                ),
                "modo": chiave_modo,
                "task": task,
                "parte": richiesta.get("track"),
                "sorgente": provenienza,
                "variante": scelta,
                "tempo_di_generazione_secondi": round(trascorso),
                **({"stile_lora": adapter[0]} if adapter else {}),
                **({"nota_stile": nota_stile + ". Dillo all'utente."} if nota_stile else {}),
            }
            return HTMLResponse(content=pagina, headers={"Content-Disposition": "inline"}), contesto

        except ErroreMusica as errore:
            messaggio = str(errore)
        except asyncio.CancelledError:
            await stato("Canzone: lavoro interrotto", finito=True)
            raise
        except Exception as errore:  # imprevisto: all'utente un messaggio, non un traceback
            messaggio = f"Errore imprevisto ({type(errore).__name__}: {errore})."
        await stato(f"Canzone non rifatta: {messaggio}", finito=True)
        return {"error": messaggio, "istruzioni": "Riferisci questo messaggio all'utente in italiano e non richiamare lo strumento da solo."}

    # ------------------------------------------------------------------
    # LoRA (menu «🎸 Stile») e audio di partenza
    # ------------------------------------------------------------------
    def _stili_lora(self) -> dict:
        """{nome: ({famiglia: (adapter, scala)}, parole)} dalla valvola stili_musica."""
        uscita = {}
        for voce in str(self.valves.stili_musica or "").split(";"):
            if "=" not in voce:
                continue
            nome, resto = voce.split("=", 1)
            elenco, _, parole = resto.partition("|")
            versioni = {}
            for pezzo in elenco.split("+"):
                parti = [p.strip() for p in pezzo.split(":")]
                if len(parti) >= 2 and parti[0] and parti[1]:
                    try:
                        scala = float(parti[2]) if len(parti) > 2 and parti[2] else 1.0
                    except ValueError:
                        scala = 1.0
                    versioni[parti[0]] = (parti[1], scala)
            if nome.strip() and versioni:
                uscita[nome.strip()] = (versioni, parole.strip().strip(","))
        return uscita

    def _stile_lora(self, __user__, scelta: str, solo_base: bool = False):
        """(variante, (nome, adapter, scala, parole) o None, nota). La versione dell'adapter per la famiglia della
        variante; se non c'è, la prima variante che ce l'ha (con solo_base solo fra le base) e una nota."""
        nome = _valvola_utente(__user__, "stile_musicale").split(" · ")[0].strip()
        stili = self._stili_lora()
        if not nome or nome.lower().startswith("nessun") or nome not in stili:
            return scelta, None, ""
        versioni, parole = stili[nome]
        famiglia = _FAMIGLIA.get(scelta, "")
        if famiglia in versioni:
            adapter, scala = versioni[famiglia]
            return scelta, (nome, adapter, scala, parole), ""
        for altra, (adapter, scala) in versioni.items():
            if altra in _VARIANTE_DI and (not solo_base or altra.endswith("base")):
                nuova = _VARIANTE_DI[altra]
                return nuova, (nome, adapter, scala, parole), f"lo stile «{nome}» c'è solo per {altra}: variante {nuova} invece di {scelta}"
        return scelta, None, f"lo stile «{nome}» non funziona con questo lavoro: fatto senza LoRA"

    @staticmethod
    def _applica_adapter(richiesta: dict, adapter):
        if not adapter:
            return
        _, file_adapter, scala, parole = adapter
        richiesta["adapter"] = file_adapter
        richiesta["adapter_scale"] = float(scala)
        if parole and parole.lower() not in str(richiesta.get("caption") or "").lower():
            richiesta["caption"] = f"{parole}, {richiesta.get('caption') or ''}".strip(" ,")

    async def _audio_di_partenza(self, audio_url, request, __user__, metadata, chat_id, message_id):
        """(byte, nome file, tipo MIME, provenienza per lo stato): il file indicato, altrimenti l'ultimo audio della
        conversazione, cioè una canzone fatta qui (il player contiene l'MP3) o un file audio allegato."""
        identificativo = re.search(r"([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})", str(audio_url or ""))
        if identificativo:
            trovato = await self._file_audio(identificativo.group(1), __user__)
            if trovato:
                return trovato
        try:
            from open_webui.models.chats import Chats
            from open_webui.utils.misc import get_message_list

            mappa = await Chats.get_messages_map_by_chat_id(chat_id) or {}
            messaggi = []
            for id_messaggio in (message_id, (metadata or {}).get("user_message_id")):
                messaggi = get_message_list(mappa, id_messaggio) if id_messaggio else []
                if messaggi:
                    break
        except Exception:
            messaggi = []
        for messaggio in reversed(messaggi):
            for f in reversed(list(messaggio.get("files") or [])):
                dati_file = f.get("file") if isinstance(f.get("file"), dict) else {}
                tipo = str((dati_file.get("meta") or {}).get("content_type") or f.get("content_type") or "")
                nome = str(f.get("name") or dati_file.get("filename") or "")
                if (tipo.startswith("audio/") or re.search(r"\.(mp3|wav|flac|ogg|m4a)$", nome, re.I)) and f.get("id"):
                    trovato = await self._file_audio(str(f["id"]), __user__)
                    if trovato:
                        return trovato
            testo = json.dumps(messaggio, ensure_ascii=False) if messaggio.get("role") == "assistant" else ""
            canzoni = re.findall(r"data:audio/mpeg;base64,([A-Za-z0-9+/=]{2000,})", testo)
            if canzoni:
                return base64.b64decode(canzoni[-1]), "canzone.mp3", "audio/mpeg", "l'ultima canzone della conversazione"
        raise ErroreMusica("in questa conversazione non trovo nessuna canzone o file audio da rifare: allegane uno o generane una prima.")

    @staticmethod
    async def _file_audio(identificativo: str, __user__):
        """Un file audio di Open WebUI dell'utente (o qualsiasi, per l'amministratore): (byte, nome, tipo, provenienza) o None."""
        try:
            from open_webui.models.files import Files
            from open_webui.storage.provider import Storage

            f = await Files.get_file_by_id(identificativo)
            utente = __user__ or {}
            if not f or (f.user_id != utente.get("id") and utente.get("role") != "admin"):
                return None
            percorso = await asyncio.to_thread(Storage.get_file, f.path)
            with open(percorso, "rb") as file:
                dati = file.read()
            tipo = str((f.meta or {}).get("content_type") or "audio/mpeg")
            return dati, f.filename or "audio.mp3", tipo, f"il file {f.filename}"
        except Exception:
            return None

    # ------------------------------------------------------------------
    # Dialogo con ace-server (i metodi con "_" non sono visibili al modello)
    # ------------------------------------------------------------------
    async def _genera(self, richiesta: dict, inizio: float, stato, stime, senza_lm: bool = False):
        """Restituisce (composizione, mp3, {"composizione": s, "sintesi": s}).

        stime è la coppia di _stima(). Con senza_lm la "composizione" è la richiesta stessa
        e dura 0: si fa solo la sintesi.
        """
        v = self.valves
        scadenza = inizio + max(30, int(v.timeout))
        stima_lm, stima_synth = stime
        tempi = aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=max(5, int(v.http_timeout)))

        async with aiohttp.ClientSession(timeout=tempi) as sessione:
            await self._controlla_modelli(sessione, richiesta.get("lm_model", ""), richiesta.get("synth_model", ""))

            if senza_lm:
                # Fase unica: POST /synth senza "audio_codes". ace-server usa l'istruzione "text2music"
                # e un contesto di silenzio (pipeline-synth.cpp, run_text2music): la durata viene da
                # "duration" (senza varrebbe 30 s), i metadati mancanti diventano "N/A".
                composto = dict(richiesta)
                composto["output_format"] = "mp3"
                composto["mp3_bitrate"] = int(v.mp3_bitrate)
                id_synth = await self._avvia(sessione, "/synth", composto)
                await self._attendi(
                    sessione, id_synth, "Canzone, fase unica: sintesi dell'audio", stima_synth, inizio, scadenza, stato
                )
                tipo, corpo = await self._chiedi(
                    sessione, "GET", "/job", parametri={"id": id_synth, "result": "1"}, lettura=120
                )
                tempi_fasi = {"composizione": 0.0, "sintesi": time.monotonic() - inizio}
                return composto, _estrai_audio(corpo, tipo), tempi_fasi

            # Fase 1: il modello linguistico compone metadati e codici audio.
            id_lm = await self._avvia(sessione, "/lm", richiesta)
            await self._attendi(
                sessione, id_lm, "Canzone, fase 1 di 2: composizione", stima_lm + stima_synth, inizio, scadenza, stato
            )
            _, corpo = await self._chiedi(sessione, "GET", "/job", parametri={"id": id_lm, "result": "1"})
            try:
                composto = json.loads(corpo)[0]
                if not isinstance(composto, dict):
                    raise ValueError
            except (ValueError, IndexError, KeyError, TypeError):
                raise ErroreMusica("ace-server ha restituito una composizione che non riesco a leggere.") from None
            if not composto.get("audio_codes"):
                raise ErroreMusica("ace-server non ha prodotto i codici audio della canzone: riprova.")

            fine_lm = time.monotonic()
            durata_lm = fine_lm - inizio
            # Se la composizione è andata più lenta o più veloce del previsto, la sintesi probabilmente
            # farà in parte lo stesso (CPU occupata da altro sì, modello letto dal disco a freddo no):
            # correzione smorzata con la radice (in una prova: composizione 122 s su 54 stimati, LM a freddo,
            # sintesi 92 s: con la radice la stima è 95 s, senza sarebbe stata 142).
            if stima_lm > 0:
                stima_synth *= min(1.8, max(0.75, (durata_lm / stima_lm) ** 0.5))

            # Fase 2: sintesi dell'audio e codifica MP3.
            composto["output_format"] = "mp3"
            composto["mp3_bitrate"] = int(v.mp3_bitrate)
            id_synth = await self._avvia(sessione, "/synth", composto)
            await self._attendi(
                sessione, id_synth, "Canzone, fase 2 di 2: sintesi dell'audio", durata_lm + stima_synth, inizio, scadenza, stato
            )
            tipo, corpo = await self._chiedi(
                sessione, "GET", "/job", parametri={"id": id_synth, "result": "1"}, lettura=120
            )
            tempi_fasi = {"composizione": durata_lm, "sintesi": time.monotonic() - fine_lm}
            return composto, _estrai_audio(corpo, tipo), tempi_fasi

    async def _controlla_modelli(self, sessione, file_lm: str, file_dit: str, adapter: str = ""):
        """Controlla su GET /props che ace-server abbia i file chiesti (li elenca all'avvio).

        Un nome sbagliato in una valvola altrimenti dà solo un job "failed", con il motivo nel log
        di ace-server. Se /props non risponde come previsto si prosegue e decide ace-server.
        """
        try:
            _, corpo = await self._chiedi(sessione, "GET", "/props")
            proprieta = json.loads(corpo)
            modelli = proprieta.get("models")
            adattatori = proprieta.get("adapters")
        except ErroreMusica as errore:
            if not errore.definitivo:
                raise  # ace-server non raggiungibile: inutile proseguire
            return
        except (ValueError, AttributeError):
            return
        if adapter and isinstance(adattatori, list):
            nomi = [str(a.get("name") if isinstance(a, dict) else a) for a in adattatori]
            if adapter not in nomi:
                raise ErroreMusica(
                    f"ace-server non ha la LoRA {adapter} (menu «🎸 Stile»): va messa nella cartella adapters e ace-server "
                    f"riavviato. LoRA presenti: {', '.join(nomi) or 'nessuna'}."
                )
        if not isinstance(modelli, dict):
            return
        for chiave, file, cosa in (
            ("lm", file_lm, "il modello linguistico (valvole lm_model e lm_model_bozza)"),
            ("dit", file_dit, "il modello della variante scelta (le varianti base vogliono un riavvio di ace-server dopo il download)"),
        ):
            presenti = modelli.get(chiave)
            if file and isinstance(presenti, list) and presenti and file not in presenti:
                raise ErroreMusica(
                    f"ace-server non ha il file {file}, {cosa}. "
                    f"File presenti: {', '.join(str(nome) for nome in presenti)}."
                )

    async def _chiedi(self, sessione, metodo: str, percorso: str, parametri=None, dati=None, lettura=None, modulo=None):
        """Una richiesta HTTP ad ace-server: restituisce (Content-Type, corpo). modulo = aiohttp.FormData (multipart)."""
        base = self.valves.ace_server_url.strip().rstrip("/")
        opzioni = {}
        if lettura:
            opzioni["timeout"] = aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=lettura)
        try:
            if modulo is not None:
                opzioni["data"] = modulo
            else:
                opzioni["json"] = dati
            async with sessione.request(metodo, base + percorso, params=parametri, **opzioni) as risposta:
                corpo = await risposta.read()
                if risposta.status >= 400:
                    try:
                        dettaglio = str(json.loads(corpo).get("error") or "")
                    except Exception:
                        dettaglio = ""
                    dettaglio = dettaglio or corpo[:200].decode("utf-8", "replace").strip()
                    raise ErroreMusica(
                        f"ace-server ha rifiutato la richiesta {percorso} (HTTP {risposta.status}: {dettaglio})."
                    )
                return risposta.headers.get("Content-Type", ""), corpo
        except ErroreMusica:
            raise
        except (aiohttp.ClientError, asyncio.TimeoutError, OSError, ValueError) as errore:
            raise ErroreMusica(
                f"Non riesco a raggiungere ace-server all'indirizzo {base} ({type(errore).__name__}). "
                "Controlla che il servizio sia acceso e l'indirizzo nelle Valves del tool.",
                definitivo=False,
            ) from None

    async def _avvia(self, sessione, percorso: str, richiesta: dict) -> str:
        _, corpo = await self._chiedi(sessione, "POST", percorso, dati=richiesta)
        try:
            id_job = str(json.loads(corpo)["id"])
        except Exception:
            raise ErroreMusica(f"ace-server non ha avviato il job {percorso}: risposta inattesa.") from None
        return id_job

    async def _annulla(self, sessione, id_job: str):
        """Chiede ad ace-server di fermare il job, senza insistere."""
        try:
            await self._chiedi(sessione, "POST", "/job", parametri={"id": id_job, "cancel": "1"}, lettura=5)
        except Exception:
            pass

    async def _attendi(self, sessione, id_job: str, fase: str, stima: float, inizio: float, scadenza: float, stato):
        """Aspetta la fine del job aggiornando la riga di stato nella chat."""
        v = self.valves
        pausa = max(0.5, float(v.poll_interval))
        ogni = max(2.0, float(v.status_interval))
        prossimo_stato = 0.0
        errori = 0
        try:
            while True:
                adesso = time.monotonic()
                if adesso >= scadenza:
                    raise ErroreMusica(
                        f"La generazione ha superato il tempo massimo di {_mmss(scadenza - inizio)} min "
                        f"ed è stata annullata ({fase.split(': ')[-1]} non conclusa)."
                    )
                if adesso >= prossimo_stato:
                    trascorso = adesso - inizio
                    if stima <= 0:
                        nota = ""
                    elif trascorso <= stima:
                        nota = f" (stima totale ≈ {_mmss(stima)})"
                    else:
                        # Oltre la stima: CPU occupata da altro (chat, immagini) o variante più lenta del previsto.
                        nota = f" (più lunga della stima di {_mmss(stima)})"
                    await stato(f"{fase} · {_mmss(trascorso)} min trascorsi{nota}")
                    prossimo_stato = adesso + ogni
                try:
                    _, corpo = await self._chiedi(sessione, "GET", "/job", parametri={"id": id_job})
                    condizione = str(json.loads(corpo).get("status") or "")
                    errori = 0
                except ErroreMusica as errore:
                    # HTTP 404 = job sparito (ace-server riavviato): inutile insistere.
                    errori += 1
                    if errore.definitivo or errori >= _MAX_ERRORI_POLLING:
                        raise
                    condizione = ""
                except ValueError:
                    condizione = ""
                if condizione == "done":
                    return
                if condizione == "failed":
                    raise ErroreMusica(
                        f"ace-server ha segnalato un errore nella {fase.split(', ')[-1]} "
                        "(i dettagli sono nel log di ace-server)."
                    )
                if condizione == "cancelled":
                    raise ErroreMusica("La generazione è stata annullata su ace-server.")
                await asyncio.sleep(pausa)
        except (ErroreMusica, asyncio.CancelledError):
            # Tempo scaduto, errore o "Stop" nella chat: non lasciare il job a consumare CPU.
            await self._annulla(sessione, id_job)
            raise
