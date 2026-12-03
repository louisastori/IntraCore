"""Exposer le scénario embarqué et le rejeu des sites configurés."""

import asyncio
from collections.abc import Callable
from http import HTTPStatus

from fastapi import APIRouter, HTTPException

from intracore.aisles import AisleNetwork
from intracore.digital_twin import TwinParameters, TwinReplay, TwinScenario, run_twin
from intracore.digital_twin_demo import demo_scenario
from intracore.domain import Identifier, SiteDefinition
from intracore.layout import LayoutFiles
from intracore.rack_storage import stock_errors
from intracore.racks import RackPattern
from intracore.robotic_picking import Picking
from intracore.simulation_defaults import default_twin_parameters
from intracore.site_management import require_site


def demo_router() -> APIRouter:
    router = APIRouter(prefix="/api/v1")

    @router.get("/simulation-demo")
    def replay() -> TwinReplay:
        return run_twin(*demo_scenario())

    return router


def twin_router(
    picking: Picking,
    layouts: LayoutFiles,
    racks: Callable[[SiteDefinition], tuple[RackPattern, ...]],
    aisles: Callable[[SiteDefinition], AisleNetwork],
) -> APIRouter:
    router = APIRouter(prefix="/api/v1/sites/{site_id}/orders/{order_id}/simulation")

    def build_scenario(site_id: str, order_id: Identifier) -> TwinScenario:
        site = require_site(picking.store, site_id)
        with stock_errors():
            saved = picking.orders.read(site.id)
            order = next(
                (order for order in saved.orders if order.id == order_id), None
            )
            if order is None:
                raise HTTPException(HTTPStatus.NOT_FOUND, "Commande introuvable.")
            return TwinScenario(
                site=site,
                layout=layouts.read(site),
                patterns=racks(site),
                aisles=aisles(site),
                inventory=picking.files.read(site.id),
                products={
                    product.sku: product for product in picking.products.read().products
                },
                order=order,
            )

    @router.post("")
    async def simulate(
        site_id: str, order_id: Identifier, request: TwinParameters
    ) -> TwinReplay:
        scenario = build_scenario(site_id, order_id)
        try:
            return await asyncio.to_thread(run_twin, scenario, request)
        except (ValueError, OverflowError) as error:
            raise HTTPException(HTTPStatus.CONFLICT, str(error)) from error

    @router.post("/default")
    async def simulate_default(site_id: str, order_id: Identifier) -> TwinReplay:
        scenario = build_scenario(site_id, order_id)
        try:
            parameters = default_twin_parameters(scenario)
            return await asyncio.to_thread(run_twin, scenario, parameters)
        except (ValueError, OverflowError) as error:
            raise HTTPException(HTTPStatus.CONFLICT, str(error)) from error

    return router
