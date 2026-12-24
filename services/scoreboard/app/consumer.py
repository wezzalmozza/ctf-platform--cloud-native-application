"""Reads flag.solved events from RabbitMQ."""

import asyncio
import logging

import aio_pika
from pydantic import ValidationError

from app.ranking import SolvedEvent, apply_event, get_settings

EXCHANGE = "ctf.events"
ROUTING_KEY = "flag.solved"
QUEUE = "scoreboard.flag-solved"
logger = logging.getLogger("scoreboard.consumer")


async def handle(message: aio_pika.abc.AbstractIncomingMessage) -> None:
    try:
        event = SolvedEvent.model_validate_json(message.body)
    except ValidationError:
        logger.error("invalid event dropped")
        await message.reject(requeue=False)
        return
    counted = await apply_event(event)
    # Acknowledged only once Redis has it; after a crash RabbitMQ sends it again.
    await message.ack()
    logger.info("event=%s team=%s counted=%s", event.event_id, event.team_id, counted)


async def run() -> None:
    url = get_settings().rabbitmq_url.get_secret_value()
    while True:
        try:
            async with await aio_pika.connect(url, timeout=5) as connection:
                channel = await connection.channel()
                await channel.set_qos(prefetch_count=10)
                exchange = await channel.declare_exchange(
                    EXCHANGE, aio_pika.ExchangeType.TOPIC, durable=True
                )
                queue = await channel.declare_queue(QUEUE, durable=True)
                await queue.bind(exchange, ROUTING_KEY)
                logger.info("waiting for events")
                async for message in queue:
                    await handle(message)
        except Exception as exc:
            logger.warning("consumer stopped: %s", type(exc).__name__)
        await asyncio.sleep(5)
