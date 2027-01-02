"""
title: ⏱ Timings
description: Shows above every chat answer how long it took, from send to the end: model loading, choice of the tools (Auto tools), waiting, prompt reading, thinking, tools, reading of the tool results, answer, tokens per second measured by the engine, draft acceptance, context used. Long answers also send an ntfy notification.
version: 0.4.0
"""

# Filtro globale di Open WebUI: una riga di stato sopra la risposta, che il modello non vede, con il tempo dall'invio alla fine e le parti intermedie

import asyncio
import re
import time

import aiohttp
from pydantic import BaseModel, Field

STATUS = {}


def duration(s):
    s = max(0.0, s)
    if s < 10:
        return f"{s:.1f}".replace(".", "⟦common.decimal⟧") + " s"
    if s < 60:
        return f"{s:.0f} s"
    m, r = divmod(int(round(s)), 60)
    return f"{m} m {r} s" if r else f"{m} m"


def number(x, digits=1):
    return f"{x:.{digits}f}".replace(".", "⟦common.decimal⟧")


def thousands(n):
    if n >= 1024 and n % 1024 == 0:  # dimensioni del contesto: 32768 = 32k
        return f"{n // 1024}k"
    return f"{n / 1000:.1f}k".replace(".", "⟦common.decimal⟧") if n >= 1000 else str(n)


def engine_reading(c):
    """Secondi di lettura del prompt secondo il motore, o None se il motore non li manda."""
    t = c.get("t") or {}
    if t.get("prompt_ms") is not None:
        return float(t["prompt_ms"]) / 1000
    j = (c.get("u") or {}).get("janas") or {}
    if j.get("input_seconds") is not None:
        return float(j["input_seconds"])
    return None


def token_prompt(c):
    """(token letti, token già in memoria) della chiamata, o None."""
    t = c.get("t") or {}
    u = c.get("u") or {}
    cache = int((u.get("prompt_tokens_details") or {}).get("cached_tokens") or 0)
    if t.get("prompt_n") is not None:  # llama.cpp/ik: prompt_n = token letti davvero, il resto era in cache
        return int(t["prompt_n"]), cache if u.get("prompt_tokens") else 0
    if u.get("prompt_tokens"):  # Janas: prompt_tokens = tutto il prompt; la cache si usa solo se ha senso
        total = int(u["prompt_tokens"])
        return (total - cache, cache) if 0 < cache < total else (total, 0)
    return None


class Filter:
    class Valves(BaseModel):
        minute_threshold: float = Field(default=@@NTFY_THRESHOLD@@, title="⟦timings.notify_above_minutes⟧",
                                     description="⟦timings.answers_take_longer_than_send_ntfy⟧")
        ntfy_url: str = Field(default="https://ntfy.sh", title="🔔 Server ntfy")
        ntfy_topic: str = Field(default="", title="🔔 Topic ntfy", description="⟦timings.empty_no_notifications⟧")
        chat_address: str = Field(default="@@CHAT_ADDRESS@@", title="⟦timings.open_webui_address⟧",
                                    description="⟦timings.open_chat_tapping_notification⟧")
        host_name: str = Field(default="@@HOST_NAME@@", title="⟦timings.start_title⟧")

    def __init__(self):
        self.valves = self.Valves()

    def _status(self, mid):
        now = time.time()
        for k in [k for k, v in STATUS.items() if now - v["t0"] > 3 * 3600]:
            STATUS.pop(k, None)
        return STATUS.setdefault(mid, {"t0": now, "prev": now, "c": [], "opened": False, "start_c": now,
                                      "calls": 0, "rag": 0.0, "reply": 0.0, "last": None, "pieces": 0,
                                      "end_t": None, "emitted": False})

    def _call(self, s):
        """La chiamata al modello in corso; ne apre una nuova al primo pezzo dopo l'inizio o dopo un giro di strumenti."""
        if not s["opened"]:
            s["opened"] = True
            s["c"].append({"start": s["t0"] if not s["c"] else s["start_c"], "first": None, "load": 0.0,
                           "load_end": False, "buf": "", "t": None, "u": None})
        return s["c"][-1]

    @staticmethod
    def _data(c, t, u):
        if t:
            c["t"] = t
        if u:
            c["u"] = u

    async def inlet(self, body: dict, __metadata__: dict = None) -> dict:
        try:
            mid = (__metadata__ or {}).get("message_id")
            if mid:
                STATUS.pop(mid, None)
                s = self._status(mid)
                s["chat_id"] = (__metadata__ or {}).get("chat_id") or ""
                s["model"] = str(body.get("model") or "")
                question = ""
                for m in reversed(body.get("messages") or []):
                    if m.get("role") == "user":
                        c = m.get("content")
                        if isinstance(c, list):
                            c = " ".join(p.get("text", "") for p in c if isinstance(p, dict) and p.get("type") == "text")
                        question = " ".join(str(c or "").split())
                        break
                s["question"] = question
        except Exception:
            pass
        return body

    async def stream(self, event: dict, __event_emitter__=None, __message_id__=None, __metadata__=None) -> dict:
        try:
            mid = __message_id__ or (__metadata__ or {}).get("message_id")
            if mid in STATUS and (__metadata__ or {}).get("auto_tools_s"):   # durata di 🧰 Auto tools
                STATUS[mid]["auto"] = float(__metadata__["auto_tools_s"])
            await self._piece(event, __event_emitter__, mid)
        except Exception:
            pass
        return event

    async def _piece(self, event, emitter, mid):
        if not mid or not isinstance(event, dict):
            return
        s = self._status(mid)
        now = time.time()
        t = event.get("timings") or {}
        u = event.get("usage") or {}
        if not t and u.get("predicted_n") is not None:  # timings messi dentro usage
            t = u
        if not event.get("choices"):  # pezzo dei dati del motore: sono della chiamata appena finita
            if s["c"]:
                self._data(s["c"][-1], t, u)
            if s["end_t"] is not None and (t or u):
                await self._emit(s, mid, emitter)
            return
        choice = event["choices"][0] or {}
        delta = choice.get("delta") or {}
        rag = delta.get("reasoning_content") or delta.get("reasoning") or ""
        text = delta.get("content") or ""
        c = self._call(s)
        self._data(c, t, u)
        # testo di caricamento di llama-swap: arriva a pezzetti (Open WebUI lo spezza), quindi si legge il testo accumulato
        if rag and c["first"] is None and not c["load_end"]:
            c["buf"] += rag
            b = c["buf"].lstrip()
            if b.startswith("━"):
                m = re.search(r"Done! \((\d+(?:\.\d+)?)s\)[^━]*━", b)
                if m:
                    c["load"] = float(m.group(1))
                    c["load_end"] = True
                return
            if b == "":
                return
        if c["load_end"] and c["first"] is None and not (rag + text).strip("━ \n") and not delta.get("tool_calls"):
            return  # la chiusura del testo di caricamento
        kind = "rag" if rag.strip() else ("reply" if (text or delta.get("tool_calls")) else None)
        if kind:
            s["pieces"] += 1
            if c["first"] is None:
                c["first"] = now
            else:
                s[kind] += now - s["prev"]
            s["last"] = kind
            s["prev"] = now
        end_ = choice.get("finish_reason")
        if end_ and c["first"] is not None and s["last"]:
            s[s["last"]] += now - s["prev"]
            s["prev"] = now
        if end_ == "tool_calls":
            s["calls"] += 1
            s["opened"] = False
            s["start_c"] = now
            s["last"] = None
            s["prev"] = now
        elif end_:
            s["end_t"] = now
            if c["t"] or c["u"]:  # motori che mettono timings e usage nel pezzo finale
                await self._emit(s, mid, emitter)
            else:
                asyncio.get_running_loop().create_task(self._after(s, mid, emitter))

    async def _after(self, s, mid, emitter):
        await asyncio.sleep(3)
        await self._emit(s, mid, emitter)

    async def _emit(self, s, mid, emitter):
        if s["emitted"]:
            return
        s["emitted"] = True
        STATUS.pop(mid, None)
        line = self._line(s, s["end_t"])
        if emitter:
            await emitter({"type": "status", "data": {"description": line, "done": True}})
        try:
            v = self.valves
            threshold = float(v.minute_threshold) * 60
            chat = s.get("chat_id") or ""
            if v.ntfy_topic.strip() and threshold > 0 and s["end_t"] - s["t0"] > threshold and chat and not chat.startswith("local:"):
                asyncio.get_running_loop().create_task(self._notify(s, line))
        except Exception:
            pass

    async def _notify(self, s, line):
        """POST JSON a ntfy (il JSON porta bene accenti ed emoji, le intestazioni HTTP no)."""
        try:
            v = self.valves
            chat = s["chat_id"]
            chat_title = ""
            try:
                from open_webui.models.chats import Chats
                c = await Chats.get_chat_by_id(chat)
                chat_title = (c.title or "").strip() if c else ""
            except Exception:
                pass
            if chat_title.lower() in ("", "new chat", "⟦timings.untitled⟧"):
                chat_title = s.get("question", "")
            if len(chat_title) > 120:
                chat_title = chat_title[:117].rstrip() + "…"
            body = {
                "topic": v.ntfy_topic.strip(),
                "title": f"⟦timings.answer_ready_after|v=v.host_name.strip()|duration=duration(s['end_t'] - s['t0'])⟧",
                "message": "\n".join(x for x in (chat_title, s.get("model", ""), line.removeprefix("⏱ ")) if x),
                "priority": 3,
                "tags": ["white_check_mark"],
            }
            if v.chat_address.strip():
                body["click"] = f"{v.chat_address.strip().rstrip('/')}/c/{chat}"
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=20)) as session:
                async with session.post(v.ntfy_url.strip().rstrip("/") or "https://ntfy.sh", json=body) as r:
                    await r.read()
        except Exception:
            pass


    def _line(self, s, now):
        cs = s["c"] or [{"start": s["t0"], "first": None, "load": 0.0, "t": None, "u": None}]
        parts = [f"⏱ {duration(now - s['t0'])}"]
        auto = s.get("auto") or 0.0   # scelta di 🧰 Auto tools, prima della chiamata al modello
        if auto >= 0.05:
            parts.append(f"⟦timings.tool_choice|duration=duration(auto)⟧")
        load = sum(c["load"] for c in cs)
        times = sum(1 for c in cs if c["load"])
        if load:
            parts.append(f"⟦timings.loading|duration=duration(load)⟧" + (f"⟦timings.times|times=times⟧" if times > 1 else ""))
        # prima chiamata: attesa e lettura del prompt
        c0 = cs[0]
        pre = (c0["first"] if c0["first"] is not None else now) - c0["start"]
        rest = max(0.0, pre - c0["load"] - auto)
        reading = engine_reading(c0)
        if reading is not None:
            wait = rest - reading
            if wait >= 0.5:
                parts.append(f"⟦timings.wait|duration=duration(wait)⟧")
            detail = token_prompt(c0)
            if detail:
                new, cache = detail
                speed = f"⟦timings.tokens_s|new=new / reading:.0f⟧" if new and reading >= 0.2 else ""
                if cache:
                    parts.append(f"⟦timings.reading_already_memory|duration=duration(reading)|new=new|token="⟦timings.new_token⟧" if new == 1 else "⟦timings.new_tokens⟧"|speed=speed|cache=cache⟧")
                else:
                    parts.append(f"⟦timings.reading_tokens|duration=duration(reading)|new=new|speed=speed⟧")
            else:
                parts.append(f"⟦timings.reading|duration=duration(reading)⟧")
        else:
            parts.append(f"⟦timings.reading|duration=duration(rest)⟧")  # senza dati del motore: lettura e attesa insieme
        if s["rag"] >= 0.1:
            parts.append(f"⟦timings.reasoning|duration=duration(s['rag'])⟧")
        # chiamate dopo gli strumenti: esecuzione degli strumenti e lettura dei loro risultati
        if s["calls"]:
            tools = reread = 0.0
            for c in cs[1:]:
                pre_k = max(0.0, (c["first"] if c["first"] is not None else now) - c["start"] - c["load"])
                l_k = engine_reading(c) if c["first"] is not None else None
                if l_k is not None and l_k <= pre_k + 0.5:
                    reread += min(l_k, pre_k)
                    tools += max(0.0, pre_k - l_k)
                else:
                    tools += pre_k
            parts.append(f"⟦timings.tools|duration=duration(tools)|s=s['calls']|chiamata="⟦timings.call⟧" if s['calls'] == 1 else "⟦timings.calls⟧"⟧")
            if reread >= 0.1:
                parts.append(f"⟦timings.reading_results|duration=duration(reread)⟧")
        parts.append(f"⟦timings.reply|duration=duration(s['reply'])⟧")
        # token/s: tempo di generazione misurato dal motore, chiamata per chiamata; se manca, quello misurato qui
        gen_n, gen_s, engine, usage_n = 0, 0.0, True, 0
        draft_n = draft_ok = 0
        context = None
        for c in cs:
            t, u = c.get("t") or {}, c.get("u") or {}
            j = u.get("janas") or {}
            usage_n += int(u.get("completion_tokens") or 0)
            if t.get("predicted_n") is not None and t.get("predicted_ms"):
                gen_n += int(t["predicted_n"])
                gen_s += float(t["predicted_ms"]) / 1000
            elif j.get("output_seconds") and u.get("completion_tokens"):
                gen_n += int(u["completion_tokens"])
                gen_s += float(j["output_seconds"])
            elif c["first"] is not None:
                engine = False
            draft_n += int(t.get("draft_n") or 0)
            draft_ok += int(t.get("draft_n_accepted") or 0)
            if t.get("n_ctx"):
                context = (int(t.get("n_past") or 0), int(t["n_ctx"]))
            elif j.get("context_size"):
                context = (int(j.get("context_used") or 0), int(j["context_size"]))
        if engine and gen_n and gen_s > 0:
            parts.append(f"⟦timings.tokens_tokens_s|n=gen_n|speed=number(gen_n / gen_s)⟧")
        elif usage_n:
            gen = s["rag"] + s["reply"]
            parts.append(f"⟦timings.tokens|n=usage_n⟧" + (f"⟦timings.tokens_s_measured_here|speed=number(usage_n / gen)⟧" if gen > 0 else ""))
        if draft_n:
            parts.append(f"⟦timings.draft_accepted|x=100 * draft_ok / draft_n:.0f⟧")
        if context and context[0]:
            parts.append(f"⟦timings.context|thousands=thousands(context[0])|migliaia2=thousands(context[1])⟧")
        return " · ".join(parts)
