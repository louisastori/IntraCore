"""Point d’entrée ASGI du backend."""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from http import HTTPStatus
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from intracore.aisle_configuration import AisleFiles, aisle_router, checked_network
from intracore.aisles import AisleNetwork, AislePlan, Bounds
from intracore.arm_kinematics import arm_kinematics_router
from intracore.collision_detection import fixed_obstacles
from intracore.digital_twin_routes import demo_router, twin_router
from intracore.domain import SiteDefinition
from intracore.guided_site import guided_site_router
from intracore.layout import LayoutFiles, SiteLayout, layout_router
from intracore.mobile_arm_coordination import mobile_arm_router
from intracore.order_route_optimization import order_plan_router
from intracore.pallet_inventory import PalletFiles, pallet_router
from intracore.pallet_packing import packing_router
from intracore.pallet_stability import stability_router
from intracore.product_catalog import ProductFiles, product_router
from intracore.rack_patterns import RackPatternFiles, rack_patterns_router
from intracore.rack_storage import protect_stock, stock_router
from intracore.racks import RackPattern
from intracore.replenishment import replenishment_router
from intracore.robotic_arm import arm_reference_router
from intracore.robotic_picking import Picking, picking_router
from intracore.simulation_sessions import SimulationSessions, simulation_router
from intracore.site_management import SnapshotFile, require_site, site_router
from intracore.site_validation import ValidationReport, validate_site
from intracore.store_orders import OrderFiles, store_order_router
from intracore.traffic_scenarios import TrafficScenarioFiles
from intracore.transport import SnapshotStore, snapshot_router
from intracore.vehicle_catalog import CatalogFiles, catalog_router


class HealthResponse(BaseModel):
    status: Literal["ok"]


async def health() -> HealthResponse:
    return HealthResponse(status="ok")


def configure_sites(
    application: FastAPI,
    state: SnapshotStore,
    repository: SnapshotFile,
    products: ProductFiles,
) -> None:
    layouts = LayoutFiles(repository.path)
    racks = RackPatternFiles(repository.path)
    aisles = AisleFiles(repository.path)
    pallets = PalletFiles(repository.path)
    orders = OrderFiles(repository.path)

    def site_patterns(site: SiteDefinition) -> tuple[RackPattern, ...]:
        return racks.patterns(site, layouts.read(site))

    def calculate(site: SiteDefinition, network: AislePlan) -> AisleNetwork:
        if not network.aisles:
            return checked_network(site, network)
        plan = layouts.read(site)
        return checked_network(site, network, plan, racks.patterns(site, plan))

    def protect_rack_change(
        site: SiteDefinition, plan: SiteLayout, patterns: tuple[RackPattern, ...]
    ) -> None:
        network = aisles.read(site)
        if network.aisles:
            checked_network(site, network, plan, patterns)
        protect_stock(site, patterns, pallets)

    def protect_plan_change(site: SiteDefinition, plan: SiteLayout) -> None:
        protect_rack_change(site, plan, racks.patterns(site, plan))

    def protect_site_change(site: SiteDefinition) -> None:
        plan = layouts.read(site)
        zone = plan.outside_site(site)
        if zone is not None:
            raise HTTPException(
                HTTPStatus.CONFLICT,
                f"Le redimensionnement couperait la zone {zone.id}.",
            )
        protect_plan_change(site, plan)

    application.include_router(site_router(state, repository, protect_site_change))
    application.include_router(
        guided_site_router(state, repository, layouts, racks, aisles)
    )
    application.include_router(layout_router(state, layouts, protect_plan_change))
    application.include_router(
        rack_patterns_router(state, layouts, racks, protect_rack_change)
    )
    application.include_router(aisle_router(state, aisles, calculate))
    application.include_router(pallet_router(state, pallets, products))
    application.include_router(stock_router(state, pallets, products, site_patterns))
    application.include_router(replenishment_router(state, pallets, site_patterns))
    application.include_router(store_order_router(state, orders, products))
    picking = Picking(state, pallets, products, orders)
    application.include_router(picking_router(picking))

    def obstacle_map(site: SiteDefinition) -> dict[str, Bounds]:
        plan = layouts.read(site)
        return fixed_obstacles(plan, racks.patterns(site, plan))

    def site_aisles(site: SiteDefinition) -> AisleNetwork:
        return calculate(site, aisles.read(site))

    sessions = SimulationSessions()
    application.include_router(
        simulation_router(
            state,
            obstacle_map,
            sessions,
            TrafficScenarioFiles(repository.path),
            layouts.read,
            site_aisles,
        )
    )

    application.include_router(
        mobile_arm_router(picking, sessions, site_patterns, site_aisles)
    )
    application.include_router(order_plan_router(picking, site_patterns, site_aisles))
    application.include_router(
        twin_router(picking, layouts, site_patterns, site_aisles)
    )

    @application.get("/api/v1/sites/{site_id}/validation")
    async def validation(site_id: str) -> ValidationReport:
        site = require_site(state, site_id)
        try:
            plan = layouts.read(site)
            rack_parameters = racks.read(site)
            aisle_plan = aisles.read(site)
        except (OSError, ValueError) as error:
            raise HTTPException(
                HTTPStatus.INTERNAL_SERVER_ERROR,
                "Impossible de lire la configuration géométrique du site.",
            ) from error
        return validate_site(site, plan, rack_parameters, aisle_plan)


def create_app(
    store: SnapshotStore | None = None,
    *,
    repository: SnapshotFile | None = None,
    vehicle_catalog: Path | None = None,
) -> FastAPI:
    state = store if store is not None else SnapshotStore()

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        if repository is not None:
            await state.publish(await asyncio.to_thread(repository.load))
        yield

    application = FastAPI(title="IntraCore", lifespan=lifespan)
    application.get("/health")(health)
    application.include_router(snapshot_router(state))
    application.include_router(arm_reference_router())
    application.include_router(arm_kinematics_router())
    application.include_router(packing_router())
    application.include_router(stability_router())
    application.include_router(demo_router())
    if repository is not None:
        products = ProductFiles(repository.path.with_name("products-v1.json"))
        application.include_router(product_router(products))
        configure_sites(application, state, repository, products)
        application.include_router(
            catalog_router(CatalogFiles.local(repository.path, vehicle_catalog))
        )
    return application


app = create_app(repository=SnapshotFile.local())
