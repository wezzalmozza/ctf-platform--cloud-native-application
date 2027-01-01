"""OSINT challenges. Every person, company and domain here is fictional, and
everything needed is inside the instance: no real person is ever searched."""

import re
import struct

from ctfweb import FLAG, Request, Response, escape, page, png, rng, sunset, text


def normalize(answer: str) -> str:
    return re.sub(r"[^a-z0-9]", "", answer.lower())


def robots() -> dict:
    return {
        "/": page(
            "Halden & Moss, accountants",
            "<p>Trusted since 1987. Our new website is much tidier than the old one.</p>"
            "<p><small>Search engines are welcome, within the limits we politely ask them "
            "to respect.</small></p>",
        ),
        "/robots.txt": text("User-agent: *\nDisallow: /old-site-2019/\n"),
        "/old-site-2019/": page(
            "Halden & Moss (2019)",
            '<p>This version is no longer online.</p><p><a href="/old-site-2019/staff.html">Staff</a></p>',
        ),
        "/old-site-2019/staff.html": page(
            "Staff notice",
            f"<p>The code of the archive room is now <code>{FLAG}</code></p>"
            "<p>Please do not publish this page.</p>",
        ),
    }


def profile() -> dict:
    posts = [
        ("12 June 2025", "Thirty today! My brother baked the cake, and nobody was hurt."),
        ("2 March 2025", "Biscuit ate my left shoe. The cat, Olive, watched and said nothing."),
        ("19 November 2024", "Back in Lisbon for work. Lovely, but it is not home."),
        ("30 August 2024", "Harbour festival in Bergen, the town where I was born. It rained, of course."),
        ("8 May 2024", "Five years since I brought Biscuit home from the shelter. Best dog ever."),
    ]
    feed = "".join(f"<article><small>{date}</small><br>{post}</article>" for date, post in posts)
    answers = {"dog": {"biscuit"}, "town": {"bergen"}, "year": {"1995"}}

    def recover(request: Request) -> Response:
        message = ""
        if request.method == "POST":
            form = request.form
            if all(normalize(form.get(name, "")) in valid for name, valid in answers.items()):
                message = f"<p>Welcome back, Nora! Private note: <code>{FLAG}</code></p>"
            else:
                message = "<p>At least one answer is wrong.</p>"
        return page(
            "Account recovery: nora.vale",
            '<form method="post"><label>Name of your dog<input name="dog"></label>'
            '<label>Town where you were born<input name="town"></label>'
            '<label>Year of birth<input name="year"></label><button>Recover</button></form>' + message,
        )

    return {
        "/": page(
            "Nora Vale (@nora.vale)",
            "<p>Designer. Rain enthusiast. I share everything!</p>"
            f'{feed}<p><a href="/recover">Forgot your password?</a></p>',
        ),
        "/recover": recover,
    }


def exif_gps(latitude: float, longitude: float) -> bytes:
    """Minimal EXIF block with GPS coordinates (north and east only)."""

    def degrees(value: float) -> bytes:
        minutes = value % 1 * 60
        return struct.pack(">6I", int(value), 1, int(minutes), 1, round(minutes % 1 * 6000), 100)

    header = b"MM\0\x2a" + struct.pack(">I", 8)
    gps_at = 8 + 2 + 12 + 4
    data_at = gps_at + 2 + 4 * 12 + 4
    main = struct.pack(">HHHIII", 1, 0x8825, 4, 1, gps_at, 0)
    gps = struct.pack(">H", 4)
    gps += struct.pack(">HHI4s", 1, 2, 2, b"N\0\0\0") + struct.pack(">HHII", 2, 5, 3, data_at)
    gps += struct.pack(">HHI4s", 3, 2, 2, b"E\0\0\0") + struct.pack(">HHII", 4, 5, 3, data_at + 24)
    return header + main + gps + struct.pack(">I", 0) + degrees(latitude) + degrees(longitude)


def geo() -> dict:
    photo = png(480, 320, bytes(sunset(480, 320, arches=True)), exif_gps(35.2964, 10.7069))

    def home(request: Request) -> Response:
        message = ""
        if request.method == "POST":
            # Both spellings are common.
            if normalize(request.form.get("town", "")) in {"eljem", "eldjem"}:
                message = f"<p>That is the place: <code>{FLAG}</code></p>"
            else:
                message = "<p>No, it was not there.</p>"
        return page(
            "Wish you were here",
            '<p><img src="/holiday.png" alt="Roman arches at sunset"></p>'
            "<p>A friend sent this drawing of their holiday, straight from their phone, and "
            "refuses to say where they are. Which town is it?</p>"
            '<form method="post"><input name="town" placeholder="Town"><button>Answer</button></form>'
            + message,
        )

    return {"/": home, "/holiday.png": Response(photo, "image/png")}


def pivot() -> dict:
    domain = "larkspur-labs.example"
    forgotten = f"staging-{rng.randrange(16**4):04x}.{domain}"
    code = f"heron-{rng.randrange(10000):04}"
    certificates = [
        (f"www.{domain}", "2026-01-08", "valid"),
        (f"mail.{domain}", "2025-11-21", "valid"),
        (forgotten, "2023-04-02", "expired"),
    ]
    commits = {
        "e41c9a7": ("Update the README", "+Larkspur Labs website"),
        "b70d2f5": ("Oops, remove the access code", f"-STAGING_ACCESS_CODE={code}\n+STAGING_ACCESS_CODE="),
        "93ae018": ("Add the contact form", '+<form action="/contact">'),
        "1f6b3cc": ("First version", "+Hello world"),
    }

    def certs(request: Request) -> Response:
        query = request.query.get("q", "").strip().lower().removeprefix("%.").removeprefix("*.")
        rows = ""
        if query:
            found = [c for c in certificates if query == domain or query == c[0]]
            rows = "".join(f"<li><code>{h}</code> issued {d}, {s}</li>" for h, d, s in found)
            rows = f"<ul>{rows}</ul>" if rows else "<p>No certificate found.</p>"
        return page(
            "Certificate log search",
            "<p>Every certificate ever issued is public.</p>"
            '<form><input name="q" placeholder="domain.example"><button>Search</button></form>' + rows,
        )

    def repository(request: Request) -> Response:
        commit = commits.get(request.query.get("commit", ""))
        if commit:
            return page(commit[0], f'<pre>{escape(commit[1])}</pre><p><a href="/code">History</a></p>')
        rows = "".join(
            f'<li><a href="/code?commit={id}">{id}</a> {title}</li>' for id, (title, _) in commits.items()
        )
        return page("larkspur-labs/website", f"<p>History of the public repository</p><ul>{rows}</ul>")

    def browse(request: Request) -> Response:
        host = request.query.get("host", "").strip().lower()
        result = ""
        if host == forgotten:
            given = request.query.get("code", "").strip()
            result = (
                f"<p>Staging server. Release key: <code>{FLAG}</code></p>"
                if given == code
                else "<p>Staging server: a valid access code is required.</p>"
            )
        elif host in {domain, f"www.{domain}"}:
            result = "<p>Larkspur Labs: we make things. Our code is open source.</p>"
        elif host:
            result = "<p>This server does not answer.</p>"
        return page(
            "Simulated browser",
            '<form><input name="host" placeholder="Server name">'
            '<input name="code" placeholder="Access code, if it asks for one">'
            f"<button>Visit</button></form>{result}",
        )

    return {
        "/": page(
            "The forgotten server",
            f"<p>Target: the fictional company <code>{domain}</code>. It once had a test server that "
            "nobody switched off. Find it, and find the way in.</p>"
            '<ul><li><a href="/certs">Certificate log search</a></li>'
            '<li><a href="/code">Their public code repository</a></li>'
            '<li><a href="/browse">Simulated browser</a></li></ul>',
        ),
        "/certs": certs,
        "/code": repository,
        "/browse": browse,
    }


CHALLENGES = {"robots": robots, "profile": profile, "geo": geo, "pivot": pivot}
