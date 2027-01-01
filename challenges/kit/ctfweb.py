"""Small web server shared by the challenges of the kit (standard library only)."""

import hashlib
import html
import os
import random
import re
import struct
import zlib
from dataclasses import dataclass, field
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qsl, urlsplit

FLAG = os.environ["FLAG"]
# Derived from the flag: different for each team, stable if the pod restarts.
SEED = hashlib.sha256(f"{os.environ['CHALLENGE']}:{FLAG}".encode()).digest()
rng = random.Random(SEED)
MAX_BODY = 64 * 1024

STYLE = """
body{font:16px/1.6 ui-monospace,Menlo,Consolas,monospace;background:#05080d;color:#c9d6e2;
max-width:46rem;margin:3rem auto;padding:0 1rem}
h1,h2{color:#39ff88}a{color:#22d3ee}code,pre{background:#0d1520;border:1px solid #1c2b3c;
border-radius:6px;padding:.15rem .4rem;word-break:break-all}pre{padding:1rem;white-space:pre-wrap}
input,textarea{width:100%;box-sizing:border-box;margin:.3rem 0 .8rem;padding:.55rem;font:inherit;
background:#0d1520;color:inherit;border:1px solid #1c2b3c;border-radius:6px}
button{font:inherit;padding:.5rem 1.2rem;background:#39ff88;color:#04140a;border:0;border-radius:6px;
cursor:pointer}article{border-left:3px solid #1c2b3c;padding-left:1rem;margin:1.2rem 0}
small{color:#7890a5}img{max-width:100%;border-radius:6px}li{margin:.4rem 0}
"""


@dataclass
class Request:
    method: str
    query: dict[str, str]
    body: bytes
    cookies: dict[str, str]

    @property
    def form(self) -> dict[str, str]:
        return dict(parse_qsl(self.body.decode("latin-1"), keep_blank_values=True))


@dataclass
class Response:
    body: bytes
    type: str = "text/html; charset=utf-8"
    headers: dict[str, str] = field(default_factory=dict)


def escape(text: object) -> str:
    return html.escape(str(text))


def page(title: str, content: str, **headers: str) -> Response:
    document = (
        f'<!doctype html><html lang="en"><meta charset="utf-8"><title>{escape(title)}</title>'
        f"<style>{STYLE}</style><h1>{escape(title)}</h1>{content}</html>"
    )
    return Response(document.encode(), headers={k.replace("_", "-"): v for k, v in headers.items()})


def text(content: str) -> Response:
    return Response(content.encode(), "text/plain; charset=utf-8")


def download(name: str, content: bytes) -> Response:
    disposition = {"Content-Disposition": f'attachment; filename="{name}"'}
    return Response(content, "application/octet-stream", disposition)


def file_challenge(title: str, story: str, name: str, content: bytes) -> dict:
    """Routes of a challenge that is only a file to download and study."""
    link = f'<p><a href="/{name}" download>⬇ {name}</a> <small>({len(content)} bytes)</small></p>'
    return {"/": page(title, story + link), f"/{name}": download(name, content)}


def serve(routes: dict) -> None:
    """Each route is a Response, or a function that turns a Request into one."""
    routes = {"/healthz": text("ok")} | routes

    class Handler(BaseHTTPRequestHandler):
        timeout = 10

        def reply(self, status: int, response: Response) -> None:
            self.send_response(status)
            self.send_header("Content-Type", response.type)
            self.send_header("Content-Length", str(len(response.body)))
            for name, value in response.headers.items():
                self.send_header(name, value)
            self.end_headers()
            self.wfile.write(response.body)

        def handle_request(self) -> None:
            url = urlsplit(self.path)
            route = routes.get(url.path)
            if route is None:
                return self.reply(404, text("Not found"))
            length = self.headers.get("Content-Length", "0")
            if not re.fullmatch(r"\d{1,9}", length) or int(length) > MAX_BODY:
                self.close_connection = True
                return self.reply(413, text("Request too large"))
            body = self.rfile.read(int(length))
            try:
                cookies = {k: v.value for k, v in SimpleCookie(self.headers.get("Cookie")).items()}
            except CookieError:
                cookies = {}
            request = Request(self.command, dict(parse_qsl(url.query)), body, cookies)
            self.reply(200, route(request) if callable(route) else route)

        do_GET = do_POST = handle_request

        def log_message(self, *_) -> None:
            pass

    ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()


def png(width: int, height: int, pixels: bytes, exif: bytes = b"") -> bytes:
    """Encodes RGB pixels as a PNG image."""

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    stride = width * 3
    rows = b"".join(b"\0" + pixels[y * stride : (y + 1) * stride] for y in range(height))
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
        + (chunk(b"eXIf", exif) if exif else b"")
        + chunk(b"IDAT", zlib.compress(rows))
        + chunk(b"IEND", b"")
    )


def sunset(width: int, height: int, arches: bool = False) -> bytearray:
    """Draws the picture used by several challenges."""
    pixels = bytearray()
    horizon = height * 7 // 10
    for y in range(height):
        for x in range(width):
            t = y / height
            color = (int(40 + 200 * t), int(30 + 90 * t), int(90 - 20 * t))
            if (x - width * 0.72) ** 2 + (y - height * 0.45) ** 2 < (height * 0.11) ** 2:
                color = (255, 214, 130)
            if y > horizon:
                color = (34, 24, 30)
            elif arches and width * 0.08 < x < width * 0.62 and y > height * 0.34:
                # Three rows of arches
                column, row = x % 32 - 16, (y - height * 0.34) % (height * 0.12)
                opening = abs(column) < 9 and row > 8 + column * column / 12
                color = (26, 18, 30) if opening else (120, 78, 52)
            pixels += bytes(color)
    return pixels
