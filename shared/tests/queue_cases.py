"""ai_queue.py with the real llama-swap and fake models (fake_model.py): every case has its own pair of processes, all at the same time.

Needs the llama-swap program (LLAMA_SWAP=path, or the one in PATH), aiohttp and pyyaml. Ports from 21000 (QUEUE_PORTS=first port).
One case only, with its details: python3 tests/queue_cases.py CASE"""
import asyncio
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time

import aiohttp

from base import MACHINES, HERE, outcome, of_file, skip, text

SWAP = os.environ.get("LLAMA_SWAP") or shutil.which("llama-swap")
FIRST_PORT = int(os.environ.get("QUEUE_PORTS", 21000))
MODELS = (("chat1", "chat", 10), ("chat2", "chat", 10), ("img1", "images", 5), ("vid1", "video", 2), ("helper", "helpers", 50))
CASES = {}


def case(f):
    CASES[f.__name__] = f
    return f


class Bench:
    """One queue + one llama-swap, and the requests a case needs."""

    def __init__(self, name, port, source, folder):
        self.name, self.port, self.url, self.bad, self.folder = name, port, f"http://127.0.0.1:{port}", [], folder
        self.db = "/proc/no/history.db" if name == "history_not_writable" else os.path.join(folder, "history.db")
        config, script = os.path.join(folder, "config.yaml"), os.path.join(folder, "ai_queue.py")
        open(script, "w", encoding="utf-8").write(source)
        open(config, "w").write(
            f"startPort: {port + 10}\nrouting:\n  router:\n    use: capacity\n    settings:\n      capacity:\n        pools:\n"
            "          ram: 10\n          chat: 1\n          images: 1\n          video: 1\n          helpers: 1\nmodels:\n" + "".join(
                f"  {m}:\n    cmd: {sys.executable} {HERE}/fake_model.py --port ${{PORT}}\n    checkEndpoint: /health\n    evict_cost: {cost}\n"
                f"    aliases: [\"alias of {m}\"]\n    capacities:\n      ram: 5\n      {pool}: 1\n" for m, pool, cost in MODELS))
        env = {k: v for k, v in os.environ.items() if "KEY" not in k} | {"LLAMA_API_KEY": "test"}
        self.log = open(os.path.join(folder, "log"), "w+")
        self.processes = [subprocess.Popen(c, stdout=self.log, stderr=self.log, env=env) for c in (
            [SWAP, "--config", config, "--listen", f"127.0.0.1:{port + 1}"],
            [sys.executable, script, "--port", str(port), "--host", "127.0.0.1", "--swap", f"http://127.0.0.1:{port + 1}", "--config", config, "--history", self.db])]

    def check(self, what, good, seen=""):
        if not good:
            self.bad.append(f"{self.name}: {what}: {seen}")

    async def ready(self):
        for _ in range(75):
            try:
                async with self.s.get(self.url + "/running") as r:
                    if r.status == 200:
                        return
            except aiohttp.ClientError:
                pass
            await asyncio.sleep(0.2)
        raise RuntimeError("the queue does not start")

    async def get(self, path, **k):
        async with self.s.get(self.url + path, **k) as r:
            return await r.json(content_type=None) if r.status == 200 else r.status

    async def ask(self, model, text="hello", path="/v1/chat/completions", headers=None, **k):
        """(status, seconds, body, start, end)"""
        t = time.time()
        async with self.s.post(self.url + path, json={"model": model, "messages": [{"content": text}], **k}, headers=headers or {}) as r:
            body = await r.read()
            return r.status, time.time() - t, body, t, time.time()

    async def job(self, model, seconds, code="", inside=None, url=None, outcome=None):
        """A job of a tool: the placeholder, then its requests. (status, waited, start, end, good answers)"""
        headers, end = {"X-Job": code} if code else {}, asyncio.Event()

        async def body():
            while not end.is_set():
                yield b" "
                try:
                    await asyncio.wait_for(end.wait(), 0.5)
                except asyncio.TimeoutError:
                    pass
        hold = asyncio.ensure_future(self.s.post(url or f"{self.url}/upstream/{model}/llama-swap-placeholder", data=body(),
                                                 headers={"Content-Type": "application/octet-stream", **headers}))
        await asyncio.sleep(0.3)
        try:
            t, good = time.time(), 0
            async with self.s.get(f"{self.url}/upstream/{model}/capabilities", headers=headers) as r:
                status = r.status
            start = time.time()
            while time.time() - start < seconds:
                async with self.s.get(f"{self.url}/upstream/{model}/jobs/1", headers=headers) as r:
                    good += r.status == 200
                await asyncio.sleep(0.4)
            if inside:
                await inside()
            if outcome:
                async with self.s.post(f"{self.url}/queue/outcome/{code}", data=outcome) as r:
                    self.check("outcome accepted", r.status == 200, r.status)
            return status, start - t, start, time.time(), good
        finally:
            hold.cancel()
            await asyncio.gather(hold, return_exceptions=True)

    async def run(self, f):
        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=None), headers={"Authorization": "Bearer test"}) as self.s:
                await self.ready()
                await asyncio.wait_for(f(self), 45)
        except Exception as e:
            self.bad.append(f"{self.name}: {e!r}")
        finally:
            for p in self.processes[::-1]:
                p.terminate()
            await asyncio.gather(*(asyncio.to_thread(p.wait, 15) for p in self.processes))
            self.log.seek(0)
            errors = [x for x in self.log.read().split("\n") if "Traceback" in x or "Error" in x and "history:" not in x]
            if errors:
                self.bad.append(f"{self.name}: log: {errors[:3]}")
            self.log.close()
        return self.bad


def later(seconds, coroutine):
    async def wait():
        await asyncio.sleep(seconds)
        return await coroutine
    return asyncio.ensure_future(wait())


@case
async def chat_and_video_wait_for_the_image(b):
    image, chat, video = later(0, b.job("img1", 5)), later(1, b.ask("alias of chat1")), later(1.2, b.job("vid1", 1))
    await asyncio.sleep(2)
    q = await b.get("/queue")
    b.check("state", q["running"]["model"] == "img1" and [x["model"] for x in q["waiting"]] == ["chat1", "vid1"], q)
    h = await b.ask("helper")
    b.check("a support model passes at once", h[0] == 200 and h[1] < 2.5, h[:2])
    image, chat, video = await asyncio.gather(image, chat, video)
    b.check("the chat waits", chat[0] == 200 and chat[4] > image[3], chat[:2])
    b.check("the video starts after", video[2] > image[3])
    b.check("image never interrupted", image[4] > 8, image[4])


@case
async def image_waits_for_the_chat(b):
    chat, image = later(0, b.ask("chat1", "wait-5")), later(0.8, b.job("img1", 1))
    chat, image = await asyncio.gather(chat, image)
    b.check("order", chat[0] == image[0] == 200 and image[2] > chat[4], (chat[:2], image[:2]))


@case
async def comments_while_a_stream_waits(b):
    image = later(0, b.job("img1", 12))
    await asyncio.sleep(1)
    t = time.time()
    async with b.s.post(b.url + "/v1/chat/completions", json={"model": "chat1", "stream": True, "messages": []}) as r:
        first, body = time.time() - t, await r.read()
    b.check("comment after 10 s", body.startswith(b": queued") and 9 < first < 12 and b'"ok"' in body, (first, body[:80]))
    await image


@case
async def who_leaves(b):
    image = later(0, b.job("img1", 30))
    await asyncio.sleep(1)
    first, second = later(0, b.ask("chat1")), later(0.1, b.ask("chat1"))
    await asyncio.sleep(0.7)
    first.cancel()
    await asyncio.sleep(0.5)
    q = await b.get("/queue")
    b.check("a closed chat leaves the queue", len(q["waiting"]) == 1, q)
    image.cancel()
    t = time.time()
    await second
    b.check("job stopped: the next starts", time.time() - t < 4, time.time() - t)
    q = await b.get("/queue")
    b.check("empty", q == {"running": None, "waiting": []}, q)


@case
async def two_jobs_on_one_model(b):
    one, two = sorted(await asyncio.gather(b.job("img1", 2, "one"), b.job("img1", 2, "two")), key=lambda x: x[2])
    b.check("one at a time", two[2] >= one[3] - 0.1, two[2] - one[3])


@case
async def stopped_while_waiting(b):
    chat, video = later(0, b.ask("chat1", "wait-4")), later(0.6, b.job("vid1", 5))
    await asyncio.sleep(1.8)
    video.cancel()
    await asyncio.gather(video, return_exceptions=True)
    await chat
    await asyncio.sleep(2)
    up = [x["model"] for x in (await b.get("/running"))["running"]]
    b.check("its model is not loaded", up == ["chat1"], up)
    b.check("empty", (await b.get("/queue"))["running"] is None)


@case
async def one_job_several_models(b):
    seen = []

    async def inside():
        t = time.time()
        async with b.s.get(b.url + "/upstream/vid1/generate", headers={"X-Job": "x1"}) as r:
            seen.append((r.status, time.time() - t))
        seen.append((await b.ask("chat1", headers={"X-Job": "x1"}))[:2])
    job, chat = later(0, b.job("img1", 2, "x1", inside)), later(1, b.ask("chat1"))
    await asyncio.gather(job, chat)
    b.check("no stall", [x[0] for x in seen] == [200, 200] and seen[1][1] < 5, seen)
    await asyncio.wait_for(asyncio.gather(b.job("img1", 1, "x2", url=b.url + "/queue/turn/ace"), b.job("vid1", 1, "x3")), 25)


@case
async def room_for_a_helper(b):
    await b.ask("chat1")
    job = later(0, b.job("img1", 6, "p1"))
    await asyncio.sleep(2)

    async def up():
        return sorted(x["model"] for x in (await b.get("/running"))["running"])
    before, h, after = await up(), await b.ask("helper"), await up()
    b.check("the idle model is closed", before == ["chat1", "img1"] and after == ["helper", "img1"] and h[1] < 4, (before, after, h[1]))
    b.check("job intact", (await job)[4] > 8)


@case
async def everything_else(b):
    b.check("list of models", len((await b.get("/v1/models"))["data"]) >= len(MODELS))
    b.check("unknown model", (await b.ask("nobody"))[0] >= 400)
    form = aiohttp.FormData()
    form.add_field("model", "chat1")
    form.add_field("file", b"x" * 3_000_000, filename="a.wav")
    async with b.s.post(b.url + "/v1/audio/transcriptions", data=form) as r:
        b.check("multipart of 3 MB", r.status == 200, r.status)
    b.check("without a placeholder", isinstance(await b.get("/upstream/img1/capabilities"), dict))
    async with b.s.get(b.url + "/ui/") as r:
        b.check("llama-swap page", r.status == 200, r.status)
    async with b.s.get(b.url + "/api/events") as r:
        b.check("live events", bool(await asyncio.wait_for(r.content.readline(), 5)))
    for path in ("/queue", "/queue/history"):
        async with b.s.get(b.url + path, headers={"Authorization": "Bearer wrong"}) as r:
            b.check("wrong key", r.status == 401, r.status)
    b.check("20 together", all(x[0] == 200 for x in await asyncio.gather(*(b.ask("chat1") for _ in range(20)))))
    b.check("empty", (await b.get("/queue"))["running"] is None)


@case
async def chat_goes_ahead(b):
    """a video works, an image waits, a chat arrives: the chat is second and the video is not interrupted"""
    video, image, chat = later(0, b.job("vid1", 4)), later(1, b.job("img1", 1)), later(1.6, b.ask("chat1"))
    await asyncio.sleep(2.2)
    q = await b.get("/queue")
    b.check("order", [x["model"] for x in q["waiting"]] == ["chat1", "img1"], q)
    video, image, chat = await asyncio.gather(video, image, chat)
    b.check("chat after the video, image last", video[3] <= chat[4] < image[2], (video[3], chat[4], image[2]))
    b.check("video never interrupted", video[4] > 7, video[4])


@case
async def chats_in_order(b):
    parts = [later(0, b.job("vid1", 3)), later(0.8, b.job("img1", 1)), later(1.2, b.ask("chat1")), later(1.6, b.ask("chat2"))]
    await asyncio.sleep(2.2)
    q = await b.get("/queue")
    b.check("order", [x["model"] for x in q["waiting"]] == ["chat1", "chat2", "img1"], q)
    video, image, one, two = await asyncio.gather(*parts)
    b.check("served in order", one[4] < two[4] < image[2])


@case
async def a_book_does_not_go_ahead(b):
    """a book sends one request after the other: the image starts after the one in progress"""
    agent = {"User-Agent": "Novel-Translator/1.0"}
    done = []

    async def translate():
        for _ in range(4):
            done.append((await b.ask("chat1", "wait-2", headers=agent))[4])
    async def image():
        return await b.job("img1", 1)
    book, image = later(0, translate()), later(1, image())
    await asyncio.sleep(1.6)
    kinds = (await b.get("/queue"))["running"]["kind"]
    await book
    image = await image
    b.check("kind", kinds == "book", kinds)
    b.check("image after the first request", done[0] < image[2] < done[1], (image[2] - done[0], done[1] - image[2]))


@case
async def requests_of_a_job_do_not_go_ahead(b):
    parts = [later(0, b.job("vid1", 3)), later(0.8, b.job("img1", 0.5, "j1")), later(1.3, b.ask("chat1", headers={"X-Job": "j1"}))]
    await asyncio.sleep(2)
    q = await b.get("/queue")
    b.check("order", [x["model"] for x in q["waiting"]] == ["img1", "chat1"], q)
    await asyncio.gather(*parts)


@case
async def a_waiting_chat_leaves(b):
    parts = [later(0, b.job("vid1", 3)), later(0.8, b.job("img1", 0.5)), later(1.2, b.ask("chat1")), later(1.5, b.ask("chat2"))]
    await asyncio.sleep(2)
    parts[2].cancel()
    await asyncio.sleep(0.4)
    q = await b.get("/queue")
    b.check("order", [x["model"] for x in q["waiting"]] == ["chat2", "img1"], q)
    await asyncio.gather(*parts, return_exceptions=True)
    b.check("empty", (await b.get("/queue"))["running"] is None)


@case
async def history_not_writable(b):
    chat, image = await asyncio.gather(b.ask("chat1", "wait-1"), later(0.5, b.job("img1", 1, "h", outcome="completed")))
    b.check("the queue works", chat[0] == image[0] == 200)
    b.check("history says it cannot", await b.get("/queue/history") == 503)


@case
async def history_of_the_turns(b):
    await b.ask("chat1", "wait-1")
    b.check("error", (await b.ask("chat1", "fail-500"))[0] == 500)
    await b.ask("chat1", headers={"User-Agent": "Novel-Translator/1.0"})
    await asyncio.gather(b.job("vid1", 7, "a", outcome="completed"), later(1, b.job("img1", 0.5, "b", outcome="failed")), later(2, b.ask("chat1")))
    await b.job("img1", 0.5, "c")
    await asyncio.sleep(1)      # until the queue sees the closed placeholder
    stopped = later(0, b.ask("chat1", "wait-20"))
    await asyncio.sleep(1.5)
    stopped.cancel()
    await asyncio.sleep(1)
    db = sqlite3.connect(b.db)
    rows = db.execute("SELECT kind, model, outcome, http, ahead, overtaken FROM turns ORDER BY arrived").fetchall()
    expected = [("chat", "chat1", "completed", 200, 0, 0), ("chat", "chat1", "failed", 500, 0, 0), ("book", "chat1", "completed", 200, 0, 0), ("job", "vid1", "completed", None, 0, 0),
                ("job", "img1", "failed", None, 1, 1), ("chat", "chat1", "completed", 200, 1, 0), ("job", "img1", "unknown", None, 0, 0), ("chat", "chat1", "stopped", None, 0, 0)]
    b.check("rows", [r[:3] + r[3:] for r in rows] == expected, rows)
    b.check("times", all(a <= (s or e) <= e for a, s, e in db.execute("SELECT arrived, started, ended FROM turns")))
    memory = db.execute("SELECT model, anonymous, file FROM memory").fetchall()
    b.check("memory of the long job", any(m == "vid1" and a > 1e6 and f > 1e6 for m, a, f in memory), memory)
    s = await b.get("/queue/history")
    b.check("summary", s["turns"] == 8 and s["kinds"]["chat"]["outcomes"] == {"completed": 2, "failed": 1, "stopped": 1} and s["models"]["vid1"]["memory_gib"]["declared"] == 5
            and s["models"]["vid1"]["work_s"]["max"] > 6.5 and s["models"]["img1"]["overtaken"] == 1, s)
    b.check("days", (await b.get("/queue/history?days=1"))["turns"] == 8)


@case
async def native_sdcpp_jobs(b):
    """POST /sdcpp/v1/img_gen: waits without a code, passes inside its job; llama-swap follows the job and keeps its model (v287 or later)"""
    chat = later(0, b.ask("chat1", "wait-3"))
    await asyncio.sleep(0.6)
    alone = await b.ask("img1", path="/sdcpp/v1/img_gen")
    b.check("accepted", alone[0] == 202, alone[:3])
    b.check("waits for the turn", alone[4] > (await chat)[4], alone[:3])
    seen = {}

    async def inside():
        code = {"X-Job": "n1"}
        made = seen["made"] = await b.ask("alias of img1", "wait-4", path="/sdcpp/v1/img_gen", headers=code)
        job = "/sdcpp/v1/jobs/" + json.loads(made[2])["id"]
        seen["helper"] = (await b.ask("helper"))[0]
        states = []
        while not states or states[-1] == "generating":
            states.append((await b.get(job, headers=code))["status"])
            await asyncio.sleep(0.5)
        seen["states"] = states
        stopped = json.loads((await b.ask("img1", "wait-9", path="/sdcpp/v1/img_gen", headers=code))[2])["id"]
        async with b.s.post(f"{b.url}/sdcpp/v1/jobs/{stopped}/cancel", json={}, headers=code) as r:
            seen["cancelled"] = r.status
    await asyncio.gather(b.job("img1", 0.5, "n1", inside), later(0.6, b.job("vid1", 0.5)))
    b.check("passes inside its job", seen["made"][1] < 3, seen["made"][:3])
    b.check("a helper in the meantime, job to its end", seen["helper"] == 200 and seen["states"][-1] == "completed" and len(seen["states"]) > 4, seen)
    b.check("cancelled", seen["cancelled"] == 200, seen)


async def _all(names, source):
    with tempfile.TemporaryDirectory() as folder:
        benches = []
        for i, n in enumerate(names):
            os.mkdir(d := os.path.join(folder, n))
            benches.append(Bench(n, FIRST_PORT + 30 * i, source, d))
        return await asyncio.gather(*(b.run(CASES[b.name]) for b in benches))


def test(machines, names=None):
    if not SWAP:
        return skip(text("what_llama_swap"))
    names = names or list(CASES)
    bad = [x for part in asyncio.run(_all(names, of_file(machines[0], "en", "ai_queue.py"))) for x in part]
    outcome(not bad, "queue_cases", bad, n=len(names))


if __name__ == "__main__":
    test(list(MACHINES), sys.argv[1:])
