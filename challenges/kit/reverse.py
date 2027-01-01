"""Reverse engineering challenges: programs that contain the flag, hidden in different ways.

The C programs are compiled once, when the image is built, with an empty space
after a marker. The flag of the team is written there at startup.
"""

import importlib.util
import marshal
from pathlib import Path

from ctfweb import FLAG, file_challenge, rng

FOLDER = Path(__file__).parent / "reverse"


def patched(name: str, marker: bytes, data: bytes) -> bytes:
    program = (FOLDER / name).read_bytes()
    at = program.index(marker) + len(marker)
    if any(program[at : at + len(data)]):
        raise ValueError(f"{name}: not enough space after the marker")
    return program[:at] + data + program[at + len(data) :]


def strings() -> dict:
    return file_challenge(
        "Plain sight",
        "<p>This program insists that it has nothing to hide. Is it telling the truth? "
        "You do not even need to run it.</p>",
        "nothing",
        patched("strings", b"note to self: ", FLAG.encode()),
    )


def xor() -> dict:
    key = b"\x4b\x1d\xa7\x32"
    hidden = bytes(((c ^ key[i % 4]) + i) & 0xFF for i, c in enumerate(FLAG.encode()))
    return file_challenge(
        "Locked box",
        "<p>The box opens only for the right password, and the password is the flag. "
        "The program must know how to check it...</p><p><small>x86-64 Linux</small></p>",
        "lockedbox",
        patched("xor", b"LOCKDATA", hidden),
    )


SNAKE = '''
SCALES = {hidden!r}

def shed(skin):
    return bytes(((ord(c) ^ 0x5A) + i) & 0xFF for i, c in enumerate(skin))

if __name__ == "__main__":
    print("Correct!" if shed(input("Password: ")) == SCALES else "Wrong.")
'''


def pyc() -> dict:
    hidden = bytes(((c ^ 0x5A) + i) & 0xFF for i, c in enumerate(FLAG.encode()))
    code = compile(SNAKE.format(hidden=hidden), "snake.py", "exec")
    return file_challenge(
        "Snake skin",
        "<p>The developer lost the source code. Only the compiled file is left, made with "
        "Python 3.12. The password is the flag.</p>",
        "snake.pyc",
        importlib.util.MAGIC_NUMBER + bytes(12) + marshal.dumps(code),
    )


def vm() -> dict:
    program = b""
    for i, c in enumerate(FLAG.encode()):
        a, b = rng.randrange(1, 256), rng.randrange(1, 256)
        # LOAD i; XOR a; ADD b; CHECK result
        program += bytes([0x10, i, 0x21, a, 0x32, b, 0x43, ((c ^ a) + b) & 0xFF])
    return file_challenge(
        "Tiny machine",
        "<p>This program is not written for your processor, but for one that its author invented. "
        "It is stripped, and the password is the flag.</p><p><small>x86-64 Linux</small></p>",
        "machine",
        patched("vm", b"TINYVM1:", program + b"\xff"),
    )


CHALLENGES = {"strings": strings, "xor": xor, "pyc": pyc, "vm": vm}
