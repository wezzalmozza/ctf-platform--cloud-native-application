#!/usr/bin/env python3
"""Runs each challenge image as restricted as in Kubernetes, and solves it.

Usage: test-challenges.py [image prefix] [tag]
"""

import re
import secrets
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from catalog import CHALLENGES
from solvers import SOLVERS, Site

prefix = sys.argv[1] if len(sys.argv) > 1 else "ctf-platform"
tag = sys.argv[2] if len(sys.argv) > 2 else "dev"
FOLDER = Path(__file__).resolve().parent.parent / "challenges"
RESTRICTIONS = [
    "--read-only", "--tmpfs=/tmp:size=16m", "--user=10001:10001", "--cap-drop=ALL",
    "--security-opt=no-new-privileges", "--memory=192m", "--cpus=0.25",
]  # fmt: skip


def docker(*args: str) -> str:
    return subprocess.run(
        ["docker", *args], check=True, text=True, stdout=subprocess.PIPE
    ).stdout.strip()


def image_of(slug: str) -> str:
    # Challenges without their own folder are part of the kit.
    name = slug if (FOLDER / slug).is_dir() else "kit"
    return f"{prefix}/challenge-{name}:{tag}"


def test(slug: str) -> bool:
    flag = f"CTF{{{secrets.token_hex(16)}}}"
    container = docker(
        "run", "-d", *RESTRICTIONS, "-e", f"FLAG={flag}", "-e", f"CHALLENGE={slug}",
        "-p", "127.0.0.1::8080", image_of(slug),
    )  # fmt: skip
    found = error = None
    try:
        site = Site("http://" + docker("port", container, "8080").splitlines()[0])
        for _ in range(60):
            try:
                site.open("/healthz")
                break
            except OSError:
                time.sleep(0.5)
        try:
            found = SOLVERS[slug](site)
        except Exception as exc:  # one broken challenge must not hide the others
            error = exc
        time.sleep(1)
        killed = docker("inspect", "-f", "{{.State.OOMKilled}}", container)
        ok = found == flag and killed == "false"
        details = f" error={error!r}" if error else ""
        print(
            f"  {'PASS' if ok else 'FAIL'}  {slug}: "
            f"solved={found == flag} out_of_memory={killed}{details}"
        )
        if not ok:
            subprocess.run(["docker", "logs", "--tail", "20", container])
        return ok
    finally:
        docker("rm", "-f", container)


# A challenge missing from one of the lists would be invisible, or impossible to start.
values = (FOLDER.parent / "deploy/helm/ctf-platform/values.yaml").read_text()
slugs = {challenge["slug"] for challenge in CHALLENGES}
missing = [slug for slug in slugs if not re.search(rf"[\[ ]{slug}[,\]\n]", values)]
if missing or slugs != SOLVERS.keys():
    raise SystemExit(f"Lists differ: values.yaml lacks {missing}, solvers {slugs ^ SOLVERS.keys()}")

with ThreadPoolExecutor(max_workers=4) as pool:
    results = list(pool.map(test, SOLVERS))
print(f"{sum(results)} of {len(results)} challenges solved")
sys.exit(0 if all(results) else 1)
