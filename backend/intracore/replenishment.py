"""Sélection et transfert déterministe de la réserve au prélèvement."""

from collections import defaultdict
from collections.abc import Callable, Mapping
from http import HTTPStatus
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict

from intracore.domain import Identifier, SiteDefinition
from intracore.pallet_inventory import (
    Pallet,
    PalletFiles,
    PalletInventory,
    RackLocation,
)
from intracore.product_catalog import Sku
from intracore.rack_storage import (
    SlotGeometry,
    rack_slots,
    require_forklift,
    stock_errors,
)
from intracore.racks import RackPattern
from intracore.site_management import require_site
from intracore.transport import SnapshotStore


class Replenishment(BaseModel):
    source: RackLocation | None
    target: RackLocation
    sku: Sku
    pallet_id: Identifier | None
    status: Literal["ready", "shortage"]


def plan_replenishment(
    inventory: PalletInventory,
    slots: Mapping[RackLocation, SlotGeometry],
) -> list[Replenishment]:
    occupied = set(inventory.locations.values())
    reserves: dict[str, list[tuple[Pallet, RackLocation]]] = defaultdict(list)
    for pallet in inventory.pallets:
        location = inventory.locations.get(pallet.id)
        if location is not None and slots[location].level.role == "reserve":
            reserves[pallet.sku].append((pallet, location))

    requests = []
    for bay_id, sku in sorted(inventory.assignments.items()):
        target = RackLocation(bay_id=bay_id, level_id="N0")
        if target in occupied:
            continue
        compatible = (
            (pallet, source)
            for pallet, source in reserves[sku]
            if slots[target].fits(pallet)
        )
        choice = min(
            compatible,
            key=lambda item: (
                item[1].bay_id != bay_id,
                slots[item[1]].level.height_m,
                item[1].bay_id,
                item[0].id,
            ),
            default=None,
        )
        requests.append(
            Replenishment(
                source=choice[1] if choice else None,
                target=target,
                sku=sku,
                pallet_id=choice[0].id if choice else None,
                status="ready" if choice else "shortage",
            )
        )
    return requests


class Transfer(BaseModel):
    model_config = ConfigDict(extra="forbid")

    vehicle_id: Identifier


def replenishment_router(
    store: SnapshotStore,
    files: PalletFiles,
    patterns: Callable[[SiteDefinition], tuple[RackPattern, ...]],
) -> APIRouter:
    router = APIRouter(prefix="/api/v1/sites/{site_id}/replenishment")

    def plans(site_id: str) -> tuple[PalletInventory, list[Replenishment]]:
        site = require_site(store, site_id)
        current = files.read(site.id)
        return current, plan_replenishment(current, rack_slots(site, patterns(site)))

    @router.get("")
    async def list_requests(site_id: str) -> list[Replenishment]:
        with stock_errors():
            return plans(site_id)[1]

    @router.post("/{bay_id}")
    async def execute(
        site_id: str, bay_id: Identifier, transfer: Transfer
    ) -> Replenishment:
        with stock_errors():
            current, requests = plans(site_id)
            require_forklift(store, current.site_id, transfer.vehicle_id)
            proposed = next(
                (request for request in requests if request.target.bay_id == bay_id),
                None,
            )
            if proposed is None or proposed.pallet_id is None:
                raise HTTPException(
                    HTTPStatus.CONFLICT, "Réapprovisionnement indisponible."
                )
            locations = {**current.locations, proposed.pallet_id: proposed.target}
            files.save(current.model_copy(update={"locations": locations}))
            return proposed

    return router
