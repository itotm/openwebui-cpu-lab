"""
title: 🌐 Web
description: Searches the web through a private SearXNG and reads web pages (main text of HTML pages and PDFs), with compact results sized for small context windows.
version: 0.1.0
"""

# Tool per Open WebUI (chiamata degli strumenti "Native")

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
_HEADERS = {
    "User-Agent": _UA,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,application/pdf;q=0.9,text/plain;q=0.8,*/*;q=0.5",
    "Accept-Language": "⟦web.en_us_en_q_0_9⟧",
    # brotli non è detto che ci sia: solo le codifiche che aiohttp sa sempre decomprimere
    "Accept-Encoding": "gzip, deflate",
}
_MAX_REDIRECT = 5

# Elementi che non sono mai testo da leggere
_TO_REMOVE = [
    "script", "style", "noscript", "template", "svg", "canvas", "iframe", "object", "embed", "form", "button",
    "input", "select", "textarea", "nav", "aside", "dialog", "video", "audio", "map", "footer",
]  # fmt: skip
_ROLES_TO_REMOVE = {"navigation", "banner", "contentinfo", "complementary", "search", "dialog", "alertdialog", "menu", "menubar"}
# Classi e id tipici di banner, menu, condivisioni, commenti...: tolti solo se il blocco è piccolo rispetto alla pagina
_NOISE = re.compile(
    r"(^|[-_\s])(cookies?|consent|gdpr|banner|newsletter|subscribe|share|sharing|social|related|recommended|promo|"
    r"advert|ads?|adv|sponsor(ed)?|popup|modal|overlay|breadcrumbs?|sidebar|comments?|disqus|menu|navbar|nav|"
    r"skip|paywall|signup|login|toolbar|widget)([-_\s]|$)",
    re.I,
)
_BLOCKS = [
    "p", "div", "section", "article", "main", "header", "blockquote", "pre", "table", "tr", "ul", "ol", "dl",
    "dt", "dd", "figure", "figcaption", "address", "details", "summary", "hr",
]  # fmt: skip
# "Read more" & co. in coda agli estratti dei motori
_EXTRACT_TAIL = re.compile(
    r"\s*(?:…|\.\.\.)?\s*(?:read more|leggi (?:di più|tutto|altro)|continua a leggere|mehr lesen|en savoir plus)\.?\s*$",
    re.I,
)
# Rimandi alle note di Wikipedia & co.: [1], [12], [N 1], [nota 3], [a], [citation needed], [senza fonte]
_NOTE = re.compile(r"\[(?:(?:[a-z] ?)?\d{1,3}|[a-z]|nota \d{1,3}|note \d{1,3}|citation needed|senza fonte|chiarimento necessario)\]", re.I)
# Righe dei link di modifica delle sezioni di Wikipedia: "[modifica | modifica wikitesto]", "[edit]"
_EDIT = re.compile(r"^\[\s*(?:modifica|edit|bearbeiten|modifier)(?:\s*\|[^\]]*)?\]$", re.I)


class WebError(Exception):
    pass


def _spaces(text) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _shorten(text: str, max_: int) -> str:
    """Taglia a 'massimo' caratteri su un confine di parola, con '…'."""
    text = _spaces(text)
    if max_ <= 0 or len(text) <= max_:
        return text
    cut = text[:max_]
    space = cut.rfind(" ")
    if space > max_ * 0.6:
        cut = cut[:space]
    return cut.rstrip(" ,;:.-–—") + "…"


def _integer(value, default: int) -> int:
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return default


def _public_ip(address: str) -> bool:
    try:
        ip = ipaddress.ip_address(address.split("%", 1)[0])
    except ValueError:
        return False
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    return ip.is_global and not ip.is_multicast


class _PublicResolver(AbstractResolver):
    """Resolver che rifiuta i nomi che puntano a indirizzi non pubblici (anche se cambiano fra controllo e connessione)."""

    def __init__(self):
        self._base = aiohttp.ThreadedResolver()

    async def resolve(self, host, port=0, family=socket.AF_INET):
        entries = await self._base.resolve(host, port, family)
        for entry in entries:
            if not _public_ip(str(entry.get("host", ""))):
                raise OSError(f"{host} points to a non-public address")
        return entries

    async def close(self):
        await self._base.close()


def _quote_numbers(metadata, keys: list) -> list:
    """Numeri [n] delle fonti, dalla tabella di Open WebUI se c'è (stessa logica di get_citation_ids), altrimenti 1..n."""
    if not isinstance(metadata, dict):
        return list(range(1, len(keys) + 1))
    table = metadata.setdefault("citation_source_ids", {})
    if not isinstance(table, dict):
        return list(range(1, len(keys) + 1))
    numbers = []
    for key in keys:
        if key not in table:
            table[key] = max([n for n in table.values() if isinstance(n, int)], default=0) + 1
        numbers.append(table[key])
    return numbers


def _text_from_html(data: bytes, charset: str = ""):
    """(titolo, testo) della parte principale di una pagina HTML, con BeautifulSoup + lxml."""
    try:
        from bs4 import BeautifulSoup, Comment
    except ImportError:  # ripiego senza BeautifulSoup: solo regex
        html = data.decode(charset or "utf-8", "replace")
        title = re.search(r"<title[^>]*>(.*?)</title>", html, re.I | re.S)
        html = re.sub(r"(?is)<(script|style|noscript|svg|nav|footer|aside|form)\b.*?</\1>", " ", html)
        html = re.sub(r"(?i)<(br|/p|/div|/h\d|/li|/tr)[^>]*>", "\n", html)
        text = re.sub(r"<[^>]+>", " ", html)
        return _spaces(title.group(1)) if title else "", text

    soup = BeautifulSoup(data, "lxml", from_encoding=charset or None)

    title = ""
    og = soup.find("meta", attrs={"property": "og:title"})
    if og and og.get("content"):
        title = og["content"]
    elif soup.title and soup.title.string:
        title = soup.title.string
    elif soup.find("h1"):
        title = soup.find("h1").get_text(" ")
    title = _shorten(title, 160)

    body = soup.body or soup
    for comment in body.find_all(string=lambda s: isinstance(s, Comment)):
        comment.extract()
    for tag in body.find_all(_TO_REMOVE):
        tag.decompose()
    for tag in body.find_all(True):
        if getattr(tag, "decomposed", False) or tag.attrs is None:
            continue
        role = str(tag.get("role") or "").lower()
        if role in _ROLES_TO_REMOVE or tag.get("aria-hidden") == "true" or tag.has_attr("hidden"):
            tag.decompose()
    # l'intestazione del sito sì, quella dell'articolo (titolo, autore, data) no
    for tag in body.find_all("header"):
        if not getattr(tag, "decomposed", False) and not tag.find_parent(["article", "main"]):
            tag.decompose()

    total = len(body.get_text(" ", strip=True)) or 1
    for tag in body.find_all(["div", "section", "ul", "ol", "table", "figure", "span", "p", "li", "aside"]):
        if getattr(tag, "decomposed", False) or tag.attrs is None:
            continue
        names = " ".join(tag.get("class") or []) + " " + str(tag.get("id") or "")
        if names.strip() and _NOISE.search(names) and len(tag.get_text(" ", strip=True)) < total * 0.2:
            tag.decompose()

    # La parte principale: l'unico <article>, altrimenti <main>, altrimenti tutta la pagina
    root = body
    articles = body.find_all("article")
    candidates = ([articles[0]] if len(articles) == 1 else []) + [body.find("main"), body.find(attrs={"role": "main"})]
    total = len(body.get_text(" ", strip=True)) or 1
    for candidate in candidates:
        if candidate is None:
            continue
        length = len(candidate.get_text(" ", strip=True))
        if length >= 400 and length >= total * 0.25:
            root = candidate
            break

    # Struttura minima in testo: titoli con #, elenchi con -, celle separate da |
    for br in root.find_all("br"):
        br.replace_with("\n")
    for h in root.find_all(re.compile(r"^h[1-6]$")):
        h.insert_before("\n\n" + "#" * int(h.name[1]) + " ")
        h.insert_after("\n\n")
    for li in root.find_all("li"):
        li.insert_before("\n- ")
        li.insert_after("\n")
    for cell in root.find_all(["td", "th"]):
        cell.insert_after(" | ")
    for block in root.find_all(_BLOCKS):
        block.insert_before("\n")
        block.insert_after("\n")
    return title, root.get_text()


def _clean_text(text: str) -> str:
    """Spazi compattati, al massimo una riga vuota di fila, niente righe ripetute di seguito o fatte solo di segni,
    niente rimandi alle note ("[12]", che il modello scambierebbe per citazioni) n\u00e9 link "[modifica]" di Wikipedia."""
    text = _NOTE.sub("", str(text or "")).replace("\u00b6", "")
    lines, previous = [], None
    for line in text.splitlines():
        line = re.sub(r"[ \t\u00a0\u200b]+", " ", line).strip().rstrip("|").strip()
        if _EDIT.match(line):
            continue
        if line in ("-", "#", "##", "###", "|", "•"):
            line = ""
        if line and line == previous:
            continue
        if not line and (not lines or lines[-1] == ""):
            continue
        lines.append(line)
        previous = line or previous
    return "\n".join(lines).strip()


def _text_from_pdf(data: bytes, limit: int):
    """(titolo, testo, pagine totali, pagine lette) con pypdf; si ferma quando il testo basta."""
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data))
    if reader.is_encrypted:
        try:
            reader.decrypt("")
        except Exception:
            raise WebError("the PDF is encrypted") from None
    title = ""
    try:
        title = str((reader.metadata or {}).get("/Title") or "")
    except Exception:
        pass
    pages = len(reader.pages)
    parts, length, read = [], 0, 0
    for page in reader.pages:
        read += 1
        try:
            parts.append(page.extract_text() or "")
        except Exception:
            parts.append("")
        length += len(parts[-1])
        if length > limit + 2000:
            break
    return _shorten(title, 160), "\n\n".join(parts), pages, read


def _truncate(text: str, max_: int):
    """(testo, troncato?) tagliato a 'massimo' caratteri, possibilmente a fine paragrafo o frase."""
    if len(text) <= max_:
        return text, False
    cut = text[:max_]
    for separator in ("\n\n", "\n", ". "):
        position = cut.rfind(separator)
        if position > max_ * 0.85:
            cut = cut[: position + (1 if separator == ". " else 0)]
            break
    return cut.rstrip(), True


class Tools:
    class Valves(BaseModel):
        searxng_url: str = Field(title="⟦web.searxng_address⟧",
            default="@@SEARXNG_URL@@",
            description="⟦web.base_address_searxng_instance_json_format⟧",
        )
        max_results: int = Field(title="⟦web.results_maximum⟧",
            default=8,
            description="⟦web.maximum_number_results_model_can_ask⟧",
        )
        snippet_chars: int = Field(title="⟦web.length_excerpts⟧",
            default=220,
            description="⟦web.maximum_characters_excerpt_each_result_0⟧",
        )
        language: str = Field(title="⟦web.language_results⟧",
            default="auto",
            description="⟦web.language_requested_searxng_auto_deduced⟧",
        )
        fetch_max_chars: int = Field(title="⟦web.characters_page_maximum⟧",
            default=12000,
            description="⟦web.limit_fetch_url_max_chars_whatever⟧",
        )
        max_download_mb: int = Field(title="⟦web.maximum_download_mb⟧",
            default=10,
            description="⟦web.above_size_page_pdf_read_only⟧",
        )
        timeout: int = Field(title="⟦web.maximum_time_s⟧",
            default=20,
            description="⟦web.maximum_time_seconds_search_downloading_page⟧",
        )
        allow_private_urls: bool = Field(title="⟦web.private_addresses⟧",
            default=False,
            description="⟦web.lets_fetch_url_read_localhost_private⟧",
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
        status = self._status(__event_emitter__)
        question = _spaces(query)
        try:
            if not question:
                raise WebError("empty query")
            final_count = max(1, min(_integer(count, 5) or 5, max(1, int(v.max_results))))
            await status(f"Searching: {_shorten(question, 80)}")

            params = {"q": question, "format": "json", "pageno": "1", "categories": "general"}
            if str(v.language or "").strip():
                params["language"] = str(v.language).strip()
            final_data = await self._searxng(params)

            entries, seen = [], set()
            # il riquadro (di solito Wikipedia) per primo: è il riassunto più affidabile
            for box in (final_data.get("infoboxes") or [])[:1]:
                url = str(box.get("id") or "")
                if not url.startswith("http"):
                    url = next((str(u.get("url")) for u in box.get("urls") or [] if str(u.get("url", "")).startswith("http")), "")
                text = _spaces(box.get("content"))
                if url and text:
                    title = _spaces(box.get("infobox")) or url
                    entries.append((title, url, _shorten(text, int(v.snippet_chars * 1.5)), ""))
                    seen.add(url.rstrip("/"))
            for result in final_data.get("results") or []:
                if len(entries) >= final_count:
                    break
                url = str(result.get("url") or "")
                if not url.startswith(("http://", "https://")) or url.split("#")[0].rstrip("/") in seen:
                    continue
                seen.add(url.split("#")[0].rstrip("/"))
                extract = _EXTRACT_TAIL.sub("", _spaces(result.get("content")))
                data = str(result.get("publishedDate") or "")[:10]
                entries.append(
                    (_shorten(result.get("title") or url, 120), url[:300], _shorten(extract, int(v.snippet_chars)), data)
                )
            entries = entries[:final_count]

            if not entries:
                faults = ", ".join(f"{m[0]}: {m[1]}" for m in (final_data.get("unresponsive_engines") or [])[:4] if len(m) > 1)
                await status(f"No results: {_shorten(question, 80)}", True)
                return f'No results for "{question}".' + (f" (Engines failing: {faults})" if faults else "")

            numbers = _quote_numbers(__metadata__, [entry[1] for entry in entries])
            lines = [f'Results for "{question}" (cite as [n]):']
            for number, (title, url, extract, data) in zip(numbers, entries):
                lines.append(f"\n[{number}] {title}" + (f" ({data})" if data else "") + f"\n{url}" + (f"\n{extract}" if extract else ""))
            await self._sources(__event_emitter__, entries, numbers)
            await status(f"Searched: {_shorten(question, 80)} · {len(entries)} results", True)
            return "\n".join(lines)

        except WebError as error:
            message = str(error)
        except asyncio.CancelledError:
            raise
        except Exception as error:  # imprevisto: al modello una riga, non un traceback
            message = f"unexpected error ({type(error).__name__}: {_shorten(str(error), 160)})"
        await status(f"Search failed: {message}", True)
        return json.dumps({"error": f"search failed: {message}"}, ensure_ascii=False)

    async def fetch_url(self, url: str, max_chars: int = 6000, __event_emitter__=None) -> str:
        """Read a web page or PDF; returns its main text.

        :param url: Full http(s) URL.
        """
        v = self.valves
        status = self._status(__event_emitter__)
        domain = ""
        try:
            address = str(url or "").strip().strip("<>\"' ")
            if not address:
                raise WebError("empty URL")
            if not re.match(r"^[a-z][a-z0-9+.-]*://", address, re.I):
                address = "https://" + address
            parts = urlparse(address)
            if parts.scheme.lower() not in ("http", "https") or not parts.hostname:
                raise WebError("only http(s) URLs can be read")
            domain = parts.hostname
            limit = _integer(max_chars, 6000)
            limit = 6000 if limit <= 0 else limit
            limit = max(500, min(limit, max(500, int(v.fetch_max_chars))))
            await status(f"Reading: {domain}")

            final_job, kind, charset, data, partly_downloaded = await self._download(address)
            domain = urlparse(final_job).hostname or domain
            pdf_note = ""
            if kind == "application/pdf" or data[:5] == b"%PDF-":
                title, text, pages, read = await asyncio.wait_for(
                    asyncio.to_thread(_text_from_pdf, data, limit), timeout=max(10, int(v.timeout))
                )
                title = title or urlparse(final_job).path.rstrip("/").rsplit("/", 1)[-1]
                pdf_note = f"PDF, {pages} pages"
                if read < pages:
                    pdf_note += f", read up to page {read}"
            elif "html" in kind or (not kind and b"<html" in data[:4096].lower()):
                title, text = await asyncio.to_thread(_text_from_html, data, charset)
            elif kind.startswith("text/") or kind.endswith(("json", "xml", "javascript")):
                title, text = "", data.decode(charset or "utf-8", "replace")
            else:
                raise WebError(f"unsupported content type: {kind or 'unknown'}")

            text = _clean_text(text)
            if not text:
                raise WebError(
                    "no text layer in this PDF (scanned?)" if pdf_note else "no readable text (the page may need JavaScript)"
                )
            total = len(text)
            text, truncated = _truncate(text, limit)

            lines = [f"Title: {title or domain}" + (f" ({pdf_note})" if pdf_note else ""), f"URL: {final_job}", "", text]
            if truncated or partly_downloaded:
                amount = f"{len(text)} of {total}" if not (partly_downloaded or (pdf_note and read < pages)) else f"first {len(text)}"
                lines.append(f"\n[Truncated: {amount} chars shown.]")
            await status(f"Read: {domain} · {len(text):,} chars" + (" (truncated)" if truncated else ""), True)
            return "\n".join(lines)

        except WebError as error:
            message = str(error)
        except asyncio.TimeoutError:
            message = f"timed out after {int(v.timeout)} s"
        except asyncio.CancelledError:
            raise
        except aiohttp.ClientError as error:
            message = f"connection failed ({type(error).__name__}: {_shorten(str(error), 160)})"
        except Exception as error:
            message = f"unexpected error ({type(error).__name__}: {_shorten(str(error), 160)})"
        await status(f"Could not read {domain or 'the page'}: {message}", True)
        return json.dumps({"error": f"could not read {domain or url}: {message}"}, ensure_ascii=False)

    # ------------------------------------------------------------------
    # Interni
    # ------------------------------------------------------------------
    @staticmethod
    def _status(__event_emitter__):
        async def status(description: str, finished: bool = False):
            if not __event_emitter__:
                return
            try:
                await __event_emitter__({"type": "status", "data": {"description": description, "done": finished, "hidden": False}})
            except Exception:
                pass  # uno stato non consegnato non deve fermare lo strumento

        return status

    @staticmethod
    async def _sources(__event_emitter__, entries: list, numbers: list):
        """Un evento "source" con un documento per risultato: chip cliccabili sotto la risposta, numerati come nel testo."""
        if not __event_emitter__ or not entries:
            return
        source = {
            "source": {"id": "search_web", "name": "search_web", "type": "web_search"},
            "document": [extract or title for title, _, extract, _ in entries],
            "metadata": [{"source": url, "name": title, "title": title, "url": url} for title, url, _, _ in entries],
            "citation_ids": list(numbers),
        }
        try:
            await __event_emitter__({"type": "source", "data": source})
        except Exception:
            pass

    async def _searxng(self, params: dict) -> dict:
        base = str(self.valves.searxng_url or "").rstrip("/")
        if not base:
            raise WebError("SearXNG URL not set (valve searxng_url)")
        times = aiohttp.ClientTimeout(total=max(5, int(self.valves.timeout)))
        try:
            async with aiohttp.ClientSession(timeout=times) as session:
                async with session.get(f"{base}/search", params=params, headers={"Accept": "application/json"}) as reply:
                    if reply.status == 403:
                        raise WebError("SearXNG refused the request (HTTP 403: is 'json' in search.formats?)")
                    if reply.status >= 400:
                        raise WebError(f"SearXNG answered HTTP {reply.status}")
                    return await reply.json(content_type=None)
        except aiohttp.ClientError as error:
            raise WebError(f"SearXNG unreachable at {base} ({type(error).__name__})") from None
        except asyncio.TimeoutError:
            raise WebError(f"SearXNG did not answer within {int(self.valves.timeout)} s") from None
        except ValueError:
            raise WebError("SearXNG returned invalid JSON") from None

    async def _check_host(self, host: str):
        """Errore se l'host è (o punta a) un indirizzo non pubblico, salvo valvola allow_private_urls."""
        if self.valves.allow_private_urls:
            return
        name = host.strip("[]").lower()
        if name == "localhost" or name.endswith((".localhost", ".local", ".internal", ".lan", ".home.arpa")):
            raise WebError(f"{host} is a local address")
        try:
            ipaddress.ip_address(name)
            addresses = [name]
        except ValueError:
            try:
                entries = await asyncio.get_running_loop().getaddrinfo(name, None, type=socket.SOCK_STREAM)
            except socket.gaierror:
                raise WebError(f"host not found: {host}") from None
            addresses = [entry[4][0] for entry in entries]
        if not addresses or not all(_public_ip(index) for index in addresses):
            raise WebError(f"{host} is not a public address")

    async def _download(self, address: str):
        """(URL finale, content-type, charset, byte, scaricato in parte?) seguendo i redirect a mano e controllandoli."""
        v = self.valves
        max_ = max(1, int(v.max_download_mb)) * 1024 * 1024
        times = aiohttp.ClientTimeout(total=max(5, int(v.timeout)), sock_connect=10)
        connector = aiohttp.TCPConnector(resolver=None if v.allow_private_urls else _PublicResolver(), limit=4)
        async with aiohttp.ClientSession(timeout=times, connector=connector, headers=_HEADERS) as session:
            for _ in range(_MAX_REDIRECT + 1):
                parts = urlparse(address)
                if parts.scheme.lower() not in ("http", "https") or not parts.hostname:
                    raise WebError(f"redirect to an unsupported URL: {address[:120]}")
                await self._check_host(parts.hostname)
                async with session.get(address, allow_redirects=False) as reply:
                    if reply.status in (301, 302, 303, 307, 308) and reply.headers.get("Location"):
                        address = urljoin(address, reply.headers["Location"])
                        continue
                    if reply.status >= 400:
                        raise WebError(f"HTTP {reply.status} {reply.reason or ''}".strip())
                    kind = (reply.content_type or "").lower()
                    charset = reply.charset or ""
                    pieces, read, in_part = [], 0, False
                    async for piece in reply.content.iter_chunked(65536):
                        pieces.append(piece)
                        read += len(piece)
                        if read >= max_:
                            in_part = True
                            break
                    return str(reply.url), kind, charset, b"".join(pieces)[:max_], in_part
            raise WebError(f"too many redirects (>{_MAX_REDIRECT})")
