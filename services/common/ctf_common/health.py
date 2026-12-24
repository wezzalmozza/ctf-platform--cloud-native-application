"""Liveness and readiness routes, used by Compose healthchecks and Kubernetes probes."""

import logging
from collections.abc import Callable

from fastapi import FastAPI, HTTPException, status

logger = logging.getLogger(__name__)


def add_health_routes(app: FastAPI, *checks: Callable[[], None]) -> None:
    """Each check raises an exception when its dependency is unavailable."""

    @app.get("/health/live", include_in_schema=False)
    def live() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/health/ready", include_in_schema=False)
    def ready() -> dict[str, str]:
        for check in checks:
            try:
                check()
            except Exception as exc:
                logger.error("not ready, %s failed: %s", check.__name__, type(exc).__name__)
                raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Not ready") from exc
        return {"status": "ok"}


def configure_logging() -> None:
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s"
    )
    logging.getLogger("httpx").setLevel(logging.WARNING)
