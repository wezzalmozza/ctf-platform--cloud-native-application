"""Web challenges. VULNERABLE ON PURPOSE."""

import base64
import hashlib
import hmac
import json
from pathlib import Path

from ctfweb import FLAG, SEED, Request, Response, escape, page


def traversal() -> dict:
    folder = Path("/tmp/files")
    folder.mkdir(exist_ok=True)
    (folder / "welcome.txt").write_text("Welcome to the document library.\n")
    (folder / "menu.txt").write_text("Monday: couscous\nTuesday: lasagna\nWednesday: leftovers\n")
    (folder / "todo.txt").write_text(
        "- move flag.txt out of the parent folder, it is right above the documents!\n"
        "- path filter: done, every ../ is removed\n"
    )
    (folder.parent / "flag.txt").write_text(FLAG + "\n")

    def view(request: Request) -> Response:
        name = request.query.get("file", "welcome.txt")
        # The vulnerability: the filter runs once, and what it leaves can form a new "../".
        path = f"{folder}/{name.replace('../', '')}"
        try:
            with open(path, "rb") as file:
                content = file.read(64 * 1024).decode(errors="replace")
        except (OSError, ValueError):
            content = "File not found."
        return page(name, f'<pre>{escape(content)}</pre><p><a href="/">Back</a></p>')

    names = ("welcome.txt", "menu.txt", "todo.txt")
    links = "".join(f'<li><a href="/view?file={n}">{n}</a></li>' for n in names)
    return {"/": page("Document library", f"<ul>{links}</ul>"), "/view": view}


def jwt() -> dict:
    def encode(data: bytes) -> str:
        return base64.urlsafe_b64encode(data).rstrip(b"=").decode()

    def decode(part: str) -> bytes:
        return base64.urlsafe_b64decode(part + "=" * (-len(part) % 4))

    def sign(message: str) -> str:
        return encode(hmac.digest(SEED, message.encode(), hashlib.sha256))

    def read(token: str) -> dict | None:
        try:
            header, payload, signature = token.split(".")
            algorithm = json.loads(decode(header))["alg"]
            # The vulnerability: the token itself says whether it needs a signature.
            if algorithm != "none" and not hmac.compare_digest(
                signature.encode(), sign(f"{header}.{payload}").encode()
            ):
                return None
            claims = json.loads(decode(payload))
            return claims if isinstance(claims, dict) else None
        except (ValueError, KeyError, TypeError):
            return None

    body = encode(b'{"alg":"HS256","typ":"JWT"}') + "." + encode(b'{"user":"visitor","role":"guest"}')
    guest = f"{body}.{sign(body)}"

    def home(request: Request) -> Response:
        token = request.cookies.get("pass")
        if token is None:
            return page(
                "Visitor desk",
                "<p>Welcome! A guest pass was placed in your cookies. Reload to use it.</p>",
                Set_Cookie=f"pass={guest}; Path=/",
            )
        claims = read(token)
        if claims is None:
            return page("Visitor desk", "<p>This pass is not valid. Delete the cookie for a new one.</p>")
        content = f"<p>Your pass: <code>{escape(token)}</code></p><p>Role: {escape(claims.get('role'))}</p>"
        if claims.get("role") == "admin":
            content += f"<p>Vault open: <code>{FLAG}</code></p>"
        else:
            content += "<p>Only the role <code>admin</code> may open the vault.</p>"
        return page("Visitor desk", content)

    return {"/": home}


CHALLENGES = {"traversal": traversal, "jwt": jwt}
