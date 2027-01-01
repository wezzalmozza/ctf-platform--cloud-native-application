"""Forensics challenges: each one is a file, generated at startup, that hides the flag."""

import base64
import io
import struct
import zipfile

from ctfweb import FLAG, file_challenge, png, rng, sunset


def zipped(name: str) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(zipfile.ZipInfo(name), FLAG + "\n", zipfile.ZIP_DEFLATED)
    return buffer.getvalue()


def polyglot() -> dict:
    return file_challenge(
        "More than meets the eye",
        "<p>A suspect sent this picture to a colleague. It opens normally, "
        "but it seems a little heavy for what it shows.</p>",
        "sunset.png",
        png(320, 200, bytes(sunset(320, 200))) + zipped("secret.txt"),
    )


def checksum(data: bytes) -> int:
    total = sum(struct.unpack(f">{(len(data) + 1) // 2}H", data + b"\0" * (len(data) % 2)))
    while total >> 16:
        total = (total & 0xFFFF) + (total >> 16)
    return ~total & 0xFFFF


def pcap() -> dict:
    client, server = bytes([192, 168, 1, 23]), bytes([192, 168, 1, 80])
    packets: list[bytes] = []

    def tcp(from_client: bool, port: int, seq: int, ack: int, flags: int, data: bytes = b"") -> None:
        source, target = (client, server) if from_client else (server, client)
        ports = (port, 80) if from_client else (80, port)
        segment = struct.pack(">HHIIBBHHH", *ports, seq, ack, 5 << 4, flags, 64240, 0, 0) + data
        pseudo = source + target + struct.pack(">BBH", 0, 6, len(segment))
        segment = segment[:16] + struct.pack(">H", checksum(pseudo + segment)) + segment[18:]
        ip = struct.pack(
            ">BBHHHBBH4s4s", 0x45, 0, 20 + len(segment), len(packets), 0x4000, 64, 6, 0, source, target
        )
        ip = ip[:10] + struct.pack(">H", checksum(ip)) + ip[12:]
        macs = (b"\x02\0\0\0\0\x50", b"\x02\0\0\0\0\x17")
        ethernet = b"".join(macs if from_client else macs[::-1]) + b"\x08\x00"
        packets.append(ethernet + ip + segment)

    def exchange(port: int, request: bytes, answer: bytes) -> None:
        c, s = rng.getrandbits(31), rng.getrandbits(31)
        syn, ack, push, fin = 0x02, 0x10, 0x18, 0x11
        tcp(True, port, c, 0, syn)
        tcp(False, port, s, c + 1, syn | ack)
        tcp(True, port, c + 1, s + 1, ack)
        tcp(True, port, c + 1, s + 1, push, request)
        tcp(False, port, s + 1, c + 1 + len(request), push, answer)
        tcp(True, port, c + 1 + len(request), s + 1 + len(answer), fin)
        tcp(False, port, s + 1 + len(answer), c + 2 + len(request), fin)
        tcp(True, port, c + 2 + len(request), s + 2 + len(answer), ack)

    def get(path: str, extra: str = "") -> bytes:
        return f"GET {path} HTTP/1.1\r\nHost: intranet.local\r\n{extra}\r\n".encode()

    def answer(status: str, body: str) -> bytes:
        return f"HTTP/1.1 {status}\r\nContent-Length: {len(body)}\r\n\r\n{body}".encode()

    login = base64.b64encode(f"backup:{FLAG}".encode()).decode()
    for i in range(30):
        if i == 19:
            header = f"Authorization: Basic {login}\r\n"
            exchange(40000 + i, get("/backup/", header), answer("200 OK", "3 archives"))
        else:
            path = rng.choice(["/", "/news", "/menu", "/calendar", "/backup/"])
            denied = path == "/backup/"
            exchange(
                40000 + i,
                get(path),
                answer("401 Unauthorized", "Login required") if denied else answer("200 OK", "Hello"),
            )

    capture = struct.pack("<IHHiIII", 0xA1B2C3D4, 2, 4, 0, 0, 65535, 1)
    for i, packet in enumerate(packets):
        time = 1767225600 + i // 4, i % 4 * 250000
        capture += struct.pack("<IIII", *time, len(packet), len(packet)) + packet
    return file_challenge(
        "Wire tap",
        "<p>We recorded the office network for one minute. Somebody logged in to the backup "
        "server, and that site does not use HTTPS. The password is the flag.</p>",
        "office.pcap",
        capture,
    )


def lsb() -> dict:
    pixels = sunset(320, 200)
    message = FLAG.encode() + b"\0"
    bits = [byte >> shift & 1 for byte in message for shift in range(7, -1, -1)]
    for i, bit in enumerate(bits):
        pixels[i] = pixels[i] & 0xFE | bit
    return file_challenge(
        "Invisible ink",
        "<p>Nothing is appended to this picture, and its metadata is clean. Yet a message travels "
        "in it: red, green, blue, red, green, blue... each colour carries the "
        "<em>least significant</em> part of the secret.</p>",
        "postcard.png",
        png(320, 200, bytes(pixels)),
    )


def disk() -> dict:
    """A FAT12 floppy: 1 boot sector, 2 FATs of 9 sectors, 14 root sectors, then the data."""
    image = bytearray(1_474_560)
    image[:62] = struct.pack(
        "<3s8sHBHBHHBHHHIIBBBI11s8s", b"\xeb\x3c\x90", b"MSDOS5.0", 512, 1, 1, 2, 224, 2880, 0xF0,
        9, 18, 2, 0, 0, 0, 0, 0x29, rng.getrandbits(32), b"EVIDENCE   ", b"FAT12   ",
    )  # fmt: skip
    image[510:512] = b"\x55\xaa"
    fat = bytearray(9 * 512)

    def set_entry(cluster: int, value: int) -> None:
        at = cluster * 3 // 2
        pair = int.from_bytes(fat[at : at + 2], "little")
        pair = pair & 0x000F | value << 4 if cluster % 2 else pair & 0xF000 | value
        fat[at : at + 2] = pair.to_bytes(2, "little")

    set_entry(0, 0xFF0)
    set_entry(1, 0xFFF)
    files = [
        (b"README  TXT", b"Holiday pictures are on the other disk.\r\n", False),
        (b"\xe5ECRET  ZIP", zipped("secret.txt"), True),
        (b"SHOPPINGTXT", b"Milk, eggs, a hammer, a shredder\r\n", False),
    ]
    root, data = 19 * 512, 33 * 512
    for i, (name, content, deleted) in enumerate(files):
        cluster = 2 + i  # each file fits in one cluster
        image[data + i * 512 : data + i * 512 + len(content)] = content
        # Deleting a file only frees its cluster and replaces the first letter of its name.
        if not deleted:
            set_entry(cluster, 0xFFF)
        date = (2026 - 1980) << 9 | 3 << 5 | 14
        entry = struct.pack("<11sBBBHHHHHHHI", name, 0x20, 0, 0, 0, date, date, 0, 0, date, cluster, len(content))
        image[root + i * 32 : root + (i + 1) * 32] = entry
    image[512 : 10 * 512] = image[10 * 512 : 19 * 512] = fat
    return file_challenge(
        "Deleted, not gone",
        "<p>This floppy disk was seized from a suspect, who had just enough time to delete one "
        "file. Bring it back.</p>",
        "floppy.img",
        bytes(image),
    )


CHALLENGES = {"polyglot": polyglot, "pcap": pcap, "lsb": lsb, "disk": disk}
