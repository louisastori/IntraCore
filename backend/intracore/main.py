"""Point d’entrée ASGI du backend."""

from typing import Literal

from fastapi import FastAPI
from pydantic import BaseModel

from intracore.transport import SnapshotStore, snapshot_router


class HealthResponse(BaseModel):
    status: Literal["ok"]


async def health() -> HealthResponse:
    return HealthResponse(status="ok")


def create_app(store: SnapshotStore | None = None) -> FastAPI:
    application = FastAPI(title="IntraCore")
    application.get("/health")(health)
    application.include_router(
        snapshot_router(store if store is not None else SnapshotStore())
    )
    return application


app = create_app()
