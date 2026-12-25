#!/usr/bin/env python3
"""Runs each challenge image as restricted as in Kubernetes, and solves it.

Usage: test-challenges.py [image prefix] [tag]
"""

import secrets
import subprocess
import sys
import time

from solvers import SOLVERS, Site

prefix = sys.argv[1] if len(sys.argv) > 1 else "ctf-platform"
tag = sys.argv[2] if len(sys.argv) > 2 else "dev"
RESTRICTIONS = [
    "--read-only", "--tmpfs=/tmp:size=16m", "--user=10001:10001", "--cap-drop=ALL",
    "--security-opt=no-new-privileges", "--memory=192m", "--cpus=0.25",
]  # fmt: skip


def docker(*args: str) -> str:
    return subprocess.run(
        ["docker", *args], check=True, text=True, stdout=subprocess.PIPE
    ).stdout.strip()


failures = 0
for slug, solve in SOLVERS.items():
    flag = f"CTF{{{secrets.token_hex(16)}}}"
    image = f"{prefix}/challenge-{slug}:{tag}"
    container = docker(
        "run", "-d", *RESTRICTIONS, "-e", f"FLAG={flag}", "-p", "127.0.0.1::8080", image
    )
    try:
        site = Site("http://" + docker("port", container, "8080").splitlines()[0])
        for _ in range(60):
            try:
                site.open("/healthz")
                break
            except OSError:
                time.sleep(0.5)
        found = solve(site)
        time.sleep(1)
        killed = docker("inspect", "-f", "{{.State.OOMKilled}}", container)
        ok = found == flag and killed == "false"
        print(f"  {'PASS' if ok else 'FAIL'}  {slug}: solved={found == flag} out_of_memory={killed}")
        if not ok:
            subprocess.run(["docker", "logs", "--tail", "20", container])
            failures += 1
    finally:
        docker("rm", "-f", container)
sys.exit(1 if failures else 0)
