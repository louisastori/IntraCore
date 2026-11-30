"""Transport en lecture de l’état courant de la simulation."""

import asyncio
from collections.abc import Callable

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from intracore.domain import WarehouseSnapshot


class SnapshotStore:
    """Dernier état publié sur la boucle asynchrone du backend."""

    def __init__(self, initial: WarehouseSnapshot | None = None) -> None:
        self._snapshot = initial or WarehouseSnapshot(
            schema_version="1", sites=(), vehicles=()
        )
        self._revision = 0
        self._changed = asyncio.Condition()

    def current(self) -> tuple[int, WarehouseSnapshot]:
        return self._revision, self._snapshot

    async def publish(self, snapshot: WarehouseSnapshot) -> None:
        await self.update(lambda _: snapshot)

    async def update(
        self, transform: Callable[[WarehouseSnapshot], WarehouseSnapshot]
    ) -> WarehouseSnapshot:
        async with self._changed:
            self._snapshot = transform(self._snapshot)
            self._revision += 1
            self._changed.notify_all()
            return self._snapshot

    async def wait_after(self, revision: int) -> tuple[int, WarehouseSnapshot]:
        async with self._changed:
            await self._changed.wait_for(lambda: self._revision > revision)
            return self.current()


def snapshot_router(store: SnapshotStore) -> APIRouter:
    router = APIRouter(prefix="/api/v1")

    @router.get("/snapshot")
    async def get_snapshot() -> WarehouseSnapshot:
        return store.current()[1]

    @router.websocket("/snapshot/stream")
    async def stream_snapshots(socket: WebSocket) -> None:
        await socket.accept()
        revision, snapshot = store.current()
        incoming = asyncio.create_task(socket.receive())
        try:
            await socket.send_text(snapshot.model_dump_json())
            while True:
                updated = asyncio.create_task(store.wait_after(revision))
                try:
                    done, _ = await asyncio.wait(
                        (incoming, updated), return_when=asyncio.FIRST_COMPLETED
                    )
                    if incoming in done:
                        if incoming.result()["type"] == "websocket.receive":
                            await socket.close(
                                code=1008, reason="Read-only snapshot stream"
                            )
                        return
                    revision, snapshot = updated.result()
                    await socket.send_text(snapshot.model_dump_json())
                finally:
                    if not updated.done():
                        updated.cancel()
                        await asyncio.gather(updated, return_exceptions=True)
        except WebSocketDisconnect:
            return
        finally:
            incoming.cancel()
            await asyncio.gather(incoming, return_exceptions=True)

    return router
