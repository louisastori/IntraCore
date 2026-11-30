"""Routes et persistance des paramètres de racks propres à chaque site."""

from collections.abc import Iterator
from contextlib import contextmanager
from http import HTTPStatus
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, ConfigDict

from intracore.domain import Identifier, SiteDefinition
from intracore.layout import LayoutFiles, SiteLayout
from intracore.racks import (
    RackParameters,
    RackPattern,
    RackPlacementError,
    calculate_racks,
    validate_racks,
)
from intracore.site_management import require_site
from intracore.storage import write_json_atomic
from intracore.transport import SnapshotStore


class _RackFile(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["1"]
    site_id: Identifier
    configurations: dict[Identifier, RackParameters]


class SiteRacks(BaseModel):
    schema_version: Literal["1"]
    site_id: Identifier
    patterns: tuple[RackPattern, ...]


@contextmanager
def _placement_errors() -> Iterator[None]:
    try:
        yield
    except RackPlacementError as error:
        raise HTTPException(HTTPStatus.CONFLICT, str(error)) from error


class RackPatternFiles:
    def __init__(self, state_path: Path, layouts: LayoutFiles) -> None:
        self.directory = state_path.with_name(f"{state_path.stem}-racks")
        self.layouts = layouts

    def read(self, site: SiteDefinition) -> dict[str, RackParameters]:
        try:
            payload = (self.directory / f"{site.id}.json").read_text(encoding="utf-8")
        except (FileNotFoundError, NotADirectoryError):
            return {}
        saved = _RackFile.model_validate_json(payload)
        if saved.site_id != site.id:
            raise ValueError("Le fichier de racks correspond à un autre site.")
        return saved.configurations

    def save(
        self, site: SiteDefinition, configurations: dict[str, RackParameters]
    ) -> None:
        saved = _RackFile(
            schema_version="1",
            site_id=site.id,
            configurations=dict(sorted(configurations.items())),
        )
        try:
            write_json_atomic(
                self.directory / f"{site.id}.json", saved.model_dump_json(indent=2)
            )
        except OSError as error:
            raise HTTPException(
                HTTPStatus.INTERNAL_SERVER_ERROR, "Impossible d’enregistrer les racks."
            ) from error

    def validate_plan(self, site: SiteDefinition, plan: SiteLayout) -> None:
        with _placement_errors():
            validate_racks(site, plan, self.read(site))

    def validate_resize(self, site: SiteDefinition) -> None:
        plan = self.layouts.read(site)
        zone = plan.outside_site(site)
        if zone is not None:
            raise HTTPException(
                HTTPStatus.CONFLICT,
                f"Le redimensionnement couperait la zone {zone.id}.",
            )
        self.validate_plan(site, plan)


def rack_patterns_router(
    store: SnapshotStore, layouts: LayoutFiles, repository: RackPatternFiles
) -> APIRouter:
    router = APIRouter(prefix="/api/v1/sites/{site_id}/rack-patterns")

    def layout_with_zone(site: SiteDefinition, zone_id: str) -> SiteLayout:
        plan = layouts.read(site)
        if not any(zone.id == zone_id for zone in plan.elements):
            raise HTTPException(HTTPStatus.NOT_FOUND, "Zone introuvable.")
        return plan

    @router.get("")
    async def list_patterns(site_id: str) -> SiteRacks:
        site = require_site(store, site_id)
        with _placement_errors():
            patterns = calculate_racks(site, layouts.read(site), repository.read(site))
        return SiteRacks(schema_version="1", site_id=site_id, patterns=patterns)

    def set_pattern(
        site_id: str, zone_id: str, parameters: RackParameters, *, save: bool
    ) -> RackPattern:
        site = require_site(store, site_id)
        plan = layout_with_zone(site, zone_id)
        configurations = repository.read(site)
        configurations[zone_id] = parameters
        with _placement_errors():
            patterns = calculate_racks(site, plan, configurations)
        if save:
            repository.save(site, configurations)
        return next(pattern for pattern in patterns if pattern.zone_id == zone_id)

    @router.post("/{zone_id}/preview")
    async def preview(
        site_id: str, zone_id: str, parameters: RackParameters
    ) -> RackPattern:
        return set_pattern(site_id, zone_id, parameters, save=False)

    @router.put("/{zone_id}")
    async def save(
        site_id: str, zone_id: str, parameters: RackParameters
    ) -> RackPattern:
        return set_pattern(site_id, zone_id, parameters, save=True)

    @router.delete("/{zone_id}", status_code=HTTPStatus.NO_CONTENT)
    async def remove(site_id: str, zone_id: str) -> Response:
        site = require_site(store, site_id)
        layout_with_zone(site, zone_id)
        configurations = repository.read(site)
        if configurations.pop(zone_id, None) is not None:
            repository.save(site, configurations)
        return Response(status_code=HTTPStatus.NO_CONTENT)

    return router
