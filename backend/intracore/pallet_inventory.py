"""Réception et persistance de palettes monoproduit."""

from http import HTTPStatus
from pathlib import Path
from typing import Annotated, Literal, Self

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, model_validator

from intracore.domain import Identifier, PositiveMeters, PositiveQuantity
from intracore.product_catalog import ProductFiles, Sku
from intracore.robotic_arm import JointAngles
from intracore.site_management import require_site
from intracore.storage import write_json_atomic
from intracore.transport import SnapshotStore


class Pallet(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: Identifier
    sku: Sku
    quantity: Annotated[int, Field(ge=0, strict=True)]
    length_m: PositiveMeters
    width_m: PositiveMeters
    height_m: PositiveMeters


class RackLocation(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    bay_id: Identifier
    level_id: Annotated[str, Field(pattern=r"^N(0|[1-9][0-9]*)$")]


class ReceivedPallet(Pallet):
    quantity: PositiveQuantity


class PickReceipt(BaseModel):
    model_config = ConfigDict(frozen=True)

    pick_id: Identifier
    order_id: Identifier
    vehicle_id: Identifier
    bay_id: Identifier
    pallet_id: Identifier
    sku: Sku
    remaining_on_pallet: Annotated[int, Field(ge=0)]
    source_angles: JointAngles
    destination_angles: JointAngles


class PickRecord(BaseModel):
    model_config = ConfigDict(frozen=True)

    fingerprint: str
    receipt: PickReceipt


class PalletInventory(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal["1"] = "1"
    site_id: Identifier
    pallets: tuple[Pallet, ...] = ()
    assignments: dict[Identifier, Sku] = Field(default_factory=dict)
    locations: dict[Identifier, RackLocation] = Field(default_factory=dict)
    picks: tuple[PickRecord, ...] = ()

    @model_validator(mode="after")
    def unique_pallets(self) -> Self:
        skus = {pallet.id: pallet.sku for pallet in self.pallets}
        if len(skus) != len(self.pallets):
            raise ValueError("Identifiant de palette dupliqué.")
        if len(set(self.locations.values())) != len(self.locations):
            raise ValueError("Plusieurs palettes occupent le même emplacement.")
        for pallet_id, location in self.locations.items():
            if (
                skus.get(pallet_id) != self.assignments.get(location.bay_id)
                or pallet_id not in skus
            ):
                raise ValueError(
                    "L’emplacement ne correspond pas à la palette et son SKU."
                )
        if any(
            pallet.quantity == 0 and pallet.id in self.locations
            for pallet in self.pallets
        ):
            raise ValueError("Une palette vide demeure dans un emplacement.")
        if len(
            {(pick.receipt.order_id, pick.receipt.pick_id) for pick in self.picks}
        ) != len(self.picks):
            raise ValueError("Identifiant de prélèvement dupliqué.")
        return self


class PalletFiles:
    def __init__(self, state_path: Path) -> None:
        self.directory = state_path.with_name(f"{state_path.stem}-pallets")

    def read(self, site_id: str) -> PalletInventory:
        try:
            data = (self.directory / f"{site_id}.json").read_text(encoding="utf-8")
        except FileNotFoundError:
            return PalletInventory(site_id=site_id)
        inventory = PalletInventory.model_validate_json(data)
        if inventory.site_id != site_id:
            raise ValueError("L’inventaire appartient à un autre site.")
        return inventory

    def save(self, inventory: PalletInventory) -> None:
        write_json_atomic(
            self.directory / f"{inventory.site_id}.json",
            inventory.model_dump_json(indent=2),
        )


def pallet_router(
    store: SnapshotStore, files: PalletFiles, products: ProductFiles
) -> APIRouter:
    router = APIRouter(prefix="/api/v1/sites/{site_id}/pallets")

    @router.get("")
    async def inventory(site_id: str) -> PalletInventory:
        site = require_site(store, site_id)
        try:
            return files.read(site.id)
        except (OSError, ValueError) as error:
            raise HTTPException(
                HTTPStatus.INTERNAL_SERVER_ERROR, "Inventaire des palettes illisible."
            ) from error

    @router.post("", status_code=HTTPStatus.CREATED)
    async def receive(site_id: str, pallet: ReceivedPallet) -> Pallet:
        current = await inventory(site_id)
        if any(existing.id == pallet.id for existing in current.pallets):
            raise HTTPException(HTTPStatus.CONFLICT, "Cette palette existe déjà.")
        try:
            if products.product(pallet.sku) is None:
                raise HTTPException(HTTPStatus.CONFLICT, "Référence article inconnue.")
            files.save(
                current.model_copy(update={"pallets": (*current.pallets, pallet)})
            )
        except (OSError, ValueError) as error:
            raise HTTPException(
                HTTPStatus.INTERNAL_SERVER_ERROR,
                "Impossible d’enregistrer la réception.",
            ) from error
        return pallet

    return router
