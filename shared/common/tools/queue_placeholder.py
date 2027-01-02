class _QueuePlaceholder:
    """Holds the turn in the queue in front of llama-swap (services/ai_queue.py) for a whole job.

    The jobs of sd-server, sa3-server and of the face service are asynchronous: one request starts them, others ask for their state, and
    between two of them nothing is in progress. So a POST stays open for the whole job, its body sent one byte every 2 seconds (no
    Content-Length: in chunks): the queue gives the turn to the job and keeps it until the POST is closed. The header X-Job ties the
    placeholder to the other requests of the job. At the end the queue is told how it went, then the connection is closed.
    Without the queue (llama-swap directly) the POST reaches the server of the model: the path must be one that reads the body before
    answering. Any path is fine for cpp-httplib (sd-server, sa3-server); the face service (aiohttp) needs a POST that reads JSON.
    """

    def __init__(self, session, base: str, root: str, path: str = "/llama-swap-placeholder"):
        self._session = session
        self._base = base
        self._url = f"{root}{path}"
        self._end = asyncio.Event()
        self._task = None
        self.code = uuid.uuid4().hex
        self.queue_present = False
        session.headers["X-Job"] = self.code

    async def __aenter__(self):
        self._task = asyncio.ensure_future(self._hold())
        await asyncio.sleep(0.3)  # it gets there before the requests of the job
        return self

    async def __aexit__(self, kind, error, trace):
        await self.close("completed" if kind is None else "stopped" if issubclass(kind, asyncio.CancelledError) else "failed")
        return False

    async def close(self, outcome: str):
        """outcome: completed (the job reached its end), failed or stopped; it goes into the history of the queue."""
        if self._task is None or self._end.is_set():
            return
        try:
            if self.queue_present:
                async with self._session.post(f"{self._base}/queue/outcome/{self.code}", data=outcome,
                                              timeout=aiohttp.ClientTimeout(total=3)) as answer:
                    await answer.read()
        except (aiohttp.ClientError, asyncio.TimeoutError):
            pass
        finally:
            self._end.set()
            if not self._task.done():
                self._task.cancel()
                await asyncio.gather(self._task, return_exceptions=True)

    async def _body(self):
        while not self._end.is_set():
            yield b" "
            try:
                await asyncio.wait_for(self._end.wait(), 2)
            except asyncio.TimeoutError:
                pass

    async def _hold(self):
        try:
            async with self._session.post(
                self._url,
                data=self._body(),
                headers={"Content-Type": "application/octet-stream"},
                timeout=aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=None),
            ) as answer:
                await answer.read()
        except (asyncio.CancelledError, Exception):
            return

    async def wait_turn(self, show, title: str) -> float:
        """Waits for the turn, showing who works and how many are ahead. Returns the seconds waited, to take away from the time of the
        job. Without the queue it returns at once and is_waiting() is used instead."""
        start, missing = time.monotonic(), 0
        while True:
            try:
                async with self._session.get(f"{self._base}/queue", params={"job": self.code},
                                             timeout=aiohttp.ClientTimeout(total=5)) as answer:
                    if answer.status in (401, 403, 404):
                        return 0.0
                    data = await answer.json(content_type=None)
                    ahead, running = data["ahead"], data.get("running") or {}
                self.queue_present = True
            except (aiohttp.ClientError, asyncio.TimeoutError, ValueError, KeyError, TypeError, AttributeError):
                ahead, running = None, {}
            if ahead == 0:
                return time.monotonic() - start
            if ahead is None:   # the placeholder has not arrived yet, or the queue does not answer
                missing += 1
                if missing > 5:
                    return time.monotonic() - start
                await asyncio.sleep(1)
                continue
            missing = 0
            waited = int(time.monotonic() - start)
            await show(f"⟦common.queued_ahead|title=title|ahead=ahead|running=running.get('model', '?')|minutes=waited // 60|seconds=waited % 60:02d⟧")
            await asyncio.sleep(2)

    async def is_waiting(self) -> bool:
        """True if llama-swap is loading nothing and every model is ready: the request waits for the job of another model
        (while it loads, the new model is "starting" and the old one "stopping")."""
        try:
            async with self._session.get(f"{self._base}/running", timeout=aiohttp.ClientTimeout(total=5)) as answer:
                data = await answer.json(content_type=None)
            states = [str(m.get("state") or "") for m in (data.get("running") or [])]
            return bool(states) and all(s == "ready" for s in states)
        except Exception:
            return False
