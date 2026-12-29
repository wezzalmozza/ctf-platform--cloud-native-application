"""Metrics read by Prometheus on /metrics. Traefik does not route this path to the outside."""

from fastapi import FastAPI
from prometheus_fastapi_instrumentator import Instrumentator


def add_metrics(app: FastAPI) -> None:
    """Counts and times requests by route, never by full URL or by user."""
    Instrumentator(
        should_group_status_codes=False,  # 429 (rate limit) must not be mixed with 404
        excluded_handlers=["^/health/", "^/metrics$"],
    ).instrument(
        app, latency_lowr_buckets=(0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5)
    ).expose(app, include_in_schema=False)
