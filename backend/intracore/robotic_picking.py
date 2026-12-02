"""Prélèvement unitaire, contrôle de portée et décompte atomique."""

from hashlib import sha256
from http import HTTPStatus

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict

from intracore.arm_kinematics import inverse
from intracore.domain import Identifier, VehicleCategory
from intracore.pallet_inventory import (
    PalletFiles,
    PalletInventory,
    PickReceipt,
    PickRecord,
    RackLocation,
)
from intracore.product_catalog import ProductFiles
from intracore.rack_storage import stock_errors
from intracore.robotic_arm import ArmModel, Point3
from intracore.site_management import require_site
from intracore.store_orders import OrderFiles
from intracore.transport import SnapshotStore


class PickRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    pick_id: Identifier
    vehicle_id: Identifier
    bay_id: Identifier
    model: ArmModel
    source: Point3
    destination: Point3


class Picking:
    def __init__(
        self,
        store: SnapshotStore,
        files: PalletFiles,
        products: ProductFiles,
        orders: OrderFiles,
    ) -> None:
        self.store = store
        self.files = files
        self.products = products
        self.orders = orders

    def order_picks(self, site_id: str, order_id: str) -> tuple[PickReceipt, ...]:
        site = require_site(self.store, site_id)
        if not any(order.id == order_id for order in self.orders.read(site.id).orders):
            raise HTTPException(HTTPStatus.NOT_FOUND, "Commande introuvable.")
        inventory = self.files.read(site.id)
        return tuple(
            record.receipt
            for record in inventory.picks
            if record.receipt.order_id == order_id
        )

    def execute(self, site_id: str, order_id: str, request: PickRequest) -> PickReceipt:
        site = require_site(self.store, site_id)
        current = self.files.read(site.id)
        fingerprint = sha256(request.model_dump_json().encode("utf-8")).hexdigest()
        for record in current.picks:
            if (
                record.receipt.order_id == order_id
                and record.receipt.pick_id == request.pick_id
            ):
                if record.fingerprint != fingerprint:
                    raise HTTPException(
                        HTTPStatus.CONFLICT,
                        "Cet identifiant de prélèvement est utilisé.",
                    )
                return record.receipt

        order = next(
            (
                entry
                for entry in self.orders.read(site.id).orders
                if entry.id == order_id
            ),
            None,
        )
        if order is None:
            raise HTTPException(HTTPStatus.NOT_FOUND, "Commande introuvable.")
        if not any(
            vehicle.id == request.vehicle_id
            and vehicle.site_id == site.id
            and vehicle.category == VehicleCategory.CATEGORY_1B
            for vehicle in self.store.current()[1].vehicles
        ):
            raise HTTPException(
                HTTPStatus.CONFLICT, "Un chariot 1B de ce site est requis."
            )
        target = RackLocation(bay_id=request.bay_id, level_id="N0")
        pallet = next(
            (
                entry
                for entry in current.pallets
                if current.locations.get(entry.id) == target
            ),
            None,
        )
        if pallet is None:
            raise HTTPException(HTTPStatus.CONFLICT, "Le niveau N0 est vide.")
        requested = next(
            (line.quantity for line in order.lines if line.sku == pallet.sku), 0
        )
        picked = sum(
            record.receipt.order_id == order.id and record.receipt.sku == pallet.sku
            for record in current.picks
        )
        if picked >= requested:
            raise HTTPException(
                HTTPStatus.CONFLICT, "Référence déjà servie ou absente de la commande."
            )
        article = self.products.product(pallet.sku)
        if article is None or article.mass_kg > request.model.payload_kg:
            raise HTTPException(
                HTTPStatus.CONFLICT, "Charge inadmissible pour le bras."
            )
        take = inverse(request.model, request.source)
        place = inverse(request.model, request.destination, take[0]) if take else ()
        if not take or not place:
            raise HTTPException(HTTPStatus.CONFLICT, "Prise ou dépôt hors de portée.")

        receipt = PickReceipt(
            pick_id=request.pick_id,
            order_id=order.id,
            vehicle_id=request.vehicle_id,
            bay_id=request.bay_id,
            pallet_id=pallet.id,
            sku=pallet.sku,
            remaining_on_pallet=pallet.quantity - 1,
            source_angles=take[0],
            destination_angles=place[0],
        )
        result = pallet.model_copy(update={"quantity": receipt.remaining_on_pallet})
        locations = current.locations.copy()
        if result.quantity == 0:
            locations.pop(pallet.id)
        updated = PalletInventory(
            site_id=current.site_id,
            pallets=tuple(
                result if entry.id == result.id else entry for entry in current.pallets
            ),
            assignments=current.assignments,
            locations=locations,
            picks=(
                *current.picks,
                PickRecord(receipt=receipt, fingerprint=fingerprint),
            ),
        )
        self.files.save(updated)
        return receipt


def picking_router(picking: Picking) -> APIRouter:
    router = APIRouter(prefix="/api/v1/sites/{site_id}/orders/{order_id}/picks")

    @router.get("")
    async def list_picks(site_id: str, order_id: Identifier) -> tuple[PickReceipt, ...]:
        with stock_errors():
            return picking.order_picks(site_id, order_id)

    @router.post("", status_code=HTTPStatus.CREATED)
    async def execute(
        site_id: str, order_id: Identifier, request: PickRequest
    ) -> PickReceipt:
        with stock_errors():
            return picking.execute(site_id, order_id, request)

    return router
