"""
title: 🌐 Web
description: Searches the web through a private SearXNG and reads web pages (main text of HTML pages and PDFs), with compact results sized for small context windows.
version: 0.1.0
"""

# Tool per Open WebUI (scritto sulla 0.13.5, chiamata degli strumenti "Native").
#
# Due metodi, con docstring corte in inglese perché lo schema va nel prompt di ogni chat (contesto da 16k): i due
# schemi insieme sono circa 190 token (count e max_chars senza descrizione: il nome basta).
#   search_web(query, count)   -> risultati numerati (titolo, URL, estratto accorciato) da SearXNG in JSON
#   fetch_url(url, max_chars)  -> testo principale di una pagina HTML o di un PDF, con titolo e URL, troncato
#
# SearXNG è il container `searxng` sulla rete Docker `ai` (10.0.0.40:8080, config in ~/.local/share/ai/searxng).
#
# I nomi sono quelli degli strumenti di serie di Open WebUI (tools/builtin.py): gli strumenti installati hanno la
# precedenza su quelli di serie con lo stesso nome, quindi se un giorno si accende anche la ricerca web di serie
# il modello vede una sola coppia search_web/fetch_url, questa.
#
# Citazioni (utils/middleware.py della 0.13.5):
#   - fetch_url è in CITATION_TOOL_NAMES: Open WebUI crea da solo la fonte (URL + primi 500 caratteri) e aggiunge
#     al risultato il suo modello RAG con il tag <source id="n"> (circa 170 token in più per chiamata). Qui quindi
#     NON si emette nessuna fonte per fetch_url, altrimenti comparirebbe due volte. Gli errori si restituiscono come
#     JSON {"error": ...}: così Open WebUI non crea la fonte e segna la chiamata come fallita.
#   - search_web non è in quell'elenco: le fonti (una per risultato) le emette lo strumento con l'evento "source".
#     I numeri [n] vengono dalla stessa tabella di Open WebUI (__metadata__["citation_source_ids"], chiave = URL),
#     così sono quelli che il modello legge nel risultato, quelli dei chip sotto la risposta e, se poi il modello
#     legge la stessa pagina con fetch_url, anche il numero della sua fonte.
#
# Sicurezza: fetch_url legge solo indirizzi pubblici (valvola allow_private_urls): niente localhost, reti
# private, tailnet (100.64.0.0/10) o rete Docker, controllati a ogni redirect e anche al momento della
# connessione (resolver che scarta gli indirizzi non pubblici, contro il DNS rebinding).
#
# Nota sull'intestazione: la riga "requirements" manca di proposito (aiohttp, pydantic, beautifulsoup4, lxml e
# pypdf sono già nell'immagine di Open WebUI 0.13.5; trafilatura e readability no).

import asyncio
import io
import ipaddress
import json
import re
import socket
from urllib.parse import urljoin, urlparse

import aiohttp
from aiohttp.abc import AbstractResolver
from pydantic import BaseModel, Field

_UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
_INTESTAZIONI = {
    "User-Agent": _UA,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,application/pdf;q=0.9,text/plain;q=0.8,*/*;q=0.5",
    "Accept-Language": "it-IT,it;q=0.9,en;q=0.8",
    # brotli non è detto che ci sia: solo le codifiche che aiohttp sa sempre decomprimere
    "Accept-Encoding": "gzip, deflate",
}
_MAX_REDIRECT = 5

# Elementi che non sono mai testo da leggere
_DA_TOGLIERE = [
    "script", "style", "noscript", "template", "svg", "canvas", "iframe", "object", "embed", "form", "button",
    "input", "select", "textarea", "nav", "aside", "dialog", "video", "audio", "map", "footer",
]  # fmt: skip
_RUOLI_DA_TOGLIERE = {"navigation", "banner", "contentinfo", "complementary", "search", "dialog", "alertdialog", "menu", "menubar"}
# Classi e id tipici di banner, menu, condivisioni, commenti...: tolti solo se il blocco è piccolo rispetto alla pagina
_RUMORE = re.compile(
    r"(^|[-_\s])(cookies?|consent|gdpr|banner|newsletter|subscribe|share|sharing|social|related|recommended|promo|"
    r"advert|ads?|adv|sponsor(ed)?|popup|modal|overlay|breadcrumbs?|sidebar|comments?|disqus|menu|navbar|nav|"
    r"skip|paywall|signup|login|toolbar|widget)([-_\s]|$)",
    re.I,
)
_BLOCCHI = [
    "p", "div", "section", "article", "main", "header", "blockquote", "pre", "table", "tr", "ul", "ol", "dl",
    "dt", "dd", "figure", "figcaption", "address", "details", "summary", "hr",
]  # fmt: skip
# "Read more" & co. in coda agli estratti dei motori
_CODA_ESTRATTO = re.compile(
    r"\s*(?:…|\.\.\.)?\s*(?:read more|leggi (?:di più|tutto|altro)|continua a leggere|mehr lesen|en savoir plus)\.?\s*$",
    re.I,
)
# Rimandi alle note di Wikipedia & co.: [1], [12], [N 1], [nota 3], [a], [citation needed], [senza fonte]
_NOTE = re.compile(r"\[(?:(?:[a-z] ?)?\d{1,3}|[a-z]|nota \d{1,3}|note \d{1,3}|citation needed|senza fonte|chiarimento necessario)\]", re.I)
# Righe dei link di modifica delle sezioni di Wikipedia: "[modifica | modifica wikitesto]", "[edit]"
_MODIFICA = re.compile(r"^\[\s*(?:modifica|edit|bearbeiten|modifier)(?:\s*\|[^\]]*)?\]$", re.I)


class ErroreWeb(Exception):
    pass


def _spazi(testo) -> str:
    return re.sub(r"\s+", " ", str(testo or "")).strip()


def _accorcia(testo: str, massimo: int) -> str:
    """Taglia a 'massimo' caratteri su un confine di parola, con '…'."""
    testo = _spazi(testo)
    if massimo <= 0 or len(testo) <= massimo:
        return testo
    taglio = testo[:massimo]
    spazio = taglio.rfind(" ")
    if spazio > massimo * 0.6:
        taglio = taglio[:spazio]
    return taglio.rstrip(" ,;:.-–—") + "…"


def _intero(valore, predefinito: int) -> int:
    try:
        return int(float(valore))
    except (TypeError, ValueError):
        return predefinito


def _ip_pubblico(indirizzo: str) -> bool:
    try:
        ip = ipaddress.ip_address(indirizzo.split("%", 1)[0])
    except ValueError:
        return False
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    return ip.is_global and not ip.is_multicast


class _ResolverPubblico(AbstractResolver):
    """Resolver che rifiuta i nomi che puntano a indirizzi non pubblici (anche se cambiano fra controllo e connessione)."""

    def __init__(self):
        self._base = aiohttp.ThreadedResolver()

    async def resolve(self, host, port=0, family=socket.AF_INET):
        voci = await self._base.resolve(host, port, family)
        for voce in voci:
            if not _ip_pubblico(str(voce.get("host", ""))):
                raise OSError(f"{host} points to a non-public address")
        return voci

    async def close(self):
        await self._base.close()


def _numeri_citazione(metadata, chiavi: list) -> list:
    """Numeri [n] delle fonti, dalla tabella di Open WebUI se c'è (stessa logica di get_citation_ids), altrimenti 1..n."""
    if not isinstance(metadata, dict):
        return list(range(1, len(chiavi) + 1))
    tabella = metadata.setdefault("citation_source_ids", {})
    if not isinstance(tabella, dict):
        return list(range(1, len(chiavi) + 1))
    numeri = []
    for chiave in chiavi:
        if chiave not in tabella:
            tabella[chiave] = max([n for n in tabella.values() if isinstance(n, int)], default=0) + 1
        numeri.append(tabella[chiave])
    return numeri


def _testo_da_html(dati: bytes, charset: str = ""):
    """(titolo, testo) della parte principale di una pagina HTML, con BeautifulSoup + lxml."""
    try:
        from bs4 import BeautifulSoup, Comment
    except ImportError:  # ripiego senza BeautifulSoup: solo regex
        html = dati.decode(charset or "utf-8", "replace")
        titolo = re.search(r"<title[^>]*>(.*?)</title>", html, re.I | re.S)
        html = re.sub(r"(?is)<(script|style|noscript|svg|nav|footer|aside|form)\b.*?</\1>", " ", html)
        html = re.sub(r"(?i)<(br|/p|/div|/h\d|/li|/tr)[^>]*>", "\n", html)
        testo = re.sub(r"<[^>]+>", " ", html)
        return _spazi(titolo.group(1)) if titolo else "", testo

    zuppa = BeautifulSoup(dati, "lxml", from_encoding=charset or None)

    titolo = ""
    og = zuppa.find("meta", attrs={"property": "og:title"})
    if og and og.get("content"):
        titolo = og["content"]
    elif zuppa.title and zuppa.title.string:
        titolo = zuppa.title.string
    elif zuppa.find("h1"):
        titolo = zuppa.find("h1").get_text(" ")
    titolo = _accorcia(titolo, 160)

    corpo = zuppa.body or zuppa
    for commento in corpo.find_all(string=lambda s: isinstance(s, Comment)):
        commento.extract()
    for tag in corpo.find_all(_DA_TOGLIERE):
        tag.decompose()
    for tag in corpo.find_all(True):
        if getattr(tag, "decomposed", False) or tag.attrs is None:
            continue
        ruolo = str(tag.get("role") or "").lower()
        if ruolo in _RUOLI_DA_TOGLIERE or tag.get("aria-hidden") == "true" or tag.has_attr("hidden"):
            tag.decompose()
    # l'intestazione del sito sì, quella dell'articolo (titolo, autore, data) no
    for tag in corpo.find_all("header"):
        if not getattr(tag, "decomposed", False) and not tag.find_parent(["article", "main"]):
            tag.decompose()

    totale = len(corpo.get_text(" ", strip=True)) or 1
    for tag in corpo.find_all(["div", "section", "ul", "ol", "table", "figure", "span", "p", "li", "aside"]):
        if getattr(tag, "decomposed", False) or tag.attrs is None:
            continue
        nomi = " ".join(tag.get("class") or []) + " " + str(tag.get("id") or "")
        if nomi.strip() and _RUMORE.search(nomi) and len(tag.get_text(" ", strip=True)) < totale * 0.2:
            tag.decompose()

    # La parte principale: l'unico <article>, altrimenti <main>, altrimenti tutta la pagina
    radice = corpo
    articoli = corpo.find_all("article")
    candidati = ([articoli[0]] if len(articoli) == 1 else []) + [corpo.find("main"), corpo.find(attrs={"role": "main"})]
    totale = len(corpo.get_text(" ", strip=True)) or 1
    for candidato in candidati:
        if candidato is None:
            continue
        lunghezza = len(candidato.get_text(" ", strip=True))
        if lunghezza >= 400 and lunghezza >= totale * 0.25:
            radice = candidato
            break

    # Struttura minima in testo: titoli con #, elenchi con -, celle separate da |
    for br in radice.find_all("br"):
        br.replace_with("\n")
    for h in radice.find_all(re.compile(r"^h[1-6]$")):
        h.insert_before("\n\n" + "#" * int(h.name[1]) + " ")
        h.insert_after("\n\n")
    for li in radice.find_all("li"):
        li.insert_before("\n- ")
        li.insert_after("\n")
    for cella in radice.find_all(["td", "th"]):
        cella.insert_after(" | ")
    for blocco in radice.find_all(_BLOCCHI):
        blocco.insert_before("\n")
        blocco.insert_after("\n")
    return titolo, radice.get_text()


def _pulisci_testo(testo: str) -> str:
    """Spazi compattati, al massimo una riga vuota di fila, niente righe ripetute di seguito o fatte solo di segni,
    niente rimandi alle note ("[12]", che il modello scambierebbe per citazioni) n\u00e9 link "[modifica]" di Wikipedia."""
    testo = _NOTE.sub("", str(testo or "")).replace("\u00b6", "")
    righe, precedente = [], None
    for riga in testo.splitlines():
        riga = re.sub(r"[ \t\u00a0\u200b]+", " ", riga).strip().rstrip("|").strip()
        if _MODIFICA.match(riga):
            continue
        if riga in ("-", "#", "##", "###", "|", "•"):
            riga = ""
        if riga and riga == precedente:
            continue
        if not riga and (not righe or righe[-1] == ""):
            continue
        righe.append(riga)
        precedente = riga or precedente
    return "\n".join(righe).strip()


def _testo_da_pdf(dati: bytes, limite: int):
    """(titolo, testo, pagine totali, pagine lette) con pypdf; si ferma quando il testo basta."""
    from pypdf import PdfReader

    lettore = PdfReader(io.BytesIO(dati))
    if lettore.is_encrypted:
        try:
            lettore.decrypt("")
        except Exception:
            raise ErroreWeb("the PDF is encrypted") from None
    titolo = ""
    try:
        titolo = str((lettore.metadata or {}).get("/Title") or "")
    except Exception:
        pass
    pagine = len(lettore.pages)
    parti, lunghezza, lette = [], 0, 0
    for pagina in lettore.pages:
        lette += 1
        try:
            parti.append(pagina.extract_text() or "")
        except Exception:
            parti.append("")
        lunghezza += len(parti[-1])
        if lunghezza > limite + 2000:
            break
    return _accorcia(titolo, 160), "\n\n".join(parti), pagine, lette


def _tronca(testo: str, massimo: int):
    """(testo, troncato?) tagliato a 'massimo' caratteri, possibilmente a fine paragrafo o frase."""
    if len(testo) <= massimo:
        return testo, False
    taglio = testo[:massimo]
    for separatore in ("\n\n", "\n", ". "):
        posizione = taglio.rfind(separatore)
        if posizione > massimo * 0.85:
            taglio = taglio[: posizione + (1 if separatore == ". " else 0)]
            break
    return taglio.rstrip(), True


class Tools:
    class Valves(BaseModel):
        searxng_url: str = Field(title="🔎 Indirizzo di SearXNG",
            default="http://10.0.0.40:8080",
            description="Indirizzo base dell'istanza SearXNG (con il formato json attivo in settings.yml).",
        )
        max_results: int = Field(title="🔢 Risultati, massimo",
            default=8,
            description="Numero massimo di risultati che il modello può chiedere a search_web (ogni risultato costa circa 100 token).",
        )
        snippet_chars: int = Field(title="✂️ Lunghezza degli estratti",
            default=220,
            description="Caratteri al massimo per l'estratto di ogni risultato (0 = come arriva da SearXNG).",
        )
        language: str = Field(title="🗣️ Lingua dei risultati",
            default="auto",
            description="Lingua chiesta a SearXNG: 'auto' (dedotta dalla domanda), oppure es. 'it', 'en', 'it-IT', 'all'.",
        )
        fetch_max_chars: int = Field(title="📄 Caratteri di una pagina, massimo",
            default=12000,
            description="Tetto a max_chars di fetch_url, qualunque cosa chieda il modello (circa 3,5 caratteri per token).",
        )
        max_download_mb: int = Field(title="📦 Download massimo (MB)",
            default=10,
            description="Oltre questa dimensione una pagina o un PDF si legge solo in parte.",
        )
        timeout: int = Field(title="⏳ Tempo massimo (s)",
            default=20,
            description="Tempo massimo in secondi per una ricerca o per scaricare una pagina.",
        )
        allow_private_urls: bool = Field(title="🔓 Indirizzi privati",
            default=False,
            description="Permette a fetch_url di leggere localhost, reti private, tailnet e rete Docker. Lasciare spento: una pagina letta potrebbe far chiamare al modello servizi interni.",
        )

    def __init__(self):
        self.valves = self.Valves()

    # ------------------------------------------------------------------
    # Metodi esposti al modello della chat
    # ------------------------------------------------------------------
    async def search_web(self, query: str, count: int = 5, __event_emitter__=None, __metadata__=None) -> str:
        """Search the web; returns numbered results (title, URL, snippet).

        :param query: Search terms, in the user's language.
        """
        v = self.valves
        stato = self._stato(__event_emitter__)
        domanda = _spazi(query)
        try:
            if not domanda:
                raise ErroreWeb("empty query")
            quanti = max(1, min(_intero(count, 5) or 5, max(1, int(v.max_results))))
            await stato(f"Searching: {_accorcia(domanda, 80)}")

            parametri = {"q": domanda, "format": "json", "pageno": "1", "categories": "general"}
            if str(v.language or "").strip():
                parametri["language"] = str(v.language).strip()
            dati = await self._searxng(parametri)

            voci, visti = [], set()
            # il riquadro (di solito Wikipedia) per primo: è il riassunto più affidabile
            for riquadro in (dati.get("infoboxes") or [])[:1]:
                url = str(riquadro.get("id") or "")
                if not url.startswith("http"):
                    url = next((str(u.get("url")) for u in riquadro.get("urls") or [] if str(u.get("url", "")).startswith("http")), "")
                testo = _spazi(riquadro.get("content"))
                if url and testo:
                    titolo = _spazi(riquadro.get("infobox")) or url
                    voci.append((titolo, url, _accorcia(testo, int(v.snippet_chars * 1.5)), ""))
                    visti.add(url.rstrip("/"))
            for risultato in dati.get("results") or []:
                if len(voci) >= quanti:
                    break
                url = str(risultato.get("url") or "")
                if not url.startswith(("http://", "https://")) or url.split("#")[0].rstrip("/") in visti:
                    continue
                visti.add(url.split("#")[0].rstrip("/"))
                estratto = _CODA_ESTRATTO.sub("", _spazi(risultato.get("content")))
                data = str(risultato.get("publishedDate") or "")[:10]
                voci.append(
                    (_accorcia(risultato.get("title") or url, 120), url[:300], _accorcia(estratto, int(v.snippet_chars)), data)
                )
            voci = voci[:quanti]

            if not voci:
                guasti = ", ".join(f"{m[0]}: {m[1]}" for m in (dati.get("unresponsive_engines") or [])[:4] if len(m) > 1)
                await stato(f"No results: {_accorcia(domanda, 80)}", True)
                return f'No results for "{domanda}".' + (f" (Engines failing: {guasti})" if guasti else "")

            numeri = _numeri_citazione(__metadata__, [voce[1] for voce in voci])
            righe = [f'Results for "{domanda}" (cite as [n]):']
            for numero, (titolo, url, estratto, data) in zip(numeri, voci):
                righe.append(f"\n[{numero}] {titolo}" + (f" ({data})" if data else "") + f"\n{url}" + (f"\n{estratto}" if estratto else ""))
            await self._fonti(__event_emitter__, voci, numeri)
            await stato(f"Searched: {_accorcia(domanda, 80)} · {len(voci)} results", True)
            return "\n".join(righe)

        except ErroreWeb as errore:
            messaggio = str(errore)
        except asyncio.CancelledError:
            raise
        except Exception as errore:  # imprevisto: al modello una riga, non un traceback
            messaggio = f"unexpected error ({type(errore).__name__}: {_accorcia(str(errore), 160)})"
        await stato(f"Search failed: {messaggio}", True)
        return json.dumps({"error": f"search failed: {messaggio}"}, ensure_ascii=False)

    async def fetch_url(self, url: str, max_chars: int = 6000, __event_emitter__=None) -> str:
        """Read a web page or PDF; returns its main text.

        :param url: Full http(s) URL.
        """
        v = self.valves
        stato = self._stato(__event_emitter__)
        dominio = ""
        try:
            indirizzo = str(url or "").strip().strip("<>\"' ")
            if not indirizzo:
                raise ErroreWeb("empty URL")
            if not re.match(r"^[a-z][a-z0-9+.-]*://", indirizzo, re.I):
                indirizzo = "https://" + indirizzo
            parti = urlparse(indirizzo)
            if parti.scheme.lower() not in ("http", "https") or not parti.hostname:
                raise ErroreWeb("only http(s) URLs can be read")
            dominio = parti.hostname
            limite = _intero(max_chars, 6000)
            limite = 6000 if limite <= 0 else limite
            limite = max(500, min(limite, max(500, int(v.fetch_max_chars))))
            await stato(f"Reading: {dominio}")

            finale, tipo, charset, dati, scaricato_in_parte = await self._scarica(indirizzo)
            dominio = urlparse(finale).hostname or dominio
            nota_pdf = ""
            if tipo == "application/pdf" or dati[:5] == b"%PDF-":
                titolo, testo, pagine, lette = await asyncio.wait_for(
                    asyncio.to_thread(_testo_da_pdf, dati, limite), timeout=max(10, int(v.timeout))
                )
                titolo = titolo or urlparse(finale).path.rstrip("/").rsplit("/", 1)[-1]
                nota_pdf = f"PDF, {pagine} pages"
                if lette < pagine:
                    nota_pdf += f", read up to page {lette}"
            elif "html" in tipo or (not tipo and b"<html" in dati[:4096].lower()):
                titolo, testo = await asyncio.to_thread(_testo_da_html, dati, charset)
            elif tipo.startswith("text/") or tipo.endswith(("json", "xml", "javascript")):
                titolo, testo = "", dati.decode(charset or "utf-8", "replace")
            else:
                raise ErroreWeb(f"unsupported content type: {tipo or 'unknown'}")

            testo = _pulisci_testo(testo)
            if not testo:
                raise ErroreWeb(
                    "no text layer in this PDF (scanned?)" if nota_pdf else "no readable text (the page may need JavaScript)"
                )
            totale = len(testo)
            testo, troncato = _tronca(testo, limite)

            righe = [f"Title: {titolo or dominio}" + (f" ({nota_pdf})" if nota_pdf else ""), f"URL: {finale}", "", testo]
            if troncato or scaricato_in_parte:
                quanto = f"{len(testo)} of {totale}" if not (scaricato_in_parte or (nota_pdf and lette < pagine)) else f"first {len(testo)}"
                righe.append(f"\n[Truncated: {quanto} chars shown.]")
            await stato(f"Read: {dominio} · {len(testo):,} chars" + (" (truncated)" if troncato else ""), True)
            return "\n".join(righe)

        except ErroreWeb as errore:
            messaggio = str(errore)
        except asyncio.TimeoutError:
            messaggio = f"timed out after {int(v.timeout)} s"
        except asyncio.CancelledError:
            raise
        except aiohttp.ClientError as errore:
            messaggio = f"connection failed ({type(errore).__name__}: {_accorcia(str(errore), 160)})"
        except Exception as errore:
            messaggio = f"unexpected error ({type(errore).__name__}: {_accorcia(str(errore), 160)})"
        await stato(f"Could not read {dominio or 'the page'}: {messaggio}", True)
        return json.dumps({"error": f"could not read {dominio or url}: {messaggio}"}, ensure_ascii=False)

    # ------------------------------------------------------------------
    # Interni
    # ------------------------------------------------------------------
    @staticmethod
    def _stato(__event_emitter__):
        async def stato(descrizione: str, finito: bool = False):
            if not __event_emitter__:
                return
            try:
                await __event_emitter__({"type": "status", "data": {"description": descrizione, "done": finito, "hidden": False}})
            except Exception:
                pass  # uno stato non consegnato non deve fermare lo strumento

        return stato

    @staticmethod
    async def _fonti(__event_emitter__, voci: list, numeri: list):
        """Un evento "source" con un documento per risultato: chip cliccabili sotto la risposta, numerati come nel testo."""
        if not __event_emitter__ or not voci:
            return
        fonte = {
            "source": {"id": "search_web", "name": "search_web", "type": "web_search"},
            "document": [estratto or titolo for titolo, _, estratto, _ in voci],
            "metadata": [{"source": url, "name": titolo, "title": titolo, "url": url} for titolo, url, _, _ in voci],
            "citation_ids": list(numeri),
        }
        try:
            await __event_emitter__({"type": "source", "data": fonte})
        except Exception:
            pass

    async def _searxng(self, parametri: dict) -> dict:
        base = str(self.valves.searxng_url or "").rstrip("/")
        if not base:
            raise ErroreWeb("SearXNG URL not set (valve searxng_url)")
        tempi = aiohttp.ClientTimeout(total=max(5, int(self.valves.timeout)))
        try:
            async with aiohttp.ClientSession(timeout=tempi) as sessione:
                async with sessione.get(f"{base}/search", params=parametri, headers={"Accept": "application/json"}) as risposta:
                    if risposta.status == 403:
                        raise ErroreWeb("SearXNG refused the request (HTTP 403: is 'json' in search.formats?)")
                    if risposta.status >= 400:
                        raise ErroreWeb(f"SearXNG answered HTTP {risposta.status}")
                    return await risposta.json(content_type=None)
        except aiohttp.ClientError as errore:
            raise ErroreWeb(f"SearXNG unreachable at {base} ({type(errore).__name__})") from None
        except asyncio.TimeoutError:
            raise ErroreWeb(f"SearXNG did not answer within {int(self.valves.timeout)} s") from None
        except ValueError:
            raise ErroreWeb("SearXNG returned invalid JSON") from None

    async def _controlla_host(self, host: str):
        """Errore se l'host è (o punta a) un indirizzo non pubblico, salvo valvola allow_private_urls."""
        if self.valves.allow_private_urls:
            return
        nome = host.strip("[]").lower()
        if nome == "localhost" or nome.endswith((".localhost", ".local", ".internal", ".lan", ".home.arpa")):
            raise ErroreWeb(f"{host} is a local address")
        try:
            ipaddress.ip_address(nome)
            indirizzi = [nome]
        except ValueError:
            try:
                voci = await asyncio.get_running_loop().getaddrinfo(nome, None, type=socket.SOCK_STREAM)
            except socket.gaierror:
                raise ErroreWeb(f"host not found: {host}") from None
            indirizzi = [voce[4][0] for voce in voci]
        if not indirizzi or not all(_ip_pubblico(ind) for ind in indirizzi):
            raise ErroreWeb(f"{host} is not a public address")

    async def _scarica(self, indirizzo: str):
        """(URL finale, content-type, charset, byte, scaricato in parte?) seguendo i redirect a mano e controllandoli."""
        v = self.valves
        massimo = max(1, int(v.max_download_mb)) * 1024 * 1024
        tempi = aiohttp.ClientTimeout(total=max(5, int(v.timeout)), sock_connect=10)
        connettore = aiohttp.TCPConnector(resolver=None if v.allow_private_urls else _ResolverPubblico(), limit=4)
        async with aiohttp.ClientSession(timeout=tempi, connector=connettore, headers=_INTESTAZIONI) as sessione:
            for _ in range(_MAX_REDIRECT + 1):
                parti = urlparse(indirizzo)
                if parti.scheme.lower() not in ("http", "https") or not parti.hostname:
                    raise ErroreWeb(f"redirect to an unsupported URL: {indirizzo[:120]}")
                await self._controlla_host(parti.hostname)
                async with sessione.get(indirizzo, allow_redirects=False) as risposta:
                    if risposta.status in (301, 302, 303, 307, 308) and risposta.headers.get("Location"):
                        indirizzo = urljoin(indirizzo, risposta.headers["Location"])
                        continue
                    if risposta.status >= 400:
                        raise ErroreWeb(f"HTTP {risposta.status} {risposta.reason or ''}".strip())
                    tipo = (risposta.content_type or "").lower()
                    charset = risposta.charset or ""
                    pezzi, letti, in_parte = [], 0, False
                    async for pezzo in risposta.content.iter_chunked(65536):
                        pezzi.append(pezzo)
                        letti += len(pezzo)
                        if letti >= massimo:
                            in_parte = True
                            break
                    return str(risposta.url), tipo, charset, b"".join(pezzi)[:massimo], in_parte
            raise ErroreWeb(f"too many redirects (>{_MAX_REDIRECT})")
