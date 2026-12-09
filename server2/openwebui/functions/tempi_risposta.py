"""
title: ⏱ Timings
description: Shows above every chat answer how long it took, from send to the end: model loading, waiting, prompt reading, thinking, tools, answer, tokens per second.
version: 0.1.0
"""
# Filtro globale di Open WebUI: riga di stato sopra la risposta, che il modello non vede, con il tempo da quando si
# preme invio fino alla risposta completa e le parti intermedie. Installato da filtri/installa_tempi.py.
# Come misura:
#  - inlet: l'ora in cui Open WebUI riceve il messaggio (subito dopo l'invio), per message_id;
#  - stream: ogni pezzo della risposta. Il tempo fra un token e il precedente va alla fase del token (ragionamento se arriva
#    in reasoning_content, risposta se in content o in una chiamata di strumento). Il testo di caricamento di llama-swap
#    («━━━━━ llama-swap loading model … Done! (12.3s) ━━━━━», sendLoadingState, che Open WebUI passa a pezzi di 5 caratteri)
#    dà il caricamento e non conta come ragionamento;
#    il tempo fra una chiamata di strumento e il primo token della richiesta seguente va agli strumenti;
#  - i timings di llama.cpp/ik nell'ultimo pezzo danno i token del prompt, il tempo di lettura vero e i token generati;
#    il resto del tempo prima del primo token è attesa (un'altra richiesta in corso sullo stesso modello, la coda);
#  - Open WebUI chiede l'uso dei token: timings e usage arrivano in un pezzo a parte, senza choices, subito DOPO il pezzo con
#    finish_reason; la riga di stato parte con quel pezzo (o 3 s dopo la fine, se non arriva).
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


class Filter:
    def __init__(self):
        self.valves = None

    def _stato(self, mid):
        ora = time.time()
        for k in [k for k, v in STATO.items() if ora - v["t0"] > 3 * 3600]:
            STATO.pop(k, None)
        return STATO.setdefault(mid, {"t0": ora, "prev": ora, "nuova": True, "chiamate": 0, "carica": 0.0,
                                      "in_carica": False, "pre": None, "rag": 0.0, "risp": 0.0, "strumenti": 0.0,
                                      "ultima": None, "prompt_n": 0, "prompt_ms": 0.0, "prompt_ms_primo": None, "prompt_n_primo": 0,
                                      "pred_n": 0, "pred_ms": 0.0, "pezzi": 0, "usage": 0, "prompt_tot": None, "cache": 0,
                                      "fine_t": None, "emessa": False})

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
            await self._pezzo(event, __event_emitter__, __message_id__ or (__metadata__ or {}).get("message_id"))
        except Exception:
            pass
        return event

    async def _pezzo(self, event, emettitore, mid):
        if not mid or not isinstance(event, dict):
            return
        s = self._stato(mid)
        ora = time.time()
        t = event.get("timings") or {}
        if t:
            s["prompt_n"] += int(t.get("prompt_n") or 0)
            s["prompt_ms"] += float(t.get("prompt_ms") or 0)
            if s["prompt_ms_primo"] is None:
                s["prompt_ms_primo"] = float(t.get("prompt_ms") or 0)
                s["prompt_n_primo"] = int(t.get("prompt_n") or 0)
            s["pred_n"] += int(t.get("predicted_n") or 0)
            s["pred_ms"] += float(t.get("predicted_ms") or 0)
        u = event.get("usage") or {}
        if u.get("completion_tokens"):
            s["usage"] += int(u["completion_tokens"])
        if u.get("prompt_tokens") and s["prompt_tot"] is None:
            s["prompt_tot"] = int(u["prompt_tokens"])
            s["cache"] = int((u.get("prompt_tokens_details") or {}).get("cached_tokens") or 0)
        if not event.get("choices"):
            if s["fine_t"] is not None and (t or u):
                await self._emetti(s, mid, emettitore)
            return
        scelta = event["choices"][0] or {}
        delta = scelta.get("delta") or {}
        rag = delta.get("reasoning_content") or delta.get("reasoning") or ""
        testo = delta.get("content") or ""
        # testo di caricamento di llama-swap: arriva a pezzetti (Open WebUI lo spezza), quindi si legge il testo accumulato
        if rag and s["pre"] is None and s["chiamate"] == 0 and not s.get("fine_carica"):
            s["buf"] = s.get("buf", "") + rag
            b = s["buf"].lstrip()
            if b.startswith("━"):
                m = re.search(r"Done! \((\d+(?:\.\d+)?)s\)[^━]*━", b)
                if m:
                    s["carica"] = float(m.group(1))
                    s["fine_carica"] = ora
                s["prev"] = ora
                return
            if b == "":
                return
        if s.get("fine_carica") and s["pre"] is None and not (rag + testo).strip("━ \n") and not delta.get("tool_calls"):
            s["prev"] = ora  # la chiusura del testo di caricamento
            return
        tipo = "rag" if rag.strip() else ("risp" if (testo or delta.get("tool_calls")) else None)
        if tipo:
            s["pezzi"] += 1
            if s["nuova"]:
                if s["pre"] is None:
                    s["pre"] = ora - s["t0"]
                else:
                    s["strumenti"] += ora - s["prev"]
                s["nuova"] = False
            else:
                s[tipo] += ora - s["prev"]
            s["ultima"] = tipo
            s["prev"] = ora
        fine = scelta.get("finish_reason")
        if fine == "tool_calls":
            if s["ultima"]:
                s[s["ultima"]] += ora - s["prev"]
            s["chiamate"] += 1
            s["nuova"] = True
            s["prev"] = ora
        elif fine:
            if s["ultima"] and not s["nuova"]:
                s[s["ultima"]] += ora - s["prev"]
            s["fine_t"] = ora
            if t or u:  # motori che mettono timings e usage nel pezzo finale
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
        parti = [f"⏱ {durata(ora - s['t0'])}"]
        pre = s["pre"] if s["pre"] is not None else ora - s["t0"]
        if s["carica"]:
            parti.append(f"caricamento {durata(s['carica'])}")
        resto = max(0.0, pre - s["carica"])
        if s["prompt_ms_primo"] is not None:
            lettura = s["prompt_ms_primo"] / 1000
            attesa = resto - lettura
            if attesa >= 1.5:
                parti.append(f"attesa {durata(attesa)}")
            if s["prompt_tot"] and s["cache"]:
                parti.append(f"lettura {durata(lettura)} ({s['prompt_n_primo']} {'token nuovo' if s['prompt_n_primo'] == 1 else 'token nuovi'}, {s['cache']} già in memoria)")
            else:
                parti.append(f"lettura {durata(lettura)} ({s['prompt_n_primo']} token)")
        else:
            parti.append(f"lettura {durata(resto)}")
        if s["rag"] >= 0.1:
            parti.append(f"ragionamento {durata(s['rag'])}")
        if s["chiamate"]:
            parti.append(f"strumenti {durata(s['strumenti'])} ({s['chiamate']} {'chiamata' if s['chiamate'] == 1 else 'chiamate'})")
        parti.append(f"risposta {durata(s['risp'])}")
        if s["pred_n"] and s["pred_ms"]:
            parti.append(f"{s['pred_n']} token, {numero(s['pred_n'] / (s['pred_ms'] / 1000))} token/s")
        elif s["usage"]:
            gen = s["rag"] + s["risp"]
            parti.append(f"{s['usage']} token" + (f", {numero(s['usage'] / gen)} token/s" if gen > 0 else ""))
        return " · ".join(parti)
