"""Réception et persistance de palettes monoproduit."""

from http import HTTPStatus
from pathlib import Path
from typing import Annotated, Literal, Self

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, model_validator

from intracore.domain import Identifier, PositiveMeters
from intracore.product_catalog import ProductFiles, Sku
from intracore.site_management import require_site
from intracore.storage import write_json_atomic
from intracore.transport import SnapshotStore

PositiveQuantity = Annotated[int, Field(gt=0, strict=True)]


class Pallet(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: Identifier
    sku: Sku
    quantity: PositiveQuantity
    length_m: PositiveMeters
    width_m: PositiveMeters
    height_m: PositiveMeters


class PalletInventory(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal["1"] = "1"
    site_id: Identifier
    pallets: tuple[Pallet, ...] = ()

    @model_validator(mode="after")
    def unique_pallets(self) -> Self:
        if len({pallet.id for pallet in self.pallets}) != len(self.pallets):
            raise ValueError("Identifiant de palette dupliqué.")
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
    async def receive(site_id: str, pallet: Pallet) -> Pallet:
        current = await inventory(site_id)
        if any(existing.id == pallet.id for existing in current.pallets):
            raise HTTPException(HTTPStatus.CONFLICT, "Cette palette existe déjà.")
        try:
            if products.product(pallet.sku) is None:
                raise HTTPException(HTTPStatus.CONFLICT, "Référence article inconnue.")
            files.save(
                PalletInventory(
                    site_id=current.site_id, pallets=(*current.pallets, pallet)
                )
            )
        except (OSError, ValueError) as error:
            raise HTTPException(
                HTTPStatus.INTERNAL_SERVER_ERROR,
                "Impossible d’enregistrer la réception.",
            ) from error
        return pallet

    return router
