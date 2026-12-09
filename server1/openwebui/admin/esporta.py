"""
title: Export files
description: Saves the code blocks of this message as files (Mermaid and Graphviz as SVG, PNG and source; charts as HTML, SVG, PNG; SVG, HTML, code) plus the message as Markdown and PDF, with a download panel.
version: 0.1.0
icon_url: data:image/svg+xml;base64,PHN2ZyB4bWxucz0naHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmcnIGZpbGw9J25vbmUnIHZpZXdCb3g9JzAgMCAyNCAyNCcgc3Ryb2tlLXdpZHRoPScxLjgnIHN0cm9rZT0nIzRiNTU2Myc+PHBhdGggc3Ryb2tlLWxpbmVjYXA9J3JvdW5kJyBzdHJva2UtbGluZWpvaW49J3JvdW5kJyBkPSdNMyAxNi41djIuMjVBMi4yNSAyLjI1IDAgMCAwIDUuMjUgMjFoMTMuNUEyLjI1IDIuMjUgMCAwIDAgMjEgMTguNzVWMTYuNU0xNi41IDEyIDEyIDE2LjVtMCAwTDcuNSAxMm00LjUgNC41VjMnLz48L3N2Zz4=
"""

# Azione di Open WebUI 0.13.5 (pulsante sotto ogni risposta).
# Non costa token: lavora sul testo del messaggio già scritto. Il lavoro lo fa /opt/documenti/converti.py
# (tipo "export") nel container `open-terminal`, attraverso l'API di Open Terminal, come lo strumento 📄 Documents;
# il pannello dei download (embed HTML, evento "embeds") è lo stesso. GENERATO da owui/funzioni.py: la parte comune
# (ICONE, _slug, _dimensione, pannello) viene da owui/documenti.py.

import base64
import html
import json
import re
import time

import aiohttp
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
             dove: str = "Sul server", home_host: str = "/srv/open-terminal/home") -> str:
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



class Action:
    class Valves(BaseModel):
        terminal_url: str = Field("http://open-terminal:8000", title="🔌 Indirizzo di Open Terminal")
        terminal_key: str = Field("", title="🔑 Chiave di Open Terminal")
        cartella: str = Field("/home/user/documenti", title="📁 Cartella dei lavori (nel container)")
        pdf: bool = Field(True, title="📕 Anche il PDF del messaggio")
        dove: str = Field("Sul server", title="🏷️ Etichetta della cartella nel pannello (vuoto = non mostrarla)")
        home_host: str = Field("/srv/open-terminal/home", title="🏠 Dove si vede /home/user del terminale sul server")

    def __init__(self):
        self.valves = self.Valves()

    async def action(self, body: dict, __user__=None, __event_emitter__=None, __metadata__=None, __chat_id__=None):
        async def stato(testo, finito=False):
            if __event_emitter__:
                await __event_emitter__({"type": "status", "data": {"description": testo, "done": finito, "hidden": False}})

        messaggi = body.get("messages") or []
        mid = body.get("id")
        messaggio = next((m for m in messaggi if m.get("id") == mid), None) or \
            next((m for m in reversed(messaggi) if m.get("role") == "assistant"), None)
        testo = (messaggio or {}).get("content") or ""
        if isinstance(testo, list):
            testo = "\n".join(p.get("text", "") for p in testo if isinstance(p, dict))
        testo = re.sub(r"<details type=\"(reasoning|tool_calls)\".*?</details>\s*", "", testo, flags=re.S).strip()
        if not testo:
            await stato("📥 Nessun testo da esportare", True)
            return
        titolo = "messaggio"
        try:
            from open_webui.models.chats import Chats
            chat = await Chats.get_chat_by_id(__chat_id__ or body.get("chat_id"))
            titolo = (chat.title if chat else "") or titolo
        except Exception:
            pass
        cartella = f"{self.valves.cartella.rstrip('/')}/{time.strftime('%Y%m%d-%H%M%S')}-esporta-{_slug(titolo, 'messaggio')}"
        await stato("📥 Esporto i file del messaggio…")
        try:
            intestazioni = {"Authorization": f"Bearer {self.valves.terminal_key}"}
            async with aiohttp.ClientSession(headers=intestazioni, timeout=aiohttp.ClientTimeout(total=300)) as s:
                base = self.valves.terminal_url.rstrip("/")
                lavoro = {"kind": "export", "title": titolo, "markdown": testo, "pdf": self.valves.pdf}
                async with s.post(f"{base}/files/write", json={"path": f"{cartella}/lavoro.json",
                                                               "content": json.dumps(lavoro, ensure_ascii=False)}) as r:
                    if r.status != 200:
                        raise RuntimeError(f"scrittura non riuscita (HTTP {r.status})")
                async with s.post(f"{base}/execute", params={"wait": "240"},
                                  json={"command": f"python3 /opt/documenti/converti.py '{cartella}'"}) as r:
                    esito = await r.json()
                uscita = "".join(e.get("data", "") for e in esito.get("output", []) if isinstance(e, dict))
                righe = [x for x in uscita.splitlines() if x.startswith("RISULTATO ")]
                if not righe:
                    raise RuntimeError(f"conversione non terminata: {uscita[-200:]}")
                risultato = json.loads(righe[-1][10:])
                if risultato.get("error"):
                    raise RuntimeError(risultato["error"])
                file = []
                for f in risultato["files"]:
                    async with s.get(f"{base}/files/view", params={"path": f["path"]}) as r:
                        file.append({**f, "data": await r.read() if f["size"] <= 3 * 1048576 else None})
        except Exception as e:
            await stato(f"❌ Esportazione non riuscita: {str(e)[:150]}", True)
            return
        nota = "; ".join(risultato.get("warnings") or [])[:300]
        pagina = pannello(f"📥 File del messaggio ({len(file)})", file, None, cartella, nota, self.valves.dove, self.valves.home_host)
        if __event_emitter__:
            await __event_emitter__({"type": "embeds", "data": {"embeds": [pagina]}})
        await stato(f"📥 {len(file)} file pronti", True)
