"""
#[[se remix]]
title: 🎛️ Remix (ACE-Step)
description: Reworks a song of the chat or an attached audio file with ACE-Step: remix in a new style, cover, repaint or extend a part, and separates vocals and instruments (Demucs); played in the chat. Same source as the Music tool.
#[[altrimenti]]
title: 🎵 Music (ACE-Step)
description: Songs with vocals and music from a text prompt and lyrics, made with ACE-Step 1.5 (acestep.cpp ace-server@@DOVE_ACE@@) or ACE-Music V1 Flash (audio.cpp), and played in the chat (remix, cover, repaint, extend and track separation: 🎛️ Remix tool).
#[[fine]]
version: 0.11.9
"""

# Tool per Open WebUI (chiamata degli strumenti "Native")

import asyncio
import contextlib
import uuid
import base64
import shutil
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
_CODA = asyncio.Lock()

# Varianti della parte musicale (DiT) installate
_VARIANTI = {
    # "lampo": nessun modello linguistico (vedi _SENZA_LM). POST /synth senza codici audio: la DiT lavora
    # dal silenzio, guidata solo da stile, testo e metadati. È la più rapida perché manca tutta la
    # composizione; la qualità (struttura, voce in italiano) è da giudicare a orecchio: nessuna misura.
    "lampo": ("acestep-v15-turbo-Q4_K_M.gguf", 8, 3.0, 1.0, "⟦musica.turbo_2b_senza_modello_linguistico⟧"),
    # "bozza": come "veloce" ma con il modello linguistico piccolo (valvola lm_model_bozza, 1.7B invece di 4B):
    # composizione circa 20 s più rapida su 30 s di musica, un po' meno curata ().
    # Il CFG 1.0 nella fase 2 dell'LM era stato provato: sulla CPU fa risparmiare solo 2-3 s.
    "bozza": ("acestep-v15-turbo-Q4_K_M.gguf", 8, 3.0, 1.0, "⟦musica.turbo_2b_con_modello_linguistico⟧"),
    # In ordine di qualità crescente. Punteggi: test indipendente su 4 modelli (inglese, GPU);
    # le due versioni "plus" (fusioni sftturbo50 della community) non sono misurate: si dichiarano
    # un po' più ricche della turbo corrispondente, allo stesso costo.
    "veloce": ("acestep-v15-turbo-Q4_K_M.gguf", 8, 3.0, 1.0, "⟦musica.turbo_2b_la_piu_rapida⟧"),
    "veloce-plus": ("@@FILE_VELOCE_PLUS@@", 8, 3.0, 1.0, "⟦musica.sftturbo50_2b_rapida_con_piu⟧"),
    "alta": ("acestep-v15-xl-turbo-Q4_K_M.gguf", 8, 3.0, 2.7, "⟦musica.xl_turbo_miglior_rapporto_qualita⟧"),
    "alta-plus": ("acestep-v15-xl-sftturbo50-Q4_K_M.gguf", 8, 3.0, 2.7, "⟦musica.xl_sftturbo50_come_alta_con⟧"),
    "finale": ("acestep-v15-sft-Q4_K_M.gguf", 50, 1.0, 6.25, "⟦musica.sft_2b_a_passi_4⟧"),
    "massima": ("acestep-v15-xl-sft-Q4_K_M.gguf", 50, 1.0, 17.0, "⟦musica.xl_sft_a_passi_la⟧"),
    # DiT base: non nel menu; le usano le LoRA addestrate sulla base e i modi aggiungi/estrai/completa.
    # Costo stimato come le SFT (stessa architettura, 50 passi): da misurare.
    "base": ("acestep-v15-base-Q4_K_M.gguf", 50, 1.0, 6.25, "⟦musica.base_2b_a_passi⟧"),
    "base-xl": ("acestep-v15-xl-base-Q4_K_M.gguf", 50, 1.0, 17.0, "⟦musica.base_xl_a_passi⟧"),
    # ACE-Music V1 Flash su audio.cpp (non ace-server): file, passi e costo non servono (vedi _ACPP)
    "ace-music": ("", 0, 0.0, 0.0, "ACE-Music V1 Flash (audio.cpp)"),
}
# Varianti che non passano da ace-server ma da audiocpp_server attraverso llama-swap
_ACPP = {"ace-music"}
# Varianti senza la fase di composizione: niente POST /lm, una sola fase
_SENZA_LM = {"lampo"}
# Varianti che usano il modello linguistico piccolo (valvole lm_model_bozza e lm_costo_bozza);
# le altre usano lm_model e lm_costo
_LM_BOZZA = {"bozza"}
# Menu a tendina delle preferenze dell'utente. Tempi per 60 s di canzone con tutti i metadati,
# a 150 W dove c'è un numero preciso, altrimenti stimati.
_PREDEFINITA = "⟦musica.predefinita_scelta_dall_amministratore⟧"
_PREDEFINITO = "⟦musica.predefinito_scelto_dall_amministratore⟧"
_PREDEFINITI = "⟦musica.predefiniti_scelti_dall_amministratore⟧"
_TEMPI = @@TEMPI_MUSICA@@   # per 60 s di canzone, misurati su questa macchina
_OPZIONI_VARIANTE = [
    _PREDEFINITA,
    f"⟦musica.lampo_per_60_s_turbo|tempi=_TEMPI['lampo']⟧",
    f"⟦musica.bozza_per_60_s_turbo|tempi=_TEMPI['bozza']⟧",
    f"⟦musica.veloce_per_60_s_turbo|tempi=_TEMPI['veloce']⟧",
    f"⟦musica.veloce_plus_per_60_s|tempi=_TEMPI['veloce-plus']⟧",
    f"⟦musica.alta_per_60_s_xl|tempi=_TEMPI['alta']⟧",
    f"⟦musica.alta_plus_per_60_s|tempi=_TEMPI['alta-plus']⟧",
    f"⟦musica.finale_per_60_s_sft|tempi=_TEMPI['finale']⟧",
    f"⟦musica.massima_per_60_s_xl|tempi=_TEMPI['massima']⟧",
    "⟦musica.ace_music_15_min_per⟧",
]
# modello linguistico: etichetta -> (file, tempo della composizione rispetto al 4B Q8_0, misurato)
# restano solo 4B Q6_K e 1.7B Q8_0
_LM_FILE = {
    "4B Q6_K": ("acestep-5Hz-lm-4B-Q6_K.gguf", 0.8),
    "1.7B Q8_0": ("acestep-5Hz-lm-1.7B-Q8_0.gguf", 0.48),
}
_DESCRIZIONE_LM = {
    "4B Q6_K": f"⟦musica.il_piu_fedele_per_60|tempi=_TEMPI['4B']⟧",
    "1.7B Q8_0": f"⟦musica.piccolo_e_rapido_per_60|tempi=_TEMPI['1.7B']⟧",
}


def _opzioni_lm(consigliati: set) -> list:
    return [_PREDEFINITO] + [
        ("⭐ " if nome in consigliati else "") + f"{nome} · {_DESCRIZIONE_LM[nome]}" for nome in _LM_FILE
    ]


_OPZIONI_LM = _opzioni_lm({"4B Q6_K"})
_OPZIONI_LM_BOZZA = _opzioni_lm({"1.7B Q8_0"})
_OPZIONI_PASSI = [
    _PREDEFINITI,
    "⟦musica.20_il_piu_rapido_qualita⟧",
    "24",
    f"⟦musica.32_scelto_finale_per_60|tempi=_TEMPI['passi 32']⟧",
    "40",
    f"⟦musica.50_valore_di_riferimento_finale|tempi=_TEMPI['passi 50']⟧",
    "64",
    "80",
    "⟦musica.100_il_massimo_di_ace⟧",
]


def _chiave_opzione(valore) -> str:
    """Valore di un menu a tendina: il testo prima di "·", senza stella; "" per le voci "predefinit…"."""
    testo = str(valore or "").replace("⭐", "").split("·")[0].strip()
    return "" if testo.lower().startswith("predefinit") else testo


# parola di un menu nella lingua scelta -> parola del codice; vuota se sono le stesse
_VOCI_MENU = dict(v.split("=") for v in "⟦musica.voci_menu⟧".split(";") if v)


def _in_codice(voce: str) -> str:
    """La voce di un menu con la prima parola come la conosce il codice: «draft · 448×256» -> «bozza · 448×256»."""
    m = re.match(r"\W*([\w-]+)(?= ·| \(|$)", voce)
    return voce[:m.start(1)] + _VOCI_MENU[m.group(1)] + voce[m.end(1):] if m and m.group(1) in _VOCI_MENU else voce


def _nel_menu(parola: str) -> str:
    """Una parola del codice come sta nel menu: «bozza» -> «draft»."""
    return next((a for a, b in _VOCI_MENU.items() if b == parola), parola)


def _valvola_utente(__user__, nome: str) -> str:
    """Una preferenza dell'utente: Open WebUI passa le UserValves come oggetto o come dizionario."""
    valvole = (__user__ or {}).get("valves") if isinstance(__user__, dict) else None
    if isinstance(valvole, dict):
        return _in_codice(str(valvole.get(nome) or ""))
    return _in_codice(str(getattr(valvole, nome, "") or ""))


# Varianti i cui passi vengono dalla valvola passi_finale (le SFT; le turbo sono distillate per 8 passi)
_PASSI_DA_VALVOLA = {"finale", "massima", "base", "base-xl"}
_SINONIMI = dict(x.split("=") for x in "⟦musica.sinonimi_variante⟧".split(";"))   # altri nomi -> variante


def _variante(nome: str) -> str:
    n = "-".join(str(nome or "").strip().lower().replace("_", " ").split())
    n = _VOCI_MENU.get(n, n)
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
_NOTE_CANTATE = dict(x.split("=") for x in "⟦musica.note⟧".split(";"))
_ALTERAZIONI = dict(x.split("=") for x in "⟦musica.alterazioni⟧".split(";"))
_TONALITA = re.compile(
    "⟦musica.do_re_mi_fa_sol⟧",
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
    _, passi_tabella, _, costo_dit, _ = _VARIANTI.get(variante, _VARIANTI["veloce"])
    if passi > 0:
        costo_dit *= passi / passi_tabella
    fissa = 2.0 if metadati_completi else 8.0
    composizione = 0.0 if variante in _SENZA_LM else (fissa + 0.77 * durata) * costo_lm
    sintesi = 5.0 + durata * (0.45 + 0.57 * costo_dit)
    return composizione * correzione, sintesi * correzione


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
            await stato(f"⟦musica.in_coda_davanti_ora_lavora|titolo=titolo|davanti=davanti|lavora=lavora.get('modello', '?')|secondi=secondi // 60|secondi2=secondi % 60:02d⟧")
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


class ErroreMusica(Exception):
    """Errore con un messaggio già pronto per l'utente (in italiano)."""

    def __init__(self, messaggio: str, definitivo: bool = True):
        super().__init__(messaggio)
        # definitivo=False: errore di rete passeggero, durante l'attesa si riprova
        self.definitivo = definitivo


def _mmss(secondi: float) -> str:
    secondi = max(0, int(round(secondi)))
    return f"{secondi // 60}:{secondi % 60:02d}"


def _ultimo_messaggio(messaggi) -> str:
    """Il testo dell'ultimo messaggio dell'utente ('' se non c'è)."""
    for m in reversed(messaggi or []):
        if isinstance(m, dict) and m.get("role") == "user":
            contenuto = m.get("content")
            if isinstance(contenuto, list):
                contenuto = " ".join(str(x.get("text") or "") for x in contenuto
                                     if isinstance(x, dict) and x.get("type") == "text")
            return str(contenuto or "")
    return ""


_NUMERI = {a: int(b) for a, b in (x.split("=") for x in "⟦musica.numeri⟧".split(";"))}
_N = r"(?<!half )(\d+(?:[.,]\d+)?|" + "|".join(sorted(_NUMERI, key=len, reverse=True)) + r")"
_MIN = "⟦musica.minuti_minuto_minutes_minute_mins⟧"
_SEC = "⟦musica.secondi_secondo_seconds_second_secs⟧"


def _numero(s: str) -> float:
    s = s.lower()
    return float(_NUMERI[s]) if s in _NUMERI else float(s.replace(",", "."))


def _durata_nel_messaggio(testo: str) -> int:
    """Durata chiesta nel messaggio dell'utente, in secondi (0 se non c'è): «2 minuti e 30 secondi», «2 min 30»,
    «2m30s», «da 2:30», «2:30 minuti», «un minuto e mezzo», «mezzo minuto», «90 secondi», «2,5 minuti»."""
    t = " ".join((testo or "").lower().split())
    totale = 0.0
    m = re.search(r"\b(\d+)m(?:(\d{1,2})s)?\b", t)                                   # 2m30s, 3m
    if m:
        totale = int(m.group(1)) * 60 + int(m.group(2) or 0)
    if not totale:                                                                     # da 2:30, 2:30 minuti
        for m in re.finditer(r"\b(\d{1,2}):([0-5]\d)\b", t):
            prima, dopo = t[max(0, m.start() - 14):m.start()], t[m.end():m.end() + 6]
            if re.search("⟦musica.bda_bdi_durata_lung_aoh⟧", prima) or dopo.strip().startswith("min"):
                totale = int(m.group(1)) * 60 + int(m.group(2))
                break
    if not totale:
        m = re.search(rf"\b{_N}\s*{_MIN}(?:\s*(?:⟦!musica.e_fra_tempi⟧|,)?\s*(?:(⟦!musica.mezzo⟧)\b|{_N}\s*{_SEC}|"
                      rf"(\d{{1,2}})(?=\s*(?:$|[,.;:!?)]))))?", t)
        if m:
            totale = _numero(m.group(1)) * 60 + (30 if m.group(2) else 0)
            if m.group(3):
                totale += _numero(m.group(3))
            elif m.group(4):
                totale += int(m.group(4))
    if not totale and re.search("⟦musica.bmezzo_minuto_b_bhalf_a⟧", t):
        totale = 30
    if not totale:
        m = re.search(rf"\b{_N}\s*{_SEC}", t)
        if m:
            totale = _numero(m.group(1))
    return int(round(totale)) if 5 <= totale <= 7200 else 0


def _durata_dal_testo(testo: str) -> int:
    """Durata stimata dalle righe cantate (circa 4 righe ogni 15 s), a decine di secondi; 0 per i brani strumentali."""
    if not testo or testo == "[Instrumental]":
        return 0
    righe = [r for r in testo.splitlines() if r.strip() and not re.fullmatch(r"\s*[\[(].*[\])]\s*", r)]
    return max(30, int(round(len(righe) * 3.75 / 10.0)) * 10) if righe else 0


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
    nota = _NOTE_CANTATE.get(nota.lower(), nota.upper())
    alterazione = _ALTERAZIONI.get((alterazione or "").lower(), "")
    # "Am" è minore, "AM" maggiore; senza modo si intende maggiore.
    minore = modo == "m" or (modo or "").lower() in "⟦musica.minore⟧".split()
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
        raise ErroreMusica("⟦musica.ace_server_ha_risposto_ma⟧")
    return audio


_PAGINA = """<!DOCTYPE html>
<html lang="⟦!musica.codice_lingua⟧">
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
  <p class="azioni"><a id="scarica" href="#" download="__FILE__">⟦!musica.scarica_l_mp3⟧</a> <span class="meta">(__PESO__)</span></p>
  <p class="avviso" id="avviso">⟦!musica.il_browser_non_riesce⟧ "⟦!musica.scarica_l_mp3⟧".</p>
  <h2>⟦!musica.stile⟧</h2>
  <p class="stile">__STILE__</p>
  <details>
    <summary>⟦!musica.testo_della_canzone⟧</summary>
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
    peso = f"{len(mp3) / 1048576:.1f} MB".replace(".", "⟦comuni.decimale⟧")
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


# Stili (LoRA di ACE-Step): "Nome=file dell'adapter:forza|famiglia|parole in testa allo stile", separati da ";"
_STILI_PREDEFINITI = (
    "⟦!stili_musica.genere⟧ · ⟦!stili_musica.acustico⟧=roti-acoustic-2b:1.0|2b|roti-4custic;"
    "⟦!stili_musica.genere⟧ · ⟦!stili_musica.acustico⟧=roti-acoustic-xl:1.0|xl|roti-4custic;"
    "⟦!stili_musica.genere⟧ · Alternative=roti-alternative-2b:1.0|2b|roti-4ltrntv;"
    "⟦!stili_musica.genere⟧ · Alternative=roti-alternative-xl:1.0|xl|roti-4ltrntv;"
    "⟦!stili_musica.genere⟧ · Alternative rock=roti-alternative-rock-2b:1.0|2b|roti-4lt-r0kk;"
    "⟦!stili_musica.genere⟧ · Alternative rock=roti-alternative-rock-xl:1.0|xl|roti-4lt-r0kk;"
    "⟦!stili_musica.genere⟧ · Ambient=roti-ambient-2b:0.7|2b|roti-4mbnt;"
    "⟦!stili_musica.genere⟧ · Ambient=roti-ambient-xl:1.0|xl|roti-4mbnt;"
    "⟦!stili_musica.genere⟧ · Blues=blues-2b-base.safetensors:1.1|2b-base|blues;"
    "⟦!stili_musica.genere⟧ · Country=||Traditional Nashville country song, 1970s honky-tonk style, banjo picking, crying pedal steel guitar, fiddle fills, "
    "acoustic guitar boom-chicka strumming, upright bass, brushed train-beat drums, Southern twang, storytelling;"
    "⟦!stili_musica.genere⟧ · Deep house=roti-deep-house-2b:1.0|2b|roti-d33ph0us;"
    "⟦!stili_musica.genere⟧ · Deep house=roti-deep-house-xl:1.0|xl|roti-d33ph0us;"
    "⟦!stili_musica.genere⟧ · Dream pop=roti-dream-pop-2b:1.0|2b|roti-drmp0p;"
    "⟦!stili_musica.genere⟧ · Dream pop=roti-dream-pop-xl:1.0|xl|roti-drmp0p;"
    "⟦!stili_musica.genere⟧ · Dubstep=roti-dubstep-2b:0.7|2b|roti-dubst3pp;"
    "⟦!stili_musica.genere⟧ · Dubstep=roti-dubstep-xl:1.0|xl|roti-dubst3pp;"
    "⟦!stili_musica.genere⟧ · EDM=roti-edm-2b:1.0|2b|roti-3dmm;"
    "⟦!stili_musica.genere⟧ · EDM=roti-edm-xl:1.0|xl|roti-3dmm;"
    "⟦!stili_musica.genere⟧ · ⟦!stili_musica.elettronica⟧=roti-electronic-2b:1.0|2b|roti-3l3ktr0n;"
    "⟦!stili_musica.genere⟧ · ⟦!stili_musica.elettronica⟧=roti-electronic-xl:1.0|xl|roti-3l3ktr0n;"
    "⟦!stili_musica.genere⟧ · Electropop=roti-electropop-2b:1.0|2b|roti-3l3ktrp0p;"
    "⟦!stili_musica.genere⟧ · Electropop=roti-electropop-xl:1.0|xl|roti-3l3ktrp0p;"
    "⟦!stili_musica.genere⟧ · Emo=roti-emo-2b:0.5|2b|roti-em00;"
    "⟦!stili_musica.genere⟧ · Emo=roti-emo-xl:1.0|xl|roti-em00;"
    "⟦!stili_musica.genere⟧ · ⟦!stili_musica.sperimentale⟧=roti-experimental-2b:1.0|2b|roti-3xpr1mtl;"
    "⟦!stili_musica.genere⟧ · ⟦!stili_musica.sperimentale⟧=roti-experimental-xl:1.0|xl|roti-3xpr1mtl;"
    "⟦!stili_musica.genere⟧ · Folk=roti-folk-2b:1.0|2b|roti-f0lkk;"
    "⟦!stili_musica.genere⟧ · Folk=roti-folk-xl:1.0|xl|roti-f0lkk;"
    "⟦!stili_musica.genere⟧ · Funk=roti-funk-2b:1.0|2b|roti-funkk;"
    "⟦!stili_musica.genere⟧ · Funk=roti-funk-xl:1.0|xl|roti-funkk;"
    "⟦!stili_musica.genere⟧ · Future bass=roti-future-bass-2b:0.7|2b|roti-fbass;"
    "⟦!stili_musica.genere⟧ · Future bass=roti-future-bass-xl:1.0|xl|roti-fbass;"
    "⟦!stili_musica.genere⟧ · Grunge=roti-grunge-2b:1.0|2b|roti-grungg;"
    "⟦!stili_musica.genere⟧ · Grunge=roti-grunge-xl:1.0|xl|roti-grungg;"
    "⟦!stili_musica.genere⟧ · Hip hop=roti-hip-hop-2b:1.0|2b|roti-h1php0p;"
    "⟦!stili_musica.genere⟧ · Hip hop=roti-hip-hop-xl:1.0|xl|roti-h1php0p;"
    "⟦!stili_musica.genere⟧ · House=roti-house-2b:1.0|2b|roti-h0us3;"
    "⟦!stili_musica.genere⟧ · House=roti-house-xl:1.0|xl|roti-h0us3;"
    "⟦!stili_musica.genere⟧ · Indie=roti-indie-2b:1.0|2b|roti-1nd33;"
    "⟦!stili_musica.genere⟧ · Indie=roti-indie-xl:1.0|xl|roti-1nd33;"
    "⟦!stili_musica.genere⟧ · Indie rock=roti-indie-rock-2b:0.7|2b|roti-1ndr0k;"
    "⟦!stili_musica.genere⟧ · Indie rock=roti-indie-rock-xl:1.0|xl|roti-1ndr0k;"
    "⟦!stili_musica.genere⟧ · Industrial=roti-industrial-2b:1.0|2b|roti-1ndstrl;"
    "⟦!stili_musica.genere⟧ · Industrial=roti-industrial-xl:1.0|xl|roti-1ndstrl;"
    "⟦!stili_musica.genere⟧ · Jazz=roti-jazz-2b:1.0|2b|roti-j4zzz;"
    "⟦!stili_musica.genere⟧ · Jazz=roti-jazz-xl:1.0|xl|roti-j4zzz;"
    "⟦!stili_musica.genere⟧ · J-pop=roti-j-pop-2b:1.0|2b|roti-jp0pp;"
    "⟦!stili_musica.genere⟧ · J-pop=roti-j-pop-xl:1.0|xl|roti-jp0pp;"
    "⟦!stili_musica.genere⟧ · Lo-fi=roti-lo-fi-2b:1.0|2b|roti-l0f1y;"
    "⟦!stili_musica.genere⟧ · Lo-fi=roti-lo-fi-xl:1.0|xl|roti-l0f1y;"
    "⟦!stili_musica.genere⟧ · Metal=roti-metal-2b:1.0|2b|roti-m3t4al;"
    "⟦!stili_musica.genere⟧ · Metal=roti-metal-xl:1.0|xl|roti-m3t4al;"
    "⟦!stili_musica.genere⟧ · Metalcore=roti-metalcore-2b:1.0|2b|roti-mtcrr;"
    "⟦!stili_musica.genere⟧ · Metalcore=roti-metalcore-xl:1.0|xl|roti-mtcrr;"
    "⟦!stili_musica.genere⟧ · Phonk=roti-phonk-2b:1.0|2b|roti-ph0nkk;"
    "⟦!stili_musica.genere⟧ · Phonk=roti-phonk-xl:1.0|xl|roti-ph0nkk;"
    "⟦!stili_musica.genere⟧ · Pop=roti-pop-2b:1.0|2b|roti-p0pp4;"
    "⟦!stili_musica.genere⟧ · Pop=roti-pop-xl:1.0|xl|roti-p0pp4;"
    "⟦!stili_musica.genere⟧ · Post-punk=roti-post-punk-2b:1.0|2b|roti-p0stpnk;"
    "⟦!stili_musica.genere⟧ · Post-punk=roti-post-punk-xl:1.0|xl|roti-p0stpnk;"
    "⟦!stili_musica.genere⟧ · Prog rock=roti-progressive-rock-2b:1.0|2b|roti-prgr0k;"
    "⟦!stili_musica.genere⟧ · Prog rock=roti-progressive-rock-xl:1.0|xl|roti-prgr0k;"
    "⟦!stili_musica.genere⟧ · ⟦!stili_musica.rock_psichedelico⟧=roti-psychedelic-rock-2b:1.0|2b|roti-psych-r0kk;"
    "⟦!stili_musica.genere⟧ · ⟦!stili_musica.rock_psichedelico⟧=roti-psychedelic-rock-xl:1.0|xl|roti-psych-r0kk;"
    "⟦!stili_musica.genere⟧ · Punk=roti-punk-2b:0.5|2b|roti-punkkk;"
    "⟦!stili_musica.genere⟧ · Punk=roti-punk-xl:1.0|xl|roti-punkkk;"
    "⟦!stili_musica.genere⟧ · Rap=roti-rap-2b:1.0|2b|roti-r4pz;"
    "⟦!stili_musica.genere⟧ · Rap=roti-rap-xl:1.0|xl|roti-r4pz;"
    "⟦!stili_musica.genere⟧ · R&B=roti-r-b-2b:1.0|2b|roti-rrnbb;"
    "⟦!stili_musica.genere⟧ · R&B=roti-r-b-xl:1.0|xl|roti-rrnbb;"
    "⟦!stili_musica.genere⟧ · Reggae=reggae-2b-base.safetensors:1.0|2b-base|reggae;"
    "⟦!stili_musica.genere⟧ · Rock=roti-rock-2b:1.0|2b|roti-r0kkk;"
    "⟦!stili_musica.genere⟧ · Rock=roti-rock-xl:1.0|xl|roti-r0kkk;"
    "⟦!stili_musica.genere⟧ · Shoegaze=roti-shoegaze-2b:1.0|2b|roti-sh0gz;"
    "⟦!stili_musica.genere⟧ · Shoegaze=roti-shoegaze-xl:1.0|xl|roti-sh0gz;"
    "⟦!stili_musica.genere⟧ · Synth pop=roti-synth-pop-2b:0.3|2b|roti-s1nthp0p;"
    "⟦!stili_musica.genere⟧ · Synth pop=roti-synth-pop-xl:1.0|xl|roti-s1nthp0p;"
    "⟦!stili_musica.genere⟧ · Synthwave=roti-synthwave-2b:1.0|2b|roti-s1nthwv;"
    "⟦!stili_musica.genere⟧ · Synthwave=roti-synthwave-xl:1.0|xl|roti-s1nthwv;"
    "⟦!stili_musica.genere⟧ · Techno=roti-techno-2b:1.0|2b|roti-t3kn0;"
    "⟦!stili_musica.genere⟧ · Techno=roti-techno-xl:1.0|xl|roti-t3kn0;"
    "⟦!stili_musica.genere⟧ · Trap=roti-trap-2b:1.0|2b|roti-tr4ph0p;"
    "⟦!stili_musica.genere⟧ · Trap=roti-trap-xl:1.0|xl|roti-tr4ph0p;"
    "⟦!stili_musica.genere⟧ · Eurobeat=eurobeat-2b:1.0|2b|Eurobeats;"
    "⟦!stili_musica.genere⟧ · Eurobeat=eurobeat-xl.safetensors:0.8|xl|in1tial_dl0r4;"
    "⟦!stili_musica.genere⟧ · Minimal techno=minimal-techno-xl:0.85|xl|;"
    "⟦!stili_musica.genere⟧ · ⟦!stili_musica.naija_afrobeat⟧=naija-2b:1.0|2b-base|afroNaijaOldaStyle;"
    "⟦!stili_musica.genere⟧ · ⟦!stili_musica.capodanno_cinese⟧=capodanno-cinese-2b:1.0|2b|;"
)
# nome dell'adapter qui sopra -> nome della sua cartella su questa macchina, se è diverso
_ADATTATORI = @@ADATTATORI@@
_STILI_PREDEFINITI = re.sub(r"=([^:|;]+):", lambda m: f"={_ADATTATORI.get(m[1], m[1])}:", _STILI_PREDEFINITI)
_NESSUNO_STILE = "⟦musica.nessuno_il_suono_di_base⟧"


def _opzioni_stile(valore: str) -> list:
    nomi = [v.split("=", 1)[0].strip() for v in str(valore or "").split(";") if "=" in v]
    return [_NESSUNO_STILE] + list(dict.fromkeys(nomi))


# Varianti equivalenti tra le due famiglie (per gli stili, che valgono per una sola)
_VERSO_2B = {"alta": "veloce", "alta-plus": "veloce-plus", "massima": "finale"}
_VERSO_XL = {"veloce": "alta", "veloce-plus": "alta-plus", "finale": "massima", "lampo": "alta", "bozza": "alta"}
_ESTENSIONI_AUDIO = (".mp3", ".wav", ".flac", ".ogg", ".oga", ".opus", ".m4a", ".aac", ".webm")
_MODI_RIFAI = {
    "remix": "⟦musica.remix_stessa_canzone_struttura_melodia⟧",
    "cover": "⟦musica.cover_reinterpretazione_libera_nello_sti⟧",
    "repaint": "⟦musica.repaint_rifa_solo_i_secondi⟧",
    "extend": "⟦musica.extend_aggiunge_musica_in_fondo⟧",
    "lego": "⟦musica.aggiungi_uno_strumento_nuovo_sopra⟧",
    "extract": "⟦musica.estrai_una_traccia_sola_dal⟧",
    "complete": "⟦musica.completa_arrangiamento_intorno_a_una⟧",
}
_TRACCE_ACE = ("vocals", "backing_vocals", "drums", "bass", "guitar", "keyboard", "percussion", "strings", "synth", "fx", "brass", "woodwinds")
_SINONIMI_ACE = {"voce": "vocals", "cori": "backing_vocals", "batteria": "drums", "basso": "bass", "chitarra": "guitar", "tastiere": "keyboard",
                 "piano": "keyboard", "pianoforte": "keyboard", "percussioni": "percussion", "archi": "strings", "synth": "synth",
                 "sintetizzatore": "synth", "effetti": "fx", "ottoni": "brass", "fiati": "woodwinds", "legni": "woodwinds"}
_TRACCE = {  # parametro -> (modello Demucs, two_stems, descrizione)
    "voice": ("htdemucs", "vocals", "⟦musica.voce_e_base_strumentale⟧"),
    "4": ("htdemucs", "", "⟦musica.voce_batteria_basso_altro⟧"),
    "6": ("htdemucs_6s", "", "⟦musica.voce_batteria_basso_chitarra_piano⟧"),
    "best": ("htdemucs_ft", "", "⟦musica.4_tracce_qualita_migliore_circa⟧"),
}
_NOMI_TRACCE = {"vocals": "⟦musica.voce⟧", "no_vocals": "⟦musica.base_senza_voce⟧", "drums": "⟦musica.batteria⟧", "bass": "⟦musica.basso⟧",
                "other": "⟦musica.altro_strumento⟧", "guitar": "⟦musica.chitarra⟧", "piano": "Piano"}
_SINONIMI_TRACCE = {"voce": "voice", "karaoke": "voice", "vocals": "voice", "2": "voice", "quattro": "4", "sei": "6",
                    "migliore": "best", "ft": "best", "fine": "best"}


async def _durata_audio(dati: bytes) -> float:
    """Durata in secondi con ffprobe (c'è nell'immagine di Open WebUI); 0 se non si capisce. Su file temporaneo:
    da pipe ffprobe non può cercare e per molti mp3 risponde N/A."""
    import tempfile
    try:
        with tempfile.NamedTemporaryFile(suffix=".audio") as f:
            f.write(dati); f.flush()
            processo = await asyncio.create_subprocess_exec(
                "ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f.name,
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
            uscita, _ = await asyncio.wait_for(processo.communicate(), timeout=60)
        return float(uscita.decode().strip() or 0)
    except Exception:
        return 0.0


_PAGINA_TRACCE = """<!DOCTYPE html>
<html lang="⟦!musica.codice_lingua⟧"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<style>
  :root { color-scheme: light dark; --sfondo: #f6f4f1; --bordo: #dcd7cf; --testo: #1f1d1a; --tenue: #6b655c; --accento: #8a4b2f; }
  @media (prefers-color-scheme: dark) { :root { --sfondo: #23211f; --bordo: #3d3935; --testo: #f1ede7; --tenue: #a9a197; --accento: #e5a47f; } }
  html, body { margin: 0; padding: 0; background: transparent; }
  body { font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; color: var(--testo); }
  .scheda { background: var(--sfondo); border: 1px solid var(--bordo); border-radius: 14px; padding: 16px 18px; line-height: 1.45; }
  h1 { font-size: 1.1rem; margin: 0 0 2px; } .meta { font-size: 0.82rem; color: var(--tenue); margin: 0 0 10px; }
  .traccia { margin: 10px 0 0; } .nome { font-weight: 600; font-size: 0.92rem; }
  .nome a { color: var(--accento); font-weight: 600; text-decoration: none; margin-left: 8px; font-size: 0.85rem; }
  audio { width: 100%; display: block; margin-top: 3px; } .piede { font-size: 0.78rem; color: var(--tenue); margin: 12px 0 0; }
</style></head><body><div class="scheda"><h1>__TITOLO__</h1><p class="meta">__META__</p>__TRACCE__<p class="piede">__PIEDE__</p></div>
<script>
(function () {
  document.querySelectorAll('audio').forEach(function (player) {
    var link = document.getElementById('d-' + player.id), dati = player.getAttribute('src'), tipo = player.dataset.tipo;
    try {
      var b = atob(dati.slice(dati.indexOf(',') + 1)), u = new Uint8Array(b.length);
      for (var i = 0; i < b.length; i++) u[i] = b.charCodeAt(i);
      var url = URL.createObjectURL(new Blob([u], { type: tipo })); link.href = url;
      player.addEventListener('error', function () { if (player.src !== url) { player.src = url; player.load(); } });
    } catch (e) { link.href = dati; }
  });
  function h() { parent.postMessage({ type: 'iframe:height', height: Math.ceil(document.body.getBoundingClientRect().height) }, '*'); }
  window.addEventListener('load', h); new ResizeObserver(h).observe(document.body); h();
})();
</script></body></html>
"""


def _pagina_tracce(titolo: str, meta: str, tracce: list, piede: str) -> str:
    """tracce: [(nome mostrato, nome file, mime, byte)]."""
    blocchi, dati = [], {}
    for n, (nome, file, mime, contenuto) in enumerate(tracce):
        segnaposto = f"__AUDIO{n}__"
        dati[segnaposto] = f"data:{mime};base64," + base64.b64encode(contenuto).decode("ascii")
        peso = f"{len(contenuto) / 1048576:.1f} MB".replace(".", "⟦comuni.decimale⟧")
        blocchi.append(f"<div class=\"traccia\"><div class=\"nome\">{html.escape(nome)}<a id=\"d-t{n}\" href=\"#\" download=\"{html.escape(file, quote=True)}\">⟦!musica.scarica⟧ ({peso})</a></div><audio id=\"t{n}\" controls preload=\"metadata\" data-tipo=\"{mime}\" src=\"{segnaposto}\"></audio></div>")
    pagina = (_PAGINA_TRACCE.replace("__TITOLO__", html.escape(titolo)).replace("__META__", html.escape(meta))
              .replace("__PIEDE__", html.escape(piede)).replace("__TRACCE__", "".join(blocchi)))
    for segnaposto, valore in dati.items():
        pagina = pagina.replace(segnaposto, valore)
    return pagina


class Tools:
    class Valves(BaseModel):
        ace_server_url: str = Field(title="⟦musica.indirizzo_di_ace_server⟧", 
            default="http://@@LLAMA_IP@@:8085",
            description="⟦musica.indirizzo_di_ace_server_acestep⟧",
        )
        lm_model: str = Field(title="⟦musica.modello_linguistico⟧", 
            default="acestep-5Hz-lm-4B-Q6_K.gguf",
            description="⟦musica.file_del_modello_linguistico_lm⟧",
        )
        lm_costo: float = Field(title="⟦musica.stima_costo_del_modello_linguistico⟧", 
            default=0.8,
            description="⟦musica.per_la_stima_dei_tempi⟧",
        )
        # 1.7B: 31-38 s contro i 51-59 s del 4B su 30 s di musica
        lm_model_bozza: str = Field(title="⟦musica.modello_linguistico_della_bozza⟧", 
            default="acestep-5Hz-lm-1.7B-Q8_0.gguf",
            description="⟦musica.file_del_modello_linguistico_della⟧",
        )
        lm_costo_bozza: float = Field(title="⟦musica.stima_costo_del_modello_della⟧", 
            default=0.5,
            description="⟦musica.per_la_stima_dei_tempi_2⟧",
        )
        passi_finale: int = Field(title="⟦musica.passi_di_finale_e_massima⟧", 
            default=32,
            description="⟦musica.passi_della_dit_per_le⟧",
        )
        variante_predefinita: str = Field(title="⟦musica.variante_predefinita⟧", 
            default="alta",
            description="⟦musica.variante_usata_quando_ne_la⟧",
        )
        variante_rifai: str = Field(title="⟦musica.variante_di_rifai_canzone⟧",
            default="veloce",
            description="⟦musica.variante_di_remix_cover_allungamento⟧",
        )
        guidance_scale: float = Field(title="🧭 Guidance scale", default=1.0, description="⟦musica.guidance_scale_della_sintesi_1⟧")
        default_duration: int = Field(title="⟦musica.durata_predefinita⟧", 
            default=60,
            description="⟦musica.durata_in_secondi_quando_il⟧",
        )
        max_duration: int = Field(title="⟦musica.durata_massima⟧", 
            default=600,
            description="⟦musica.durata_massima_in_secondi_fino⟧",
        )
        mp3_bitrate: int = Field(title="⟦musica.bitrate_dell_mp3⟧", 
            default=128,
            description="⟦musica.bitrate_dell_mp3_in_kbps⟧",
        )
        poll_interval: float = Field(title="⟦musica.intervallo_di_controllo⟧", 
            default=2.0,
            description="⟦musica.ogni_quanti_secondi_chiedere_ad⟧",
        )
        status_interval: float = Field(title="⟦musica.intervallo_della_riga_di_stato⟧", 
            default=5.0,
            description="⟦musica.ogni_quanti_secondi_aggiornare_la⟧",
        )
        timeout: int = Field(title="⟦musica.tempo_massimo⟧", 
            default=1800,
            description="⟦musica.tempo_massimo_in_secondi_per⟧",
        )
        margine_tempo: float = Field(title="⟦musica.margine_sulla_stima⟧",
            default=1.5,
            description="⟦musica.il_tempo_massimo_di_una⟧",
        )
        http_timeout: int = Field(title="⟦musica.tempo_massimo_di_una_richiesta⟧", 
            default=30,
            description="⟦musica.tempo_massimo_in_secondi_per_2⟧",
        )
        llama_swap_url: str = Field(title="⟦musica.indirizzo_di_llama_swap⟧",
            default="@@LLAMA_OWUI@@",
            description="⟦musica.indirizzo_di_llama_swap_senza⟧",
        )
        llama_swap_api_key: str = Field(title="⟦musica.chiave_di_llama_swap⟧",
            default="",
            description="⟦musica.chiave_api_di_llama_swap⟧",
        )
        modello_ace_music: str = Field(title="⟦musica.voce_di_ace_music⟧",
            default="audio-ace-music",
            description="⟦musica.voce_di_llama_swap_con⟧",
        )
        ace_music_secondi: float = Field(title="⟦musica.stima_ace_music_secondi_di⟧",
            default=@@ACE_SECONDI@@,
            description="⟦musica.per_la_stima_dei_tempi_3⟧",
        )
        ace_music_crescita: float = Field(title="⟦musica.stima_ace_music_crescita_con⟧",
            default=@@ACE_CRESCITA@@,
            description="⟦musica.quanto_cresce_il_costo_per⟧",
        )
        modello_tracce: str = Field(title="⟦musica.voce_che_separa_le_tracce⟧",
            default="audio-tracce",
            description="⟦musica.voce_di_llama_swap_del⟧",
        )
        forza_remix: float = Field(title="⟦musica.forza_del_remix⟧",
            default=0.3,
            description="⟦musica.audio_cover_strength_del_remix⟧",
        )
        forza_cover: float = Field(title="⟦musica.forza_della_cover⟧",
            default=0.5,
            description="⟦musica.audio_cover_strength_della_cover⟧",
        )
        stili: str = Field(title="⟦musica.stili⟧",
            default=_STILI_PREDEFINITI,
            description="⟦musica.stili_come_lora_di_ace⟧",
        )
        correzione_stima: float = Field(title="⟦musica.correzione_della_stima⟧", 
            default=@@STIMA_MUSICA@@,
            description="⟦musica.moltiplica_la_stima_dei_tempi⟧",
        )

    class UserValves(BaseModel):
        # str con "enum" nello schema (non Literal): Open WebUI mostra il menu a tendina, e un valore
        # salvato con un'etichetta vecchia non fa fallire la validazione (si ricade sul predefinito).
        variante: str = Field(title="⟦musica.variante_2⟧", 
            default=_PREDEFINITA,
            description="⟦musica.la_tua_variante_in_ordine⟧",
            json_schema_extra={"enum": _OPZIONI_VARIANTE},
        )
        modello_linguistico: str = Field(title="⟦musica.modello_linguistico⟧", 
            default=_PREDEFINITO,
            description="⟦musica.modello_linguistico_che_compone_la⟧",
            json_schema_extra={"enum": _OPZIONI_LM},
        )
        modello_linguistico_bozza: str = Field(title="⟦musica.modello_linguistico_della_bozza⟧", 
            default=_PREDEFINITO,
            description="⟦musica.modello_linguistico_della_variante_bozza⟧",
            json_schema_extra={"enum": _OPZIONI_LM_BOZZA},
        )
        passi_finale: str = Field(title="⟦musica.passi_di_finale_e_massima⟧", 
            default=_PREDEFINITI,
            description="⟦musica.passi_della_sintesi_per_le⟧",
            json_schema_extra={"enum": _OPZIONI_PASSI},
        )
        stile: str = Field(title="⟦musica.stile_2⟧",
            default=_NESSUNO_STILE,
            description="⟦musica.stile_delle_canzoni_lora_di⟧",
            json_schema_extra={"enum": _opzioni_stile(_STILI_PREDEFINITI)},
        )

    def __init__(self):
        self.valves = self.Valves()

    # ------------------------------------------------------------------
    # Metodo esposto al modello della chat
    # ------------------------------------------------------------------
#[[se remix]]
    async def _genera_canzone(
#[[altrimenti]]
    async def genera_canzone(
#[[fine]]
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
        style: str = "",
        __event_emitter__=None,
        __user__=None,
        __request__=None,
        __chat_id__=None,
        __message_id__=None,
        __messages__=None,
    ):
        """Song with sung vocals, played in the chat (~@@MINUTI_CANZONE@@ min per 60 s). Call once; on error report it, no retry; then one short sentence, no lyrics or links.

        :param caption: English, 3-4 sentences, 40-60 words, only what is heard: genre and era; main instruments and how they are played; rhythm and energy, and how the song grows from verse to chorus; the voice (gender, timbre, delivery); mood; sound of the recording. No lyrics, bpm, key or artist names.
        :param lyrics: Full lyrics in the sung language, sections [Verse 1], [Chorus], [Bridge] split by a blank line, ~4 short lines per 15 s; "[Instrumental]" = no vocals.
        :param language: it, en, fr, es, de or cs.
        :param duration: Seconds 10-600 (0 = from the lyrics).
        :param bpm: Always: 30-300.
        :param title: Short title.
        :param variante: Only if asked for speed or quality, fastest to best: ⟦!musica.varianti⟧; ace-music (slow) only if named.
        :param keyscale: Always, e.g. "F# minor".
        :param timesignature: Always: "2", "3", "4" or "6".
        :param style: Only if the user names a music style.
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
                    "⟦musica.manca_la_descrizione_dello_stile⟧"
                )
            testo = _pulisci_testo(lyrics)
            lingua = _codice_lingua(language)
            titolo = " ".join((title or "").split())[:120] or "⟦musica.canzone⟧"

            try:
                durata = int(float(duration or 0))
            except (TypeError, ValueError):
                durata = 0
            massimo = max(10, int(v.max_duration))
            # la durata scritta dall'utente vince; senza durata, stima dal testo, poi il predefinito
            nel_messaggio = _durata_nel_messaggio(_ultimo_messaggio(__messages__))
            if nel_messaggio:
                durata = nel_messaggio
            elif durata <= 0:
                durata = _durata_dal_testo(testo) or int(v.default_duration)
            nota_durata = (f"⟦musica.chiesti_minuti_ma_i_modelli|mmss=_mmss(durata)|mmss2=_mmss(massimo)⟧" if durata > massimo else "")
            durata = max(10, min(durata, massimo))

            try:
                battiti = int(float(bpm or 0))
            except (TypeError, ValueError):
                battiti = 0
            if not 30 <= battiti <= 300:
                battiti = 0

            # Preferenze dell'utente (UserValves, menu a tendina)
            utente = _chiave_opzione(_valvola_utente(__user__, "variante"))
            fissa = _variante(utente)   # la valvola prima del messaggio
            scelta = fissa or _variante(variante) or _variante(v.variante_predefinita) or "veloce"
            stile_valvola = self._stile(_valvola_utente(__user__, "stile"), scelta)
            if scelta in _ACPP:
                risultato = await self._canzone_acpp(stile, testo, lingua, durata, titolo, bool(stile_valvola or self._stile_scritto(style, __messages__, scelta)), stato,
                                                     __request__, __user__, __chat_id__, __message_id__)
                if nota_durata and isinstance(risultato, tuple) and isinstance(risultato[-1], dict):
                    risultato[-1]["nota_durata"] = nota_durata
                return risultato
            stile_lora, nota_stile = stile_valvola or self._stile_scritto(style, __messages__, scelta), ""
            tolto = ""
            if stile_lora:
                nuova, nota_stile = self._variante_per_stile(scelta, stile_lora)
                if fissa and nuova != scelta and not stile_valvola:   # la variante della valvola non si cambia per uno stile del messaggio
                    tolto = f"⟦musica.stile_non_usato_vuole_la|stile=stile_lora['nome']|nuova=_nel_menu(nuova)|scelta=_nel_menu(scelta)⟧"
                    stile_lora, nota_stile = None, ""
                else:
                    scelta = nuova
            if stile_lora:
                if stile_lora["parole"] and not stile.lower().startswith(stile_lora["parole"].lower()):
                    stile = f"{stile_lora['parole']}, {stile}"
            valvole = self._dalle_valvole(fissa, stile_valvola, variante, style, scelta)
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
            avvisi = [tolto] if tolto else []  # aggiunti alla prima riga di stato
            if senza_lm and not testo:
                # Senza modello linguistico nessuno scrive il testo: "[Instrumental]" è la condizione
                # "senza voce" con cui la DiT è stata addestrata.
                testo = "[Instrumental]"
                avvisi.append("⟦musica.testo_assente_brano_strumentale⟧")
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
            if stile_lora:
                if stile_lora["file"]:
                    richiesta["adapter"], richiesta["adapter_scale"] = stile_lora["file"], stile_lora["forza"]
                avvisi.append(f"⟦musica.stile_3|stile=stile_lora['nome']⟧" + (f" ({nota_stile})" if nota_stile else ""))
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
                    for nome, valore in (("BPM", battiti), ("⟦musica.tonalita⟧", tonalita_chiesta), ("tempo", tempo_chiesto))
                    if not valore
                ]
                if mancanti:
                    avvisi.append(f"⟦musica.senza_li_decide_la_sintesi|join=', '.join(mancanti)⟧")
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
                await stato("⟦musica.canzone_in_coda_un_altra⟧")
            await _CODA.acquire()   # si aspetta il turno senza limite
            try:
                async with self._turno_ace(stato, "⟦musica.canzone⟧"):
                    inizio = time.monotonic()
                    await stato(f"⟦musica.variante|scelta=_nel_menu(scelta)|descrizione=descrizione⟧" + "".join(f" · {avviso}" for avviso in avvisi))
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
                meta.append(f"⟦musica.lingua|lingua=lingua_reale⟧")

            nome_variante = _nel_menu(scelta) + (f"⟦musica.a_passi|passi=passi⟧" if scelta in _PASSI_DA_VALVOLA else "")
            if senza_lm:
                # Una sola fase: il tempo totale è quello della sintesi.
                piede = (
                    f"⟦musica.generata_con_ace_step_1|nome=nome_variante|mmss=_mmss(trascorso)⟧"
                )
                pronta = f"⟦musica.canzone_pronta_in_min_una|mmss=_mmss(trascorso)⟧"
            else:
                piede = (
                    f"⟦musica.generata_con_ace_step_1_2|nome=nome_variante|mmss=_mmss(trascorso)|mmss2=_mmss(tempi_fasi['composizione'])|mmss3=_mmss(tempi_fasi['sintesi'])⟧"
                )
                pronta = (
                    f"⟦musica.canzone_pronta_in_min_composizione|mmss=_mmss(trascorso)|mmss2=_mmss(tempi_fasi['composizione'])|mmss3=_mmss(tempi_fasi['sintesi'])⟧"
                )

            pagina = _pagina_html(
                titolo=titolo,
                meta=" · ".join(meta),
                stile=stile,
                testo="⟦musica.brano_strumentale_senza_testo⟧" if strumentale else testo_reale,
                piede=piede,
                mp3=mp3,
            )

            await stato(pronta + (f" · {valvole}" if valvole else "") + (f" · {tolto}" if tolto else ""), finito=True)
            indirizzo = await self._salva_audio(__request__, __user__, mp3, "audio/mpeg", _nome_file(titolo), __chat_id__, __message_id__)

            # Il modello della chat riceve solo questo riassunto, non l'HTML.
            contesto = {
                "stato": "ok",
                "messaggio": (
                    "Song generated. The audio player with its download button is already visible to the user above this reply. "
                    "Reply with one short sentence in the user\'s language: do not repeat the lyrics and do not create links."
                ),
                "titolo": titolo,
                "durata_secondi": round(durata_reale),
                "bpm": bpm_reale or None,
                "tonalita": tonalita or None,
                "lingua": lingua_reale or None,
                "tempo_di_generazione_secondi": round(trascorso),
                "tempo_composizione_secondi": None if senza_lm else round(tempi_fasi["composizione"]),
                "tempo_sintesi_secondi": round(tempi_fasi["sintesi"]),
                "variante": _nel_menu(scelta),
                "passi_sintesi": int(passi),
                **({"stile": stile_lora["nome"]} if stile_lora else {}),
                **({"nota_durata": nota_durata} if nota_durata else {}),
                **({"valvole": f"⟦musica.scelte_dell_utente_valgono_al|valvole=valvole or "⟦musica.variante_dalle_valvole⟧"⟧" + (f"; {tolto}" if tolto else "")} if valvole or tolto else {}),
                **({"audio_url": indirizzo} if indirizzo else {}),
            }
            return HTMLResponse(content=pagina, headers={"Content-Disposition": "inline"}), contesto

        except ErroreMusica as errore:
            messaggio = str(errore)
        except asyncio.CancelledError:
            await stato("⟦musica.generazione_della_canzone_interrotta⟧", finito=True)
            raise
        except Exception as errore:  # imprevisto: all'utente un messaggio, non un traceback
            messaggio = f"⟦musica.errore_imprevisto_durante_la_generazione|type=type(errore).__name__|errore=errore⟧"

        await stato(f"⟦musica.canzone_non_generata|messaggio=messaggio⟧", finito=True)
        # La chiave "error" fa segnare la chiamata come fallita a Open WebUI.
        return {
            "error": messaggio,
            "istruzioni": "Tell the user this message in their language; do not call the tool again on your own.",
        }

#[[se remix]]
    async def rifai_canzone(
#[[altrimenti]]
    async def _rifai_canzone(
#[[fine]]
        self,
        mode: str,
        caption: str,
        lyrics: str = "",
        audio_url: str = "",
        start: float = 0,
        end: float = 0,
        seconds: int = 0,
        title: str = "",
        variante: str = "",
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
#[[se remix]]
        :param variante: Only if asked for speed or quality, fastest to best: ⟦!musica.varianti⟧; ace-music (slow) only if named.
        :param style: Only if the user names a music style.
#[[altrimenti]]
        :param variante: As in genera_canzone.
        :param style: As in genera_canzone.
#[[fine]]
        :param track: lego/extract/complete: vocals, backing_vocals, drums, bass, guitar, keyboard, percussion, strings, synth, fx, brass or woodwinds; complete: e.g. "drums | bass".
        """
        v = self.valves
        inizio = time.monotonic()
        stato = self._stato(__event_emitter__)
        try:
            modo = str(mode or "").strip().lower()
            modo = {"rifai": "remix", "reinterpreta": "cover", "ridipingi": "repaint", "prolunga": "extend", "allunga": "extend",
                    "continua": "extend", "outpaint": "extend", "inpaint": "repaint", "aggiungi": "lego", "estrai": "extract",
                    "isola": "extract", "completa": "complete", "arrangia": "complete"}.get(modo, modo)
            if modo not in _MODI_RIFAI:
                raise ErroreMusica(f"⟦musica.modo_sconosciuto_usa_remix_cover|mode=mode⟧")
            tracce_ace = ""
            if modo in ("lego", "extract", "complete"):
                parti = [_SINONIMI_ACE.get(t.strip().lower(), t.strip().lower()) for t in str(track or "").replace(",", "|").split("|") if t.strip()]
                if not parti or (modo != "complete" and len(parti) > 1):
                    raise ErroreMusica(f"⟦musica.per_serve_una_traccia_track|modo=modo|join=', '.join(_TRACCE_ACE)⟧")
                tracce_ace = " | ".join(p.upper() for p in parti) if modo == "complete" and len(parti) > 1 else parti[0]
            stile = " ".join((caption or "").split())
            if not stile:
                raise ErroreMusica("⟦musica.manca_lo_stile_caption_in⟧")
            dati, nome, nota_audio = await self._audio_di_partenza(audio_url, __request__, __user__, __chat_id__, __message_id__, __metadata__)
            durata = await _durata_audio(dati)
            massimo = max(10, int(v.max_duration))
            if durata and durata > massimo + 1 and modo != "repaint":
                raise ErroreMusica(f"⟦musica.l_audio_dura_min_oltre|mmss=_mmss(durata)|mmss2=_mmss(massimo)⟧")
            utente = _chiave_opzione(_valvola_utente(__user__, "variante"))
            fissa = _variante(utente)   # la valvola prima del messaggio
            tolto = ""
            if fissa in _ACPP:
                tolto, fissa = f"⟦musica.variante_delle_valvole_non_usata|fissa=_nel_menu(fissa)⟧", ""
            scelta = fissa or _variante(variante) or _variante(v.variante_rifai) or "veloce"
            if scelta in _ACPP:  # remix e cover solo con ACE-Step
                scelta = _variante(v.variante_rifai) or "veloce"
            if scelta in _SENZA_LM or scelta in _LM_BOZZA:
                scelta = "veloce"  # qui il modello linguistico non serve: lampo e bozza sono la turbo
            stile_valvola = self._stile(_valvola_utente(__user__, "stile"), scelta)
            stile_lora, nota_stile = stile_valvola or self._stile_scritto(style, __messages__, scelta), ""
            if stile_lora:
                nuova, nota_stile = self._variante_per_stile(scelta, stile_lora)
                if fissa and nuova != scelta and not stile_valvola:
                    tolto = f"⟦musica.stile_non_usato_vuole_la|stile=stile_lora['nome']|nuova=_nel_menu(nuova)|scelta=_nel_menu(scelta)⟧"
                    stile_lora, nota_stile = None, ""
                else:
                    scelta = nuova
            if stile_lora:
                if stile_lora["parole"]:
                    stile = f"{stile_lora['parole']}, {stile}"
            if modo in ("lego", "extract", "complete") and scelta not in ("base", "base-xl"):
                xl = "-xl" in _VARIANTI[scelta][0]
                if stile_lora and stile_lora["famiglia"] in ("2b", "xl"):
                    stile_lora, nota_stile = None, "⟦musica.stile_tolto_aggiungi_estrai_completa⟧"
                scelta = "base-xl" if xl else "base"
            valvole = self._dalle_valvole(fissa, stile_valvola, variante, style, scelta)
            file_dit, passi, shift, _, _ = _VARIANTI[scelta]
            if scelta in _PASSI_DA_VALVOLA:
                try:
                    passi = int(_chiave_opzione(_valvola_utente(__user__, "passi_finale")) or v.passi_finale)
                except (TypeError, ValueError):
                    passi = 50
                passi = passi if 1 <= passi <= 100 else 50
            testo = _pulisci_testo(lyrics) if str(lyrics or "").strip() else ""
            richiesta = {"synth_model": file_dit, "caption": stile, "lyrics": testo, "inference_steps": int(passi),
                         "guidance_scale": float(v.guidance_scale), "shift": float(shift), "output_format": "mp3",
                         "mp3_bitrate": int(v.mp3_bitrate)}
            if testo == "[Instrumental]":
                richiesta["vocal_language"] = "unknown"
            if stile_lora and stile_lora["file"]:
                richiesta["adapter"], richiesta["adapter_scale"] = stile_lora["file"], stile_lora["forza"]
            riferimento = False
            if modo == "remix":
                richiesta["task_type"], richiesta["audio_cover_strength"] = "cover-nofsq", float(v.forza_remix)
                riferimento = True  # ref_audio = src_audio, come consiglia acestep.cpp
                durata_nuova = durata
            elif modo == "cover":
                richiesta["task_type"], richiesta["audio_cover_strength"] = "cover", float(v.forza_cover)
                durata_nuova = durata
            elif modo == "repaint":
                a, b = float(start or 0), float(end or 0)
                if b <= a:
                    raise ErroreMusica("⟦musica.per_repaint_servono_start_ed⟧")
                richiesta.update(task_type="repaint", repainting_start=max(0.0, a), repainting_end=b)
                durata_nuova = max(durata, b)
            elif modo in ("lego", "extract", "complete"):
                richiesta.update(task_type=modo, track=tracce_ace)
                if modo == "extract":
                    richiesta["caption"] = stile or f"{tracce_ace} only"
                durata_nuova = durata
            else:
                if not durata:
                    raise ErroreMusica("⟦musica.non_riesco_a_leggere_la⟧")
                aggiunta = max(5, min(120, int(float(seconds or 0) or 30)))
                if durata + aggiunta > massimo + 60:
                    aggiunta = max(5, int(massimo + 60 - durata))
                richiesta.update(task_type="repaint", repainting_start=round(durata, 2), repainting_end=round(durata + aggiunta, 2))
                durata_nuova = durata + aggiunta
            titolo = " ".join((title or "").split())[:120] or f"⟦musica.titolo_rifatto|modo=modo.capitalize()|nome=os.path.splitext(nome)[0] or "⟦musica.canzone_senza_nome⟧"⟧"
            stima = _stima(int(durata_nuova or 60), scelta, max(0.0, float(v.correzione_stima)), int(passi), 0.0, True)[1]

            if _CODA.locked():
                await stato("⟦musica.in_coda_un_altra_generazione⟧")
            await _CODA.acquire()   # si aspetta il turno senza limite
            try:
                async with self._turno_ace(stato, "⟦musica.canzone⟧"):
                    inizio = time.monotonic()
                    await stato(f"⟦musica.modo_variante|modo=_MODI_RIFAI[modo]|scelta=_nel_menu(scelta)⟧" + (f"⟦musica.stile_4|stile=stile_lora['nome']⟧" if stile_lora else "")
                                + (f" ({nota_stile})" if nota_stile else "") + (f" · {tolto}" if tolto else ""))
                    mp3 = await self._sintesi_con_audio(richiesta, dati, nome, riferimento, inizio, stima, stato)
            finally:
                _CODA.release()
            trascorso = time.monotonic() - inizio
            durata_reale = await _durata_audio(mp3) or durata_nuova
            dettaglio = {"repaint": f"⟦musica.secondi|richiesta=richiesta.get('repainting_start', 0):g|richiesta2=richiesta.get('repainting_end', 0):g⟧",
                         "extend": f" (+{durata_nuova - durata:.0f} s)"}.get(modo, "")
            piede = f"⟦musica.ace_step_1_5_variante|modi=_MODI_RIFAI[modo]|dettaglio=dettaglio|scelta=_nel_menu(scelta)|mmss=_mmss(trascorso)|nome=nome⟧"
            pagina = _pagina_html(titolo=titolo, meta=f"{_mmss(durata_reale)} min · {modo}", stile=stile,
                                  testo=testo or "⟦musica.testo_non_indicato⟧", piede=piede, mp3=mp3)
            await stato(f"⟦musica.pronto_in_min|modo=modo.capitalize()|mmss=_mmss(trascorso)⟧" + (f" · {valvole}" if valvole else "")
                        + (f" · {tolto}" if tolto else ""), finito=True)
            indirizzo = await self._salva_audio(__request__, __user__, mp3, "audio/mpeg", _nome_file(titolo), __chat_id__, __message_id__)
            contesto = {
                "stato": "ok",
                "messaggio": "The player is already visible to the user above this reply. Reply with one short sentence in the user's language, without links.",
                "modo": modo, "titolo": titolo, "durata_secondi": round(durata_reale), "variante": _nel_menu(scelta),
                "tempo_di_generazione_secondi": round(trascorso),
                **({"nota_audio": nota_audio} if nota_audio else {}),
                **({"stile": stile_lora["nome"]} if stile_lora else {}),
                **({"valvole": f"⟦musica.scelte_dell_utente_valgono_al|valvole=valvole or "⟦musica.variante_dalle_valvole⟧"⟧" + (f"; {tolto}" if tolto else "")} if valvole or tolto else {}),
                **({"audio_url": indirizzo} if indirizzo else {}),
            }
            return HTMLResponse(content=pagina, headers={"Content-Disposition": "inline"}), contesto
        except ErroreMusica as errore:
            messaggio = str(errore)
        except asyncio.CancelledError:
            await stato("⟦musica.lavoro_sulla_canzone_interrotto⟧", finito=True)
            raise
        except Exception as errore:
            messaggio = f"⟦musica.errore_imprevisto|type=type(errore).__name__|errore=errore⟧"
        await stato(f"⟦musica.canzone_non_rifatta|messaggio=messaggio⟧", finito=True)
        return {"error": messaggio, "istruzioni": "Tell the user this message in their language; do not call the tool again on your own."}

#[[se remix]]
    async def separa_tracce(
#[[altrimenti]]
    async def _separa_tracce(
#[[fine]]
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
        :param audio_url: As in rifai_canzone.
        """
        v = self.valves
        inizio = time.monotonic()
        stato = self._stato(__event_emitter__)
        try:
            chiave_tracce = str(tracks or "voice").strip().lower()
            chiave_tracce = _SINONIMI_TRACCE.get(chiave_tracce, chiave_tracce)
            if chiave_tracce not in _TRACCE:
                chiave_tracce = "voice"
            modello, due, descrizione = _TRACCE[chiave_tracce]
            dati, nome, nota_audio = await self._audio_di_partenza(audio_url, __request__, __user__, __chat_id__, __message_id__, __metadata__)
            durata = await _durata_audio(dati)
            base = str(v.llama_swap_url or "").strip().rstrip("/")
            chiave = str(v.llama_swap_api_key or "").strip() or await self._chiave_da_open_webui(base)
            voce = str(v.modello_tracce or "audio-tracce").strip()
            radice = f"{base}/upstream/{voce}"
            intestazioni = {"Authorization": f"Bearer {chiave}"} if chiave else {}
            scadenza = inizio + max(60, int(v.timeout))
            tempi = aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=max(60, int(v.http_timeout)))
            async with aiohttp.ClientSession(timeout=tempi, headers=intestazioni) as sessione, _Segnaposto(sessione, base, radice) as segnaposto:
                attesa = await segnaposto.turno(stato, f"⟦musica.separazione|descrizione=descrizione⟧")
                inizio += attesa
                scadenza += attesa
                async def richiedi(metodo, percorso, corpo=None, lettura=None):
                    opzioni = {"timeout": aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=lettura)} if lettura else {}
                    try:
                        async with sessione.request(metodo, radice + percorso, json=corpo, **opzioni) as risposta:
                            testo = await risposta.text()
                            if risposta.status >= 400:
                                raise ErroreMusica(f"servizio tracce: HTTP {risposta.status} {testo[:200]}")
                            return json.loads(testo or "{}")
                    except (aiohttp.ClientError, asyncio.TimeoutError) as errore:
                        raise ErroreMusica(f"⟦musica.llama_swap_non_raggiungibile|type=type(errore).__name__⟧", definitivo=False) from None

                await stato(f"⟦musica.separazione_avvio_del_servizio|descrizione=descrizione⟧")
                await richiedi("GET", "/health", lettura=600)
                lavoro = await richiedi("POST", "/jobs", {"audio": base64.b64encode(dati).decode("ascii"), "nome": nome, "model": modello,
                                                         "two_stems": due, "format": "mp3", "bitrate": int(v.mp3_bitrate)}, lettura=300)
                id_lavoro, errori = str(lavoro.get("id") or ""), 0
                if not id_lavoro:
                    raise ErroreMusica("⟦musica.il_servizio_tracce_non_ha⟧")
                avvio = time.monotonic()
                try:
                    while True:
                        if time.monotonic() >= scadenza:
                            raise ErroreMusica("⟦musica.tempo_massimo_superato_durante_la⟧")
                        await asyncio.sleep(max(0.5, float(v.poll_interval)))
                        try:
                            s = await richiedi("GET", f"/jobs/{id_lavoro}", lettura=300)
                            errori = 0
                        except ErroreMusica as errore:
                            errori += 1
                            if errori >= _MAX_ERRORI_POLLING:
                                raise errore
                            continue
                        if s.get("status") == "completed":
                            break
                        if s.get("status") in ("failed", "cancelled"):
                            raise ErroreMusica(f"⟦musica.separazione_non_riuscita|s=(s.get('error') or {}).get('message', s.get('status'))⟧")
                        await stato(f"⟦musica.separazione_in_corso|cosa=descrizione|fase="⟦musica.in_coda⟧" if s.get('status') == 'queued' else "⟦musica.calcolo⟧"|tempo=_mmss(time.monotonic() - inizio)⟧")
                except (ErroreMusica, asyncio.CancelledError):
                    try:
                        await asyncio.shield(richiedi("POST", f"/jobs/{id_lavoro}/cancel", {}, lettura=5))
                    except Exception:
                        pass
                    raise
            secondi = time.monotonic() - avvio
            radice_nome = os.path.splitext(nome)[0] or "canzone"
            tracce, indirizzi = [], {}
            for traccia in (s.get("result") or {}).get("tracks") or []:
                contenuto = base64.b64decode(traccia.get("b64") or "")
                file = f"{radice_nome}-{traccia['name']}.{traccia.get('format', 'mp3')}"
                mime = "audio/mpeg" if traccia.get("format", "mp3") == "mp3" else "audio/wav"
                tracce.append((_NOMI_TRACCE.get(traccia["name"], traccia["name"]), file, mime, contenuto))
                indirizzo = await self._salva_audio(__request__, __user__, contenuto, mime, file, __chat_id__, __message_id__)
                if indirizzo:
                    indirizzi[traccia["name"]] = indirizzo
            if not tracce:
                raise ErroreMusica("⟦musica.il_servizio_ha_finito_ma⟧")
            totale = time.monotonic() - inizio
            pagina = _pagina_tracce(f"⟦musica.tracce_di|radice=radice_nome⟧", f"{descrizione} · {_mmss(durata)} min" if durata else descrizione, tracce,
                                    f"⟦musica.separate_con_demucs_in_min|modello=modello|mmss=_mmss(secondi)|mmss2=_mmss(totale)⟧")
            await stato(f"⟦musica.tracce_separate_in_min_tracce|mmss=_mmss(totale)|tracce=len(tracce)⟧", finito=True)
            contesto = {"stato": "ok", "messaggio": "The tracks are already visible to the user with their download buttons. Reply with one short sentence in the user's language, without links.",
                        "tracce": list(indirizzi) or [t[0] for t in tracce], "audio_url_per_traccia": indirizzi,
                        "tempo_secondi": round(totale), **({"nota_audio": nota_audio} if nota_audio else {})}
            return HTMLResponse(content=pagina, headers={"Content-Disposition": "inline"}), contesto
        except ErroreMusica as errore:
            messaggio = str(errore)
        except asyncio.CancelledError:
            await stato("⟦musica.separazione_interrotta⟧", finito=True)
            raise
        except Exception as errore:
            messaggio = f"⟦musica.errore_imprevisto|type=type(errore).__name__|errore=errore⟧"
        await stato(f"⟦musica.tracce_non_separate|messaggio=messaggio⟧", finito=True)
        return {"error": messaggio, "istruzioni": "Tell the user this message in their language; do not call the tool again on your own."}

    # ------------------------------------------------------------------
    # Stili, audio della conversazione, file di Open WebUI
    # ------------------------------------------------------------------
    @staticmethod
    def _stato(__event_emitter__):
        async def stato(descrizione: str, finito: bool = False):
            if not __event_emitter__:
                return
            try:
                await __event_emitter__({"type": "status", "data": {"description": descrizione, "done": finito, "hidden": False}})
            except Exception:
                pass
        return stato

    def _stile(self, richiesto: str, scelta: str = ""):
        """Lo stile chiesto (nome esatto, anche senza il gruppo, o parte del nome se un solo nome corrisponde): {"nome", "file", "forza", "famiglia", "parole"}.
        Se il nome esiste per 2B e per XL si prende quello della famiglia della variante scelta."""
        richiesto = str(richiesto or "").strip()
        if not richiesto or richiesto == _NESSUNO_STILE or richiesto.lower().startswith("nessuno"):
            return None
        voci = []
        for voce in str(self.valves.stili or "").split(";"):
            if "=" not in voce:
                continue
            nome, resto = voce.split("=", 1)
            parti = (resto.split("|") + ["", ""])[:3]
            file, _, forza = parti[0].strip().rpartition(":")
            try:
                forza = float(forza)
            except ValueError:
                file, forza = parti[0].strip(), 1.0
            famiglia = parti[1].strip().lower() if file.strip() else "tutte"
            voci.append({"nome": nome.strip(), "file": file.strip(), "forza": forza,
                         "famiglia": famiglia if famiglia in ("xl", "2b-base", "xl-base", "tutte") else "2b", "parole": parti[2].strip().strip(",").strip()})
        r = richiesto.lower()
        esatti = [s for s in voci if r in (s["nome"].lower(), s["nome"].split("·")[-1].strip().lower())]
        if not esatti:  # parte del nome, senza il gruppo («jazz», «eurobeat», «a cappella»)
            simili = [s for s in voci if r in s["nome"].lower()]
            if len({s["nome"] for s in simili}) == 1:
                esatti = simili
        if not esatti:
            return None
        xl = "-xl" in _VARIANTI.get(scelta, ("",))[0]
        return next((s for s in esatti if s["famiglia"].startswith("xl") == xl), esatti[0])

    def _stile_scritto(self, style: str, messaggi, scelta: str):
        """Lo stile passato dal modello di chat, solo se l'utente l'ha scritto; senza messaggi (chiamate dall'API) vale com'è."""
        stile, testo = self._stile(style, scelta), _ultimo_messaggio(messaggi).lower()
        if not stile or not testo:
            return stile
        parole = lambda x: {p for p in re.findall(r"[a-zà-ù0-9]{3,}", x.lower()) if p not in "⟦musica.parole_vuote⟧".split()}
        nome = stile["nome"].split("·")[-1]
        return stile if (parole(style) | parole(nome)) & parole(testo) else None

    def _dalle_valvole(self, fissa: str, stile_valvola, variante: str, style: str, scelta: str) -> str:
        """«dalle valvole: variante finale (non lampo), stile Jazz» per la riga finale; "" se le valvole sono predefinite."""
        cose = []
        if fissa:
            altra = _variante(variante)
            cose.append(f"⟦musica.variante_fissa|fissa=_nel_menu(fissa)⟧" + (f"⟦musica.non|altra=_nel_menu(altra)⟧" if altra and altra != fissa else "") + (f"⟦musica.qui|scelta=_nel_menu(scelta)⟧" if scelta != fissa else ""))
        if stile_valvola:
            altro = self._stile(style, scelta)
            cose.append(f"⟦musica.stile_3|stile=stile_valvola['nome']⟧" + (f"⟦musica.non_2|altro=altro['nome']⟧" if altro and altro["nome"] != stile_valvola["nome"] else ""))
        return "⟦musica.dalle_valvole⟧" + ", ".join(cose) if cose else ""

    @staticmethod
    def _variante_per_stile(scelta: str, stile: dict):
        """Variante della famiglia dello stile (una LoRA del 2B non va sull'XL e viceversa): (variante, nota)."""
        xl = "-xl-" in _VARIANTI[scelta][0]
        if stile["famiglia"] in ("2b-base", "xl-base"):
            nuova = "base" if stile["famiglia"] == "2b-base" else "base-xl"
            if nuova == scelta:
                return scelta, ""
            return nuova, f"⟦musica.variante_invece_di_lo_stile|nuova=_nel_menu(nuova)|scelta=_nel_menu(scelta)⟧"
        if stile["famiglia"] == "xl" and not xl:
            nuova = _VERSO_XL.get(scelta, "alta")
        elif stile["famiglia"] == "2b" and xl:
            nuova = _VERSO_2B.get(scelta, "veloce")
        else:
            return scelta, ""
        return nuova, f"⟦musica.variante_invece_di_lo_stile_2|nuova=_nel_menu(nuova)|scelta=_nel_menu(scelta)|stile=stile['famiglia'].upper()⟧"

    async def _canzone_acpp(self, stile, testo, lingua, durata, titolo, stile_chiesto, stato, request, user, chat_id, message_id):
        """una canzone con ACE-Music V1 Flash (audiocpp_server attraverso llama-swap). Risposta sincrona: la riga
        di stato mostra tempo trascorso e stima; tempo scaduto o "Stop" fanno chiudere il processo a llama-swap."""
        v = self.valves
        modello = str(v.modello_ace_music or "audio-ace-music").strip()
        base = re.sub(r"/v1$", "", str(v.llama_swap_url or "").strip().rstrip("/"))
        radice = f"{base}/upstream/{modello}"
        chiave = str(v.llama_swap_api_key or "").strip() or await self._chiave_da_open_webui(base)
        intestazioni = {"Authorization": f"Bearer {chiave}"} if chiave else {}
        strumentale = not testo or testo == "[Instrumental]"
        opzioni = {"duration_sec": float(durata), "seed": int.from_bytes(os.urandom(4), "little")}
        if not strumentale:
            opzioni["lyrics"] = testo
            if lingua and lingua != "unknown":
                opzioni["language"] = lingua
        corpo = {"model": "ace-music", "request": {"text": stile, "options": opzioni}}
        stima = (max(0.0, float(v.ace_music_secondi)) + max(0.0, float(v.ace_music_crescita)) * durata) * durata * max(0.0, float(v.correzione_stima))
        avvisi = "⟦musica.niente_stili_valgono_solo_per⟧" if stile_chiesto else ""
        if _CODA.locked():
            await stato("⟦musica.canzone_in_coda_un_altra⟧")
        await _CODA.acquire()   # si aspetta il turno senza limite
        try:
            inizio = time.monotonic()
            scadenza = self._scadenza(inizio, stima, 60)
            ogni = max(2.0, float(v.status_interval))
            tempi = aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=max(60, int(v.http_timeout)))
            async with aiohttp.ClientSession(timeout=tempi, headers=intestazioni) as sessione, _Segnaposto(sessione, base, radice) as segnaposto:
                attesa = await segnaposto.turno(stato, "⟦musica.canzone_con_ace_music⟧")
                inizio += attesa
                scadenza += attesa
                async def richiedi(metodo, percorso, dati=None, lettura=None):
                    try:
                        async with sessione.request(metodo, radice + percorso, json=dati,
                                                    timeout=aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=lettura)) as r:
                            grezzo = await r.read()
                            if r.status >= 400:
                                raise ErroreMusica(f"ACE-Music ({modello}): HTTP {r.status} {grezzo[:200].decode('utf-8', 'replace')}")
                    except (aiohttp.ClientError, asyncio.TimeoutError) as errore:
                        raise ErroreMusica(f"⟦musica.llama_swap_non_raggiungibile_per|modello=modello|type=type(errore).__name__⟧") from None
                    return await asyncio.to_thread(json.loads, grezzo) if len(grezzo) > 1_000_000 else json.loads(grezzo or b"{}")

                await stato(f"⟦musica.variante_ace_music_ace_music|avvisi=avvisi⟧")
                await richiedi("GET", "/health", lettura=600)
                fine_avvio = time.monotonic()
                compito = asyncio.ensure_future(richiedi("POST", "/v1/tasks/run", corpo, lettura=max(120, int(scadenza - time.monotonic()) + 30)))
                try:
                    while True:
                        finiti, _ = await asyncio.wait({compito}, timeout=ogni)
                        if compito in finiti:
                            risposta = compito.result()
                            break
                        adesso = time.monotonic()
                        if adesso >= scadenza:
                            raise ErroreMusica(f"⟦musica.la_generazione_ha_superato_il|mmss=_mmss(scadenza - inizio)⟧")
                        nota = f"⟦musica.stima_min|mmss=_mmss(max(stima, adesso - fine_avvio))⟧" if stima > 0 else ""
                        await stato(f"⟦musica.canzone_con_ace_music_min|mmss=_mmss(adesso - inizio)|nota=nota⟧")
                except (ErroreMusica, asyncio.CancelledError) as errore:
                    compito.cancel()
                    async def chiudi():
                        async with sessione.post(f"{base}/api/models/unload/{modello}", timeout=aiohttp.ClientTimeout(total=20)) as r:
                            await r.read()
                    try:
                        await asyncio.shield(chiudi())
                    except Exception:
                        pass
                    if isinstance(errore, ErroreMusica):
                        raise ErroreMusica(f"⟦musica.ho_fatto_chiudere_audio_cpp|errore=errore⟧") from None
                    raise
            fine = time.monotonic()
        finally:
            _CODA.release()

        wav = b""
        risultato = risposta.get("result") if isinstance(risposta, dict) and isinstance(risposta.get("result"), dict) else {}
        for d in (risultato, risposta if isinstance(risposta, dict) else {}):
            for k in ("audio", "audio_base64", "wav", "audio_data"):
                if isinstance(d.get(k), str):
                    dati = d[k].split(",", 1)[-1] if d[k].startswith("data:") else d[k]
                    try:
                        dati = base64.b64decode(dati, validate=False)
                    except ValueError:
                        continue
                    if dati[:4] == b"RIFF":
                        wav = dati
                        break
            if wav:
                break
        if not wav:
            chiavi = sorted(risposta)[:8] if isinstance(risposta, dict) else type(risposta).__name__
            raise ErroreMusica(f"⟦musica.audio_cpp_ha_finito_ma|chiavi=chiavi⟧")
        await stato("⟦musica.canzone_con_ace_music_conversione⟧")
        mp3 = await self._mp3_da_wav(wav, int(v.mp3_bitrate))
        durata_reale = await _durata_audio(mp3) or float(durata)
        trascorso = time.monotonic() - inizio
        meta = [f"{_mmss(durata_reale)} min"] + ([] if strumentale else [f"⟦musica.lingua|lingua=lingua⟧"])
        piede = (f"⟦musica.generata_con_ace_music_v1|mmss=_mmss(trascorso)|mmss2=_mmss(fine_avvio - inizio)|mmss3=_mmss(fine - fine_avvio)|opzioni=opzioni['seed']⟧")
        pagina = _pagina_html(titolo=titolo, meta=" · ".join(meta), stile=stile,
                              testo="⟦musica.brano_strumentale_senza_testo⟧" if strumentale else testo, piede=piede, mp3=mp3)
        await stato(f"⟦musica.canzone_pronta_in_min_ace|mmss=_mmss(trascorso)⟧", finito=True)
        indirizzo = await self._salva_audio(request, user, mp3, "audio/mpeg", _nome_file(titolo), chat_id, message_id)
        contesto = {
            "stato": "ok",
            "messaggio": ("Song generated. The audio player with its download button is already visible to the user above this reply. "
                          "Reply with one short sentence in the user\'s language: do not repeat the lyrics and do not create links."),
            "titolo": titolo, "durata_secondi": round(durata_reale), "lingua": None if strumentale else lingua,
            "tempo_di_generazione_secondi": round(trascorso), "variante": "ace-music",
            **({"audio_url": indirizzo} if indirizzo else {}),
        }
        return HTMLResponse(content=pagina, headers={"Content-Disposition": "inline"}), contesto

    async def _mp3_da_wav(self, wav: bytes, kbps: int) -> bytes:
        """WAV -> MP3 con ffmpeg (c'è nell'immagine di Open WebUI), su file temporanei per avere la durata esatta."""
        ffmpeg = shutil.which("ffmpeg")
        if not ffmpeg:
            raise ErroreMusica("⟦musica.ffmpeg_non_e_installato_nel⟧")
        with tempfile.TemporaryDirectory(prefix="musica-acpp-") as cartella:
            ingresso, uscita = os.path.join(cartella, "in.wav"), os.path.join(cartella, "out.mp3")
            await asyncio.to_thread(lambda: open(ingresso, "wb").write(wav))
            processo = await asyncio.create_subprocess_exec(
                ffmpeg, "-hide_banner", "-loglevel", "error", "-nostdin", "-y", "-i", ingresso,
                "-vn", "-codec:a", "libmp3lame", "-b:a", f"{max(64, int(kbps))}k", uscita,
                stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.PIPE)
            _, errori = await asyncio.wait_for(processo.communicate(), timeout=300)
            if processo.returncode != 0:
                raise ErroreMusica(f"⟦musica.conversione_in_mp3_non_riuscita|errori=errori.decode('utf-8', 'replace')[:200]⟧")
            return await asyncio.to_thread(lambda: open(uscita, "rb").read())

    async def _chiave_da_open_webui(self, base: str) -> str:
        """Chiave della connessione OpenAI di Open WebUI che punta allo stesso llama-swap (come lo strumento Sounds)."""
        try:
            from open_webui.models.config import Config

            valori = await Config.get_many("openai.api_base_urls", "openai.api_keys")
            for indirizzo, chiave in zip(valori.get("openai.api_base_urls") or [], valori.get("openai.api_keys") or []):
                if re.sub(r"/v1$", "", str(indirizzo).strip().rstrip("/")) == base:
                    return str(chiave or "")
        except Exception:
            pass
        return ""

    @staticmethod
    def _utente_owui(__user__):
        from open_webui.models.users import UserModel

        if not __user__:
            raise ErroreMusica("⟦musica.utente_di_open_webui_non⟧")
        return UserModel(**{k: val for k, val in dict(__user__).items() if k != "valves"})  # come lo strumento Images

    async def _salva_audio(self, request, __user__, dati: bytes, mime: str, nome: str, chat_id, message_id) -> str:
        """Salva l'audio come file di Open WebUI legato al messaggio (tabella dei file della chat, senza allegato visibile).
        Restituisce l'indirizzo "/api/v1/files/<id>/content", o "" se non si può (chat temporanea, errore)."""
        try:
            from open_webui.routers.images import upload_image
            from open_webui.utils.chat_id import is_saved_chat_id

            if request is None or not message_id or not is_saved_chat_id(chat_id):
                return ""
            radice = os.path.splitext(nome)[0] or "audio"
            _, file = await upload_image(request, dati, mime, {"chat_id": chat_id, "message_id": message_id, "name": nome},
                                         self._utente_owui(__user__), name=radice)
            return str(file.get("url") or "")
        except Exception:
            return ""

    async def _leggi_file(self, id_file: str, __user__):
        """(byte, nome, mime) di un file di Open WebUI, se l'utente può leggerlo e se è audio; None altrimenti."""
        from open_webui.models.files import Files
        from open_webui.storage.provider import Storage

        file = await Files.get_file_by_id(id_file)
        if not file:
            return None
        utente = self._utente_owui(__user__)
        if file.user_id != utente.id and getattr(utente, "role", "") != "admin":
            return None
        meta = file.meta or {}
        nome = str(meta.get("name") or file.filename or "audio")
        mime = str(meta.get("content_type") or "")
        if not (mime.startswith("audio/") or mime == "video/webm" or nome.lower().endswith(_ESTENSIONI_AUDIO)):
            return None
        percorso = await asyncio.to_thread(Storage.get_file, file.path)
        return await asyncio.to_thread(lambda: open(percorso, "rb").read()), nome, mime

    async def _audio_di_partenza(self, audio_url, request, __user__, chat_id, message_id, metadata):
        """(byte, nome, nota). Prima l'indirizzo indicato dalla chat ("/api/v1/files/<id>/content" o id), poi l'audio più
        recente della conversazione: allegati dei messaggi e file prodotti dagli strumenti (tabella dei file della chat)."""
        indicato = str(audio_url or "").strip()
        nota = ""
        if indicato:
            trovato = re.search(r"files/([A-Za-z0-9_-]+)", indicato) or re.fullmatch(r"([A-Za-z0-9_-]{8,})", indicato)
            if trovato:
                letto = await self._leggi_file(trovato.group(1), __user__)
                if letto:
                    return letto[0], letto[1], ""
            nota = "the given audio_url could not be read: used the latest audio of the conversation instead"
        try:
            from open_webui.models.chats import Chats
            from open_webui.utils.chat_id import is_saved_chat_id
            from open_webui.utils.misc import get_message_list

            if is_saved_chat_id(chat_id):
                mappa = await Chats.get_messages_map_by_chat_id(chat_id) or {}
                messaggi = []
                for id_messaggio in (message_id, (metadata or {}).get("user_message_id")):
                    messaggi = get_message_list(mappa, id_messaggio) if id_messaggio and id_messaggio in mappa else []
                    if messaggi:
                        break
                for messaggio in reversed(messaggi):
                    candidati = []
                    for f in messaggio.get("files") or []:
                        candidati.append(str(f.get("id") or (f.get("file") or {}).get("id") or ""))
                    try:
                        for cf in await Chats.get_chat_files_by_chat_id_and_message_id(chat_id, messaggio.get("id")):
                            candidati.append(cf.file_id)
                    except Exception:
                        pass
                    for id_file in reversed([c for c in candidati if c]):
                        letto = await self._leggi_file(id_file, __user__)
                        if letto:
                            return letto[0], letto[1], nota
        except ErroreMusica:
            raise
        except Exception:
            pass
        raise ErroreMusica("⟦musica.non_trovo_nessun_audio_nella⟧")

    @contextlib.asynccontextmanager
    async def _turno_ace(self, stato, titolo: str):
        """ace-server non passa da llama-swap: prende il turno nella coda unica con /coda/turno/ace-server (senza la coda: niente)."""
        v = self.valves
        base = re.sub(r"/v1$", "", str(v.llama_swap_url or "").strip().rstrip("/"))
        chiave = str(v.llama_swap_api_key or "").strip() or await self._chiave_da_open_webui(base)
        async with aiohttp.ClientSession(headers={"Authorization": f"Bearer {chiave}"} if chiave else {}) as sessione, \
                _Segnaposto(sessione, base, f"{base}/coda/turno/ace-server", "") as segnaposto:
            await segnaposto.turno(stato, titolo)
            yield

    async def _sintesi_con_audio(self, richiesta: dict, dati: bytes, nome: str, riferimento: bool, inizio: float, stima: float, stato) -> bytes:
        """POST /synth multipart (request + audio [+ ref_audio]), attesa, MP3 del risultato."""
        v = self.valves
        scadenza = self._scadenza(inizio, stima)
        tempi = aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=max(5, int(v.http_timeout)))
        base = v.ace_server_url.strip().rstrip("/")
        async with aiohttp.ClientSession(timeout=tempi) as sessione:
            await self._controlla_modelli(sessione, "", richiesta.get("synth_model", ""))
            modulo = aiohttp.FormData()
            modulo.add_field("request", json.dumps(richiesta), content_type="application/json")
            modulo.add_field("audio", dati, filename=nome or "audio.mp3", content_type="application/octet-stream")
            if riferimento:
                modulo.add_field("ref_audio", dati, filename=nome or "audio.mp3", content_type="application/octet-stream")
            try:
                async with sessione.post(base + "/synth", data=modulo, timeout=aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=300)) as risposta:
                    corpo = await risposta.read()
                    if risposta.status >= 400:
                        try:
                            dettaglio = str(json.loads(corpo).get("error") or "")
                        except Exception:
                            dettaglio = corpo[:200].decode("utf-8", "replace")
                        raise ErroreMusica(f"⟦musica.ace_server_ha_rifiutato_la|risposta=risposta.status|dettaglio=dettaglio⟧")
                    id_synth = str(json.loads(corpo)["id"])
            except ErroreMusica:
                raise
            except (aiohttp.ClientError, asyncio.TimeoutError, OSError, ValueError, KeyError) as errore:
                raise ErroreMusica(f"⟦musica.non_riesco_a_mandare_l|type=type(errore).__name__⟧", definitivo=False) from None
            await self._attendi(sessione, id_synth, "⟦musica.sintesi_dell_audio⟧", stima, inizio, scadenza, stato)
            tipo, corpo = await self._chiedi(sessione, "GET", "/job", parametri={"id": id_synth, "result": "1"}, lettura=120)
            return _estrai_audio(corpo, tipo)

    # ------------------------------------------------------------------
    # Dialogo con ace-server (i metodi con "_" non sono visibili al modello)
    # ------------------------------------------------------------------
    def _scadenza(self, inizio: float, stima: float, minimo: int = 30) -> float:
        """fine del tempo concesso, il più alto fra la valvola timeout e margine_tempo × stima."""
        v = self.valves
        try:
            dinamico = max(0.0, float(v.margine_tempo)) * max(0.0, float(stima))
        except (TypeError, ValueError):
            dinamico = 0.0
        return inizio + max(minimo, int(v.timeout), dinamico)

    async def _genera(self, richiesta: dict, inizio: float, stato, stime, senza_lm: bool = False):
        """Restituisce (composizione, mp3, {"composizione": s, "sintesi": s}).

        stime è la coppia di _stima(). Con senza_lm la "composizione" è la richiesta stessa
        e dura 0: si fa solo la sintesi.
        """
        v = self.valves
        stima_lm, stima_synth = stime
        scadenza = self._scadenza(inizio, stima_lm + stima_synth)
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
                    sessione, id_synth, "⟦musica.canzone_fase_unica_sintesi_dell⟧", stima_synth, inizio, scadenza, stato
                )
                tipo, corpo = await self._chiedi(
                    sessione, "GET", "/job", parametri={"id": id_synth, "result": "1"}, lettura=120
                )
                tempi_fasi = {"composizione": 0.0, "sintesi": time.monotonic() - inizio}
                return composto, _estrai_audio(corpo, tipo), tempi_fasi

            # Fase 1: il modello linguistico compone metadati e codici audio.
            id_lm = await self._avvia(sessione, "/lm", richiesta)
            await self._attendi(
                sessione, id_lm, "⟦musica.canzone_fase_1_di_2⟧", stima_lm + stima_synth, inizio, scadenza, stato
            )
            _, corpo = await self._chiedi(sessione, "GET", "/job", parametri={"id": id_lm, "result": "1"})
            try:
                composto = json.loads(corpo)[0]
                if not isinstance(composto, dict):
                    raise ValueError
            except (ValueError, IndexError, KeyError, TypeError):
                raise ErroreMusica("⟦musica.ace_server_ha_restituito_una⟧") from None
            if not composto.get("audio_codes"):
                raise ErroreMusica("⟦musica.ace_server_non_ha_prodotto⟧")

            fine_lm = time.monotonic()
            durata_lm = fine_lm - inizio
            # Se la composizione è andata più lenta o più veloce del previsto, la sintesi probabilmente
            # farà in parte lo stesso (CPU occupata da altro sì, modello letto dal disco a freddo no):
            # correzione smorzata con la radice. Prova: composizione 122 s su 54 stimati
            # (LM a freddo), sintesi 92 s: con la radice la stima è 95 s, senza sarebbe stata 142.
            if stima_lm > 0:
                stima_synth *= min(1.8, max(0.75, (durata_lm / stima_lm) ** 0.5))

            # Fase 2: sintesi dell'audio e codifica MP3 (lo stile, LoRA della DiT, resta quello chiesto)
            for chiave in ("adapter", "adapter_scale"):
                if chiave in richiesta:
                    composto[chiave] = richiesta[chiave]
            composto["output_format"] = "mp3"
            composto["mp3_bitrate"] = int(v.mp3_bitrate)
            id_synth = await self._avvia(sessione, "/synth", composto)
            await self._attendi(
                sessione, id_synth, "⟦musica.canzone_fase_2_di_2⟧", durata_lm + stima_synth, inizio, scadenza, stato
            )
            tipo, corpo = await self._chiedi(
                sessione, "GET", "/job", parametri={"id": id_synth, "result": "1"}, lettura=120
            )
            tempi_fasi = {"composizione": durata_lm, "sintesi": time.monotonic() - fine_lm}
            return composto, _estrai_audio(corpo, tipo), tempi_fasi

    async def _controlla_modelli(self, sessione, file_lm: str, file_dit: str):
        """Controlla su GET /props che ace-server abbia i file chiesti (li elenca all'avvio).

        Un nome sbagliato in una valvola altrimenti dà solo un job "failed", con il motivo nel log
        di ace-server. Se /props non risponde come previsto si prosegue e decide ace-server.
        """
        try:
            _, corpo = await self._chiedi(sessione, "GET", "/props")
            modelli = json.loads(corpo).get("models")
        except ErroreMusica as errore:
            if not errore.definitivo:
                raise  # ace-server non raggiungibile: inutile proseguire
            return
        except (ValueError, AttributeError):
            return
        if not isinstance(modelli, dict):
            return
        for chiave, file, cosa in (
            ("lm", file_lm, "⟦musica.il_modello_linguistico_valvole_lm⟧"),
            ("dit", file_dit, "⟦musica.il_modello_della_variante_scelta⟧"),
        ):
            presenti = modelli.get(chiave)
            if file and isinstance(presenti, list) and presenti and file not in presenti:
                raise ErroreMusica(
                    f"⟦musica.ace_server_non_ha_il|file=file|cosa=cosa|join=', '.join(str(nome) for nome in presenti)⟧"
                )

    async def _chiedi(self, sessione, metodo: str, percorso: str, parametri=None, dati=None, lettura=None):
        """Una richiesta HTTP ad ace-server: restituisce (Content-Type, corpo)."""
        base = self.valves.ace_server_url.strip().rstrip("/")
        opzioni = {}
        if lettura:
            opzioni["timeout"] = aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=lettura)
        try:
            async with sessione.request(metodo, base + percorso, params=parametri, json=dati, **opzioni) as risposta:
                corpo = await risposta.read()
                if risposta.status >= 400:
                    try:
                        dettaglio = str(json.loads(corpo).get("error") or "")
                    except Exception:
                        dettaglio = ""
                    dettaglio = dettaglio or corpo[:200].decode("utf-8", "replace").strip()
                    raise ErroreMusica(
                        f"⟦musica.ace_server_ha_rifiutato_la_2|percorso=percorso|risposta=risposta.status|dettaglio=dettaglio⟧"
                    )
                return risposta.headers.get("Content-Type", ""), corpo
        except ErroreMusica:
            raise
        except (aiohttp.ClientError, asyncio.TimeoutError, OSError, ValueError) as errore:
            raise ErroreMusica(
                f"⟦musica.non_riesco_a_raggiungere_ace|base=base|type=type(errore).__name__⟧",
                definitivo=False,
            ) from None

    async def _avvia(self, sessione, percorso: str, richiesta: dict) -> str:
        _, corpo = await self._chiedi(sessione, "POST", percorso, dati=richiesta)
        try:
            id_job = str(json.loads(corpo)["id"])
        except Exception:
            raise ErroreMusica(f"⟦musica.ace_server_non_ha_avviato|percorso=percorso⟧") from None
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
                        f"⟦musica.la_generazione_ha_superato_il_2|mmss=_mmss(scadenza - inizio)|fase=fase.split(': ')[-1]⟧"
                    )
                if adesso >= prossimo_stato:
                    trascorso = adesso - inizio
                    if stima <= 0:
                        nota = ""
                    elif trascorso <= stima:
                        nota = f"⟦musica.stima_totale|mmss=_mmss(stima)⟧"
                    else:
                        # Oltre la stima: CPU occupata da altro (chat, immagini) o variante più lenta del previsto.
                        nota = f"⟦musica.piu_lunga_della_stima_di|mmss=_mmss(stima)⟧"
                    await stato(f"⟦musica.min_trascorsi|fase=fase|mmss=_mmss(trascorso)|nota=nota⟧")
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
                        f"⟦musica.ace_server_ha_segnalato_un|fase=fase.split(', ')[-1]⟧"
                    )
                if condizione == "cancelled":
                    raise ErroreMusica("⟦musica.la_generazione_e_stata_annullata⟧")
                await asyncio.sleep(pausa)
        except (ErroreMusica, asyncio.CancelledError):
            # Tempo scaduto, errore o "Stop" nella chat: non lasciare il job a consumare CPU.
            await self._annulla(sessione, id_job)
            raise
