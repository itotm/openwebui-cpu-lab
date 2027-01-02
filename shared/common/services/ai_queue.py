#!/usr/bin/env python3
"""The single queue in front of llama-swap: one heavy job at a time.

Support models (pools "helpers" and "small", embeddings, background removal) always pass, also during a job.
Order: a chat that arrives goes ahead of everything that waits, behind the other waiting chats; the job at work is never interrupted.
Everything else is in order of arrival. A chat is a POST to /v1/chat/completions without X-Job; the requests of a book translation
(User-Agent Novel-Translator) are not: they follow one another for hours and would keep every other job waiting.
- /v1/* with a heavy model: the turn lasts as long as the answer. With streaming, who waits receives an SSE comment every 10 s.
- /upstream/<heavy model>/*: the job is the "placeholder" request of the tools (a POST in chunks, kept open until the end): it stops here and
  holds the turn; the other requests for that model pass during its turn. Without a placeholder the turn is the single request.
- /sdcpp/v1/img_gen and vid_gen: same rules, the model is in the JSON body. State and cancellation of those jobs always pass.
- Header X-Job: a code chosen by the tool, the same in the placeholder and in the other requests of the job. It tells apart two jobs on the
  same model and lets a job use several models without queueing again.
- POST /queue/turn/<name>: a placeholder for a program outside llama-swap (ace-server).
- POST /queue/outcome/<code>: the tool says how its job ended, before it closes the placeholder.
- A support model that has to load during a job: the idle heavy models are closed first, until it fits. llama-swap does not count the requests
  to /upstream as work in progress and could close the very model that is working.
- If who has the turn closes the connection, the turn passes at once to the next.
GET /queue says who works and who waits; GET /queue?job=<code> also how many are ahead of it. GET /queue/history[?days=N]: summary of the past
turns, by kind and by model. Key: the one of llama-swap (LLAMA_API_KEY or /etc/llama/api-key).
Usage: ai_queue.py --port 8080 --swap http://127.0.0.1:8081 --config /etc/llama-swap/config.yaml --history ~/ai-queue/history.db"""
import argparse
import asyncio
import json
import os
import re
import sqlite3
import statistics
import time
from urllib.parse import unquote

import aiohttp
import yaml
from aiohttp import web

HOP_HEADERS = {"connection", "keep-alive", "transfer-encoding", "te", "trailer", "upgrade", "host", "content-length", "proxy-authorization"}
SUPPORT_POOLS, SUPPORT_MODELS = {"helpers", "small"}, {"embeddinggemma-2", "img-background"}
SILENCE = 60          # seconds without a byte from the placeholder (it sends one every 2): who held it is dead
MEMORY_EVERY = 5      # seconds between two readings of the memory of the models at work
BOOK_AGENT = "Novel-Translator"
OUTCOMES = {"completed", "failed", "stopped"}


class Models:
    """ids and aliases of config.yaml, read again when it changes."""

    def __init__(self, file):
        self.file, self.read_at = file, None
        self.names, self.light, self.needs, self.pools, self.cost = {}, set(), {}, {}, {}

    def read(self):
        changed = os.stat(self.file).st_mtime
        if changed == self.read_at:
            return
        try:
            config = yaml.safe_load(open(self.file, encoding="utf-8"))
            models = config["models"]
            pools = config["routing"]["router"]["settings"]["capacity"]["pools"]
        except Exception as e:
            if self.read_at is None:
                raise
            print("⟦messages.unreadable_config_keeping_previous_one⟧", e, flush=True)
            return
        self.read_at, self.pools = changed, pools
        self.names = {alias: k for k, v in models.items() for alias in [k, *(v.get("aliases") or [])]}
        self.needs = {k: v.get("capacities") or {} for k, v in models.items()}
        self.cost = {k: v.get("evict_cost") or 1 for k, v in models.items()}
        self.light = {k for k in models if k in SUPPORT_MODELS or SUPPORT_POOLS & set(self.needs[k])}

    def heavy(self, name):
        """id of the model if it has to queue, None if it is a support model or unknown (llama-swap answers)."""
        self.read()
        k = self.names.get(str(name or ""))
        return None if k is None or k in self.light else k

    def to_close(self, new, loaded, at_work):
        """Idle models to close (the cheapest first) so that «new» fits; [] if it fits already or if that would not be enough."""
        def fits(models):
            return all(sum(self.needs.get(x, {}).get(pool, 0) for x in [*models, new]) <= size for pool, size in self.pools.items())

        # the idle support models count too, and cost less than all: the other helper is closed first (it loads again in 3 s)
        # and the chat stays loaded. Those closed without need are put back.
        left, closing = list(loaded), []
        for m in sorted((x for x in loaded if x not in at_work), key=lambda x: self.cost.get(x, 1)):
            if fits(left):
                break
            left.remove(m)
            closing.append(m)
        if not fits(left):
            return []
        for m in sorted(closing, key=lambda x: -self.cost.get(x, 1)):
            if fits([*left, m]):
                left.append(m)
                closing.remove(m)
        return closing


class Turn:
    def __init__(self, model, kind, code=""):
        self.model, self.kind, self.code, self.models = model, kind, code, {model}
        self.arrived, self.started = time.time(), None
        self.go = asyncio.Event()
        self.ahead = self.overtaken = 0       # turns ahead on arrival; chats that passed in front of it
        self.outcome, self.http, self.memory = None, None, {}      # memory: model -> [anonymous, file] bytes, the highest seen


class Queue:
    def __init__(self, on_end=None):
        self.turns, self.on_end = [], on_end      # the first turn is the one at work

    def enter(self, model, kind, code=""):
        t = Turn(model, kind, code)
        place = len(self.turns)
        if kind == "chat" and place > 1:
            place = next((i for i, x in enumerate(self.turns) if i and x.kind != "chat"), place)
            for x in self.turns[place:]:
                x.overtaken += 1
        t.ahead = place
        self.turns.insert(place, t)
        if place == 0:
            self._start()
        return t

    def _start(self):
        self.turns[0].started = time.time()
        self.turns[0].go.set()

    def leave(self, t):
        if t not in self.turns:
            return
        first = self.turns[0] is t
        self.turns.remove(t)
        if first and self.turns:
            self._start()
        if self.on_end:
            self.on_end(t)

    def find(self, model, code=""):
        """The job a request belongs to: by code, or (tools without a code) the first without a code on that model."""
        if code and (t := next((t for t in self.turns if t.code == code), None)):
            return t
        return next((t for t in self.turns if t.kind == "job" and t.model == model and not t.code), None)

    def state(self):
        now = time.time()
        rows = [{"model": t.model, "kind": t.kind, "seconds": round(now - (t.started or t.arrived))} for t in self.turns]
        return {"running": rows[0] if rows else None, "waiting": rows[1:]}


class History:
    """One row per turn in SQLite. No texts: no prompts, titles, file names or users. If the file cannot be opened or written the queue
    goes on working: the turn is lost and the reason is printed once."""
    TABLES = """
        CREATE TABLE IF NOT EXISTS turns (id INTEGER PRIMARY KEY, arrived REAL, started REAL, ended REAL, kind TEXT, model TEXT, models TEXT,
                                          ahead INTEGER, overtaken INTEGER, outcome TEXT, http INTEGER);
        CREATE TABLE IF NOT EXISTS memory (turn INTEGER REFERENCES turns(id), model TEXT, anonymous INTEGER, file INTEGER);
        CREATE INDEX IF NOT EXISTS turns_arrived ON turns(arrived);"""

    def __init__(self, file):
        self.file, self.failed, self.writes = os.path.expanduser(file or ""), "", set()

    def _open(self):
        db = sqlite3.connect(self.file, timeout=5)
        db.executescript(self.TABLES)
        return db

    def add(self, t):
        """Called in the event loop: writes in a thread and does not wait for it."""
        if not self.file:
            return
        row = (t.arrived, t.started, time.time(), t.kind, t.model, json.dumps(sorted(t.models)), t.ahead, t.overtaken, t.outcome or "unknown", t.http)
        task = asyncio.ensure_future(asyncio.to_thread(self._write, row, {m: tuple(v) for m, v in t.memory.items()}))
        self.writes.add(task)
        task.add_done_callback(self.writes.discard)

    def _write(self, row, memory):
        try:
            db = self._open()
            try:
                with db:
                    turn = db.execute("INSERT INTO turns (arrived, started, ended, kind, model, models, ahead, overtaken, outcome, http) "
                                      "VALUES (?,?,?,?,?,?,?,?,?,?)", row).lastrowid
                    db.executemany("INSERT INTO memory VALUES (?,?,?,?)", [(turn, m, *v) for m, v in memory.items()])
            finally:
                db.close()
            self.failed = ""
        except (sqlite3.Error, OSError) as e:
            if str(e) != self.failed:
                print("history:", self.file, repr(e), flush=True)
            self.failed = str(e)

    def summary(self, days, declared):
        """{"turns", "since", "kinds": {kind: …}, "models": {model: … + memory in GiB}}. Seconds are median and highest."""
        db = self._open()
        try:
            since = time.time() - days * 86400 if days else 0
            rows = db.execute("SELECT kind, model, arrived, started, ended, outcome, overtaken FROM turns WHERE arrived >= ? ORDER BY arrived", (since,)).fetchall()
            memory = db.execute("SELECT m.model, MAX(m.anonymous), MAX(m.file), MAX(m.anonymous + m.file) FROM memory m JOIN turns t ON t.id = m.turn "
                                "WHERE t.arrived >= ? GROUP BY m.model", (since,)).fetchall()
        finally:
            db.close()

        def figures(part):
            def pair(values):
                return {"median": round(statistics.median(values), 1), "max": round(max(values), 1)} if values else None
            outcomes = {}
            for r in part:
                outcomes[r[5]] = outcomes.get(r[5], 0) + 1
            return {"turns": len(part), "wait_s": pair([(r[3] or r[4]) - r[2] for r in part]), "work_s": pair([r[4] - r[3] for r in part if r[3]]),
                    "outcomes": outcomes, "overtaken": sum(r[6] for r in part)}

        def by(column):
            return {k: figures([r for r in rows if r[column] == k]) for k in sorted({r[column] for r in rows})}

        models = by(1)
        for model, anonymous, file, total in memory:
            models.setdefault(model, {"turns": 0})["memory_gib"] = {"anonymous": round(anonymous / 2 ** 30, 1), "file": round(file / 2 ** 30, 1),
                                                                    "total": round(total / 2 ** 30, 1), "declared": declared.get(model, {}).get("ram")}
        return {"turns": len(rows), "since": rows[0][2] if rows else None, "kinds": by(0), "models": models}


def process_memory(ports, known):
    """{port: (anonymous, file)} bytes of the processes with that port on their command line. known: port -> pid, kept between readings."""
    def pid_of(port):
        for p in filter(str.isdigit, os.listdir("/proc")):
            try:
                args = open(f"/proc/{p}/cmdline", "rb").read().decode("utf-8", "replace").split("\0")
            except OSError:
                continue
            if os.path.basename(args[0]) not in ("env", "nice", "sh", "bash") and any(b == port and "port" in a for a, b in zip(args, args[1:])):
                return p

    found = {}
    for port in ports:
        if not os.path.exists(f"/proc/{known.get(port)}"):
            known[port] = pid_of(port)
        try:
            status = dict(line.split(":", 1) for line in open(f"/proc/{known[port]}/status") if ":" in line)
            found[port] = tuple(int(status[k].split()[0]) * 1024 for k in ("RssAnon", "RssFile"))
        except (OSError, KeyError, ValueError):
            pass
    return found


def create(swap, config, history_file=""):
    models, history, room = Models(config), History(history_file), asyncio.Lock()
    queue = Queue(history.add)
    models.read()
    key = os.environ.get("LLAMA_API_KEY") or (open("/etc/llama/api-key").read().strip() if os.path.exists("/etc/llama/api-key") else "")
    auth = {"Authorization": f"Bearer {key}"} if key else {}
    app = web.Application(client_max_size=2 ** 30)
    app["queue"] = queue

    async def session(app):
        app["http"] = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=None, sock_connect=15), auto_decompress=False,
                                            connector=aiohttp.TCPConnector(limit=0, force_close=True))
        watch = asyncio.ensure_future(watch_memory())
        yield
        watch.cancel()
        await asyncio.gather(watch, *history.writes, return_exceptions=True)
        await app["http"].close()
    app.cleanup_ctx.append(session)

    def denied(req):
        if key and req.headers.get("Authorization", "") != f"Bearer {key}":
            return web.json_response({"error": {"message": "⟦messages.invalid_key⟧"}}, status=401)

    async def loaded():
        async with app["http"].get(swap + "/running", headers=auth, timeout=aiohttp.ClientTimeout(total=5)) as r:
            return (await r.json(content_type=None))["running"]

    async def watch_memory():
        """While a job works, the highest memory of its models goes into its turn. Only to compare with what config.yaml declares."""
        known = {}
        while True:
            await asyncio.sleep(MEMORY_EVERY)
            if not history.file or not queue.turns:
                continue
            t = queue.turns[0]
            try:
                ports = {str(m.get("proxy") or "").rsplit(":", 1)[-1]: m["model"] for m in await loaded() if m["model"] in t.models}
                for port, (anonymous, file) in (await asyncio.to_thread(process_memory, [p for p in ports if p.isdigit()], known)).items():
                    top = t.memory.setdefault(ports[port], [0, 0])
                    if anonymous + file > sum(top):
                        top[:] = anonymous, file
            except (aiohttp.ClientError, asyncio.TimeoutError, KeyError, ValueError, TypeError, OSError) as e:
                print("watch_memory:", repr(e), flush=True)

    async def make_room(name):
        """Before loading a support model during a job (see above). When in doubt it does nothing."""
        name = models.names.get(str(name or ""))
        if name is None or not queue.turns:
            return
        async with room:
            try:
                up = [m["model"] for m in await loaded()]
                if name in up or not queue.turns:
                    return
                job = queue.turns[0]
                for m in models.to_close(name, up, job.models):
                    if not queue.turns or queue.turns[0] is not job:
                        return      # it ended in the meantime
                    print(f"⟦messages.closing_idle_room_needed_while_works|m=m|name=name|job=job.model⟧", flush=True)
                    async with app["http"].post(f"{swap}/api/models/unload/{m}", headers=auth, timeout=aiohttp.ClientTimeout(total=30)) as r:
                        await r.read()
            except (aiohttp.ClientError, asyncio.TimeoutError, KeyError, ValueError) as e:
                print("make_room:", repr(e), flush=True)

    async def forward(req, body=None, response=None, turn=None):
        """Passes the request to llama-swap and sends the answer back as it comes. response: SSE already begun while waiting.
        turn: where to write how it ended."""
        headers = [(k, v) for k, v in req.headers.items() if k.lower() not in HOP_HEADERS]
        data = body if body is not None else (req.content if req.can_read_body else None)
        if body is None and data is not None and req.content_length is not None:      # without it aiohttp sends chunks: img-background reads Content-Length
            headers.append(("Content-Length", str(req.content_length)))
        try:
            async with app["http"].request(req.method, swap + req.raw_path, headers=headers, data=data, allow_redirects=False) as r:
                if turn:
                    turn.http = r.status
                if response is None:
                    response = web.StreamResponse(status=r.status, reason=r.reason)
                    for k, v in r.headers.items():
                        if k.lower() not in HOP_HEADERS:
                            response.headers.add(k, v)
                    if r.content_length is not None:
                        response.content_length = r.content_length
                    await response.prepare(req)
                elif r.status != 200:      # the 200 has already left: the error goes into the stream
                    text = (await r.read()).decode("utf-8", "replace")[:2000]
                    await response.write(b"data: " + json.dumps({"error": {"message": text, "code": r.status}}).encode() + b"\n\ndata: [DONE]\n\n")
                    await response.write_eof()
                    return response
                async for piece in r.content.iter_any():
                    await response.write(piece)
                await response.write_eof()
                return response
        except aiohttp.ClientConnectorError:
            if turn:
                turn.http = 502
            if response is not None:
                raise
            return web.json_response({"error": {"message": "⟦messages.llama_swap_does_not_answer⟧"}}, status=502)

    async def own_turn(req, turn, body=None, stream=False):
        """A request that is a turn by itself: waits, passes, leaves. Its outcome is the HTTP code, or "stopped" if who asked goes away."""
        response = None
        try:
            while not turn.go.is_set():
                try:
                    await asyncio.wait_for(turn.go.wait(), 10)
                except asyncio.TimeoutError:
                    if not stream:
                        continue
                    if response is None:
                        response = web.StreamResponse(headers={"Content-Type": "text/event-stream", "Cache-Control": "no-cache"})
                        await response.prepare(req)
                    await response.write(b": queued\n\n")
            response = await forward(req, body, response, turn)
            turn.outcome = "completed" if (turn.http or 500) < 400 else "failed"
            return response
        except (asyncio.CancelledError, ConnectionError):
            turn.outcome = "stopped"
            raise
        except aiohttp.ClientError:
            turn.outcome = "failed"
            raise
        finally:
            queue.leave(turn)

    async def placeholder(req, model):
        if no := denied(req):
            return no
        code = req.headers.get("X-Job", "")
        t = None if code and queue.find(None, code) else queue.enter(model, "job", code)     # None: inside a job that has its turn already
        try:
            while await asyncio.wait_for(req.content.readany(), SILENCE):
                pass
            return web.Response(text="ok")
        except (asyncio.TimeoutError, ConnectionError, aiohttp.ClientError):
            return web.Response(status=408)
        finally:
            if t:
                queue.leave(t)

    async def turn(req):
        return await placeholder(req, req.match_info["name"])

    async def outcome(req):
        if no := denied(req):
            return no
        t, said = queue.find(None, req.match_info["code"]), (await req.text()).strip()
        if t is None or said not in OUTCOMES:
            return web.Response(status=404 if t is None else 400)
        t.outcome = said
        return web.Response(text="ok")

    async def in_job(req, name, body=None):
        """A request of a tool for a heavy model: during the turn of its job, or as a turn of its own."""
        code = req.headers.get("X-Job", "")
        while (t := queue.find(name, code)) and not t.go.is_set():     # the tool has a placeholder in the queue: wait with it
            try:
                await asyncio.wait_for(t.go.wait(), 2)
            except asyncio.TimeoutError:
                pass
        if t:
            t.models.add(name)
            return await forward(req, body)
        return await own_turn(req, queue.enter(name, "request"), body)

    async def upstream(req):
        asked = unquote(req.match_info["model"])
        name = models.heavy(asked)
        if name is None:
            await make_room(asked)
            return await forward(req)
        if req.method == "POST" and "chunked" in req.headers.get("Transfer-Encoding", "").lower() and req.content_type == "application/octet-stream":
            return await placeholder(req, name)
        return await in_job(req, name)

    async def generate(req):
        body = await req.read()
        try:
            asked = json.loads(body).get("model")
        except (ValueError, AttributeError):
            asked = None
        name = models.heavy(asked)
        if name is None:
            await make_room(asked)
            return await forward(req, body)
        return await in_job(req, name, body)

    async def v1(req):
        if req.method != "POST":
            return await forward(req)
        body, asked, stream = await req.read(), None, False
        if req.content_type == "application/json":
            try:
                d = json.loads(body)
                asked, stream = d.get("model"), d.get("stream") is True
            except (ValueError, AttributeError):
                pass
        elif req.content_type == "multipart/form-data":
            m = re.search(rb'name="model"\r\n(?:[^\r\n]+\r\n)*\r\n([^\r\n]+)', body)
            asked = m and m[1].decode("utf-8", "replace")
        name = models.heavy(asked)
        if name is None:
            await make_room(asked)
            return await forward(req, body)
        code = req.headers.get("X-Job", "")
        if code and (t := queue.find(None, code)) and t.go.is_set():
            t.models.add(name)
            return await forward(req, body)
        if code or req.path != "/v1/chat/completions":
            kind = "request"
        else:
            kind = "book" if req.headers.get("User-Agent", "").startswith(BOOK_AGENT) else "chat"
        return await own_turn(req, queue.enter(name, kind), body, stream)

    async def other(req):
        return await forward(req)

    async def state(req):
        if no := denied(req):
            return no
        d = queue.state()
        if code := req.query.get("job"):
            d["ahead"] = next((i for i, t in enumerate(queue.turns) if t.code == code), None)
        return web.json_response(d)

    async def past(req):
        if no := denied(req):
            return no
        try:
            days = float(req.query.get("days", 0))
            return web.json_response(await asyncio.to_thread(history.summary, days, models.needs))
        except (sqlite3.Error, OSError, ValueError) as e:
            return web.json_response({"error": {"message": str(e)}}, status=400 if isinstance(e, ValueError) else 503)

    app.router.add_get("/queue", state)
    app.router.add_get("/queue/history", past)
    app.router.add_post("/queue/turn/{name}", turn)
    app.router.add_post("/queue/outcome/{code}", outcome)
    app.router.add_post("/sdcpp/v1/img_gen", generate)
    app.router.add_post("/sdcpp/v1/vid_gen", generate)
    app.router.add_route("*", "/upstream/{model}/{rest:.*}", upstream)
    app.router.add_route("*", "/v1/{rest:.*}", v1)
    app.router.add_route("*", "/{rest:.*}", other)
    return app


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--port", type=int, default=8080)
    a.add_argument("--host", default=None, help="⟦messages.all_addresses_default⟧")
    a.add_argument("--swap", default="http://127.0.0.1:8081")
    a.add_argument("--config", default="/etc/llama-swap/config.yaml")
    a.add_argument("--history", default="", help="SQLite file of the past turns; empty = no history")
    a = a.parse_args()
    web.run_app(create(a.swap.rstrip("/"), a.config, a.history), host=a.host, port=a.port, handler_cancellation=True, access_log=None, print=None,
                shutdown_timeout=3)      # the live events of the status bar never end by themselves
