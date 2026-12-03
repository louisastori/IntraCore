"""Plan métrique indépendant de l’instantané de flotte."""

import math
from collections.abc import Callable, Iterator
from enum import StrEnum
from http import HTTPStatus
from itertools import combinations
from pathlib import Path
from typing import Annotated, Literal, Self

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, model_validator

from intracore.domain import Identifier, PositiveMeters, SiteDefinition
from intracore.site_management import require_site
from intracore.storage import write_json_atomic
from intracore.transport import SnapshotStore

Coordinate = Annotated[float, Field(strict=True, ge=0, allow_inf_nan=False)]
BOUNDARY_TOLERANCE_M = 1e-9


class LayoutKind(StrEnum):
    RECEIVING = "receiving"
    DISPATCH = "dispatch"
    RACK_AREA = "rack_area"
    OBSTACLE = "obstacle"
    WRAPPING = "wrapping"
    CHARGING = "charging"
    CHARGING_BAY = "charging_bay"
    DOCK_BAY = "dock_bay"

    def parent_kinds(self) -> tuple["LayoutKind", ...]:
        if self == LayoutKind.CHARGING_BAY:
            return (LayoutKind.CHARGING,)
        if self == LayoutKind.DOCK_BAY:
            return (LayoutKind.RECEIVING, LayoutKind.DISPATCH)
        return ()


class AccessSide(StrEnum):
    WEST = "west"
    EAST = "east"
    SOUTH = "south"
    NORTH = "north"


class LayoutElement(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: Identifier
    kind: LayoutKind
    x_m: Coordinate
    y_m: Coordinate
    length_m: PositiveMeters
    width_m: PositiveMeters
    parent_id: Identifier | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    access_side: AccessSide | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    @model_validator(mode="after")
    def check_access(self) -> Self:
        if self.kind.parent_kinds():
            if self.parent_id is None or self.access_side is None:
                raise ValueError(
                    f"L’emplacement {self.id} requiert une zone et un côté d’accès."
                )
        elif self.parent_id is not None or self.access_side is not None:
            raise ValueError(
                "La zone parente et l’accès sont réservés aux emplacements."
            )
        return self

    def supports(self, child: "LayoutElement") -> bool:
        return (
            child.parent_id == self.id
            and self.kind in child.kind.parent_kinds()
            and self.contains(child)
        )

    def outside_site(self, site: SiteDefinition) -> bool:
        return _exceeds(self.x_m + self.length_m, site.dimensions.length_m) or _exceeds(
            self.y_m + self.width_m, site.dimensions.width_m
        )

    def contains(self, other: "LayoutElement") -> bool:
        return (
            not _exceeds(self.x_m, other.x_m)
            and not _exceeds(self.y_m, other.y_m)
            and not _exceeds(other.x_m + other.length_m, self.x_m + self.length_m)
            and not _exceeds(other.y_m + other.width_m, self.y_m + self.width_m)
        )

    def conflicts_with(self, other: "LayoutElement") -> bool:
        intersection_x = min(
            self.x_m + self.length_m, other.x_m + other.length_m
        ) - max(self.x_m, other.x_m)
        intersection_y = min(self.y_m + self.width_m, other.y_m + other.width_m) - max(
            self.y_m, other.y_m
        )
        wrapping_in_dispatch = (
            self.kind == LayoutKind.DISPATCH
            and other.kind == LayoutKind.WRAPPING
            and self.contains(other)
        ) or (
            other.kind == LayoutKind.DISPATCH
            and self.kind == LayoutKind.WRAPPING
            and other.contains(self)
        )
        return (
            intersection_x > BOUNDARY_TOLERANCE_M
            and intersection_y > BOUNDARY_TOLERANCE_M
            and not wrapping_in_dispatch
            and not self.supports(other)
            and not other.supports(self)
        )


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
        by_id = {zone.id: zone for zone in self.elements}
        for zone in self.elements:
            if zone.parent_id is not None:
                parent = by_id.get(zone.parent_id)
                if parent is None or not parent.supports(zone):
                    raise ValueError(
                        f"L’emplacement {zone.id} doit tenir dans sa zone {zone.parent_id}."
                    )
        return self

    def outside_site(self, site: SiteDefinition) -> LayoutElement | None:
        return next((zone for zone in self.elements if zone.outside_site(site)), None)

    def conflicting_pairs(self) -> Iterator[tuple[LayoutElement, LayoutElement]]:
        return (
            (first, second)
            for first, second in combinations(self.elements, 2)
            if first.conflicts_with(second)
        )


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


def layout_router(
    store: SnapshotStore,
    repository: LayoutFiles,
    validate_change: Callable[[SiteDefinition, SiteLayout], None],
) -> APIRouter:
    router = APIRouter(prefix="/api/v1/sites")

    @router.get("/{site_id}/layout")
    async def get_layout(site_id: str) -> SiteLayout:
        return repository.read(require_site(store, site_id))

    @router.put("/{site_id}/layout")
    async def update_layout(site_id: str, plan: SiteLayout) -> SiteLayout:
        site = require_site(store, site_id)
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
        conflict = next(plan.conflicting_pairs(), None)
        if conflict is not None:
            first, second = conflict
            raise HTTPException(
                HTTPStatus.CONFLICT,
                f"Les zones {first.id} et {second.id} se chevauchent.",
            )
        try:
            validate_change(site, plan)
            repository.save(plan)
        except OSError as error:
            raise HTTPException(
                HTTPStatus.INTERNAL_SERVER_ERROR, "Impossible d’enregistrer le plan."
            ) from error
        return plan

    return router
