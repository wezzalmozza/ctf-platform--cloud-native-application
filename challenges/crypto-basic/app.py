"""CTF challenge: text encrypted with a short repeating XOR key."""

import hashlib
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

FLAG = os.environ["FLAG"]
MESSAGE = f"Dear agent, the operation is confirmed. Your access code is {FLAG} Destroy this message."
# Derived from the flag: different for each team, stable if the pod restarts.
KEY = hashlib.sha256(b"key:" + FLAG.encode()).digest()[:5]
CIPHERTEXT = bytes(c ^ KEY[i % len(KEY)] for i, c in enumerate(MESSAGE.encode())).hex()

PAGE = f"""<!doctype html>
<title>Intercepted message</title>
<style>body{{font-family:sans-serif;max-width:40rem;margin:4rem auto}}code{{word-break:break-all}}</style>
<h1>Intercepted message</h1>
<p>Our analysts know three things: the cipher is XOR, the key is 5 bytes long and
repeats, and this sender always starts with "Dear agent".</p>
<code id="ciphertext">{CIPHERTEXT}</code>
""".encode()


class Handler(BaseHTTPRequestHandler):
    timeout = 10

    def do_GET(self) -> None:
        body = {"/": PAGE, "/healthz": b"ok"}.get(self.path)
        self.send_response(200 if body else 404)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body or b"")))
        self.end_headers()
        self.wfile.write(body or b"")

    def log_message(self, *_) -> None:
        pass


ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
