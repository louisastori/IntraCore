"""Géométrie des allées, voies virtuelles et jonctions."""

from itertools import combinations
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, model_validator

from intracore.domain import Identifier, PositiveMeters, SiteDefinition
from intracore.geometry import GeometryKind, GeometryReference, PlacementError
from intracore.layout import BOUNDARY_TOLERANCE_M, Coordinate, LayoutKind, SiteLayout
from intracore.racks import RackPattern

type LaneSide = Literal["low", "high"]


class _MetricModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Point(_MetricModel):
    x_m: Coordinate
    y_m: Coordinate


class Bounds(_MetricModel):
    min_x_m: float
    max_x_m: float
    min_y_m: float
    max_y_m: float

    @classmethod
    def rectangle(cls, x: float, y: float, length: float, width: float) -> Self:
        return cls(min_x_m=x, max_x_m=x + length, min_y_m=y, max_y_m=y + width)

    def intersection(self, other: Self) -> Self | None:
        left, right = max(self.min_x_m, other.min_x_m), min(self.max_x_m, other.max_x_m)
        bottom, top = max(self.min_y_m, other.min_y_m), min(self.max_y_m, other.max_y_m)
        if left - right > BOUNDARY_TOLERANCE_M or bottom - top > BOUNDARY_TOLERANCE_M:
            return None
        right = left if right - left <= BOUNDARY_TOLERANCE_M else right
        top = bottom if top - bottom <= BOUNDARY_TOLERANCE_M else top
        return type(self)(min_x_m=left, max_x_m=right, min_y_m=bottom, max_y_m=top)

    def overlaps(self, other: Self) -> bool:
        return (
            min(self.max_x_m, other.max_x_m) - max(self.min_x_m, other.min_x_m)
            > BOUNDARY_TOLERANCE_M
            and min(self.max_y_m, other.max_y_m) - max(self.min_y_m, other.min_y_m)
            > BOUNDARY_TOLERANCE_M
        )

    def contains(self, other: Self) -> bool:
        return (
            self.min_x_m - other.min_x_m <= BOUNDARY_TOLERANCE_M
            and self.min_y_m - other.min_y_m <= BOUNDARY_TOLERANCE_M
            and other.max_x_m - self.max_x_m <= BOUNDARY_TOLERANCE_M
            and other.max_y_m - self.max_y_m <= BOUNDARY_TOLERANCE_M
        )


class AisleDefinition(_MetricModel):
    id: Identifier
    kind: Literal["internal", "main"]
    start: Point
    end: Point
    width_m: PositiveMeters

    @model_validator(mode="after")
    def orthogonal_axis(self) -> Self:
        if (self.start.x_m == self.end.x_m) == (self.start.y_m == self.end.y_m):
            raise ValueError(
                "L’axe doit être horizontal ou vertical, de longueur positive."
            )
        return self

    def horizontal(self) -> bool:
        return self.start.y_m == self.end.y_m


class AislePlan(_MetricModel):
    schema_version: Literal["1"]
    site_id: Identifier
    aisles: tuple[AisleDefinition, ...]

    @model_validator(mode="after")
    def unique_ids(self) -> Self:
        if len({aisle.id for aisle in self.aisles}) != len(self.aisles):
            raise ValueError("Les identifiants d’allées doivent être uniques.")
        return self


class Lane(_MetricModel):
    id: Identifier
    bounds: Bounds


class Aisle(_MetricModel):
    definition: AisleDefinition
    bounds: Bounds
    lanes: tuple[Lane, Lane]


class Junction(_MetricModel):
    id: str
    aisle_ids: tuple[Identifier, Identifier]
    bounds: Bounds


class AisleNetwork(_MetricModel):
    schema_version: Literal["1"]
    site_id: Identifier
    aisles: tuple[Aisle, ...]
    junctions: tuple[Junction, ...]


class AislePlacementError(PlacementError):
    """Un couloir est incompatible avec la géométrie du site."""


def _build_aisle(definition: AisleDefinition) -> Aisle:
    start, end = definition.start, definition.end
    if (start.x_m, start.y_m) > (end.x_m, end.y_m):
        start, end = end, start
        definition = definition.model_copy(update={"start": start, "end": end})
    half_width = definition.width_m / 2
    if definition.horizontal():
        bounds = Bounds(
            min_x_m=start.x_m,
            max_x_m=end.x_m,
            min_y_m=start.y_m - half_width,
            max_y_m=start.y_m + half_width,
        )
        low_edge, center, high_edge = bounds.min_y_m, start.y_m, bounds.max_y_m
        lower = bounds.model_copy(update={"max_y_m": center})
        upper = bounds.model_copy(update={"min_y_m": center})
    else:
        bounds = Bounds(
            min_x_m=start.x_m - half_width,
            max_x_m=start.x_m + half_width,
            min_y_m=start.y_m,
            max_y_m=end.y_m,
        )
        low_edge, center, high_edge = bounds.min_x_m, start.x_m, bounds.max_x_m
        lower = bounds.model_copy(update={"max_x_m": center})
        upper = bounds.model_copy(update={"min_x_m": center})
    if not low_edge < center < high_edge:
        raise AislePlacementError(
            f"La largeur de {definition.id} est trop petite pour son axe.",
            GeometryReference(kind="aisle", id=definition.id),
        )
    return Aisle(
        definition=definition,
        bounds=bounds,
        lanes=(
            Lane(id=f"{definition.id}-low", bounds=lower),
            Lane(id=f"{definition.id}-high", bounds=upper),
        ),
    )


def _junctions(aisles: tuple[Aisle, ...]) -> tuple[Junction, ...]:
    junctions = []
    for first, second in combinations(aisles, 2):
        overlap = first.bounds.intersection(second.bounds)
        if overlap is None:
            continue
        first_id, second_id = first.definition.id, second.definition.id
        has_length = overlap.max_x_m > overlap.min_x_m
        has_width = overlap.max_y_m > overlap.min_y_m
        if first.definition.horizontal() == second.definition.horizontal():
            if has_length and has_width:
                raise AislePlacementError(
                    f"Les allées parallèles {first_id} et {second_id} se recouvrent.",
                    GeometryReference(kind="aisle", id=first_id),
                    GeometryReference(kind="aisle", id=second_id),
                )
        elif has_length or has_width:
            junctions.append(
                Junction(
                    id=f"{first_id}:{second_id}",
                    aisle_ids=(first_id, second_id),
                    bounds=overlap,
                )
            )
    return tuple(junctions)


def build_network(
    site: SiteDefinition,
    definition: AislePlan,
    plan: SiteLayout | None = None,
    patterns: tuple[RackPattern, ...] = (),
) -> AisleNetwork:
    aisles = tuple(
        _build_aisle(aisle) for aisle in sorted(definition.aisles, key=lambda a: a.id)
    )
    fixed: list[tuple[GeometryKind, str, Bounds]] = [
        (
            "zone",
            zone.id,
            Bounds.rectangle(zone.x_m, zone.y_m, zone.length_m, zone.width_m),
        )
        for zone in (plan.elements if plan else ())
        if zone.kind != LayoutKind.RACK_AREA
    ]
    fixed.extend(
        ("bay", bay.id, Bounds.rectangle(bay.x_m, bay.y_m, bay.length_m, bay.width_m))
        for pattern in patterns
        for bay in pattern.bays
    )
    for aisle in aisles:
        edge = aisle.bounds
        if (
            edge.min_x_m < -BOUNDARY_TOLERANCE_M
            or edge.min_y_m < -BOUNDARY_TOLERANCE_M
            or edge.max_x_m - site.dimensions.length_m > BOUNDARY_TOLERANCE_M
            or edge.max_y_m - site.dimensions.width_m > BOUNDARY_TOLERANCE_M
        ):
            raise AislePlacementError(
                f"L’allée {aisle.definition.id} dépasse le périmètre du site.",
                GeometryReference(kind="aisle", id=aisle.definition.id),
            )
        for kind, element_id, bounds in fixed:
            if edge.overlaps(bounds):
                raise AislePlacementError(
                    f"L’allée {aisle.definition.id} recouvre {element_id}.",
                    GeometryReference(kind="aisle", id=aisle.definition.id),
                    GeometryReference(kind=kind, id=element_id),
                )
    return AisleNetwork(
        schema_version=definition.schema_version,
        site_id=definition.site_id,
        aisles=aisles,
        junctions=_junctions(aisles),
    )
