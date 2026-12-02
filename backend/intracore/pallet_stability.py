"""Vérification statique des appuis et des masses supportées."""

from collections.abc import Sequence
from math import fsum, isclose
from typing import Annotated, Literal, Self

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, model_validator

from intracore.domain import Identifier
from intracore.pallet_packing import (
    MAX_ITEMS,
    Deck,
    PackingRequest,
    PackingResult,
    Placement,
    contacts,
    orientations,
    pack,
)
from intracore.robotic_arm import Point3


class StabilityRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    pallet: Deck
    placements: Annotated[tuple[Placement, ...], Field(max_length=MAX_ITEMS)]

    @model_validator(mode="after")
    def unique_items(self) -> Self:
        if len({item.item.id for item in self.placements}) != len(self.placements):
            raise ValueError("Identifiant d’unité dupliqué.")
        return self


class StabilityIssue(BaseModel):
    item_id: Identifier | None
    code: Literal[
        "over_capacity",
        "unknown_capacity",
        "unsupported",
        "overlap",
        "outside",
        "orientation",
        "deck_overload",
    ]


class StabilityReport(BaseModel):
    stable: bool
    top_loads_kg: dict[Identifier, float]
    center_of_mass: Point3 | None
    issues: tuple[StabilityIssue, ...]


def _loads(
    placements: Sequence[Placement],
) -> tuple[dict[str, float], list[StabilityIssue]]:
    loads = dict.fromkeys((item.item.id for item in placements), 0.0)
    issues = []
    for placed in sorted(placements, key=lambda item: (-item.box.z_m, item.item.id)):
        box = placed.box
        product = placed.item.product
        weight = loads[placed.item.id]
        if weight > 0 and product.max_top_load_kg is None:
            issues.append(
                StabilityIssue(item_id=placed.item.id, code="unknown_capacity")
            )
        elif product.max_top_load_kg is not None and weight > product.max_top_load_kg:
            issues.append(StabilityIssue(item_id=placed.item.id, code="over_capacity"))
        if box.z_m == 0:
            continue
        supports = contacts(box, placements)
        total_contact = fsum(area for _, area in supports)
        if total_contact == 0 or not isclose(
            total_contact, box.length_m * box.width_m, rel_tol=1e-9
        ):
            issues.append(StabilityIssue(item_id=placed.item.id, code="unsupported"))
        else:
            for support, area in supports:
                loads[support.item.id] += (weight + product.mass_kg) * (
                    area / total_contact
                )
    return loads, issues


def evaluate_stability(deck: Deck, placements: Sequence[Placement]) -> StabilityReport:
    loads, issues = _loads(placements)
    mass = fsum(item.item.product.mass_kg for item in placements)
    if mass > deck.max_load_kg:
        issues.append(StabilityIssue(item_id=None, code="deck_overload"))
    for index, placed in enumerate(placements):
        box = placed.box
        if not box.inside(deck):
            issues.append(StabilityIssue(item_id=placed.item.id, code="outside"))
        if (box.length_m, box.width_m, box.height_m) not in orientations(
            placed.item.product
        ):
            issues.append(StabilityIssue(item_id=placed.item.id, code="orientation"))
        if any(box.overlaps(other.box) for other in placements[index + 1 :]):
            issues.append(StabilityIssue(item_id=placed.item.id, code="overlap"))
    center = (
        Point3(
            x_m=fsum(
                (item.box.x_m + item.box.length_m / 2)
                * (item.item.product.mass_kg / mass)
                for item in placements
            ),
            y_m=fsum(
                (item.box.y_m + item.box.width_m / 2)
                * (item.item.product.mass_kg / mass)
                for item in placements
            ),
            z_m=fsum(
                (item.box.z_m + item.box.height_m / 2)
                * (item.item.product.mass_kg / mass)
                for item in placements
            ),
        )
        if placements
        else None
    )
    return StabilityReport(
        stable=not issues,
        top_loads_kg=loads,
        center_of_mass=center,
        issues=tuple(issues),
    )


def _accept(placement: Placement, previous: Sequence[Placement]) -> bool:
    return placement.box.z_m == 0 or not _loads((*previous, placement))[1]


def pack_stable(request: PackingRequest) -> PackingResult:
    return pack(request, _accept)


def stability_router() -> APIRouter:
    router = APIRouter(prefix="/api/v1/pallet-packing")
    router.post("/stable")(pack_stable)

    @router.post("/stability")
    def run(request: StabilityRequest) -> StabilityReport:
        try:
            return evaluate_stability(request.pallet, request.placements)
        except (OverflowError, ValueError) as error:
            raise HTTPException(
                422, "Dimensions ou charges hors de la résolution numérique."
            ) from error

    return router
