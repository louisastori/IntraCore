"""Occupation des emplacements générés et affectation des références."""

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from http import HTTPStatus
from typing import Literal

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, ConfigDict

from intracore.domain import Identifier, SiteDefinition, VehicleCategory
from intracore.layout import BOUNDARY_TOLERANCE_M
from intracore.pallet_inventory import (
    Pallet,
    PalletFiles,
    PalletInventory,
    RackLocation,
)
from intracore.product_catalog import ProductFiles, Sku
from intracore.racks import RackBay, RackLevel, RackPattern
from intracore.site_management import require_site
from intracore.transport import SnapshotStore


@dataclass(frozen=True)
class SlotGeometry:
    bay: RackBay
    level: RackLevel
    clearance_m: float

    def fits(self, pallet: Pallet) -> bool:
        horizontal = sorted((pallet.length_m, pallet.width_m))
        available = sorted((self.bay.length_m, self.bay.width_m))
        return (
            all(
                loaded <= capacity + BOUNDARY_TOLERANCE_M
                for loaded, capacity in zip(horizontal, available, strict=True)
            )
            and pallet.height_m <= self.clearance_m + BOUNDARY_TOLERANCE_M
        )


def rack_slots(
    site: SiteDefinition, patterns: tuple[RackPattern, ...]
) -> dict[RackLocation, SlotGeometry]:
    return {
        RackLocation(bay_id=bay.id, level_id=level.id): SlotGeometry(
            bay,
            level,
            (
                bay.levels[index + 1].height_m
                if index + 1 < len(bay.levels)
                else site.dimensions.height_m
            )
            - level.height_m,
        )
        for pattern in patterns
        for bay in pattern.bays
        for index, level in enumerate(bay.levels)
    }


@contextmanager
def stock_errors() -> Iterator[None]:
    try:
        yield
    except (OSError, ValueError) as error:
        raise HTTPException(
            HTTPStatus.INTERNAL_SERVER_ERROR, "Impossible d’accéder au stock local."
        ) from error


def protect_stock(
    site: SiteDefinition, patterns: tuple[RackPattern, ...], files: PalletFiles
) -> None:
    with stock_errors():
        inventory = files.read(site.id)
    if not inventory.assignments:
        return
    slots = rack_slots(site, patterns)
    known_bays = {slot.bay_id for slot in slots}
    if not inventory.assignments.keys() <= known_bays:
        raise HTTPException(
            HTTPStatus.CONFLICT, "Une travée affectée serait supprimée."
        )
    pallets = {pallet.id: pallet for pallet in inventory.pallets}
    for pallet_id, location in inventory.locations.items():
        geometry = slots.get(location)
        if geometry is None or not geometry.fits(pallets[pallet_id]):
            raise HTTPException(
                HTTPStatus.CONFLICT, f"La palette {pallet_id} perdrait son emplacement."
            )


class BayAssignment(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sku: Sku | None


class PalletMove(BaseModel):
    model_config = ConfigDict(extra="forbid")

    vehicle_id: Identifier
    location: RackLocation | None


class StockSlot(BaseModel):
    bay_id: Identifier
    level_id: str
    role: Literal["picking", "reserve"]
    sku: Sku | None
    pallet_id: Identifier | None
    quantity: int


def require_forklift(store: SnapshotStore, site_id: str, vehicle_id: str) -> None:
    if not any(
        vehicle.id == vehicle_id
        and vehicle.site_id == site_id
        and vehicle.category == VehicleCategory.CATEGORY_5
        for vehicle in store.current()[1].vehicles
    ):
        raise HTTPException(HTTPStatus.CONFLICT, "Un chariot 5 de ce site est requis.")


def stock_router(
    store: SnapshotStore,
    files: PalletFiles,
    products: ProductFiles,
    patterns: Callable[[SiteDefinition], tuple[RackPattern, ...]],
) -> APIRouter:
    router = APIRouter(prefix="/api/v1/sites/{site_id}/stock")

    def inputs(
        site_id: str,
    ) -> tuple[PalletInventory, dict[RackLocation, SlotGeometry]]:
        site = require_site(store, site_id)
        return files.read(site.id), rack_slots(site, patterns(site))

    @router.get("")
    async def stock(site_id: str) -> list[StockSlot]:
        with stock_errors():
            warehouse, slots = inputs(site_id)
            pallets = {pallet.id: pallet for pallet in warehouse.pallets}
            placed = {
                location: pallets[pallet_id]
                for pallet_id, location in warehouse.locations.items()
            }
            return [
                StockSlot(
                    bay_id=location.bay_id,
                    level_id=location.level_id,
                    role=geometry.level.role,
                    sku=warehouse.assignments.get(location.bay_id),
                    pallet_id=placed[location].id if location in placed else None,
                    quantity=placed[location].quantity if location in placed else 0,
                )
                for location, geometry in slots.items()
            ]

    @router.put("/bays/{bay_id}", status_code=HTTPStatus.NO_CONTENT)
    async def assign(
        site_id: str, bay_id: Identifier, request: BayAssignment
    ) -> Response:
        with stock_errors():
            warehouse, slots = inputs(site_id)
            if RackLocation(bay_id=bay_id, level_id="N0") not in slots:
                raise HTTPException(HTTPStatus.NOT_FOUND, "Travée introuvable.")
            if warehouse.assignments.get(bay_id) == request.sku:
                return Response(status_code=HTTPStatus.NO_CONTENT)
            if any(
                location.bay_id == bay_id for location in warehouse.locations.values()
            ):
                raise HTTPException(HTTPStatus.CONFLICT, "La travée est occupée.")
            assignments = warehouse.assignments.copy()
            if request.sku is None:
                assignments.pop(bay_id, None)
            else:
                if products.product(request.sku) is None:
                    raise HTTPException(
                        HTTPStatus.CONFLICT, "Référence article inconnue."
                    )
                assignments[bay_id] = request.sku
            files.save(warehouse.model_copy(update={"assignments": assignments}))
        return Response(status_code=HTTPStatus.NO_CONTENT)

    @router.put("/pallets/{pallet_id}")
    async def move(
        site_id: str, pallet_id: Identifier, request: PalletMove
    ) -> RackLocation | None:
        with stock_errors():
            warehouse, slots = inputs(site_id)
            require_forklift(store, site_id, request.vehicle_id)
            pallet = next(
                (item for item in warehouse.pallets if item.id == pallet_id), None
            )
            if pallet is None:
                raise HTTPException(HTTPStatus.NOT_FOUND, "Palette introuvable.")
            locations = warehouse.locations.copy()
            target = request.location
            if target == locations.get(pallet.id):
                return target
            if target is None:
                locations.pop(pallet.id, None)
            else:
                geometry = slots.get(target)
                if geometry is None:
                    raise HTTPException(
                        HTTPStatus.NOT_FOUND, "Emplacement introuvable."
                    )
                if (
                    pallet.quantity == 0
                    or warehouse.assignments.get(target.bay_id) != pallet.sku
                    or not geometry.fits(pallet)
                    or target in locations.values()
                ):
                    raise HTTPException(
                        HTTPStatus.CONFLICT,
                        "Emplacement occupé ou incompatible avec la palette.",
                    )
                locations[pallet.id] = target
            files.save(warehouse.model_copy(update={"locations": locations}))
        return target

    return router
