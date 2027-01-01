#!/usr/bin/env python3
"""Checks that metrics, logs, alerts and the dashboards work, and that they stay private."""

import base64
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

os.environ["KUBECONFIG"] = os.environ.get(
    "CTF_KUBECONFIG", str(Path.home() / ".kube/ctf-k3s.yaml")
)
SITE = os.environ.get("CTF_URL", "http://ctf.localhost:30080")
SERVICES = {"teams", "challenges", "submissions", "scoreboard", "instances"}
DASHBOARDS = [
    json.loads((Path(__file__).parent.parent / "deploy/monitoring" / name).read_text())
    for name in ("dashboard.json", "pods-dashboard.json")
]
# What Grafana would put in place of the variables of the queries.
VARIABLES = {"$__rate_interval": "5m", "$__range": "1h", "$namespace": "ctf", "$pod": ".+"}
failures = 0


def check(label: str, ok: bool, detail: object = "") -> None:
    global failures
    failures += not ok
    print(f"  {'PASS' if ok else 'FAIL'}  {label}" + ("" if ok else f": {detail}"))


def kubectl(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["kubectl", *args], text=True, capture_output=True, timeout=60)


def api(service: str, path: str, **params: str) -> dict:
    """Calls a monitoring service through the Kubernetes API: nothing needs to be exposed."""
    url = f"/api/v1/namespaces/monitoring/services/{service}/proxy{path}"
    result = kubectl("get", "--raw", f"{url}?{urllib.parse.urlencode(params)}")
    try:
        return json.loads(result.stdout)["data"]
    except (ValueError, KeyError):
        return {"error": result.stderr.strip() or result.stdout[:200]}


def fill(query: str) -> str:
    for name, value in VARIABLES.items():
        query = query.replace(name, value)
    return query


def metrics(query: str) -> list[dict]:
    return api("monitoring-prometheus:9090", "/api/v1/query", query=query).get("result", [])


def logs(query: str) -> list[dict]:
    start = str(int(time.time() - 3600) * 10**9)
    return api("loki:3100", "/loki/api/v1/query_range", query=query, start=start).get("result", [])


def eventually(function, *args, accept=bool, seconds: int = 90):
    """After an installation, the first metrics and logs take about a minute to arrive."""
    deadline = time.time() + seconds
    while not accept(result := function(*args)) and time.time() < deadline:
        time.sleep(3)
    return result


def services_up() -> set[str]:
    return {r["metric"]["service"] for r in metrics('up{job="monitoring/ctf-services"} == 1')}


def reachable(target: str) -> str:
    host, port = target.split(":")
    code = f"import socket; socket.create_connection(('{host}', {port}), 3)"
    result = kubectl("exec", "-n", "ctf", "deploy/teams", "-c", "teams", "--", "python", "-c", code)
    if result.returncode == 0:
        return "open"
    timed_out = re.search(r"TimeoutError|ConnectionRefusedError", result.stderr)
    return "blocked" if timed_out else f"error {result.stderr.strip()[-200:]}"


def public_page(path: str) -> str:
    try:
        with urllib.request.urlopen(SITE + path, timeout=10) as response:
            return response.read().decode()
    except urllib.error.HTTPError as error:
        return error.read().decode()


def grafana(path: str) -> dict:
    """Grafana needs a password, which the Kubernetes API does not forward."""
    data = json.loads(kubectl("-n", "monitoring", "get", "secret", "grafana-admin", "-o", "json").stdout)
    secret = data["data"]["admin-password"]
    login = base64.b64encode(b"admin:" + base64.b64decode(secret)).decode()
    request = urllib.request.Request(
        f"http://127.0.0.1:{grafana_port}{path}", headers={"Authorization": f"Basic {login}"}
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        return {"error": f"{error.code} {error.read()[:200]!r}"}


forward = subprocess.Popen(
    ["kubectl", "-n", "monitoring", "port-forward", "svc/prometheus-grafana", ":80"],
    stdout=subprocess.PIPE,
    text=True,
)
try:
    found = re.search(r":(\d+) ->", forward.stdout.readline())
    if not found:
        raise SystemExit("Grafana cannot be reached: run ./scripts/monitoring-install.sh")
    grafana_port = found[1]

    queries = {
        f"{d['title']}: {p['title']}": p["targets"]
        for d in DASHBOARDS
        for p in d["panels"]
        if p["type"] != "logs"
    }
    private = ["monitoring-prometheus:9090", "loki:3100", "prometheus-grafana:80"]
    with ThreadPoolExecutor(6) as pool:
        up = pool.submit(eventually, services_up, accept=lambda s: s == SERVICES)
        flags = pool.submit(eventually, metrics, "ctf_flag_attempts_total")
        cluster = {
            "pods": pool.submit(eventually, metrics, 'kube_pod_info{namespace="ctf"}'),
            "containers": pool.submit(
                eventually, metrics, 'container_memory_working_set_bytes{namespace="ctf"}'
            ),
            "machine": pool.submit(eventually, metrics, "node_memory_working_set_bytes"),
        }
        rules = pool.submit(api, "monitoring-prometheus:9090", "/api/v1/rules", type="alert")
        log_lines = pool.submit(eventually, logs, '{namespace="ctf"}')
        probes = pool.submit(logs, '{namespace="ctf"} |~ "GET /(health/|metrics)"')
        panels = {
            title: [
                pool.submit(
                    api, "monitoring-prometheus:9090", "/api/v1/query",
                    query=fill(target["expr"]),
                )
                for target in targets
            ]
            for title, targets in queries.items()
        }  # fmt: skip
        dashboards = {
            d["title"]: pool.submit(grafana, f"/api/dashboards/uid/{d['uid']}") for d in DASHBOARDS
        }
        sources = {
            name: pool.submit(grafana, f"/api/datasources/uid/{name}/health")
            for name in ("prometheus", "loki")
        }
        blocked = {t: pool.submit(reachable, t.replace(":", ".monitoring:")) for t in private}
        pages = {p: pool.submit(public_page, p) for p in ("/metrics", "/api/teams/metrics")}
finally:
    forward.terminate()

print("== Metrics ==")
check("Prometheus reads the five services", up.result() == SERVICES, SERVICES - up.result())
check("flag attempts are counted", len(flags.result()) >= 2, flags.result())
for name, result in cluster.items():
    check(f"Kubernetes metrics: {name}", bool(result.result()), "no data")

print("== Alerts ==")
groups = rules.result().get("groups", [])
health = {r["name"]: r["health"] for g in groups if g["name"] == "ctf" for r in g["rules"]}
check("the 6 alerts of the platform are loaded", len(health) == 6, health)
broken = [r["name"] for g in groups for r in g["rules"] if r["health"] == "err"]
check("no alert has an error", bool(groups) and not broken, broken or rules.result())

print("== Logs ==")
containers = {s["stream"].get("container") for s in log_lines.result()}
check("Loki receives the platform's logs", bool(containers), "no line in the last hour")
check("health checks are filtered out", not probes.result(), probes.result()[:1])

print("== Grafana ==")
for title, result in dashboards.items():
    check(f"dashboard installed: {title}", "dashboard" in result.result(), result.result())
for name, result in sources.items():
    check(f"connected to {name}", result.result().get("status") == "OK", result.result())
errors = {t: r.result() for t, rs in panels.items() for r in rs if "error" in r.result()}
check("every panel's query is valid", not errors, errors)

print("== Private ==")
for target, result in blocked.items():
    check(f"the platform cannot reach {target}", result.result() == "blocked", result.result())
for path, page in pages.items():
    check(f"{path} is not public", "http_requests_total" not in page.result(), "metrics are visible")

print(f"\n{failures} check(s) failed." if failures else "\nMonitoring verified.")
sys.exit(1 if failures else 0)
