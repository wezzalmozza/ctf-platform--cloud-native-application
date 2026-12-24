"""Sends the ranking to every connected browser."""

import asyncio
import logging

from fastapi import WebSocket

from app.ranking import CHANNEL, get_ranking, get_redis

MAX_CLIENTS = 500
clients: set[WebSocket] = set()
logger = logging.getLogger("scoreboard.live")


async def send_ranking(*targets: WebSocket) -> None:
    payload = [rank.model_dump() for rank in await get_ranking()]

    async def send(client: WebSocket) -> None:
        try:
            await asyncio.wait_for(client.send_json(payload), timeout=2)
        except Exception:
            clients.discard(client)  # gone or too slow

    await asyncio.gather(*(send(client) for client in targets))


async def run() -> None:
    while True:
        try:
            async with get_redis().pubsub() as pubsub:
                await pubsub.subscribe(CHANNEL)
                # The first message confirms the subscription, which also
                # refreshes clients that missed updates during an outage.
                async for _ in pubsub.listen():
                    await send_ranking(*clients)
        except Exception as exc:
            logger.warning("live updates paused: %s", type(exc).__name__)
        await asyncio.sleep(5)
