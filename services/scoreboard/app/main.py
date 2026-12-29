import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from ctf_common.health import configure_logging
from ctf_common.metrics import add_metrics
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect, status
from redis import RedisError

from app import consumer, live
from app.ranking import Rank, get_ranking, get_redis

configure_logging()


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    tasks = [asyncio.create_task(consumer.run()), asyncio.create_task(live.run())]
    yield
    for task in tasks:
        task.cancel()


app = FastAPI(title="Scoreboard Service", lifespan=lifespan)
add_metrics(app)


@app.get("/health/live", include_in_schema=False)
async def alive() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/health/ready", include_in_schema=False)
async def ready() -> dict[str, str]:
    try:
        await get_redis().ping()
    except RedisError as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Not ready") from exc
    return {"status": "ok"}


# The scoreboard is public on purpose: it only shows team names and points.
@app.get("/scoreboard")
async def scoreboard() -> list[Rank]:
    return await get_ranking()


@app.websocket("/ws/scoreboard")
async def scoreboard_live(websocket: WebSocket) -> None:
    if len(live.clients) >= live.MAX_CLIENTS:
        await websocket.close(status.WS_1013_TRY_AGAIN_LATER)
        return
    await websocket.accept()
    live.clients.add(websocket)
    try:
        await live.send_ranking(websocket)
        while True:
            await websocket.receive_text()  # nothing expected: detects disconnection
    except WebSocketDisconnect:
        pass
    finally:
        live.clients.discard(websocket)
