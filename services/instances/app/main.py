import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

from ctf_common.auth import Player
from ctf_common.clients import fetch_challenge, fetch_team
from ctf_common.flags import derive_flag, get_flag_settings
from ctf_common.health import add_health_routes, configure_logging
from ctf_common.metrics import add_metrics
from fastapi import Depends, FastAPI, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field

from app.manager import (
    Instance,
    InstanceManager,
    LimitReached,
    NoCapacity,
    UnknownImage,
    get_manager,
)

configure_logging()
logger = logging.getLogger("instances")

Manager = Annotated[InstanceManager, Depends(get_manager)]


async def clean_up_forever() -> None:
    while True:
        try:
            await asyncio.to_thread(lambda: get_manager().delete_expired())
        except Exception:
            logger.exception("cleanup failed, will retry")
        await asyncio.sleep(30)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    get_flag_settings()  # fail at startup if the secret is missing
    task = asyncio.create_task(clean_up_forever())
    yield
    task.cancel()


def ping_kubernetes() -> None:
    get_manager().ping()


app = FastAPI(title="Instances Service", lifespan=lifespan)
add_health_routes(app, ping_kubernetes)
add_metrics(app)


class InstanceCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    challenge_id: int = Field(ge=1, le=2**31 - 1)


@app.get("/instances")
def list_instances(user: Player, manager: Manager) -> list[Instance]:
    return manager.list_for_team(fetch_team(user).id)


@app.post("/instances", status_code=status.HTTP_201_CREATED)
def create_instance(payload: InstanceCreate, user: Player, manager: Manager) -> Instance:
    team = fetch_team(user)
    challenge = fetch_challenge(user, payload.challenge_id)
    no_instance = HTTPException(status.HTTP_409_CONFLICT, "This challenge has no instance")
    if challenge.slug is None:
        raise no_instance
    flag = derive_flag(team.id, challenge.id)
    try:
        return manager.create(team.id, challenge.id, challenge.slug, flag)
    except UnknownImage as exc:
        raise no_instance from exc
    except LimitReached as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, "Stop another instance first") from exc
    except NoCapacity as exc:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, "No capacity left, try again later"
        ) from exc


@app.delete("/instances/{instance_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_instance(instance_id: str, user: Player, manager: Manager) -> None:
    if not manager.delete(fetch_team(user).id, instance_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Instance not found")
