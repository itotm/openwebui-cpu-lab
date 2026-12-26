"""
title: 👤 Faces (PhotoMaker)
description: New images with the face of a person taken from 1–4 of their photos in the conversation (PhotoMaker on SDXL, sd-server via llama-swap). Progress and timings in the chat.
version: 0.3.2
"""

#
# Tool per Open WebUI (scritto sulla 0.13.4, chiamata degli strumenti "Native").
#
# PhotoMaker in stable-diffusion.cpp funziona solo come programma DGL, e sd-server accetta i
# programmi DGL solo da richieste locali. Per questo la voce img-photomaker di llama-swap non è un
# sd-server ma il «servizio volti» (servizio_volti.py nel container ai), che avvia il suo sd-server,
# ritaglia le foto sul volto, per la v2 calcola i dati del volto con InsightFace e compone il
# programma DGL. Questo tool parla solo con lui, attraverso llama-swap:
#   GET  /upstream/img-photomaker/photomaker/info        -> avvio (se serve) e versioni disponibili
#   POST /upstream/img-photomaker/photomaker/jobs        -> {"id": ...}
#   GET  /upstream/img-photomaker/photomaker/jobs/{id}   -> stato (progress come le immagini) e risultato
#   POST /upstream/img-photomaker/photomaker/jobs/{id}/cancel
# Il risultato (PNG) viene salvato nei file di Open WebUI e allegato al messaggio come le immagini
# generate dallo strumento di serie.
#
# La parola "img" dopo il soggetto ("a woman img") dice a PhotoMaker dove mettere il volto: il tool
# la aggiunge da solo se manca, usando il parametro subject.

import asyncio
import uuid
import base64
import io
import json
import re
import time
from urllib.parse import quote

import aiohttp
from pydantic import BaseModel, Field

_PREDEFINITO = "predefinito · decide l'amministratore"
_OPZIONI_VERSIONE = [
    _PREDEFINITO,
    "⭐ v2 · più somigliante (usa InsightFace per riconoscere il volto)",
    "v1 · senza InsightFace, somiglianza più vaga",
]
# style_strength di PhotoMaker: percentuale di passi disegnati SENZA il volto prima di inserirlo.
# Più è alta, più conta lo stile del prompt e meno la somiglianza.
_OPZIONI_IDENTITA = [
    _PREDEFINITO,
    "forte · 10, il volto conta più del prompt",
    "⭐ media · 20, equilibrio (valore di PhotoMaker)",
    "leggera · 35, più spazio allo stile",
    "minima · 50",
]
_OPZIONI_PASSI = [_PREDEFINITO, "⭐ 6 · RealVisXL Lightning, il più rapido", "8", "12 · più pulito, il doppio del tempo"]
_OPZIONI_CFG = [
    _PREDEFINITO,
    "1 · niente prompt negativo, il più rapido",
    "⭐ 1.5 · usa il prompt negativo, circa il doppio del tempo per passo",
    "2",
    "3 · rischio di colori bruciati con Lightning",
]
_OPZIONI_DIMENSIONE = [_PREDEFINITO, "512 · bozza, SDXL rende peggio", "⭐ 768", "1024 · nativa di SDXL, circa il doppio del tempo"]
_OPZIONI_RITAGLIO = [_PREDEFINITO, "⭐ sì · ritaglia ogni foto sul volto", "no · usa le foto intere"]

_VALORI_IDENTITA = {"forte": 10.0, "media": 20.0, "leggera": 35.0, "minima": 50.0}
_NEGATIVO = "(asymmetry, worst quality, low quality, illustration, 3d, 2d, painting, cartoons, sketch), open mouth, blurry, deformed, extra fingers, watermark, text"
_SOGGETTI = ("woman", "man", "girl", "boy", "person", "child", "lady", "guy", "kid", "baby")

_FASI = {
    "queued": "in coda",
    "waiting": "in attesa che finisca un altro lavoro",
    "preparing": "preparazione",
    "conditioning": "lettura del prompt e del volto",
    "sampling": "disegno",
    "vae_decode": "decodifica dell'immagine",
    "encoding": "salvataggio del PNG",
}
_TERMINALI = ("completed", "failed", "cancelled")
_BARRA = re.compile(r"\|[#=> .-]*\|\s*(\d+)/(\d+)")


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


class ErroreVisi(Exception):
    pass


def _durata(secondi: float) -> str:
    secondi = max(0, int(round(secondi)))
    return f"{secondi} s" if secondi < 60 else f"{secondi // 60}:{secondi % 60:02d}"


def _chiave_opzione(valore) -> str:
    testo = str(valore or "").replace("⭐", "").split("·")[0].strip()
    return "" if testo.lower().startswith("predefinit") else testo


def _valvola_utente(__user__, nome: str) -> str:
    valvole = (__user__ or {}).get("valves") if isinstance(__user__, dict) else None
    if isinstance(valvole, dict):
        return str(valvole.get(nome) or "")
    return str(getattr(valvole, nome, "") or "")


def _lista_url(valore) -> list:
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
    return [str(v).strip() for v in valore if isinstance(v, (str, int)) and str(v).strip()]


def _prompt_con_img(prompt: str, soggetto: str) -> str:
    """Il prompt con "img" subito dopo il soggetto: se c'è già lo si lascia, se c'è il soggetto si aggiunge
    dopo la sua prima occorrenza, altrimenti si mette davanti "a <soggetto> img, "."""
    testo = str(prompt or "").strip()
    if re.search(r"\bimg\b", testo):
        return testo
    parole = [str(soggetto or "").strip().lower()] if str(soggetto or "").strip() else []
    for parola in parole + list(_SOGGETTI):
        m = re.search(rf"\b{re.escape(parola)}\b", testo, flags=re.I)
        if m:
            return testo[: m.end()] + " img" + testo[m.end():]
    soggetto = (parole[0] if parole else "person").split()[-1]
    return f"a {soggetto} img, {testo}"


def _apri(dati: bytes):
    from PIL import Image, ImageOps

    immagine = ImageOps.exif_transpose(Image.open(io.BytesIO(dati)))
    return immagine.convert("RGB")


def _jpeg_b64(immagine, lato_max: int = 1536) -> str:
    from PIL import Image

    if max(immagine.size) > lato_max:
        immagine = immagine.copy()
        immagine.thumbnail((lato_max, lato_max), Image.LANCZOS)
    uscita = io.BytesIO()
    immagine.save(uscita, format="JPEG", quality=95)
    return base64.b64encode(uscita.getvalue()).decode("ascii")


class Tools:
    class Valves(BaseModel):
        llama_swap_url: str = Field(title="🔌 Indirizzo di llama-swap", default="http://ai-host:8080", description="Indirizzo di llama-swap come lo vede il container di Open WebUI (senza /v1).")
        llama_swap_api_key: str = Field(title="🔑 Chiave di llama-swap", default="", description="Chiave API di llama-swap. Vuoto = quella della connessione OpenAI di Open WebUI con lo stesso indirizzo.")
        voce: str = Field(title="🗂️ Voce di llama-swap", default="img-photomaker", description="Voce di llama-swap del servizio volti (servizio_volti.py).")
        versione: str = Field(title="🧬 Versione predefinita", default="v2", description="v2 (InsightFace) o v1, quando l'utente non sceglie.")
        identita: float = Field(title="🪪 Somiglianza predefinita", default=20.0, description="style_strength predefinito (10 = volto più fedele, 50 = più stile).")
        passi: int = Field(title="👣 Passi predefiniti", default=6, description="Passi predefiniti (RealVisXL Lightning: 6).")
        cfg: float = Field(title="🧭 CFG predefinito", default=1.5, description="CFG predefinito (1 = senza prompt negativo, il più rapido).")
        dimensione: int = Field(title="📏 Dimensione predefinita", default=768, description="Lato predefinito in pixel dell'immagine quadrata; con size si possono chiedere altre proporzioni.")
        negativo: str = Field(title="🚫 Prompt negativo", default=_NEGATIVO, description="Prompt negativo usato quando il CFG è sopra 1.")
        max_foto: int = Field(title="🔢 Foto del volto, massimo", default=4, description="Foto del volto usate al massimo (le altre vengono ignorate).")
        poll_interval: float = Field(title="🔁 Intervallo di controllo", default=1.0, description="Ogni quanti secondi chiedere lo stato del lavoro.")
        status_interval: float = Field(title="📣 Intervallo della riga di stato", default=5.0, description="Ogni quanti secondi aggiornare la riga di stato.")
        timeout: int = Field(title="⏳ Tempo massimo", default=3600, description="Tempo massimo in secondi per un'immagine (avvio compreso).")
        timeout_caricamento: int = Field(title="⏳ Tempo massimo di caricamento", default=900, description="Tempo massimo in secondi per l'avvio del servizio.")

    class UserValves(BaseModel):
        versione: str = Field(title="🧬 Versione", default=_PREDEFINITO, description="Versione di PhotoMaker (⭐ = consigliata).", json_schema_extra={"enum": _OPZIONI_VERSIONE})
        identita: str = Field(title="🪪 Somiglianza del volto", default=_PREDEFINITO, description="Quanto deve somigliare il volto rispetto allo stile chiesto.", json_schema_extra={"enum": _OPZIONI_IDENTITA})
        passi: str = Field(title="👣 Passi", default=_PREDEFINITO, description="Passi di disegno.", json_schema_extra={"enum": _OPZIONI_PASSI})
        cfg: str = Field(title="🧭 Forza del prompt (CFG)", default=_PREDEFINITO, description="Forza del prompt (CFG).", json_schema_extra={"enum": _OPZIONI_CFG})
        dimensione: str = Field(title="📏 Dimensione", default=_PREDEFINITO, description="Lato dell'immagine quadrata in pixel.", json_schema_extra={"enum": _OPZIONI_DIMENSIONE})
        ritaglio: str = Field(title="✂️ Ritaglio sul volto", default=_PREDEFINITO, description="Ritaglio delle foto sul volto prima di usarle.", json_schema_extra={"enum": _OPZIONI_RITAGLIO})

    def __init__(self):
        self.valves = self.Valves()

    async def generate_image_with_face(
        self,
        prompt: str,
        face_image_urls: list[str] = None,
        subject: str = "person",
        size: str = "",
        __request__=None,
        __user__=None,
        __event_emitter__=None,
        __chat_id__=None,
        __message_id__=None,
        __metadata__=None,
    ) -> str:
        """New photo-realistic image of a real person keeping their face, from 1-4 photos of them in the chat (PhotoMaker, a few minutes): new scene, outfit or style. For simple edits of one photo use edit_image. Call once per image.

        :param prompt: In English, the subject followed by "img", e.g. "a woman img as an astronaut, cinematic photo".
        :param face_image_urls: Photo urls of the same person from the chat; [] = the latest message with images.
        :param subject: woman, man, girl, boy or person.
        :param size: Optional WIDTHxHEIGHT, e.g. "832x1216".
        """
        v = self.valves
        inizio = time.monotonic()
        stato, mostra_file = self._emettitori(__event_emitter__)
        try:
            if not str(prompt or "").strip():
                raise ErroreVisi("manca la descrizione dell'immagine (prompt)")
            utente = self._utente(__user__)
            foto, nota_foto = await self._foto(_lista_url(face_image_urls), __request__, utente, __metadata__, __chat_id__, __message_id__, max(1, int(v.max_foto)))

            versione = _chiave_opzione(_valvola_utente(__user__, "versione")) or str(v.versione or "v2")
            versione = versione if versione in ("v1", "v2") else "v2"
            identita = _VALORI_IDENTITA.get(_chiave_opzione(_valvola_utente(__user__, "identita")), float(v.identita))
            passi = int(_numero(_chiave_opzione(_valvola_utente(__user__, "passi"))) or v.passi)
            cfg = float(_numero(_chiave_opzione(_valvola_utente(__user__, "cfg"))) or v.cfg)
            lato = int(_numero(_chiave_opzione(_valvola_utente(__user__, "dimensione"))) or v.dimensione)
            ritaglio = _chiave_opzione(_valvola_utente(__user__, "ritaglio")) != "no"
            m = re.match(r"^\s*(\d{3,4})\s*[x×*]\s*(\d{3,4})\s*$", str(size or ""))
            larghezza, altezza = (int(m.group(1)), int(m.group(2))) if m else (lato, lato)
            larghezza, altezza = max(256, larghezza // 64 * 64), max(256, altezza // 64 * 64)

            testo = _prompt_con_img(prompt, subject)
            corpo = {
                "versione": versione,
                "prompt": testo,
                "negative_prompt": str(v.negativo or ""),
                "images": [await asyncio.to_thread(_jpeg_b64, f) for f in foto],
                "width": larghezza,
                "height": altezza,
                "steps": max(1, passi),
                "cfg": max(1.0, cfg),
                "style_strength": max(0.0, min(100.0, identita)),
                "seed": -1,
                "ritaglio": ritaglio,
            }
            etichetta = f"PhotoMaker {versione}, {larghezza}×{altezza}, {len(foto)} fot{'o' if len(foto) == 1 else 'o'}"

            base, intestazioni = await self._llama_swap()
            radice = f"{base}/upstream/{quote(str(v.voce or 'img-photomaker'), safe='')}"
            scadenza = inizio + max(120, int(v.timeout))
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=120), headers=intestazioni) as sessione, _Segnaposto(sessione, base, radice, "/photomaker/jobs") as segnaposto:
                attesa = await segnaposto.turno(stato, etichetta)
                inizio += attesa
                scadenza += attesa
                info, caricamento = await self._carica(sessione, base, radice, stato, etichetta, segnaposto)
                if versione not in (info.get("versioni") or []):
                    if versione == "v2" and "v1" in (info.get("versioni") or []):
                        nota_foto = "; ".join(x for x in (nota_foto, "PhotoMaker v2 is not available on the server (InsightFace missing): v1 was used") if x)
                        corpo["versione"] = versione = "v1"
                    else:
                        raise ErroreVisi(f"PhotoMaker {versione} non è disponibile sul server ({info.get('insightface_errore') or 'file mancante'})")
                lavoro = await self._json(sessione, "POST", f"{radice}/photomaker/jobs", corpo)
                id_lavoro = str(lavoro.get("id") or "")
                if not id_lavoro:
                    raise ErroreVisi(f"il servizio volti non ha accettato il lavoro: {json.dumps(lavoro)[:200]}")
                note = [nota_foto] + list(lavoro.get("note") or [])
                finale, tempi_fasi, n_passi = await self._segui(sessione, radice, id_lavoro, etichetta, inizio, scadenza, stato)

            media = ((finale.get("result") or {}).get("media") or [])
            png = b""
            for voce_media in media:
                if str(voce_media.get("mime_type", "")).startswith("image/") and voce_media.get("b64_json"):
                    png = base64.b64decode(voce_media["b64_json"])
                    break
            if not png:
                raise ErroreVisi("sd-server ha finito ma non ha restituito l'immagine")

            immagini, files = await self._salva(__request__, utente, png, testo, larghezza, altezza, __chat_id__, __message_id__)
            await mostra_file(files)
            totale = time.monotonic() - inizio
            parti = ["servizio già avviato" if caricamento is None else f"avvio {_durata(caricamento)}"]
            if "sampling" in tempi_fasi and n_passi:
                parti.append(f"{n_passi} passi {_durata(tempi_fasi['sampling'])}")
            altro = sum(s for f, s in tempi_fasi.items() if f != "sampling")
            if altro >= 1:
                parti.append(f"altro {_durata(altro)}")
            await stato(f"Immagine con il volto pronta in {_durata(totale)} · {etichetta} · " + " · ".join(parti), finito=True)
            note = [n for n in note if n]
            return json.dumps(
                {
                    "status": "success",
                    "message": "The image is already visible in chat, with times in the status line above it. Reply briefly; do not create links or markdown images.",
                    "images": immagini,
                    "photomaker": versione,
                    "prompt_used": testo,
                    "size": f"{larghezza}x{altezza}",
                    "seed": lavoro.get("seed"),
                    **({"notes": "; ".join(note)} if note else {}),
                    "times_seconds": {"total": round(totale, 1), **{k: round(s, 1) for k, s in tempi_fasi.items()}},
                },
                ensure_ascii=False,
            )
        except ErroreVisi as errore:
            messaggio = str(errore)
        except asyncio.CancelledError:
            await stato(f"Immagine con il volto interrotta dopo {_durata(time.monotonic() - inizio)}", finito=True)
            raise
        except Exception as errore:
            messaggio = f"errore imprevisto ({type(errore).__name__}: {errore})"
        await stato(f"Immagine con il volto non generata: {messaggio}", finito=True)
        return json.dumps({"error": messaggio, "instructions": "Tell the user in their language; do not retry on your own."}, ensure_ascii=False)

    # ------------------------------------------------------------------
    @staticmethod
    def _emettitori(__event_emitter__):
        async def stato(descrizione: str, finito: bool = False):
            if __event_emitter__:
                try:
                    await __event_emitter__({"type": "status", "data": {"description": descrizione, "done": finito, "hidden": False}})
                except Exception:
                    pass

        async def mostra_file(files):
            if __event_emitter__:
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

    async def _llama_swap(self):
        base = re.sub(r"/v1$", "", str(self.valves.llama_swap_url or "").strip().rstrip("/"))
        chiave = str(self.valves.llama_swap_api_key or "").strip()
        if not chiave:
            try:
                from open_webui.models.config import Config

                valori = await Config.get_many("openai.api_base_urls", "openai.api_keys")
                for indirizzo, k in zip(valori.get("openai.api_base_urls") or [], valori.get("openai.api_keys") or []):
                    if re.sub(r"/v1$", "", str(indirizzo).strip().rstrip("/")) == base:
                        chiave = str(k or "")
            except Exception:
                pass
        return base, ({"Authorization": f"Bearer {chiave}"} if chiave else {})

    @staticmethod
    def _chat_salvata(chat_id) -> bool:
        try:
            from open_webui.utils.chat_id import is_saved_chat_id

            return is_saved_chat_id(chat_id)
        except Exception:
            return False

    async def _salva(self, request, utente, png: bytes, prompt: str, larghezza: int, altezza: int, chat_id, message_id):
        from open_webui.models.chats import Chats
        from open_webui.routers.images import upload_image

        _, immagine = await upload_image(request, png, "image/png", {"model": "photomaker", "prompt": prompt, "size": f"{larghezza}x{altezza}"}, utente)
        files = [{"type": "image", **immagine}]
        if self._chat_salvata(chat_id) and message_id:
            nel_db = await Chats.add_message_files_by_id_and_message_id(chat_id, message_id, files)
            if nel_db is not None:
                files = nel_db
        return [immagine], files

    async def _immagine_da_url(self, request, utente, metadata, url: str):
        from open_webui.routers.images import load_url_image

        scritto_male = re.search(r"api/v1/files/([A-Za-z0-9_-]+)", url)
        if scritto_male and not url.startswith(("http://", "https://", "data:", "/api/v1/files/")):
            url = f"/api/v1/files/{scritto_male.group(1)}/content"
        risolto = await load_url_image(url, utente)
        if not isinstance(risolto, str) or not risolto.startswith("data:") or "," not in risolto:
            raise ValueError("nessuna immagine")
        return await asyncio.to_thread(_apri, base64.b64decode(risolto.split(",", 1)[1]))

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
                    return [[u for u in gruppo if u] for gruppo in get_images_from_messages(messaggi)]
        except Exception:
            pass
        return []

    async def _foto(self, urls, request, utente, metadata, chat_id, message_id, massimo: int):
        foto, note = [], []
        for url in urls:
            try:
                foto.append(await self._immagine_da_url(request, utente, metadata, url))
            except Exception:
                pass
        if urls and 0 < len(foto) < len(urls):
            note.append(f"{len(urls) - len(foto)} of the {len(urls)} photos could not be read")
        if not foto:
            for gruppo in await self._immagini_della_conversazione(chat_id, message_id, metadata):
                for url in gruppo:
                    try:
                        foto.append(await self._immagine_da_url(request, utente, metadata, str(url)))
                    except Exception:
                        pass
                if foto:
                    break
            if foto and urls:
                note.append("the given photo URLs could not be read: the photos of the most recent message with images were used")
        if not foto:
            raise ErroreVisi("in questa conversazione non trovo foto della persona: allegane da 1 a 4 con il volto ben visibile")
        if len(foto) > massimo:
            note.append(f"only the first {massimo} of {len(foto)} photos were used")
            foto = foto[:massimo]
        return foto, "; ".join(note)

    async def _json(self, sessione, metodo: str, url: str, corpo=None, lettura=None):
        opzioni = {"timeout": aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=lettura)} if lettura else {}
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
                        dettaglio = "chiave API rifiutata (llama_swap_api_key nelle Valves)"
                    raise ErroreVisi(f"HTTP {risposta.status}: {dettaglio}")
                return json.loads(testo) if testo.strip() else {}
        except aiohttp.ClientError as errore:
            raise ErroreVisi(f"llama-swap non raggiungibile ({type(errore).__name__})") from None
        except asyncio.TimeoutError:
            raise ErroreVisi("llama-swap non ha risposto in tempo") from None

    async def _carica(self, sessione, base, radice, stato, etichetta, segnaposto=None):
        avvio = time.monotonic()
        richiesta = asyncio.ensure_future(self._json(sessione, "GET", f"{radice}/photomaker/info", lettura=max(60, int(self.valves.timeout_caricamento))))
        done, _ = await asyncio.wait({richiesta}, timeout=1.5)
        if richiesta in done:
            return richiesta.result(), None
        try:
            while True:
                if segnaposto is not None and await segnaposto.in_coda():
                    await stato(f"Volto ({etichetta}) · in coda, aspetto che finisca un'altra generazione · {_durata(time.monotonic() - avvio)}")
                else:
                    await stato(f"Volto ({etichetta}) · avvio del servizio volti · {_durata(time.monotonic() - avvio)}")
                done, _ = await asyncio.wait({richiesta}, timeout=max(1.0, float(self.valves.status_interval) / 2))
                if richiesta in done:
                    return richiesta.result(), time.monotonic() - avvio
        except asyncio.CancelledError:
            richiesta.cancel()
            raise

    async def _segui(self, sessione, radice, id_lavoro, etichetta, inizio, scadenza, stato):
        v = self.valves
        fasi, fase_attuale, inizio_fase = {}, None, 0.0
        passi_totali, ultimo, prossimo, errori = 0, "", 0.0, 0
        try:
            while True:
                if time.monotonic() >= scadenza:
                    raise ErroreVisi(f"tempo massimo di {_durata(scadenza - inizio)} superato, lavoro annullato")
                try:
                    lavoro = await self._json(sessione, "GET", f"{radice}/photomaker/jobs/{id_lavoro}")
                    errori = 0
                except ErroreVisi as errore:
                    if "HTTP 404" in str(errore):
                        raise ErroreVisi("il servizio volti è stato chiuso a metà lavoro: llama-swap l'ha scaricato (a mano o con un riavvio)") from None
                    errori += 1
                    if errori >= 5:
                        raise
                    await asyncio.sleep(1)
                    continue
                condizione = str(lavoro.get("status") or "")
                p = lavoro.get("progress") or {}
                fase = str(p.get("stage") or condizione or "")
                trascorso = int(p.get("elapsed_ms") or 0) / 1000.0
                inizio_questa = trascorso - int(p.get("stage_elapsed_ms") or 0) / 1000.0
                if fase and fase != fase_attuale:
                    if fase_attuale is not None:
                        fasi[fase_attuale] = fasi.get(fase_attuale, 0.0) + max(0.0, inizio_questa - inizio_fase)
                    fase_attuale, inizio_fase = fase, inizio_questa
                if fase == "sampling" and p.get("total"):
                    passi_totali = max(passi_totali, int(p["total"]))
                if condizione in _TERMINALI:
                    if fase_attuale is not None and condizione == "completed":
                        fasi[fase_attuale] = fasi.get(fase_attuale, 0.0) + max(0.0, trascorso - inizio_fase)
                    if condizione == "failed":
                        e = lavoro.get("error") or {}
                        raise ErroreVisi(f"sd-server: {e.get('message') if isinstance(e, dict) else e}")
                    if condizione == "cancelled":
                        raise ErroreVisi("il lavoro è stato annullato")
                    return lavoro, {k: s for k, s in fasi.items() if k not in ("queued", "waiting")}, passi_totali
                descrizione = _FASI.get(fase, fase or "in corso")
                if fase == "sampling" and p.get("total"):
                    descrizione += f" · passo {min(int(p.get('completed') or 0) + 1, int(p['total']))} di {p['total']}"
                adesso = time.monotonic()
                if descrizione != ultimo or adesso >= prossimo:
                    await stato(f"Volto ({etichetta}) · {descrizione} · {_durata(adesso - inizio)}")
                    ultimo, prossimo = descrizione, adesso + max(2.0, float(v.status_interval))
                await asyncio.sleep(max(0.3, float(v.poll_interval)))
        except (ErroreVisi, asyncio.CancelledError):
            try:
                await asyncio.shield(self._json(sessione, "POST", f"{radice}/photomaker/jobs/{id_lavoro}/cancel", {}, lettura=5))
            except Exception:
                pass
            raise


def _numero(valore) -> float:
    m = re.search(r"\d+(?:[.,]\d+)?", str(valore if valore is not None else ""))
    return float(m.group(0).replace(",", ".")) if m else 0.0
