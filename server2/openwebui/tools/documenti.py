"""
title: 📄 Documents
description: Creates documents (PDF, DOCX, ODT, HTML, Markdown, PPTX), spreadsheets (XLSX, ODS, CSV), charts and diagrams (Mermaid, Graphviz, SVG for exact figures) in the strumenti container, with a download panel in the chat.
version: 0.3.1
"""


#   Insieme a converti.py: un SVG senza dimensioni in pixel (o piccole) prende il lato lungo di 1000 px (PNG da 2000, non da 30).


# Strumento di Open WebUI 0.13.5 (chiamata degli strumenti "Native").
#
# Il lavoro lo fa /opt/documenti/converti.py nel container `strumenti` (Open Terminal + pandoc, LibreOffice,
# weasyprint, matplotlib, Chart.js, mermaid-cli, graphviz), attraverso l'API di Open Terminal:
#   1. POST /files/write    lavoro.json in /home/user/documenti/<aaaammgg-hhmmss>-<nome>/
#   2. POST /execute?wait=  python3 /opt/documenti/converti.py <cartella>  -> riga «RISULTATO {json}»
#   3. GET  /files/view     i file prodotti (anche il sorgente: .md, .mmd, .dot, .json)
# In chat compare un pannello (embed HTML) con l'anteprima di grafici e diagrammi e un pulsante di download per
# ogni file (data URI, quindi funziona anche dalla tailnet senza altri servizi). I file oltre `max_mb_pannello`
# vanno nei file di Open WebUI e compaiono come schede sotto il messaggio. Tutti i file restano anche sul PC in
# ~/AI/terminale/documenti/<cartella del lavoro>/.
#
# Le docstring sono corte apposta: finiscono nel prompt di ogni richiesta quando lo strumento è acceso.

import base64
import html
import json
import re
import time
import uuid

import aiohttp
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

ICONE = {"pdf": "📕", "docx": "📘", "odt": "📘", "pptx": "📙", "html": "🌐", "md": "📝", "xlsx": "📗", "ods": "📗",
         "csv": "📗", "svg": "🖼️", "png": "🖼️", "mmd": "🧜", "dot": "🕸️", "json": "🔣"}


class ErroreDoc(Exception):
    pass


def _slug(testo: str, predefinito: str = "documento") -> str:
    s = re.sub(r"[^\w\- ]+", "", str(testo or ""), flags=re.U).strip()
    return re.sub(r"\s+", "-", s)[:50].strip("-") or predefinito


def _dimensione(n: int) -> str:
    return f"{n / 1048576:.1f} MB" if n >= 1048576 else f"{max(1, round(n / 1024))} KB"


def pannello(titolo: str, file: list, anteprima: bytes | None, cartella: str, nota: str = "",
             dove: str = "Sul PC", home_host: str = "~/AI/terminale") -> str:
    """Pagina dell'embed: anteprima SVG facoltativa e un pulsante di download per file (data URI)."""
    pulsanti = []
    for f in file:
        est = f["name"].rsplit(".", 1)[-1].lower()
        etichetta = f'{ICONE.get(est, "📄")} {html.escape(f["name"])} <small>{_dimensione(f["size"])}</small>'
        if f.get("data") is not None:
            uri = f"data:{f['mime']};base64,{base64.b64encode(f['data']).decode()}"
            pulsanti.append(f'<a class="p" download="{html.escape(f["name"])}" href="{uri}">{etichetta}</a>')
        else:
            pulsanti.append(f'<span class="p g" title="Troppo grande per il pannello: scheda sotto il messaggio">{etichetta} ↓</span>')
    img = ""
    if anteprima:
        img = f'<img alt="" src="data:image/svg+xml;base64,{base64.b64encode(anteprima).decode()}">'
    percorso = html.escape(cartella.replace("/home/user", home_host.rstrip("/"), 1))
    piede = " · ".join(x for x in (html.escape(nota), f"{html.escape(dove)}: <code>{percorso}</code>" if dove else "") if x)
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>
:root{{color-scheme:light dark;--b:#d0d7de;--f:#f6f8fa;--t:#1f2328;--m:#59636e}}
@media (prefers-color-scheme:dark){{:root{{--b:#3d444d;--f:#151b23;--t:#e6edf3;--m:#9198a1}}}}
body{{margin:0;font:13px/1.4 system-ui,sans-serif;color:var(--t);background:transparent}}
.c{{border:1px solid var(--b);border-radius:12px;padding:10px 12px}}
.h{{font-weight:600;margin-bottom:8px}} img{{display:block;max-width:100%;max-height:520px;margin:4px auto 10px;background:#fff;border-radius:8px}}
.r{{display:flex;flex-wrap:wrap;gap:6px}} .p{{display:inline-flex;gap:6px;align-items:center;padding:5px 10px;border:1px solid var(--b);
border-radius:999px;background:var(--f);color:var(--t);text-decoration:none}} .p:hover{{border-color:#0969da}} .g{{opacity:.6}}
small{{color:var(--m)}} .n{{color:var(--m);font-size:12px;margin-top:8px}}
</style></head><body><div class="c"><div class="h">{html.escape(titolo)}</div>{img}<div class="r">{"".join(pulsanti)}</div>
<div class="n">{piede}</div></div>
<script>(function(){{function h(){{parent.postMessage({{type:'iframe:height',height:Math.ceil(document.body.getBoundingClientRect().height)+4}},'*')}}
window.addEventListener('load',h);new ResizeObserver(h).observe(document.body);h()}})();</script></body></html>"""


class Tools:
    class Valves(BaseModel):
        terminal_url: str = Field("http://strumenti:8000", title="🔌 Indirizzo di Open Terminal")
        terminal_key: str = Field("", title="🔑 Chiave di Open Terminal")
        cartella: str = Field("/home/user/documenti", title="📁 Cartella dei lavori (nel container)")
        max_mb_pannello: float = Field(3.0, title="📦 MB massimi di un file nel pannello (oltre: scheda file)")
        scadenza: int = Field(240, title="⏱️ Secondi massimi di una conversione")
        dove: str = Field("Sul PC", title="🏷️ Etichetta della cartella nel pannello (vuoto = non mostrarla)")
        home_host: str = Field("~/AI/terminale", title="🏠 Dove si vede /home/user del terminale sul server")

    def __init__(self):
        self.valves = self.Valves()

    async def create_document(self, title: str, markdown: str, format: str = "pdf", __event_emitter__=None,
                              __request__=None, __user__=None, __metadata__=None):
        """
        Create a downloadable document from Markdown.
        :param format: pdf, docx, odt, html, md or pptx
        :param markdown: Full content. Figures: ```chart {"type":"bar|line|pie","x":[..],"series":[{"name":"..","values":[..]}]}``` or ```mermaid``` blocks.
        """
        return await self._lavoro({"kind": "document", "title": title, "markdown": markdown, "format": format},
                                  title, __event_emitter__, __request__, __user__, __metadata__)

    async def create_spreadsheet(self, title: str, sheets: list[dict], format: str = "xlsx", __event_emitter__=None,
                                 __request__=None, __user__=None, __metadata__=None):
        """
        Create a spreadsheet.
        :param sheets: [{"name":"..","rows":[["Header",..],[..]],"chart":{"type":"bar|line|pie"}}]; "=SUM(B2:B9)" is a formula; chart optional
        :param format: xlsx, ods or csv
        """
        return await self._lavoro({"kind": "spreadsheet", "title": title, "sheets": sheets, "format": format},
                                  title, __event_emitter__, __request__, __user__, __metadata__)

    async def create_chart(self, chart: dict, title: str = "", __event_emitter__=None, __request__=None,
                           __user__=None, __metadata__=None):
        """
        Show a chart in the chat and give it as HTML (interactive), SVG, PNG and JSON.
        :param chart: {"type":"bar|barh|stacked_bar|line|area|pie|donut|scatter","x":[..],"series":[{"name":"..","values":[..]}],"x_label":"..","y_label":".."}
        """
        return await self._lavoro({"kind": "chart", "title": title, "chart": chart}, title or "grafico",
                                  __event_emitter__, __request__, __user__, __metadata__)

    async def create_diagram(self, source: str, language: str = "mermaid", title: str = "", __event_emitter__=None,
                             __request__=None, __user__=None, __metadata__=None):
        """
        Draw a diagram and give it as SVG, PNG and source file.
        :param language: mermaid or graphviz; svg = you write the full <svg> yourself, for exact figures (geometry, theorems, labelled shapes): pixel coordinates in viewBox=\"0 0 800 600\", font-size 22 or more, every point computed exactly (a square on a side shares that whole side and lies outside the shape)
        """
        return await self._lavoro({"kind": "diagram", "title": title, "source": source, "language": language},
                                  title or "diagramma", __event_emitter__, __request__, __user__, __metadata__)

    # ------------------------------------------------------------------------------------------------------
    async def _lavoro(self, lavoro: dict, titolo: str, emettitore, request, utente, metadata):
        inizio = time.monotonic()

        async def stato(testo, finito=False):
            if emettitore:
                try:
                    await emettitore({"type": "status", "data": {"description": testo, "done": finito, "hidden": False}})
                except Exception:
                    pass

        nomi = {"document": "documento", "spreadsheet": "foglio", "chart": "grafico", "diagram": "diagramma"}
        tipo = nomi[lavoro["kind"]]
        cartella = f"{self.valves.cartella.rstrip('/')}/{time.strftime('%Y%m%d-%H%M%S')}-{_slug(titolo, tipo)}"
        try:
            if not self.valves.terminal_key:
                raise ErroreDoc("chiave di Open Terminal non impostata nelle valvole dello strumento")
            await stato(f"📄 Preparo il {tipo}…")
            intestazioni = {"Authorization": f"Bearer {self.valves.terminal_key}"}
            limite = aiohttp.ClientTimeout(total=self.valves.scadenza + 30)
            async with aiohttp.ClientSession(headers=intestazioni, timeout=limite) as s:
                base = self.valves.terminal_url.rstrip("/")
                async with s.post(f"{base}/files/write", json={"path": f"{cartella}/lavoro.json",
                                                               "content": json.dumps(lavoro, ensure_ascii=False)}) as r:
                    if r.status != 200:
                        raise ErroreDoc(f"Open Terminal: scrittura non riuscita (HTTP {r.status})")
                async with s.post(f"{base}/execute", params={"wait": str(self.valves.scadenza)},
                                  json={"command": f"python3 /opt/documenti/converti.py '{cartella}'"}) as r:
                    esito = await r.json()
                testo = "".join(e.get("data", "") for e in esito.get("output", []) if isinstance(e, dict))
                righe = [x for x in testo.splitlines() if x.startswith("RISULTATO ")]
                if not righe:
                    raise ErroreDoc(f"conversione non terminata (stato {esito.get('status')}): {testo[-300:]}")
                risultato = json.loads(righe[-1][10:])
                if risultato.get("error"):
                    await stato(f"❌ {risultato['error'][:150]}", True)
                    return json.dumps({"error": risultato["error"], "hint": "Fix the input and call the tool again."},
                                      ensure_ascii=False)
                file = []
                for f in risultato["files"]:
                    async with s.get(f"{base}/files/view", params={"path": f["path"]}) as r:
                        if r.status != 200:
                            raise ErroreDoc(f"file {f['name']} non leggibile (HTTP {r.status})")
                        file.append({**f, "data": await r.read()})
            schede = await self._file_grandi(file, request, utente, metadata, emettitore)
            anteprima = next((f["data"] for f in file if f["name"].endswith(".svg") and f.get("data")), None) \
                if lavoro["kind"] in ("chart", "diagram") else None
            avvisi = risultato.get("warnings") or []
            nota = "; ".join(avvisi)[:300]
            await stato(f"📄 Fatto in {time.monotonic() - inizio:.0f} s: {', '.join(f['name'] for f in file)}", True)
            contesto = {"ok": True, "files": [f["name"] for f in file],
                        "note": "The user already sees a download panel with these files (and the picture); don't write links, don't repeat the content and don't call the tool again for the same thing."}
            if avvisi:
                contesto["warnings"] = avvisi
            if schede:
                contesto["large_files_attached"] = schede
            pagina = pannello(titolo or tipo.capitalize(), file, anteprima, cartella, nota, self.valves.dove, self.valves.home_host)
            return HTMLResponse(content=pagina, headers={"Content-Disposition": "inline"}), json.dumps(contesto, ensure_ascii=False)
        except ErroreDoc as e:
            messaggio = str(e)
        except aiohttp.ClientError as e:
            messaggio = f"Open Terminal non raggiungibile ({type(e).__name__}: {e})"
        except Exception as e:
            messaggio = f"errore imprevisto ({type(e).__name__}: {e})"
        await stato(f"❌ {messaggio[:150]}", True)
        return json.dumps({"error": messaggio, "instructions": "Tell the user briefly; do not retry on your own."}, ensure_ascii=False)

    async def _file_grandi(self, file, request, utente, metadata, emettitore) -> list:
        """I file oltre la soglia vanno nei file di Open WebUI (schede sotto il messaggio) invece che nel pannello."""
        soglia = int(self.valves.max_mb_pannello * 1048576)
        grandi = [f for f in file if f["size"] > soglia]
        if not grandi or request is None or not utente:
            return []
        from open_webui.models.users import UserModel
        from open_webui.routers.images import upload_image

        user = UserModel(**{k: v for k, v in dict(utente).items() if k != "valves"})
        meta = {"chat_id": (metadata or {}).get("chat_id"), "message_id": (metadata or {}).get("message_id")}
        schede = []
        for f in grandi:
            nome, est = f["name"].rsplit(".", 1)
            _, info = await upload_image(request, f["data"], f["mime"], dict(meta), user, name=nome)
            schede.append({"type": "file", "id": info["id"], "url": info["url"], "name": f["name"], "size": f["size"]})
            f["data"] = None
        if emettitore:
            try:
                await emettitore({"type": "chat:message:files", "data": {"files": schede}})
            except Exception:
                pass
        return [x["name"] for x in schede]
