"""Coordonner la voie et la pose arrêtée avec le prélèvement du bras."""

from collections.abc import Callable
from http import HTTPStatus
from math import cos, sin
from typing import TYPE_CHECKING, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict

from intracore.aisles import Aisle, AisleNetwork, Bounds, Lane
from intracore.domain import Identifier, SiteDefinition, VehiclePose
from intracore.layout import BOUNDARY_TOLERANCE_M
from intracore.pallet_inventory import Pallet, PickReceipt, RackLocation
from intracore.rack_storage import stock_errors
from intracore.racks import RackBay, RackPattern
from intracore.robotic_arm import ArmModel, Point3
from intracore.robotic_picking import Picking, PickRequest
from intracore.simulation_clock import TickNumber
from intracore.site_management import require_site

if TYPE_CHECKING:
    from intracore.simulation_sessions import SimulationSessions


class CoordinatedPick(BaseModel):
    model_config = ConfigDict(extra="forbid")

    pick_id: Identifier
    vehicle_id: Identifier
    bay_id: Identifier
    session_id: Identifier
    expected_tick: TickNumber
    side: Literal["left", "right"]
    model: ArmModel
    destination: Point3


def adjacent_lane(aisle: Aisle, bay: RackBay) -> Lane | None:
    if aisle.definition.kind != "internal":
        return None
    corridor = aisle.bounds
    x = bay.x_m + bay.length_m / 2
    y = bay.y_m + bay.width_m / 2
    if aisle.definition.horizontal():
        if not corridor.min_x_m <= x <= corridor.max_x_m:
            return None
        return aisle.lanes[int(y > corridor.max_y_m)]
    if not corridor.min_y_m <= y <= corridor.max_y_m:
        return None
    return aisle.lanes[int(x > corridor.max_x_m)]


def pick_source(
    pose: VehiclePose,
    network: AisleNetwork,
    bay: RackBay,
    pallet: Pallet,
    side: Literal["left", "right"],
) -> Point3:
    position = Bounds.rectangle(pose.x_m, pose.y_m, 0, 0)
    if not any(
        lane is not None and lane.bounds.contains(position)
        for lane in (adjacent_lane(aisle, bay) for aisle in network.aisles)
    ):
        raise HTTPException(
            HTTPStatus.CONFLICT, "Le 1B doit occuper la voie côté rack."
        )
    dx = bay.x_m + bay.length_m / 2 - pose.x_m
    dy = bay.y_m + bay.width_m / 2 - pose.y_m
    along = dx * cos(pose.heading_rad) + dy * sin(pose.heading_rad)
    lateral = -dx * sin(pose.heading_rad) + dy * cos(pose.heading_rad)
    if (lateral if side == "left" else -lateral) <= BOUNDARY_TOLERANCE_M:
        raise HTTPException(
            HTTPStatus.CONFLICT, "Le rack se trouve de l’autre côté du chariot."
        )
    return Point3(x_m=along, y_m=lateral, z_m=pallet.height_m)


def mobile_arm_router(
    picking: Picking,
    sessions: "SimulationSessions",
    racks: Callable[[SiteDefinition], tuple[RackPattern, ...]],
    aisles: Callable[[SiteDefinition], AisleNetwork],
) -> APIRouter:
    router = APIRouter(
        prefix="/api/v1/sites/{site_id}/orders/{order_id}/coordinated-picks"
    )

    @router.post("", status_code=HTTPStatus.CREATED)
    async def execute(
        site_id: str, order_id: Identifier, request: CoordinatedPick
    ) -> PickReceipt:
        site = require_site(picking.store, site_id)
        with stock_errors():
            pose = sessions.parked_pose(
                site.id, request.vehicle_id, request.session_id, request.expected_tick
            )
            bay = next(
                (
                    bay
                    for pattern in racks(site)
                    for bay in pattern.bays
                    if bay.id == request.bay_id
                ),
                None,
            )
            if bay is None:
                raise HTTPException(HTTPStatus.NOT_FOUND, "Travée introuvable.")
            stock = picking.files.read(site.id)
            target = RackLocation(bay_id=bay.id, level_id="N0")
            pallet = next(
                (
                    pallet
                    for pallet in stock.pallets
                    if stock.locations.get(pallet.id) == target
                ),
                None,
            )
            if pallet is None:
                raise HTTPException(HTTPStatus.CONFLICT, "Le niveau N0 est vide.")
            source = pick_source(pose, aisles(site), bay, pallet, request.side)
            return picking.execute(
                site.id,
                order_id,
                PickRequest(
                    pick_id=request.pick_id,
                    vehicle_id=request.vehicle_id,
                    bay_id=request.bay_id,
                    model=request.model,
                    source=source,
                    destination=request.destination,
                ),
            )

    return router
