"""Consultation et enregistrement des allées par site."""

from collections.abc import Callable
from http import HTTPStatus
from pathlib import Path

from fastapi import APIRouter, HTTPException

from intracore.aisles import AisleNetwork, AislePlacementError, AislePlan, build_network
from intracore.domain import SiteDefinition
from intracore.layout import SiteLayout
from intracore.racks import RackPattern
from intracore.site_management import require_site
from intracore.storage import write_json_atomic
from intracore.transport import SnapshotStore


class AisleFiles:
    def __init__(self, state_path: Path) -> None:
        self.directory = state_path.with_name(f"{state_path.stem}-aisles")

    def read(self, site: SiteDefinition) -> AislePlan:
        try:
            payload = (self.directory / f"{site.id}.json").read_text(encoding="utf-8")
        except (FileNotFoundError, NotADirectoryError):
            return AislePlan(schema_version="1", site_id=site.id, aisles=())
        saved = AislePlan.model_validate_json(payload)
        if saved.site_id != site.id:
            raise ValueError("Le fichier d’allées correspond à un autre site.")
        return saved

    def save(self, plan: AislePlan) -> None:
        try:
            write_json_atomic(
                self.directory / f"{plan.site_id}.json", plan.model_dump_json(indent=2)
            )
        except OSError as error:
            raise HTTPException(
                HTTPStatus.INTERNAL_SERVER_ERROR, "Impossible d’enregistrer les allées."
            ) from error


def checked_network(
    site: SiteDefinition,
    aisles: AislePlan,
    plan: SiteLayout | None = None,
    patterns: tuple[RackPattern, ...] = (),
) -> AisleNetwork:
    try:
        return build_network(site, aisles, plan, patterns)
    except AislePlacementError as error:
        raise HTTPException(HTTPStatus.CONFLICT, str(error)) from error


def aisle_router(
    store: SnapshotStore,
    files: AisleFiles,
    calculate: Callable[[SiteDefinition, AislePlan], AisleNetwork],
) -> APIRouter:
    router = APIRouter(prefix="/api/v1/sites/{site_id}/aisles")

    def evaluate(site_id: str, plan: AislePlan) -> AisleNetwork:
        site = require_site(store, site_id)
        if plan.site_id != site.id:
            raise HTTPException(
                HTTPStatus.CONFLICT, "Le réseau correspond à un autre site."
            )
        return calculate(site, plan)

    @router.get("")
    async def get_aisles(site_id: str) -> AisleNetwork:
        site = require_site(store, site_id)
        return calculate(site, files.read(site))

    @router.post("/preview")
    async def preview(site_id: str, plan: AislePlan) -> AisleNetwork:
        return evaluate(site_id, plan)

    @router.put("")
    async def save(site_id: str, plan: AislePlan) -> AisleNetwork:
        network = evaluate(site_id, plan)
        files.save(
            AislePlan(
                schema_version=network.schema_version,
                site_id=network.site_id,
                aisles=tuple(aisle.definition for aisle in network.aisles),
            )
        )
        return network

    return router
