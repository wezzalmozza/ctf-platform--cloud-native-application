"""Publishes solves to RabbitMQ (transactional outbox).

A solve is saved in PostgreSQL first and published afterwards, so a RabbitMQ
outage delays the scoreboard but never loses points. A solve can be published
twice after a crash: the scoreboard ignores event ids it has already counted.
"""

import asyncio
import json
import logging

import aio_pika
from ctf_common import db
from pydantic import SecretStr
from pydantic_settings import BaseSettings
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models import Solve

EXCHANGE = "ctf.events"
ROUTING_KEY = "flag.solved"
logger = logging.getLogger("submissions.outbox")


class BrokerSettings(BaseSettings):
    rabbitmq_url: SecretStr


def pending_events() -> list[dict]:
    with Session(db.get_engine()) as session:
        solves = session.scalars(
            select(Solve).where(Solve.published.is_(False)).order_by(Solve.id).limit(100)
        )
        return [
            {
                "event_id": solve.id,
                "team_id": solve.team_id,
                "team_name": solve.team_name,
                "challenge_id": solve.challenge_id,
                "points": solve.points,
                "timestamp": solve.created_at.timestamp(),
            }
            for solve in solves
        ]


def mark_published(event_id: int) -> None:
    with Session(db.get_engine()) as session:
        session.execute(update(Solve).where(Solve.id == event_id).values(published=True))
        session.commit()


async def publish_pending(exchange: aio_pika.abc.AbstractExchange) -> None:
    for event in await asyncio.to_thread(pending_events):
        message = aio_pika.Message(
            json.dumps(event).encode(),
            content_type="application/json",
            delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
        )
        # Raises if the broker does not confirm, or if no queue receives the message.
        await exchange.publish(message, ROUTING_KEY, mandatory=True, timeout=5)
        await asyncio.to_thread(mark_published, event["event_id"])


async def run() -> None:
    url = BrokerSettings().rabbitmq_url.get_secret_value()
    while True:
        try:
            async with await aio_pika.connect(url, timeout=5) as connection:
                channel = await connection.channel(publisher_confirms=True, on_return_raises=True)
                exchange = await channel.declare_exchange(
                    EXCHANGE, aio_pika.ExchangeType.TOPIC, durable=True
                )
                logger.info("connected to RabbitMQ")
                while True:
                    await publish_pending(exchange)
                    await asyncio.sleep(1)
        except Exception as exc:
            logger.warning("publishing paused, retrying in 5s: %s", type(exc).__name__)
            await asyncio.sleep(5)
