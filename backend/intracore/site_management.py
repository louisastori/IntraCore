"""Persistance et édition locale des sites."""

import os
import tempfile
from http import HTTPStatus
from pathlib import Path

from fastapi import APIRouter, HTTPException

from intracore.domain import SiteDefinition, WarehouseSnapshot
from intracore.transport import SnapshotStore


class SnapshotFile:
    def __init__(self, path: Path, demo: Path) -> None:
        self.path = path
        self.demo = demo

    @classmethod
    def local(cls) -> "SnapshotFile":
        default_dir = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "IntraCore"
        default_demo = Path(__file__).resolve().parents[2] / "contracts"
        default_demo = default_demo / "examples" / "warehouse-snapshot-v1.json"
        state = Path(
            os.environ.get("INTRACORE_STATE_FILE") or default_dir / "sites-v1.json"
        )
        demo = Path(os.environ.get("INTRACORE_DEMO_FILE") or default_demo)
        return cls(state, demo)

    def load(self) -> WarehouseSnapshot:
        try:
            value = self.path.read_text(encoding="utf-8")
        except (FileNotFoundError, NotADirectoryError):
            value = self.demo.read_text(encoding="utf-8")
        return WarehouseSnapshot.model_validate_json(value)

    def save(self, snapshot: WarehouseSnapshot) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=self.path.parent,
                prefix=".intracore-",
                delete=False,
            ) as destination:
                temporary = Path(destination.name)
                destination.write(snapshot.model_dump_json(indent=2))
                destination.write("\n")
                destination.flush()
                os.fsync(destination.fileno())
            temporary.replace(self.path)
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)


def site_router(store: SnapshotStore, repository: SnapshotFile) -> APIRouter:
    router = APIRouter(prefix="/api/v1/sites")

    def save(
        current: WarehouseSnapshot, sites: tuple[SiteDefinition, ...]
    ) -> WarehouseSnapshot:
        snapshot = WarehouseSnapshot(
            schema_version=current.schema_version,
            sites=sites,
            vehicles=current.vehicles,
        )
        try:
            repository.save(snapshot)
        except OSError as error:
            raise HTTPException(
                HTTPStatus.INTERNAL_SERVER_ERROR,
                "Impossible d’enregistrer la configuration locale.",
            ) from error
        return snapshot

    @router.get("")
    async def list_sites() -> tuple[SiteDefinition, ...]:
        return store.current()[1].sites

    @router.post("", status_code=HTTPStatus.CREATED)
    async def create_site(site: SiteDefinition) -> WarehouseSnapshot:
        def append(current: WarehouseSnapshot) -> WarehouseSnapshot:
            if any(existing.id == site.id for existing in current.sites):
                raise HTTPException(HTTPStatus.CONFLICT, "Cet identifiant existe déjà.")
            return save(current, (*current.sites, site))

        return await store.update(append)

    @router.put("/{site_id}")
    async def replace_site(site_id: str, site: SiteDefinition) -> WarehouseSnapshot:
        if site.id != site_id:
            raise HTTPException(HTTPStatus.CONFLICT, "L’identifiant du site est fixe.")

        def replace(current: WarehouseSnapshot) -> WarehouseSnapshot:
            if not any(existing.id == site_id for existing in current.sites):
                raise HTTPException(HTTPStatus.NOT_FOUND, "Site introuvable.")
            sites = tuple(
                site if existing.id == site_id else existing
                for existing in current.sites
            )
            return save(current, sites)

        return await store.update(replace)

    return router
