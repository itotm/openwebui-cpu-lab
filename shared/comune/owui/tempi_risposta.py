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

STATO = {}


def durata(s):
    s = max(0.0, s)
    if s < 10:
        return f"{s:.1f}".replace(".", "⟦comuni.decimale⟧") + " s"
    if s < 60:
        return f"{s:.0f} s"
    m, r = divmod(int(round(s)), 60)
    return f"{m} m {r} s" if r else f"{m} m"


def numero(x, cifre=1):
    return f"{x:.{cifre}f}".replace(".", "⟦comuni.decimale⟧")


def migliaia(n):
    if n >= 1024 and n % 1024 == 0:  # dimensioni del contesto: 32768 = 32k
        return f"{n // 1024}k"
    return f"{n / 1000:.1f}k".replace(".", "⟦comuni.decimale⟧") if n >= 1000 else str(n)


def lettura_motore(c):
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
        tot = int(u["prompt_tokens"])
        return (tot - cache, cache) if 0 < cache < tot else (tot, 0)
    return None


class Filter:
    class Valves(BaseModel):
        soglia_minuti: float = Field(default=@@NTFY_SOGLIA@@, title="⟦tempi.notifica_oltre_minuti⟧",
                                     description="⟦tempi.le_risposte_che_durano_piu⟧")
        ntfy_url: str = Field(default="https://ntfy.sh", title="🔔 Server ntfy")
        ntfy_topic: str = Field(default="", title="🔔 Topic ntfy", description="⟦tempi.vuoto_niente_notifiche⟧")
        indirizzo_chat: str = Field(default="@@INDIRIZZO_CHAT@@", title="⟦tempi.indirizzo_di_open_webui⟧",
                                    description="⟦tempi.per_aprire_la_chat_toccando⟧")
        nome_host: str = Field(default="@@NOME_HOST@@", title="⟦tempi.inizio_del_titolo⟧")

    def __init__(self):
        self.valves = self.Valves()

    def _stato(self, mid):
        ora = time.time()
        for k in [k for k, v in STATO.items() if ora - v["t0"] > 3 * 3600]:
            STATO.pop(k, None)
        return STATO.setdefault(mid, {"t0": ora, "prev": ora, "c": [], "aperta": False, "inizio_c": ora,
                                      "chiamate": 0, "rag": 0.0, "risp": 0.0, "ultima": None, "pezzi": 0,
                                      "fine_t": None, "emessa": False})

    def _chiamata(self, s):
        """La chiamata al modello in corso; ne apre una nuova al primo pezzo dopo l'inizio o dopo un giro di strumenti."""
        if not s["aperta"]:
            s["aperta"] = True
            s["c"].append({"inizio": s["t0"] if not s["c"] else s["inizio_c"], "primo": None, "carica": 0.0,
                           "fine_carica": False, "buf": "", "t": None, "u": None})
        return s["c"][-1]

    @staticmethod
    def _dati(c, t, u):
        if t:
            c["t"] = t
        if u:
            c["u"] = u

    async def inlet(self, body: dict, __metadata__: dict = None) -> dict:
        try:
            mid = (__metadata__ or {}).get("message_id")
            if mid:
                STATO.pop(mid, None)
                s = self._stato(mid)
                s["chat_id"] = (__metadata__ or {}).get("chat_id") or ""
                s["modello"] = str(body.get("model") or "")
                domanda = ""
                for m in reversed(body.get("messages") or []):
                    if m.get("role") == "user":
                        c = m.get("content")
                        if isinstance(c, list):
                            c = " ".join(p.get("text", "") for p in c if isinstance(p, dict) and p.get("type") == "text")
                        domanda = " ".join(str(c or "").split())
                        break
                s["domanda"] = domanda
        except Exception:
            pass
        return body

    async def stream(self, event: dict, __event_emitter__=None, __message_id__=None, __metadata__=None) -> dict:
        try:
            mid = __message_id__ or (__metadata__ or {}).get("message_id")
            if mid in STATO and (__metadata__ or {}).get("auto_strumenti_s"):   # durata di 🧰 Auto tools
                STATO[mid]["auto"] = float(__metadata__["auto_strumenti_s"])
            await self._pezzo(event, __event_emitter__, mid)
        except Exception:
            pass
        return event

    async def _pezzo(self, event, emettitore, mid):
        if not mid or not isinstance(event, dict):
            return
        s = self._stato(mid)
        ora = time.time()
        t = event.get("timings") or {}
        u = event.get("usage") or {}
        if not t and u.get("predicted_n") is not None:  # timings messi dentro usage
            t = u
        if not event.get("choices"):  # pezzo dei dati del motore: sono della chiamata appena finita
            if s["c"]:
                self._dati(s["c"][-1], t, u)
            if s["fine_t"] is not None and (t or u):
                await self._emetti(s, mid, emettitore)
            return
        scelta = event["choices"][0] or {}
        delta = scelta.get("delta") or {}
        rag = delta.get("reasoning_content") or delta.get("reasoning") or ""
        testo = delta.get("content") or ""
        c = self._chiamata(s)
        self._dati(c, t, u)
        # testo di caricamento di llama-swap: arriva a pezzetti (Open WebUI lo spezza), quindi si legge il testo accumulato
        if rag and c["primo"] is None and not c["fine_carica"]:
            c["buf"] += rag
            b = c["buf"].lstrip()
            if b.startswith("━"):
                m = re.search(r"Done! \((\d+(?:\.\d+)?)s\)[^━]*━", b)
                if m:
                    c["carica"] = float(m.group(1))
                    c["fine_carica"] = True
                return
            if b == "":
                return
        if c["fine_carica"] and c["primo"] is None and not (rag + testo).strip("━ \n") and not delta.get("tool_calls"):
            return  # la chiusura del testo di caricamento
        tipo = "rag" if rag.strip() else ("risp" if (testo or delta.get("tool_calls")) else None)
        if tipo:
            s["pezzi"] += 1
            if c["primo"] is None:
                c["primo"] = ora
            else:
                s[tipo] += ora - s["prev"]
            s["ultima"] = tipo
            s["prev"] = ora
        fine = scelta.get("finish_reason")
        if fine and c["primo"] is not None and s["ultima"]:
            s[s["ultima"]] += ora - s["prev"]
            s["prev"] = ora
        if fine == "tool_calls":
            s["chiamate"] += 1
            s["aperta"] = False
            s["inizio_c"] = ora
            s["ultima"] = None
            s["prev"] = ora
        elif fine:
            s["fine_t"] = ora
            if c["t"] or c["u"]:  # motori che mettono timings e usage nel pezzo finale
                await self._emetti(s, mid, emettitore)
            else:
                asyncio.get_running_loop().create_task(self._dopo(s, mid, emettitore))

    async def _dopo(self, s, mid, emettitore):
        await asyncio.sleep(3)
        await self._emetti(s, mid, emettitore)

    async def _emetti(self, s, mid, emettitore):
        if s["emessa"]:
            return
        s["emessa"] = True
        STATO.pop(mid, None)
        riga = self._riga(s, s["fine_t"])
        if emettitore:
            await emettitore({"type": "status", "data": {"description": riga, "done": True}})
        try:
            v = self.valves
            soglia = float(v.soglia_minuti) * 60
            chat = s.get("chat_id") or ""
            if v.ntfy_topic.strip() and soglia > 0 and s["fine_t"] - s["t0"] > soglia and chat and not chat.startswith("local:"):
                asyncio.get_running_loop().create_task(self._notifica(s, riga))
        except Exception:
            pass

    async def _notifica(self, s, riga):
        """POST JSON a ntfy (il JSON porta bene accenti ed emoji, le intestazioni HTTP no)."""
        try:
            v = self.valves
            chat = s["chat_id"]
            titolo_chat = ""
            try:
                from open_webui.models.chats import Chats
                c = await Chats.get_chat_by_id(chat)
                titolo_chat = (c.title or "").strip() if c else ""
            except Exception:
                pass
            if titolo_chat.lower() in ("", "new chat", "⟦tempi.nuova_chat⟧"):
                titolo_chat = s.get("domanda", "")
            if len(titolo_chat) > 120:
                titolo_chat = titolo_chat[:117].rstrip() + "…"
            corpo = {
                "topic": v.ntfy_topic.strip(),
                "title": f"⟦tempi.risposta_pronta_dopo|v=v.nome_host.strip()|durata=durata(s['fine_t'] - s['t0'])⟧",
                "message": "\n".join(x for x in (titolo_chat, s.get("modello", ""), riga.removeprefix("⏱ ")) if x),
                "priority": 3,
                "tags": ["white_check_mark"],
            }
            if v.indirizzo_chat.strip():
                corpo["click"] = f"{v.indirizzo_chat.strip().rstrip('/')}/c/{chat}"
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=20)) as sessione:
                async with sessione.post(v.ntfy_url.strip().rstrip("/") or "https://ntfy.sh", json=corpo) as r:
                    await r.read()
        except Exception:
            pass


    def _riga(self, s, ora):
        cs = s["c"] or [{"inizio": s["t0"], "primo": None, "carica": 0.0, "t": None, "u": None}]
        parti = [f"⏱ {durata(ora - s['t0'])}"]
        auto = s.get("auto") or 0.0   # scelta di 🧰 Auto tools, prima della chiamata al modello
        if auto >= 0.05:
            parti.append(f"⟦tempi.scelta_strumenti|durata=durata(auto)⟧")
        carica = sum(c["carica"] for c in cs)
        volte = sum(1 for c in cs if c["carica"])
        if carica:
            parti.append(f"⟦tempi.caricamento|durata=durata(carica)⟧" + (f"⟦tempi.volte|volte=volte⟧" if volte > 1 else ""))
        # prima chiamata: attesa e lettura del prompt
        c0 = cs[0]
        pre = (c0["primo"] if c0["primo"] is not None else ora) - c0["inizio"]
        resto = max(0.0, pre - c0["carica"] - auto)
        lettura = lettura_motore(c0)
        if lettura is not None:
            attesa = resto - lettura
            if attesa >= 0.5:
                parti.append(f"⟦tempi.attesa|durata=durata(attesa)⟧")
            dett = token_prompt(c0)
            if dett:
                nuovi, cache = dett
                vel = f"⟦tempi.a_token_s|nuovi=nuovi / lettura:.0f⟧" if nuovi and lettura >= 0.2 else ""
                if cache:
                    parti.append(f"⟦tempi.lettura_gia_in_memoria|durata=durata(lettura)|nuovi=nuovi|token="⟦tempi.token_nuovo⟧" if nuovi == 1 else "⟦tempi.token_nuovi⟧"|vel=vel|cache=cache⟧")
                else:
                    parti.append(f"⟦tempi.lettura_token|durata=durata(lettura)|nuovi=nuovi|vel=vel⟧")
            else:
                parti.append(f"⟦tempi.lettura|durata=durata(lettura)⟧")
        else:
            parti.append(f"⟦tempi.lettura|durata=durata(resto)⟧")  # senza dati del motore: lettura e attesa insieme
        if s["rag"] >= 0.1:
            parti.append(f"⟦tempi.ragionamento|durata=durata(s['rag'])⟧")
        # chiamate dopo gli strumenti: esecuzione degli strumenti e lettura dei loro risultati
        if s["chiamate"]:
            strumenti = rilettura = 0.0
            for c in cs[1:]:
                pre_k = max(0.0, (c["primo"] if c["primo"] is not None else ora) - c["inizio"] - c["carica"])
                l_k = lettura_motore(c) if c["primo"] is not None else None
                if l_k is not None and l_k <= pre_k + 0.5:
                    rilettura += min(l_k, pre_k)
                    strumenti += max(0.0, pre_k - l_k)
                else:
                    strumenti += pre_k
            parti.append(f"⟦tempi.strumenti|durata=durata(strumenti)|s=s['chiamate']|chiamata="⟦tempi.chiamata⟧" if s['chiamate'] == 1 else "⟦tempi.chiamate⟧"⟧")
            if rilettura >= 0.1:
                parti.append(f"⟦tempi.lettura_dei_risultati|durata=durata(rilettura)⟧")
        parti.append(f"⟦tempi.risposta|durata=durata(s['risp'])⟧")
        # token/s: tempo di generazione misurato dal motore, chiamata per chiamata; se manca, quello misurato qui
        gen_n, gen_s, motore, usage_n = 0, 0.0, True, 0
        bozza_n = bozza_ok = 0
        contesto = None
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
            elif c["primo"] is not None:
                motore = False
            bozza_n += int(t.get("draft_n") or 0)
            bozza_ok += int(t.get("draft_n_accepted") or 0)
            if t.get("n_ctx"):
                contesto = (int(t.get("n_past") or 0), int(t["n_ctx"]))
            elif j.get("context_size"):
                contesto = (int(j.get("context_used") or 0), int(j["context_size"]))
        if motore and gen_n and gen_s > 0:
            parti.append(f"⟦tempi.token_e_velocita|n=gen_n|velocita=numero(gen_n / gen_s)⟧")
        elif usage_n:
            gen = s["rag"] + s["risp"]
            parti.append(f"⟦tempi.token_soli|n=usage_n⟧" + (f"⟦tempi.misurati_qui|velocita=numero(usage_n / gen)⟧" if gen > 0 else ""))
        if bozza_n:
            parti.append(f"⟦tempi.bozza_accettata|x=100 * bozza_ok / bozza_n:.0f⟧")
        if contesto and contesto[0]:
            parti.append(f"⟦tempi.contesto_di|migliaia=migliaia(contesto[0])|migliaia2=migliaia(contesto[1])⟧")
        return " · ".join(parti)
