"""Binary exploitation challenges: a page that sends the player's input to a vulnerable program."""

import re
import subprocess
import tempfile
from functools import partial
from pathlib import Path

from ctfweb import FLAG, Request, Response, download, escape, page, text

FOLDER = Path(__file__).parent / "pwn"
OUTPUT_LIMIT = 64 * 1024


def run(program: Path, data: bytes) -> bytes:
    # Limits on output, CPU time and core files: a hijacked program cannot exhaust the pod.
    command = ["prlimit", f"--fsize={OUTPUT_LIMIT}", "--cpu=3", "--core=0", str(program)]
    with tempfile.TemporaryFile(dir="/tmp") as output:
        try:
            process = subprocess.run(
                command, input=data, stdout=output, stderr=subprocess.STDOUT,
                env={"FLAG": FLAG}, timeout=5,
            )  # fmt: skip
            code = process.returncode
            end = f"\n[killed by signal {-code}]\n" if code < 0 else f"\n[exit code {code}]\n"
        except subprocess.TimeoutExpired:
            end = "\n[stopped after 5 seconds]\n"
        output.seek(0)
        return output.read(OUTPUT_LIMIT) + end.encode()


def unescape(value: str) -> bytes:
    """Turns the text of the form into bytes: \\x41 and \\n are understood."""
    value = value.replace("\r\n", "\n").replace("\\n", "\n")
    return re.sub(r"\\x([0-9a-fA-F]{2})", lambda m: chr(int(m[1], 16)), value).encode("latin-1", "replace")


def challenge(name: str, title: str, story: str) -> dict:
    program = FOLDER / name
    source = (FOLDER / f"{name}.c").read_text()

    def home(request: Request) -> Response:
        result = ""
        if request.method == "POST":
            output = run(program, unescape(request.form.get("input", "")))
            result = f"<h2>Output</h2><pre>{escape(output.decode('latin-1'))}</pre>"
        return page(
            title,
            f'{story}<p><a href="/{name}" download>⬇ program</a> (x86-64 Linux) · '
            f'<a href="/{name}.c">source code</a></p>'
            '<form method="post"><label>Input of the program (<code>\\x41</code> and <code>\\n</code> '
            'are understood)<textarea name="input" rows="4"></textarea></label><button>Run</button></form>'
            f"{result}<p><small>From a script, send the raw bytes: "
            "<code>curl --data-binary @payload THIS_ADDRESS/run</code></small></p>",
        )

    def raw(request: Request) -> Response:
        return Response(run(program, request.body), "application/octet-stream")

    return {
        "/": home,
        "/run": raw,
        f"/{name}": download(name, program.read_bytes()),
        f"/{name}.c": text(source),
    }


CHALLENGES = {
    "overflow": partial(
        challenge, "overflow", "Noisy neighbours",
        "<p>The program stores your name right next to something important.</p>",
    ),
    "ret2win": partial(
        challenge, "ret2win", "Take the exit",
        "<p>One function of this program is never called. Convince it otherwise.</p>",
    ),
    "format": partial(
        challenge, "format", "Echo chamber",
        "<p>It repeats everything you say, a little too literally. The flag is in its memory.</p>",
    ),
    "heap": partial(
        challenge, "heap", "Ghost in the heap",
        "<p>Deleted accounts are gone for good. Or are they? All the commands go in one input.</p>",
    ),
}  # fmt: skip
