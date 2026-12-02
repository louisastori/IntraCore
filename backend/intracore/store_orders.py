"""Commandes magasins et références demandées par site."""

from http import HTTPStatus
from pathlib import Path
from typing import Annotated, Literal, Self

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, model_validator

from intracore.domain import DisplayName, Identifier, PositiveQuantity
from intracore.product_catalog import ProductFiles, Sku
from intracore.site_management import require_site
from intracore.storage import write_json_atomic
from intracore.transport import SnapshotStore


class OrderLine(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    sku: Sku
    quantity: PositiveQuantity


class StoreOrder(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: Identifier
    store: DisplayName
    lines: Annotated[tuple[OrderLine, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def unique_lines(self) -> Self:
        if len({line.sku for line in self.lines}) != len(self.lines):
            raise ValueError("Chaque référence doit figurer une seule fois.")
        return self


class SiteOrders(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal["1"] = "1"
    site_id: Identifier
    orders: tuple[StoreOrder, ...] = ()

    @model_validator(mode="after")
    def unique_orders(self) -> Self:
        if len({order.id for order in self.orders}) != len(self.orders):
            raise ValueError("Identifiant de commande dupliqué.")
        return self


class OrderFiles:
    def __init__(self, state_path: Path) -> None:
        self.directory = state_path.with_name(f"{state_path.stem}-orders")

    def read(self, site_id: str) -> SiteOrders:
        try:
            data = (self.directory / f"{site_id}.json").read_text(encoding="utf-8")
        except FileNotFoundError:
            return SiteOrders(site_id=site_id)
        document = SiteOrders.model_validate_json(data)
        if document.site_id != site_id:
            raise ValueError("Le fichier de commandes appartient à un autre site.")
        return document

    def add(self, current: SiteOrders, order: StoreOrder) -> None:
        document = SiteOrders(site_id=current.site_id, orders=(*current.orders, order))
        write_json_atomic(
            self.directory / f"{current.site_id}.json",
            document.model_dump_json(indent=2),
        )


def store_order_router(
    store: SnapshotStore, files: OrderFiles, products: ProductFiles
) -> APIRouter:
    router = APIRouter(prefix="/api/v1/sites/{site_id}/orders")

    def load(site_id: str) -> SiteOrders:
        site = require_site(store, site_id)
        try:
            return files.read(site.id)
        except (OSError, ValueError) as error:
            raise HTTPException(
                HTTPStatus.INTERNAL_SERVER_ERROR, "Commandes magasins illisibles."
            ) from error

    @router.get("")
    async def list_orders(site_id: str) -> SiteOrders:
        return load(site_id)

    @router.get("/{order_id}")
    async def detail(site_id: str, order_id: Identifier) -> StoreOrder:
        order = next(
            (order for order in load(site_id).orders if order.id == order_id), None
        )
        if order is None:
            raise HTTPException(HTTPStatus.NOT_FOUND, "Commande introuvable.")
        return order

    @router.post("", status_code=HTTPStatus.CREATED)
    async def register(site_id: str, order: StoreOrder) -> StoreOrder:
        current = load(site_id)
        if any(existing.id == order.id for existing in current.orders):
            raise HTTPException(HTTPStatus.CONFLICT, "Cette commande existe déjà.")
        try:
            known = {item.sku for item in products.read().products}
            unknown = next(
                (line.sku for line in order.lines if line.sku not in known), None
            )
            if unknown is not None:
                raise HTTPException(
                    HTTPStatus.CONFLICT, f"Référence inconnue {unknown}."
                )
            files.add(current, order)
        except (OSError, ValueError) as error:
            raise HTTPException(
                HTTPStatus.INTERNAL_SERVER_ERROR,
                "Impossible d’enregistrer la commande.",
            ) from error
        return order

    return router
