"""Point d’entrée ASGI du backend."""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI
from pydantic import BaseModel

from intracore.layout import LayoutFiles, layout_router
from intracore.rack_patterns import RackPatternFiles, rack_patterns_router
from intracore.site_management import SnapshotFile, site_router
from intracore.transport import SnapshotStore, snapshot_router


class HealthResponse(BaseModel):
    status: Literal["ok"]


async def health() -> HealthResponse:
    return HealthResponse(status="ok")


def create_app(
    store: SnapshotStore | None = None, *, repository: SnapshotFile | None = None
) -> FastAPI:
    state = store if store is not None else SnapshotStore()

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        if repository is not None:
            await state.publish(await asyncio.to_thread(repository.load))
        yield

    application = FastAPI(title="IntraCore", lifespan=lifespan)
    application.get("/health")(health)
    application.include_router(snapshot_router(state))
    if repository is not None:
        layouts = LayoutFiles(repository.path)
        racks = RackPatternFiles(repository.path, layouts)
        application.include_router(
            site_router(state, repository, racks.validate_resize)
        )
        application.include_router(layout_router(state, layouts, racks.validate_plan))
        application.include_router(rack_patterns_router(state, layouts, racks))
    return application


app = create_app(repository=SnapshotFile.local())
