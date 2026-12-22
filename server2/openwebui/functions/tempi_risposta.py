"""
title: ⏱ Timings
description: Shows above every chat answer how long it took, from send to the end: model loading, choice of the tools (Auto tools), waiting, prompt reading, thinking, tools, reading of the tool results, answer, tokens per second measured by the engine, draft acceptance, context used. Long answers also send an ntfy notification.
version: 0.4.0
"""
# Filtro globale di Open WebUI: riga di stato sopra la risposta, che il modello non vede, con il tempo da quando si
# preme invio fino alla risposta completa e le parti intermedie. Installato da filtri/installa_tempi.py.
# Come misura:
#  - inlet: l'ora in cui Open WebUI riceve il messaggio (subito dopo l'invio), per message_id;
#  - stream: ogni pezzo della risposta, diviso per chiamata al modello (una risposta con strumenti fa più chiamate: la
#    prima, poi una dopo ogni giro di strumenti). Il tempo fra un token e il precedente va alla fase del token
#    (ragionamento se arriva in reasoning_content, risposta se in content o in una chiamata di strumento);
#  - il testo di caricamento di llama-swap («━━━━━ llama-swap loading model … Done! (12.3s) ━━━━━», sendLoadingState,
#    che Open WebUI passa a pezzi di 5 caratteri) dà il caricamento e non conta come ragionamento, in ogni chiamata
#    (un modello ricaricato dopo uno strumento non finisce nel ragionamento né nel calcolo dei token/s);
#  - i dati del motore a fine chiamata: llama.cpp/ik mandano `timings` (prompt_n, prompt_ms, predicted_n, predicted_ms,
#    draft_n, draft_n_accepted, n_past, n_ctx), Janas manda `usage.janas` (input_seconds, output_seconds, context_used,
#    context_size) con `usage.completion_tokens`. Da questi: lettura del prompt vera (anche per Janas), token/s
import asyncio
import re
import time

STATO = {}


def durata(s):
    s = max(0.0, s)
    if s < 10:
        return f"{s:.1f}".replace(".", ",") + " s"
    if s < 60:
        return f"{s:.0f} s"
    m, r = divmod(int(round(s)), 60)
    return f"{m} m {r} s" if r else f"{m} m"


def numero(x, cifre=1):
    return f"{x:.{cifre}f}".replace(".", ",")


def migliaia(n):
    if n >= 1024 and n % 1024 == 0:  # dimensioni del contesto: 32768 = 32k
        return f"{n // 1024}k"
    return f"{n / 1000:.1f}k".replace(".", ",") if n >= 1000 else str(n)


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
    def __init__(self):
        self.valves = None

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

    def inlet(self, body: dict, __metadata__: dict = None) -> dict:
        try:
            mid = (__metadata__ or {}).get("message_id")
            if mid:
                STATO.pop(mid, None)
                self._stato(mid)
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
        if emettitore:
            await emettitore({"type": "status", "data": {"description": self._riga(s, s["fine_t"]), "done": True}})

    def _riga(self, s, ora):
        cs = s["c"] or [{"inizio": s["t0"], "primo": None, "carica": 0.0, "t": None, "u": None}]
        parti = [f"⏱ {durata(ora - s['t0'])}"]
        auto = s.get("auto") or 0.0   # scelta di 🧰 Auto tools, prima della chiamata al modello
        if auto >= 0.05:
            parti.append(f"scelta strumenti {durata(auto)}")
        carica = sum(c["carica"] for c in cs)
        volte = sum(1 for c in cs if c["carica"])
        if carica:
            parti.append(f"caricamento {durata(carica)}" + (f" ({volte} volte)" if volte > 1 else ""))
        # prima chiamata: attesa e lettura del prompt
        c0 = cs[0]
        pre = (c0["primo"] if c0["primo"] is not None else ora) - c0["inizio"]
        resto = max(0.0, pre - c0["carica"] - auto)
        lettura = lettura_motore(c0)
        if lettura is not None:
            attesa = resto - lettura
            if attesa >= 0.5:
                parti.append(f"attesa {durata(attesa)}")
            dett = token_prompt(c0)
            if dett:
                nuovi, cache = dett
                vel = f" a {nuovi / lettura:.0f} token/s" if nuovi and lettura >= 0.2 else ""
                if cache:
                    parti.append(f"lettura {durata(lettura)} ({nuovi} {'token nuovo' if nuovi == 1 else 'token nuovi'}{vel}, {cache} già in memoria)")
                else:
                    parti.append(f"lettura {durata(lettura)} ({nuovi} token{vel})")
            else:
                parti.append(f"lettura {durata(lettura)}")
        else:
            parti.append(f"lettura {durata(resto)}")  # senza dati del motore: lettura e attesa insieme
        if s["rag"] >= 0.1:
            parti.append(f"ragionamento {durata(s['rag'])}")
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
            parti.append(f"strumenti {durata(strumenti)} ({s['chiamate']} {'chiamata' if s['chiamate'] == 1 else 'chiamate'})")
            if rilettura >= 0.1:
                parti.append(f"lettura dei risultati {durata(rilettura)}")
        parti.append(f"risposta {durata(s['risp'])}")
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
            parti.append(f"{gen_n} token, {numero(gen_n / gen_s)} token/s")
        elif usage_n:
            gen = s["rag"] + s["risp"]
            parti.append(f"{usage_n} token" + (f", {numero(usage_n / gen)} token/s (misurati qui)" if gen > 0 else ""))
        if bozza_n:
            parti.append(f"bozza accettata {100 * bozza_ok / bozza_n:.0f}%")
        if contesto and contesto[0]:
            parti.append(f"contesto {migliaia(contesto[0])} di {migliaia(contesto[1])}")
        return " · ".join(parti)
