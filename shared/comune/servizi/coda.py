#!/usr/bin/env python3
"""Coda unica davanti a llama-swap: un lavoro pesante per volta, in ordine di arrivo.
I modelli di supporto (SUPPORTO: posti «aiutanti» e «piccoli», embedding, sfondo) passano sempre, anche durante un lavoro.
- /v1/* con un modello pesante: il turno dura quanto la risposta. Se la risposta è in streaming, chi aspetta riceve un commento SSE ogni 10 s.
- /upstream/<modello pesante>/*: il lavoro è la richiesta «segnaposto» degli strumenti (POST a pezzi, tenuta aperta fino alla fine): si ferma
  qui e tiene il turno; le altre richieste a quel modello passano durante il suo turno. Senza segnaposto il turno dura la singola richiesta.
- Intestazione X-Lavoro: un codice scelto dallo strumento, uguale nel segnaposto e nelle altre richieste dello stesso lavoro. Distingue due
  lavori sullo stesso modello e lascia che un lavoro usi più modelli senza rimettersi in fila.
- /coda/turno/<nome>: un segnaposto per un programma fuori da llama-swap (ace-server).
- Un modello di supporto che deve caricarsi durante un lavoro: prima si chiudono i modelli pesanti fermi, finché ci sta. llama-swap v283 non
  conta le richieste a /upstream come lavoro in corso e potrebbe chiudere proprio il modello che lavora.
- Se chi ha il turno chiude la connessione, il turno passa subito al prossimo. GET /coda dice chi lavora e chi aspetta.
GET /coda?lavoro=<codice> dice quanti ha davanti. Chiave: la stessa di llama-swap (LLAMA_API_KEY o /etc/llama/api-key).
Uso: coda.py --porta 8080 --swap http://127.0.0.1:8081 --config /etc/llama-swap/config.yaml"""
import argparse, asyncio, json, os, re, time
from urllib.parse import unquote
import aiohttp, yaml
from aiohttp import web

SALTO = {"connection", "keep-alive", "transfer-encoding", "te", "trailer", "upgrade", "host", "content-length", "proxy-authorization"}
SUPPORTO_POSTI, SUPPORTO = {"aiutanti", "piccoli"}, {"embeddinggemma-2", "img-sfondo"}
SILENZIO = 60      # secondi senza un byte dal segnaposto (ne manda uno ogni 2): chi lo teneva è morto


class Modelli:
    """id e alias di config.yaml, riletto quando cambia."""
    def __init__(s, file): s.file, s.quando, s.nomi, s.leggeri, s.posti, s.pool, s.costo = file, None, {}, set(), {}, {}, {}
    def leggi(s):
        m = os.stat(s.file).st_mtime
        if m == s.quando: return
        try:
            tutto = yaml.safe_load(open(s.file, encoding="utf-8")); d = tutto["models"]
            pool = tutto["routing"]["router"]["settings"]["capacity"]["pools"]
        except Exception as e:
            if s.quando is None: raise
            print("⟦messaggi.config_illeggibile_tengo_quella_di⟧", e, flush=True); return
        s.quando = m; s.nomi = {a: k for k, v in d.items() for a in [k, *(v.get("aliases") or [])]}
        s.pool = pool; s.posti = {k: v.get("capacities") or {} for k, v in d.items()}; s.costo = {k: v.get("evict_cost") or 1 for k, v in d.items()}
        s.leggeri = {k for k, v in d.items() if k in SUPPORTO or SUPPORTO_POSTI & set(v.get("capacities") or {})}
    def pesante(s, nome):
        """id del modello se deve fare la coda, None se è di supporto o sconosciuto (risponde llama-swap)."""
        s.leggi(); k = s.nomi.get(str(nome or "")); return None if k is None or k in s.leggeri else k
    def da_chiudere(s, nuovo, caricati, al_lavoro):
        """Modelli pesanti fermi da chiudere (i meno costosi prima) perché «nuovo» ci stia; [] se ci sta già o se non basterebbe."""
        def ci_sta(m): return all(sum(s.posti.get(x, {}).get(p, 0) for x in [*m, nuovo]) <= n for p, n in s.pool.items())
        # contano anche i modelli di supporto fermi, che costano meno di tutti: prima si
        # chiude l'altro aiutante (si ricarica in 3 s) e la chat resta caricata. Quelli tolti senza bisogno si rimettono.
        restano, via = list(caricati), []
        for m in sorted((x for x in caricati if x not in al_lavoro), key=lambda x: s.costo.get(x, 1)):
            if ci_sta(restano): break
            restano.remove(m); via.append(m)
        if not ci_sta(restano): return []
        for m in sorted(via, key=lambda x: -s.costo.get(x, 1)):
            if ci_sta([*restano, m]): restano.append(m); via.remove(m)
        return via


class Turno:
    def __init__(s, modello, cosa, codice=""):
        s.modello, s.cosa, s.codice, s.modelli, s.da, s.via = modello, cosa, codice, {modello}, time.time(), asyncio.Event()


class Coda:
    def __init__(s): s.fila = []          # il primo è quello che lavora
    def entra(s, modello, cosa, codice=""):
        t = Turno(modello, cosa, codice); s.fila.append(t)
        if len(s.fila) == 1: s._parte()
        return t
    def _parte(s): s.fila[0].via.set(); s.fila[0].da = time.time()
    def esce(s, t):
        primo = s.fila and s.fila[0] is t
        if t in s.fila: s.fila.remove(t)
        if primo and s.fila: s._parte()
    def cerca(s, modello, codice=""):
        """Il lavoro a cui appartiene una richiesta: per codice, o (strumenti senza codice) il primo senza codice su quel modello."""
        if codice and (t := next((t for t in s.fila if t.codice == codice), None)): return t
        return next((t for t in s.fila if t.cosa == "lavoro" and t.modello == modello and not t.codice), None)
    def stato(s):
        f = lambda t: {"modello": t.modello, "cosa": t.cosa, "da_s": round(time.time() - t.da)}
        return {"lavora": f(s.fila[0]) if s.fila else None, "aspettano": [f(t) for t in s.fila[1:]]}


def crea(swap, config):
    modelli, coda, posto = Modelli(config), Coda(), asyncio.Lock(); modelli.leggi()
    chiave = os.environ.get("LLAMA_API_KEY") or (open("/etc/llama/api-key").read().strip() if os.path.exists("/etc/llama/api-key") else "")
    app = web.Application(client_max_size=2 ** 30); app["coda"] = coda

    async def sessione(app):
        app["http"] = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=None, sock_connect=15), auto_decompress=False,
                                            connector=aiohttp.TCPConnector(limit=0, force_close=True))
        yield; await app["http"].close()
    app.cleanup_ctx.append(sessione)

    def negato(req):
        if chiave and req.headers.get("Authorization", "") != f"Bearer {chiave}": return web.json_response({"error": {"message": "⟦messaggi.chiave_non_valida⟧"}}, status=401)

    async def fai_posto(nome):
        """Prima di caricare un modello di supporto durante un lavoro (vedi sopra). In caso di dubbio non fa niente."""
        nome = modelli.nomi.get(str(nome or ""))
        if nome is None or not coda.fila: return
        testate = {"Authorization": f"Bearer {chiave}"} if chiave else {}
        async with posto:
            try:
                async with app["http"].get(swap + "/running", headers=testate, timeout=aiohttp.ClientTimeout(total=5)) as r:
                    su = [m["model"] for m in (await r.json(content_type=None))["running"]]
                if nome in su or not coda.fila: return
                lavoro = coda.fila[0]
                for m in modelli.da_chiudere(nome, su, lavoro.modelli):
                    if not coda.fila or coda.fila[0] is not lavoro: return   # finito nel frattempo
                    print(f"⟦messaggi.chiudo_fermo_serve_posto_per|m=m|nome=nome|lavoro=lavoro.modello⟧", flush=True)
                    async with app["http"].post(f"{swap}/api/models/unload/{m}", headers=testate, timeout=aiohttp.ClientTimeout(total=30)) as r: await r.read()
            except (aiohttp.ClientError, asyncio.TimeoutError, KeyError, ValueError) as e: print("fai_posto:", repr(e), flush=True)

    async def passa(req, corpo=None, risposta=None):
        """Gira la richiesta a llama-swap e rimanda la risposta man mano. risposta: SSE già cominciata mentre si aspettava."""
        testate = [(k, v) for k, v in req.headers.items() if k.lower() not in SALTO]
        dati = corpo if corpo is not None else (req.content if req.can_read_body else None)
        if corpo is None and dati is not None and req.content_length is not None:      # senza, aiohttp manda a pezzi: img-sfondo legge Content-Length
            testate.append(("Content-Length", str(req.content_length)))
        try:
            async with app["http"].request(req.method, swap + req.raw_path, headers=testate, data=dati, allow_redirects=False) as r:
                if risposta is None:
                    risposta = web.StreamResponse(status=r.status, reason=r.reason)
                    for k, v in r.headers.items():
                        if k.lower() not in SALTO: risposta.headers.add(k, v)
                    if r.content_length is not None: risposta.content_length = r.content_length
                    await risposta.prepare(req)
                elif r.status != 200:      # la testata 200 è già partita: l'errore va nel flusso
                    testo = (await r.read()).decode("utf-8", "replace")[:2000]
                    await risposta.write(b"data: " + json.dumps({"error": {"message": testo, "code": r.status}}).encode() + b"\n\ndata: [DONE]\n\n")
                    await risposta.write_eof(); return risposta
                async for pezzo in r.content.iter_any(): await risposta.write(pezzo)
                await risposta.write_eof(); return risposta
        except aiohttp.ClientConnectorError:
            if risposta is not None: raise
            return web.json_response({"error": {"message": "⟦messaggi.llama_swap_muto⟧"}}, status=502)

    async def segnaposto(req, modello):
        if n := negato(req): return n
        codice = req.headers.get("X-Lavoro", "")
        t = None if codice and coda.cerca(None, codice) else coda.entra(modello, "lavoro", codice)     # None: è dentro un lavoro che ha già il turno
        try:
            while await asyncio.wait_for(req.content.readany(), SILENZIO): pass
            return web.Response(text="ok")
        except (asyncio.TimeoutError, ConnectionError, aiohttp.ClientError): return web.Response(status=408)
        finally:
            if t: coda.esce(t)

    async def turno(req): return await segnaposto(req, req.match_info["nome"])

    async def upstream(req):
        nome = modelli.pesante(unquote(req.match_info["modello"]))
        if nome is None: await fai_posto(unquote(req.match_info["modello"])); return await passa(req)
        if req.method == "POST" and "chunked" in req.headers.get("Transfer-Encoding", "").lower() and req.content_type == "application/octet-stream":
            return await segnaposto(req, nome)
        codice = req.headers.get("X-Lavoro", "")
        while (t := coda.cerca(nome, codice)) and not t.via.is_set():     # lo strumento ha un segnaposto in fila: aspetta con lui
            try: await asyncio.wait_for(t.via.wait(), 2)
            except asyncio.TimeoutError: pass
        if t: t.modelli.add(nome); return await passa(req)
        t = coda.entra(nome, "richiesta")
        try: await t.via.wait(); return await passa(req)
        finally: coda.esce(t)

    async def v1(req):
        if req.method != "POST": return await passa(req)
        corpo = await req.read(); nome, flusso = None, False
        if req.content_type == "application/json":
            try: d = json.loads(corpo); nome, flusso = d.get("model"), d.get("stream") is True
            except (ValueError, AttributeError): pass
        elif req.content_type == "multipart/form-data":
            m = re.search(rb'name="model"\r\n(?:[^\r\n]+\r\n)*\r\n([^\r\n]+)', corpo); nome = m and m[1].decode("utf-8", "replace")
        chiesto, nome = nome, modelli.pesante(nome)
        if nome is None: await fai_posto(chiesto); return await passa(req, corpo)
        if (c := req.headers.get("X-Lavoro", "")) and (t := coda.cerca(None, c)) and t.via.is_set(): t.modelli.add(nome); return await passa(req, corpo)
        t, risposta = coda.entra(nome, "chat"), None
        try:
            while not t.via.is_set():
                try: await asyncio.wait_for(t.via.wait(), 10)
                except asyncio.TimeoutError:
                    if not flusso: continue
                    if risposta is None:
                        risposta = web.StreamResponse(headers={"Content-Type": "text/event-stream", "Cache-Control": "no-cache"}); await risposta.prepare(req)
                    await risposta.write(b": in coda\n\n")
            return await passa(req, corpo, risposta)
        finally: coda.esce(t)

    async def altro(req): return await passa(req)
    async def stato(req):
        if n := negato(req): return n
        d = coda.stato()
        if c := req.query.get("lavoro"): d["davanti"] = next((i for i, t in enumerate(coda.fila) if t.codice == c), None)
        return web.json_response(d)
    app.router.add_get("/coda", stato)
    app.router.add_post("/coda/turno/{nome}", turno)
    app.router.add_route("*", "/upstream/{modello}/{resto:.*}", upstream)
    app.router.add_route("*", "/v1/{resto:.*}", v1)
    app.router.add_route("*", "/{resto:.*}", altro)
    return app


if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("--porta", type=int, default=8080); a.add_argument("--host", default=None, help="⟦messaggi.di_serie_tutti_gli_indirizzi⟧")
    a.add_argument("--swap", default="http://127.0.0.1:8081"); a.add_argument("--config", default="/etc/llama-swap/config.yaml"); a = a.parse_args()
    web.run_app(crea(a.swap.rstrip("/"), a.config), host=a.host, port=a.porta, handler_cancellation=True, access_log=None, print=None)
