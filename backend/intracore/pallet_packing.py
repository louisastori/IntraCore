"""Placement orthogonal déterministe des articles sur une palette."""

from collections.abc import Callable, Sequence
from math import fsum, isclose
from typing import Annotated, Self

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field, model_validator

from intracore.domain import Identifier, PositiveMeters
from intracore.layout import BOUNDARY_TOLERANCE_M, Coordinate
from intracore.product_catalog import PositiveMeasure, Product

MAX_ITEMS = 256
type Triplet = tuple[float, float, float]


class Deck(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    length_m: PositiveMeters
    width_m: PositiveMeters
    height_m: PositiveMeters
    max_load_kg: PositiveMeasure


class Box(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    x_m: Coordinate
    y_m: Coordinate
    z_m: Coordinate
    length_m: PositiveMeters
    width_m: PositiveMeters
    height_m: PositiveMeters

    @property
    def max_x(self) -> float:
        return self.x_m + self.length_m

    @property
    def max_y(self) -> float:
        return self.y_m + self.width_m

    @property
    def max_z(self) -> float:
        return self.z_m + self.height_m

    def inside(self, deck: Deck) -> bool:
        return (
            self.max_x <= deck.length_m + BOUNDARY_TOLERANCE_M
            and self.max_y <= deck.width_m + BOUNDARY_TOLERANCE_M
            and self.max_z <= deck.height_m + BOUNDARY_TOLERANCE_M
        )

    def contact_area(self, other: "Box") -> float:
        return max(0, min(self.max_x, other.max_x) - max(self.x_m, other.x_m)) * max(
            0, min(self.max_y, other.max_y) - max(self.y_m, other.y_m)
        )

    def overlaps(self, other: "Box") -> bool:
        return (
            min(self.max_z, other.max_z) - max(self.z_m, other.z_m)
            > BOUNDARY_TOLERANCE_M
            and self.contact_area(other) > 0
        )


class PackingItem(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: Identifier
    product: Product


class Placement(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    item: PackingItem
    box: Box


class PackingRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    pallet: Deck
    items: Annotated[tuple[PackingItem, ...], Field(max_length=MAX_ITEMS)]

    @model_validator(mode="after")
    def unique_items(self) -> Self:
        if len({item.id for item in self.items}) != len(self.items):
            raise ValueError("Identifiant d’unité dupliqué.")
        return self


class PackingResult(BaseModel):
    placements: tuple[Placement, ...]
    unplaced: tuple[Identifier, ...]
    mass_kg: float


def orientations(product: Product) -> tuple[Triplet, ...]:
    x, y, z = product.length_m, product.width_m, product.height_m
    choices: tuple[Triplet, ...] = ((x, y, z), (y, x, z))
    if product.orientation == "any":
        choices += ((x, z, y), (z, x, y), (y, z, x), (z, y, x))
    return tuple(sorted(set(choices), key=lambda size: (size[2], size[1], size[0])))


def contacts(
    box: Box, placements: Sequence[Placement]
) -> list[tuple[Placement, float]]:
    return [
        (support, area)
        for support in placements
        if abs(support.box.max_z - box.z_m) <= BOUNDARY_TOLERANCE_M
        and support.box.z_m < box.z_m
        and (area := box.contact_area(support.box)) > 0
    ]


def fully_supported(box: Box, placements: Sequence[Placement]) -> bool:
    return box.z_m == 0 or isclose(
        fsum(area for _, area in contacts(box, placements)),
        box.length_m * box.width_m,
        rel_tol=1e-9,
    )


def _pack_item(
    deck: Deck,
    item: PackingItem,
    anchors: set[Triplet],
    placements: list[Placement],
    accept: Callable[[Placement, Sequence[Placement]], bool] | None,
) -> Placement | None:
    sizes = orientations(item.product)
    for x, y, z in sorted(
        anchors,
        key=lambda anchor: (anchor[2], anchor[0] + anchor[1], anchor[1], anchor[0]),
    ):
        for length, width, height in sizes:
            box = Box(
                x_m=x, y_m=y, z_m=z, length_m=length, width_m=width, height_m=height
            )
            if (
                box.inside(deck)
                and not any(box.overlaps(placement.box) for placement in placements)
                and fully_supported(box, placements)
            ):
                placement = Placement(item=item, box=box)
                if accept is None or accept(placement, placements):
                    return placement
    return None


def pack(
    request: PackingRequest,
    accept: Callable[[Placement, Sequence[Placement]], bool] | None = None,
) -> PackingResult:
    anchors: set[Triplet] = {(0, 0, 0)}
    placements: list[Placement] = []
    unplaced = []
    mass = 0.0
    for item in request.items:
        total = mass + item.product.mass_kg
        placement = (
            _pack_item(request.pallet, item, anchors, placements, accept)
            if total <= request.pallet.max_load_kg
            else None
        )
        if placement is None:
            unplaced.append(item.id)
            continue
        placements.append(placement)
        mass = total
        box = placement.box
        anchors.discard((box.x_m, box.y_m, box.z_m))
        anchors.update(
            (
                (box.max_x, box.y_m, box.z_m),
                (box.x_m, box.max_y, box.z_m),
                (box.x_m, box.y_m, box.max_z),
            )
        )
    return PackingResult(
        placements=tuple(placements), unplaced=tuple(unplaced), mass_kg=mass
    )


def packing_router() -> APIRouter:
    router = APIRouter(prefix="/api/v1/pallet-packing")

    @router.post("")
    def run(request: PackingRequest) -> PackingResult:
        return pack(request)

    return router
