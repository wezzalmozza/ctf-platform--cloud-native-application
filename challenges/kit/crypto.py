"""Cryptography challenges. WEAK ON PURPOSE."""

import random

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from ctfweb import FLAG, SEED, Request, Response, escape, page, rng, text


def is_prime(n: int) -> bool:
    """Miller-Rabin test, for a large odd n."""
    if any(n % p == 0 for p in (3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47)):
        return False
    d, s = n - 1, 0
    while d % 2 == 0:
        d, s = d // 2, s + 1
    for _ in range(20):
        x = pow(rng.randrange(2, n - 1), d, n)
        if x in (1, n - 1):
            continue
        for _ in range(s - 1):
            x = x * x % n
            if x == n - 1:
                break
        else:
            return False
    return True


def prime(bits: int) -> int:
    while True:
        # The two highest bits are set, so the product of two primes has the full size.
        n = rng.getrandbits(bits) | 3 << (bits - 2) | 1
        if n % 3 == 2 and is_prime(n):
            return n


def rsa() -> dict:
    n = prime(512) * prime(512)
    # The vulnerability: e = 3 without padding, so the message cubed is smaller than n.
    c = pow(int.from_bytes(FLAG.encode()), 3, n)
    return {
        "/": page(
            "Tiny exponent",
            "<p>To save battery, our sensor encrypts with textbook RSA and a very small "
            "exponent. No padding either: fewer bytes to send!</p>"
            f'<pre id="key">n = {n}\ne = 3\nc = {c}</pre>'
            "<p>The message is the flag, read as a big-endian number.</p>",
        )
    }


DAY = 1773446400  # 2026-03-14 00:00 UTC

SEED_SOURCE = '''import random, time

seed = int(time.time())              # a new key every second!
key = random.Random(seed).randbytes(len(flag))
print(bytes(a ^ b for a, b in zip(flag, key)).hex())
'''


def seed() -> dict:
    key = random.Random(DAY + rng.randrange(86400)).randbytes(len(FLAG))
    ciphertext = bytes(a ^ b for a, b in zip(FLAG.encode(), key)).hex()
    return {
        "/": page(
            "Time will tell",
            "<p>This script encrypted the flag, some time on 14 March 2026 (UTC).</p>"
            f'<pre>{escape(SEED_SOURCE)}</pre><p>Output: <code id="ciphertext">{ciphertext}</code></p>',
        )
    }


def ecb() -> dict:
    cipher = Cipher(algorithms.AES(SEED[:16]), modes.ECB())

    def encrypt(request: Request) -> Response:
        try:
            data = bytes.fromhex(request.query.get("data", ""))
        except ValueError:
            return text("data must be hexadecimal")
        if len(data) > 2048:
            return text("data is limited to 2048 bytes")
        # The vulnerability: in ECB mode, equal blocks give equal ciphertexts.
        message = data + FLAG.encode()
        padding = 16 - len(message) % 16
        encryptor = cipher.encryptor()
        return text((encryptor.update(message + bytes([padding]) * padding) + encryptor.finalize()).hex())

    return {
        "/": page(
            "Block party",
            "<p>Our encryption service appends a secret to your data, then encrypts everything:</p>"
            "<pre>AES-128-ECB(key, your_data || flag || PKCS#7 padding)</pre>"
            "<p>The key never changes and never leaves the server. Data and result are hexadecimal:</p>"
            '<p><a href="/encrypt?data=41414141">/encrypt?data=41414141</a></p>'
            "<p><small>You will want to write a script.</small></p>",
        ),
        "/encrypt": encrypt,
    }


CHALLENGES = {"rsa": rsa, "seed": seed, "ecb": ecb}
