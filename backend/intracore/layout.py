"""Plan métrique indépendant de l’instantané de flotte."""

import math
from enum import StrEnum
from http import HTTPStatus
from pathlib import Path
from typing import Annotated, Literal, Self

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, model_validator

from intracore.domain import Identifier, PositiveMeters, SiteDefinition
from intracore.storage import write_json_atomic
from intracore.transport import SnapshotStore

Coordinate = Annotated[float, Field(strict=True, ge=0, allow_inf_nan=False)]
BOUNDARY_TOLERANCE_M = 1e-9


class LayoutKind(StrEnum):
    RECEIVING = "receiving"
    DISPATCH = "dispatch"
    RACK_AREA = "rack_area"
    OBSTACLE = "obstacle"


class LayoutElement(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: Identifier
    kind: LayoutKind
    x_m: Coordinate
    y_m: Coordinate
    length_m: PositiveMeters
    width_m: PositiveMeters


class SiteLayout(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal["1"]
    site_id: Identifier
    elements: tuple[LayoutElement, ...]

    @model_validator(mode="after")
    def unique_ids(self) -> Self:
        ids = {zone.id for zone in self.elements}
        if len(ids) != len(self.elements):
            raise ValueError("Les identifiants de zones doivent être uniques.")
        return self

    def outside_site(self, site: SiteDefinition) -> LayoutElement | None:
        for zone in self.elements:
            if _exceeds(zone.x_m + zone.length_m, site.dimensions.length_m) or _exceeds(
                zone.y_m + zone.width_m, site.dimensions.width_m
            ):
                return zone
        return None


def _exceeds(edge: float, limit: float) -> bool:
    return edge > limit and not math.isclose(
        edge, limit, rel_tol=0, abs_tol=BOUNDARY_TOLERANCE_M
    )


class LayoutFiles:
    def __init__(self, state_path: Path) -> None:
        self.directory = state_path.with_name(f"{state_path.stem}-layouts")

    def read(self, site: SiteDefinition) -> SiteLayout:
        try:
            raw = (self.directory / f"{site.id}.json").read_text(encoding="utf-8")
        except (FileNotFoundError, NotADirectoryError):
            return SiteLayout(schema_version="1", site_id=site.id, elements=())
        plan = SiteLayout.model_validate_json(raw)
        if plan.site_id != site.id:
            raise ValueError("Le fichier de plan correspond à un autre site.")
        return plan

    def save(self, layout: SiteLayout) -> None:
        write_json_atomic(
            self.directory / f"{layout.site_id}.json", layout.model_dump_json(indent=2)
        )

    def validate_resize(self, site: SiteDefinition) -> None:
        zone = self.read(site).outside_site(site)
        if zone is not None:
            raise HTTPException(
                HTTPStatus.CONFLICT,
                f"Le redimensionnement couperait la zone {zone.id}.",
            )


def layout_router(store: SnapshotStore, repository: LayoutFiles) -> APIRouter:
    router = APIRouter(prefix="/api/v1/sites")

    def find_site(site_id: str) -> SiteDefinition:
        for site in store.current()[1].sites:
            if site.id == site_id:
                return site
        raise HTTPException(HTTPStatus.NOT_FOUND, "Site introuvable.")

    @router.get("/{site_id}/layout")
    async def get_layout(site_id: str) -> SiteLayout:
        return repository.read(find_site(site_id))

    @router.put("/{site_id}/layout")
    async def update_layout(site_id: str, plan: SiteLayout) -> SiteLayout:
        site = find_site(site_id)
        if plan.site_id != site.id:
            raise HTTPException(
                HTTPStatus.CONFLICT, "Le plan correspond à un autre site."
            )
        zone = plan.outside_site(site)
        if zone is not None:
            raise HTTPException(
                HTTPStatus.UNPROCESSABLE_ENTITY,
                f"La zone {zone.id} dépasse le périmètre du site.",
            )
        try:
            repository.save(plan)
        except OSError as error:
            raise HTTPException(
                HTTPStatus.INTERNAL_SERVER_ERROR, "Impossible d’enregistrer le plan."
            ) from error
        return plan

    return router
