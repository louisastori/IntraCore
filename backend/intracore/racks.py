"""Calcul déterministe des emplacements de racks."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from intracore.domain import Identifier, PositiveMeters, SiteDefinition
from intracore.geometry import GeometryReference, PlacementError
from intracore.layout import BOUNDARY_TOLERANCE_M, Coordinate, LayoutKind, SiteLayout

MAX_LOCATIONS = 10_000
Count = Annotated[int, Field(strict=True, gt=0)]
type Interval = tuple[float, float]


class RackParameters(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    orientation: Literal["x", "y"]
    rows: Count
    bays_per_row: Count
    bay_length_m: PositiveMeters
    bay_depth_m: PositiveMeters
    bay_gap_m: Coordinate
    row_gap_m: Coordinate
    offset_x_m: Coordinate
    offset_y_m: Coordinate
    level_heights_m: Annotated[
        tuple[Coordinate, ...], Field(min_length=1, max_length=MAX_LOCATIONS)
    ]

    @model_validator(mode="after")
    def ordered_levels(self) -> Self:
        if self.level_heights_m[0] != 0 or any(
            lower >= upper
            for lower, upper in zip(
                self.level_heights_m, self.level_heights_m[1:], strict=False
            )
        ):
            raise ValueError("Les niveaux doivent commencer à 0 m et être croissants.")
        return self


class RackLevel(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str
    height_m: float
    role: Literal["picking", "reserve"]


class RackBay(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: Identifier
    x_m: float
    y_m: float
    length_m: float
    width_m: float
    levels: tuple[RackLevel, ...]


class RackPattern(BaseModel):
    model_config = ConfigDict(frozen=True)

    site_id: Identifier
    zone_id: Identifier
    parameters: RackParameters
    bays: tuple[RackBay, ...]


class RackPlacementError(PlacementError):
    """Les paramètres ne respectent pas le plan du site."""


@dataclass(frozen=True)
class _Grid:
    x: tuple[Interval, ...]
    y: tuple[Interval, ...]

    def overlaps(self, other: "_Grid") -> bool:
        # Each bay occupies a cell in a Cartesian product of the two axes.
        return _overlap(self.x, other.x) and _overlap(self.y, other.y)


def _overlap(first: Sequence[Interval], second: Sequence[Interval]) -> bool:
    first_index = second_index = 0
    if min(first[-1][1], second[-1][1]) <= max(first[0][0], second[0][0]):
        return False
    while first_index < len(first) and second_index < len(second):
        first_min, first_max = first[first_index]
        second_min, second_max = second[second_index]
        if (
            min(first_max, second_max) - max(first_min, second_min)
            > BOUNDARY_TOLERANCE_M
        ):
            return True
        if first_max <= second_max:
            first_index += 1
        else:
            second_index += 1
    return False


def _axis(
    origin: float,
    offset: float,
    limit: float,
    size: float,
    gap: float,
    count: int,
    zone_id: str,
) -> tuple[Interval, ...]:
    if offset + count * size + (count - 1) * gap - limit > BOUNDARY_TOLERANCE_M:
        raise RackPlacementError(
            f"Les racks dépassent la zone {zone_id}.",
            GeometryReference(kind="zone", id=zone_id),
        )
    starts = (origin + offset + index * size + index * gap for index in range(count))
    return tuple((start, start + size) for start in starts)


def _grids(
    site: SiteDefinition, plan: SiteLayout, configurations: Mapping[str, RackParameters]
) -> dict[str, _Grid]:
    locations = sum(
        settings.rows * settings.bays_per_row * len(settings.level_heights_m)
        for settings in configurations.values()
    )
    if locations > MAX_LOCATIONS:
        raise RackPlacementError("Le site ne peut dépasser 10 000 emplacements.")

    zones = {element.id: element for element in plan.elements}
    fixed = {
        element.id: _Grid(
            ((element.x_m, element.x_m + element.length_m),),
            ((element.y_m, element.y_m + element.width_m),),
        )
        for element in plan.elements
        if element.kind != LayoutKind.RACK_AREA
    }
    grids: dict[str, _Grid] = {}
    for zone_id, settings in sorted(configurations.items()):
        zone = zones.get(zone_id)
        if zone is None or zone.kind != LayoutKind.RACK_AREA:
            raise RackPlacementError(
                f"La zone de stockage {zone_id} est requise.",
                GeometryReference(kind="zone", id=zone_id),
            )
        if settings.level_heights_m[-1] > site.dimensions.height_m:
            raise RackPlacementError(
                f"Un niveau de {zone_id} dépasse la hauteur du site.",
                GeometryReference(kind="zone", id=zone_id),
            )
        bay_axis = (settings.bay_length_m, settings.bay_gap_m, settings.bays_per_row)
        row_axis = (settings.bay_depth_m, settings.row_gap_m, settings.rows)
        x, y = (
            (bay_axis, row_axis)
            if settings.orientation == "x"
            else (row_axis, bay_axis)
        )
        grid = _Grid(
            _axis(zone.x_m, settings.offset_x_m, zone.length_m, *x, zone_id),
            _axis(zone.y_m, settings.offset_y_m, zone.width_m, *y, zone_id),
        )
        for others in (fixed, grids):
            for other_id, other in others.items():
                if grid.overlaps(other):
                    raise RackPlacementError(
                        f"Les racks de {zone_id} recouvrent {other_id}.",
                        GeometryReference(kind="zone", id=zone_id),
                        GeometryReference(kind="zone", id=other_id),
                    )
        grids[zone_id] = grid
    return grids


def validate_racks(
    site: SiteDefinition, plan: SiteLayout, configurations: Mapping[str, RackParameters]
) -> None:
    _grids(site, plan, configurations)


def calculate_racks(
    site: SiteDefinition, plan: SiteLayout, configurations: Mapping[str, RackParameters]
) -> tuple[RackPattern, ...]:
    grids = _grids(site, plan, configurations)
    return tuple(
        _pattern(site.id, zone_id, configurations[zone_id], grid)
        for zone_id, grid in grids.items()
    )


def _pattern(
    site_id: str, zone_id: str, settings: RackParameters, grid: _Grid
) -> RackPattern:
    levels = tuple(
        RackLevel(
            id=f"N{index}", height_m=height, role="picking" if index == 0 else "reserve"
        )
        for index, height in enumerate(settings.level_heights_m)
    )
    along_x = settings.orientation == "x"
    rows, bays = (grid.y, grid.x) if along_x else (grid.x, grid.y)
    return RackPattern(
        site_id=site_id,
        zone_id=zone_id,
        parameters=settings,
        bays=tuple(
            RackBay(
                id=f"{zone_id}-row-{row}-bay-{bay}",
                x_m=along[0] if along_x else across[0],
                y_m=across[0] if along_x else along[0],
                length_m=settings.bay_length_m if along_x else settings.bay_depth_m,
                width_m=settings.bay_depth_m if along_x else settings.bay_length_m,
                levels=levels,
            )
            for row, across in enumerate(rows, start=1)
            for bay, along in enumerate(bays, start=1)
        ),
    )
