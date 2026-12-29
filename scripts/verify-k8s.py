#!/usr/bin/env python3
"""Checks the platform on k3s: launches and solves challenges, then attacks from inside one.

Stops the test teams' running instances. Takes about a minute.
"""

import json
import os
import subprocess
import sys
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

os.environ["CTF_URL"] = "http://ctf.localhost:30080"
os.environ["KUBECONFIG"] = str(Path.home() / ".kube/ctf-k3s.yaml")

from ctf_dev import login, request  # noqa: E402  (needs CTF_URL)
from solvers import SOLVERS, Site  # noqa: E402

failures = 0


def check(label: str, ok: bool, detail: object = "") -> None:
    global failures
    failures += not ok
    print(f"  {'PASS' if ok else 'FAIL'}  {label}" + ("" if ok else f": {detail}"))


def kubectl(*args: str, stdin: str | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["kubectl", *args], input=stdin, text=True, capture_output=True, timeout=60
    )


def get(*args: str) -> dict:
    result = kubectl("get", *args, "-o", "json")
    if result.returncode:
        raise SystemExit(result.stderr)
    return json.loads(result.stdout)


def wait_until(condition, seconds: int) -> bool:
    deadline = time.time() + seconds
    while not (done := condition()) and time.time() < deadline:
        time.sleep(1)
    return bool(done)


def instances(token: str) -> list[dict]:
    return request("GET", "/api/instances", token)[1] or []


def stop_all(token: str) -> None:
    pods = [f"pod/{instance['id']}" for instance in instances(token)]
    for pod in pods:
        request("DELETE", f"/api/instances/{pod.removeprefix('pod/')}", token)
    # The API hides a stopping pod at once, but the pod keeps its slot until it is gone.
    if pods:
        kubectl("wait", "--for=delete", *pods, "-n", "challenges", "--timeout=20s")


def start(token: str, challenge_id: int) -> dict:
    status, body, _ = request("POST", "/api/instances", token, {"challenge_id": challenge_id})
    if status != 201:
        raise SystemExit(f"Cannot start an instance: {status} {body}")
    wait_until(lambda: any(i["id"] == body["id"] and i["ready"] for i in instances(token)), 60)
    return body


def solve(slug: str, instance: dict) -> str | None:
    host = urllib.parse.urlsplit(instance["url"]).hostname
    site = Site("http://127.0.0.1:30080", host)
    for _ in range(15):  # Traefik needs a moment to learn the new route
        try:
            site.open("/healthz")
            break
        except OSError:
            time.sleep(1)
    return SOLVERS[slug](site)


print("== End-to-end test on k3s ==")
smoke = subprocess.run([sys.executable, "-B", str(Path(__file__).parent / "smoke-test.py")])
check("platform works", smoke.returncode == 0, "see above")
seed = subprocess.run([sys.executable, "-B", str(Path(__file__).parent / "seed-challenges.py")])
if smoke.returncode or seed.returncode:
    raise SystemExit("Fix the platform before testing isolation.")

print("== Challenge instances ==")
player1, player2 = login("player1"), login("player2")
catalog = {c["slug"]: c["id"] for c in request("GET", "/api/challenges", player1)[1] if c["slug"]}
stop_all(player1)
stop_all(player2)
for slug, challenge_id in catalog.items():
    if slug not in SOLVERS:
        continue
    instance = start(player1, challenge_id)
    flag = solve(slug, instance)
    check(f"{slug} starts and can be solved", flag is not None, "no flag found")
    if flag:
        body = {"challenge_id": challenge_id, "flag": flag}
        status, answer, headers = request("POST", "/api/submissions", player1, body)
        if status == 429:
            time.sleep(int(headers["Retry-After"]) + 1)
            status, answer, _ = request("POST", "/api/submissions", player1, body)
        # 409: already solved by a previous run of this script.
        accepted = status == 409 or (status == 200 and answer["correct"])
        check(f"{slug} flag is accepted", accepted, (status, answer))
    stop_all(player1)

mine = start(player1, catalog["web-sqli"])
start(player1, catalog["web-sqli"])
code = request("POST", "/api/instances", player1, {"challenge_id": catalog["web-sqli"]})[0]
check("third instance refused", code == 409, code)
other = start(player2, catalog["web-sqli"])
code = request("DELETE", f"/api/instances/{mine['id']}", player2)[0]
check("another team cannot stop it", code == 404, code)

print("== Attack from inside a challenge pod ==")
PROBE = """
import socket, sys
try:
    socket.create_connection((sys.argv[1], int(sys.argv[2])), 3).close()
    print("open")
except OSError as error:
    print("blocked", error)
"""


def probe(namespace: str, pod: str, host: str, port: int) -> str:
    result = kubectl("exec", "-n", namespace, pod, "--", "python", "-c", PROBE, host, str(port))
    return result.stdout.strip() or f"error {result.stderr.strip()}"


def service_ip(name: str, namespace: str = "ctf") -> str:
    return get("service", name, "-n", namespace)["spec"]["clusterIP"]


node = get("nodes")["items"][0]["status"]["addresses"]
node_ip = next(a["address"] for a in node if a["type"] == "InternalIP")
targets = {
    "PostgreSQL": (service_ip("postgres"), 5432),
    "Redis": (service_ip("redis"), 6379),
    "RabbitMQ": (service_ip("rabbitmq"), 5672),
    "Keycloak": (service_ip("keycloak"), 8080),
    "Teams API": (service_ip("teams"), 8000),
    "Kubernetes API": (service_ip("kubernetes", "default"), 443),
    "Kubernetes API on the node": (node_ip, 6443),
    "kubelet": (node_ip, 10250),
    "another team's instance": (
        get("pod", other["id"], "-n", "challenges")["status"]["podIP"], 8080
    ),
    "Internet": ("1.1.1.1", 443),
    "DNS server": (service_ip("kube-dns", "kube-system"), 53),
}  # fmt: skip
with ThreadPoolExecutor(4) as pool:
    results = pool.map(lambda t: probe("challenges", mine["id"], *t), targets.values())
for name, result in zip(targets, results):
    check(f"cannot reach {name}", result.startswith("blocked"), result)
# Proves that "blocked" comes from the policies, not from a broken probe.
result = probe("ctf", "deploy/teams", "postgres", 5432)
check("control: Teams reaches PostgreSQL", result == "open", result)
result = probe("ctf", "deploy/scoreboard", "postgres", 5432)
check("Scoreboard cannot reach PostgreSQL", result.startswith("blocked"), result)

INSIDE = """
import os
status = dict(line.split(":", 1) for line in open("/proc/self/status"))
def writable(path):
    try:
        open(path, "w").close()
        return True
    except OSError:
        return False
print(os.getuid() != 0)
print(int(status["CapEff"], 16) == 0 and int(status["CapBnd"], 16) == 0)
print(status["NoNewPrivs"].strip() == "1")
print(status["Seccomp"].strip() == "2")
print(not writable("/srv/x") and not writable("/etc/x"))
print(not os.path.exists("/var/run/secrets/kubernetes.io"))
"""
lines = kubectl("exec", "-n", "challenges", mine["id"], "--", "python", "-c", INSIDE)
labels = [
    "not root", "no Linux capability", "cannot gain privileges", "seccomp filter active",
    "read-only filesystem", "no Kubernetes token",
]  # fmt: skip
answers = lines.stdout.split()
for index, label in enumerate(labels):
    check(label, answers[index : index + 1] == ["True"], lines.stderr or answers)

print("== Kubernetes permissions ==")


def allowed(verb: str, resource: str, namespace: str) -> bool:
    account = "--as=system:serviceaccount:ctf:instances"
    # kubectl reads "pods/exec" as a pod named "exec", so the subresource goes in a flag.
    resource, _, subresource = resource.partition("/")
    result = kubectl(
        "auth", "can-i", verb, resource, f"--subresource={subresource}", "-n", namespace, account
    )
    answer = result.stdout.strip()
    if answer not in ("yes", "no"):
        raise SystemExit(f"Cannot check permissions: {result.stderr}")
    return answer == "yes"


check("Instances can create challenge pods", allowed("create", "pods", "challenges"))
for verb, resource, namespace in [
    ("create", "pods", "ctf"),
    ("get", "secrets", "ctf"),
    ("get", "secrets", "challenges"),
    ("create", "pods/exec", "challenges"),
    ("create", "deployments", "challenges"),
    ("delete", "networkpolicies", "challenges"),
    ("create", "rolebindings", "challenges"),
    ("list", "nodes", "default"),
]:
    check(f"Instances cannot {verb} {resource} in {namespace}", not allowed(verb, resource, namespace))

privileged = {
    "apiVersion": "v1",
    "kind": "Pod",
    "metadata": {"name": "attack", "namespace": "challenges"},
    "spec": {
        "hostPID": True,
        "containers": [{"name": "a", "image": "a", "securityContext": {"privileged": True}}],
    },
}
result = kubectl("create", "--dry-run=server", "-f", "-", stdin=json.dumps(privileged))
check("privileged pod refused", "violates PodSecurity" in result.stderr, result.stderr)

print("== Expiry ==")
spec = get("pod", mine["id"], "-n", "challenges")["spec"]
check("Kubernetes stops it after 30 minutes", spec["activeDeadlineSeconds"] == 1800)
kubectl("annotate", "pod", mine["id"], "-n", "challenges", "--overwrite", "ctf/expires-at=0")
gone = wait_until(lambda: kubectl("get", "pod", mine["id"], "-n", "challenges").returncode, 45)
check("expired instance is deleted", gone)
routes = f"ingress/{mine['id']}", f"service/{mine['id']}"
gone = wait_until(
    lambda: not kubectl("get", *routes, "-n", "challenges", "--ignore-not-found").stdout, 20
)
check("its address is removed too", gone)
stop_all(player1)
stop_all(player2)

print(f"\n{failures} check(s) failed." if failures else "\nKubernetes deployment verified.")
sys.exit(1 if failures else 0)
