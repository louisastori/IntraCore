"""Référentiel local des articles et de leurs propriétés unitaires."""

from http import HTTPStatus
from pathlib import Path
from threading import Lock
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, model_validator

from intracore.storage import write_json_atomic

Sku = Annotated[str, Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")]
PositiveMeasure = Annotated[float, Field(gt=0, allow_inf_nan=False)]
NonnegativeMeasure = Annotated[float, Field(ge=0, allow_inf_nan=False)]


class Product(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    sku: Sku
    name: Annotated[str, Field(min_length=1, max_length=160, pattern=r"\S")]
    length_m: PositiveMeasure
    width_m: PositiveMeasure
    height_m: PositiveMeasure
    mass_kg: PositiveMeasure
    orientation: Literal["upright", "any"] = "upright"
    max_top_load_kg: NonnegativeMeasure | None = None


class ProductCatalog(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal[1] = 1
    products: tuple[Product, ...] = ()

    @model_validator(mode="after")
    def unique_skus(self) -> "ProductCatalog":
        if len({product.sku for product in self.products}) != len(self.products):
            raise ValueError("SKU dupliqué dans le catalogue.")
        return self


class ProductFiles:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.lock = Lock()

    def read(self) -> ProductCatalog:
        try:
            data = self.path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return ProductCatalog()
        return ProductCatalog.model_validate_json(data)

    def product(self, sku: str) -> Product | None:
        return next(
            (product for product in self.read().products if product.sku == sku), None
        )

    def save(self, entry: Product) -> Product:
        with self.lock:
            current = {product.sku: product for product in self.read().products}
            current[entry.sku] = entry
            catalog = ProductCatalog(
                products=tuple(current[sku] for sku in sorted(current))
            )
            write_json_atomic(self.path, catalog.model_dump_json(indent=2))
        return entry


def product_router(files: ProductFiles) -> APIRouter:
    router = APIRouter(prefix="/api/v1/products")

    @router.get("")
    def list_products() -> tuple[Product, ...]:
        try:
            return tuple(sorted(files.read().products, key=lambda product: product.sku))
        except (OSError, ValueError) as error:
            raise HTTPException(
                HTTPStatus.INTERNAL_SERVER_ERROR, "Catalogue d’articles illisible."
            ) from error

    @router.get("/{sku}")
    def get_product(sku: Sku) -> Product:
        try:
            product = files.product(sku)
        except (OSError, ValueError) as error:
            raise HTTPException(
                HTTPStatus.INTERNAL_SERVER_ERROR, "Catalogue d’articles illisible."
            ) from error
        if product is None:
            raise HTTPException(HTTPStatus.NOT_FOUND, "Article introuvable.")
        return product

    @router.put("/{sku}")
    def put_product(sku: Sku, entry: Product) -> Product:
        if sku != entry.sku:
            raise HTTPException(
                HTTPStatus.CONFLICT, "Le SKU du corps doit correspondre à la route."
            )
        try:
            return files.save(entry)
        except (OSError, ValueError) as error:
            raise HTTPException(
                HTTPStatus.INTERNAL_SERVER_ERROR, "Catalogue d’articles inaccessible."
            ) from error

    return router
