"""
title: 📄 Documents
description: Creates documents (PDF, DOCX, ODT, HTML, Markdown, PPTX), spreadsheets (XLSX, ODS, CSV), charts and diagrams (Mermaid, Graphviz, SVG for exact figures) in the Open Terminal container, with a download panel in the chat. Switched on with the 📄 Documents toggle.
version: 0.3.1
"""

# Strumento di Open WebUI (chiamata degli strumenti "Native")

import base64
import html
import json
import re
import time
import uuid

import aiohttp
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

ICONS = {"pdf": "📕", "docx": "📘", "odt": "📘", "pptx": "📙", "html": "🌐", "md": "📝", "xlsx": "📗", "ods": "📗",
         "csv": "📗", "svg": "🖼️", "png": "🖼️", "mmd": "🧜", "dot": "🕸️", "json": "🔣"}


class DocError(Exception):
    pass


def _slug(text: str, default: str = "⟦documents.document⟧") -> str:
    s = re.sub(r"[^\w\- ]+", "", str(text or ""), flags=re.U).strip()
    return re.sub(r"\s+", "-", s)[:50].strip("-") or default


def _size(n: int) -> str:
    return f"{n / 1048576:.1f} MB" if n >= 1048576 else f"{max(1, round(n / 1024))} KB"


def panel(title: str, file: list, preview: bytes | None, folder: str, note: str = "",
             where: str = "@@WHERE@@", home_host: str = "@@HOME_HOST@@") -> str:
    """Pagina dell'embed: anteprima SVG facoltativa e un pulsante di download per file (data URI)."""
    buttons = []
    for f in file:
        est = f["name"].rsplit(".", 1)[-1].lower()
        label = f'{ICONS.get(est, "📄")} {html.escape(f["name"])} <small>{_size(f["size"])}</small>'
        if f.get("data") is not None:
            uri = f"data:{f['mime']};base64,{base64.b64encode(f['data']).decode()}"
            buttons.append(f'<a class="p" download="{html.escape(f["name"])}" href="{uri}">{label}</a>')
        else:
            buttons.append(f"<span class=\"p g\" title=\"⟦!documents.too_large_panel_card_under_message⟧\">{label} ↓</span>")
    img = ""
    if preview:
        img = f'<img alt="" src="data:image/svg+xml;base64,{base64.b64encode(preview).decode()}">'
    path = html.escape(folder.replace("/home/user", home_host.rstrip("/"), 1))
    foot = " · ".join(x for x in (html.escape(note), f"{html.escape(where)}: <code>{path}</code>" if where else "") if x)
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>
:root{{color-scheme:light dark;--b:#d0d7de;--f:#f6f8fa;--t:#1f2328;--m:#59636e}}
@media (prefers-color-scheme:dark){{:root{{--b:#3d444d;--f:#151b23;--t:#e6edf3;--m:#9198a1}}}}
body{{margin:0;font:13px/1.4 system-ui,sans-serif;color:var(--t);background:transparent}}
.c{{border:1px solid var(--b);border-radius:12px;padding:10px 12px}}
.h{{font-weight:600;margin-bottom:8px}} img{{display:block;max-width:100%;max-height:520px;margin:4px auto 10px;background:#fff;border-radius:8px}}
.r{{display:flex;flex-wrap:wrap;gap:6px}} .p{{display:inline-flex;gap:6px;align-items:center;padding:5px 10px;border:1px solid var(--b);
border-radius:999px;background:var(--f);color:var(--t);text-decoration:none}} .p:hover{{border-color:#0969da}} .g{{opacity:.6}}
small{{color:var(--m)}} .n{{color:var(--m);font-size:12px;margin-top:8px}}
</style></head><body><div class="c"><div class="h">{html.escape(title)}</div>{img}<div class="r">{"".join(buttons)}</div>
<div class="n">{foot}</div></div>
<script>(function(){{function h(){{parent.postMessage({{type:'iframe:height',height:Math.ceil(document.body.getBoundingClientRect().height)+4}},'*')}}
window.addEventListener('load',h);new ResizeObserver(h).observe(document.body);h()}})();</script></body></html>"""


class Tools:
    class Valves(BaseModel):
        terminal_url: str = Field("@@TERMINAL_URL@@", title="⟦documents.open_terminal_address⟧")
        terminal_key: str = Field("", title="⟦documents.open_terminal_key⟧")
        folder: str = Field("/home/user/documents", title="⟦documents.jobs_folder_container⟧")
        max_panel_mb: float = Field(3.0, title="⟦documents.maximum_mb_file_panel_above_file⟧")
        deadline: int = Field(240, title="⟦documents.maximum_seconds_conversion⟧")
        where: str = Field("@@WHERE@@", title="⟦documents.label_folder_panel_empty_do_not⟧")
        home_host: str = Field("@@HOME_HOST@@", title="⟦documents.where_terminal_home_user_seen_server⟧")

    def __init__(self):
        self.valves = self.Valves()

    async def create_document(self, title: str, markdown: str, format: str = "pdf", __event_emitter__=None,
                              __request__=None, __user__=None, __metadata__=None):
        """
        Create a downloadable document from Markdown.
        :param format: pdf, docx, odt, html, md or pptx
        :param markdown: Full content. Figures: ```chart {"type":"bar|line|pie","x":[..],"series":[{"name":"..","values":[..]}]}``` or ```mermaid``` blocks.
        """
        return await self._job({"kind": "document", "title": title, "markdown": markdown, "format": format},
                                  title, __event_emitter__, __request__, __user__, __metadata__)

    async def create_spreadsheet(self, title: str, sheets: list[dict], format: str = "xlsx", __event_emitter__=None,
                                 __request__=None, __user__=None, __metadata__=None):
        """
        Create a spreadsheet.
        :param sheets: [{"name":"..","rows":[["Header",..],[..]],"chart":{"type":"bar|line|pie"}}]; "=SUM(B2:B9)" is a formula; chart optional
        :param format: xlsx, ods or csv
        """
        return await self._job({"kind": "spreadsheet", "title": title, "sheets": sheets, "format": format},
                                  title, __event_emitter__, __request__, __user__, __metadata__)

    async def create_chart(self, chart: dict, title: str = "", __event_emitter__=None, __request__=None,
                           __user__=None, __metadata__=None):
        """
        Show a chart in the chat and give it as HTML (interactive), SVG, PNG and JSON.
        :param chart: {"type":"bar|barh|stacked_bar|line|area|pie|donut|scatter","x":[..],"series":[{"name":"..","values":[..]}],"x_label":"..","y_label":".."}
        """
        return await self._job({"kind": "chart", "title": title, "chart": chart}, title or "⟦converter.chart⟧",
                                  __event_emitter__, __request__, __user__, __metadata__)

    async def create_diagram(self, source: str, language: str = "mermaid", title: str = "", __event_emitter__=None,
                             __request__=None, __user__=None, __metadata__=None):
        """
        Draw a diagram and give it as SVG, PNG and source file.
        :param language: mermaid or graphviz; svg = you write the full <svg> yourself, for exact figures (geometry, theorems, labelled shapes): pixel coordinates in viewBox=\"0 0 800 600\", font-size 22 or more, every point computed exactly (a square on a side shares that whole side and lies outside the shape)
        """
        return await self._job({"kind": "diagram", "title": title, "source": source, "language": language},
                                  title or "⟦converter.diagram⟧", __event_emitter__, __request__, __user__, __metadata__)

    # ------------------------------------------------------------------------------------------------------
    async def _job(self, job: dict, title: str, emitter, request, user, metadata):
        start = time.monotonic()

        async def status(text, finished=False):
            if emitter:
                try:
                    await emitter({"type": "status", "data": {"description": text, "done": finished, "hidden": False}})
                except Exception:
                    pass

        names = {"document": "⟦converter.document⟧", "spreadsheet": "⟦converter.sheet_name⟧", "chart": "⟦converter.chart⟧", "diagram": "⟦converter.diagram⟧"}
        kind = names[job["kind"]]
        folder = f"{self.valves.folder.rstrip('/')}/{time.strftime('%Y%m%d-%H%M%S')}-{_slug(title, kind)}"
        try:
            if not self.valves.terminal_key:
                raise DocError("⟦documents.open_terminal_key_not_set_tool⟧")
            await status(f"⟦documents.preparing|kind=kind⟧")
            headers = {"Authorization": f"Bearer {self.valves.terminal_key}"}
            limit = aiohttp.ClientTimeout(total=self.valves.deadline + 30)
            async with aiohttp.ClientSession(headers=headers, timeout=limit) as s:
                base = self.valves.terminal_url.rstrip("/")
                async with s.post(f"{base}/files/write", json={"path": f"{folder}/job.json",
                                                               "content": json.dumps(job, ensure_ascii=False)}) as r:
                    if r.status != 200:
                        raise DocError(f"⟦documents.open_terminal_writing_failed_http|r=r.status⟧")
                async with s.post(f"{base}/execute", params={"wait": str(self.valves.deadline)},
                                  json={"command": f"python3 /opt/documents/convert.py '{folder}'"}) as r:
                    outcome = await r.json()
                text = "".join(e.get("data", "") for e in outcome.get("output", []) if isinstance(e, dict))
                lines = [x for x in text.splitlines() if x.startswith("RESULT ")]
                if not lines:
                    raise DocError(f"⟦documents.conversion_not_finished_status|outcome=outcome.get('status')|text=text[-300:]⟧")
                result = json.loads(lines[-1].removeprefix("RESULT "))
                if result.get("error"):
                    await status(f"❌ {result['error'][:150]}", True)
                    return json.dumps({"error": result["error"], "hint": "Fix the input and call the tool again."},
                                      ensure_ascii=False)
                file = []
                for f in result["files"]:
                    async with s.get(f"{base}/files/view", params={"path": f["path"]}) as r:
                        if r.status != 200:
                            raise DocError(f"⟦documents.file_not_readable_http|f=f['name']|r=r.status⟧")
                        file.append({**f, "data": await r.read()})
            cards = await self._large_file(file, request, user, metadata, emitter)
            preview = next((f["data"] for f in file if f["name"].endswith(".svg") and f.get("data")), None) \
                if job["kind"] in ("chart", "diagram") else None
            notices = result.get("warnings") or []
            note = "; ".join(notices)[:300]
            await status(f"⟦documents.done_s|time=time.monotonic() - start:.0f|join=', '.join(f['name'] for f in file)⟧", True)
            context = {"ok": True, "files": [f["name"] for f in file],
                        "note": "The user already sees a download panel with these files (and the picture); don't write links, don't repeat the content and don't call the tool again for the same thing."}
            if notices:
                context["warnings"] = notices
            if cards:
                context["large_files_attached"] = cards
            page = panel(title or kind.capitalize(), file, preview, folder, note, self.valves.where, self.valves.home_host)
            return HTMLResponse(content=page, headers={"Content-Disposition": "inline"}), json.dumps(context, ensure_ascii=False)
        except DocError as e:
            message = str(e)
        except aiohttp.ClientError as e:
            message = f"⟦documents.open_terminal_unreachable|type=type(e).__name__|e=e⟧"
        except Exception as e:
            message = f"⟦documents.unexpected_error|type=type(e).__name__|e=e⟧"
        await status(f"❌ {message[:150]}", True)
        return json.dumps({"error": message, "instructions": "Tell the user briefly; do not retry on your own."}, ensure_ascii=False)

    async def _large_file(self, file, request, final_user, metadata, emitter) -> list:
        """I file oltre la soglia vanno nei file di Open WebUI (schede sotto il messaggio) invece che nel pannello."""
        threshold = int(self.valves.max_panel_mb * 1048576)
        large = [f for f in file if f["size"] > threshold]
        if not large or request is None or not final_user:
            return []
        from open_webui.models.users import UserModel
        from open_webui.routers.images import upload_image

        user = UserModel(**{k: v for k, v in dict(final_user).items() if k != "valves"})
        meta = {"chat_id": (metadata or {}).get("chat_id"), "message_id": (metadata or {}).get("message_id")}
        cards = []
        for f in large:
            name, est = f["name"].rsplit(".", 1)
            _, info = await upload_image(request, f["data"], f["mime"], dict(meta), user, name=name)
            cards.append({"type": "file", "id": info["id"], "url": info["url"], "name": f["name"], "size": f["size"]})
            f["data"] = None
        if emitter:
            try:
                await emitter({"type": "chat:message:files", "data": {"files": cards}})
            except Exception:
                pass
        return [x["name"] for x in cards]
