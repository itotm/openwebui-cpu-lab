"""Fake model server for queue_cases.py: /health at once; a POST reads its whole body (also in chunks) and sleeps the N seconds of "wait-N"."""
import json
import re
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

jobs = {}


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def reply(self, data, code=200):
        data = json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        job = re.fullmatch(r"/sdcpp/v1/jobs/(\w+)", self.path)
        if job:
            left = jobs.get(job[1], 0) - time.time()
            return self.reply({"id": job[1], "status": "generating" if left > 0 else "completed"}, 200 if job[1] in jobs else 404)
        self.reply({"ok": 1})

    def do_POST(self):
        body = b""
        if self.headers.get("Transfer-Encoding"):
            while n := int(self.rfile.readline().strip() or b"0", 16):
                body += self.rfile.read(n)
                self.rfile.readline()
            self.rfile.readline()
        else:
            body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        wait = re.search(rb"wait-([\d.]+)", body)
        seconds = float(wait[1]) if wait else 0
        if self.path.endswith("_gen"):      # asynchronous, like sd-server
            jobs[name := f"j{len(jobs)}"] = time.time() + seconds
            return self.reply({"id": name, "status": "queued", "poll_url": f"/sdcpp/v1/jobs/{name}"}, 202)
        cancel = re.fullmatch(r"/sdcpp/v1/jobs/(\w+)/cancel", self.path)
        if cancel:
            jobs.pop(cancel[1], None)
            return self.reply({"id": cancel[1], "status": "cancelled"})
        time.sleep(seconds)
        self.reply({"error": "asked"} if b"fail-500" in body else {"ok": 1}, 500 if b"fail-500" in body else 200)


ThreadingHTTPServer(("127.0.0.1", int(sys.argv[-1])), Handler).serve_forever()
