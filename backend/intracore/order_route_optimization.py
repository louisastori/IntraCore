"""Planification des arrêts utiles et de la palette dans l’ordre de visite."""

import asyncio
from collections import Counter, defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from http import HTTPStatus
from math import dist, fsum

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict

from intracore.aisles import Aisle, AisleNetwork, Lane
from intracore.aisles import Point as MetricPoint
from intracore.domain import Identifier, SiteDefinition
from intracore.mobile_arm_coordination import adjacent_lane
from intracore.navigation_graph import (
    NavEdge,
    NavigationGraph,
    NavNode,
    Point,
    build_navigation_graph,
)
from intracore.pallet_inventory import Pallet, PalletInventory
from intracore.pallet_packing import (
    MAX_ITEMS,
    Deck,
    PackingItem,
    PackingRequest,
    PackingResult,
)
from intracore.pallet_stability import pack_stable
from intracore.product_catalog import Product
from intracore.rack_storage import stock_errors
from intracore.racks import RackBay, RackPattern
from intracore.robotic_picking import Picking
from intracore.serpentine_navigation import SerpentineConfig, SerpentineNavigation
from intracore.site_management import require_site
from intracore.store_orders import StoreOrder


class PrepareOrder(BaseModel):
    model_config = ConfigDict(extra="forbid")

    start: MetricPoint
    finish: MetricPoint | None = None
    serpentine: SerpentineConfig
    pallet: Deck


class OrderStop(BaseModel):
    bay_id: Identifier
    sku: str
    unit_ids: tuple[Identifier, ...]
    point: Point


class OrderPlan(BaseModel):
    order_id: Identifier
    stops: tuple[OrderStop, ...]
    path: tuple[Point, ...]
    distance_m: float
    finish_reachable: bool
    missing: dict[str, int]
    packing: PackingResult


@dataclass(frozen=True)
class Waypoint:
    lane_id: str
    along: float
    point: Point


def project(aisle: Aisle, lane: Lane, point: Point) -> Waypoint:
    bounds = lane.bounds
    cross_x = bounds.min_x_m + (bounds.max_x_m - bounds.min_x_m) / 2
    cross_y = bounds.min_y_m + (bounds.max_y_m - bounds.min_y_m) / 2
    if aisle.definition.horizontal():
        along = min(bounds.max_x_m, max(bounds.min_x_m, point[0]))
        return Waypoint(lane.id, along, (along, cross_y))
    along = min(bounds.max_y_m, max(bounds.min_y_m, point[1]))
    return Waypoint(lane.id, along, (cross_x, along))


def closest_waypoint(network: AisleNetwork, point: Point) -> Waypoint:
    return min(
        (
            project(aisle, lane, point)
            for aisle in network.aisles
            for lane in aisle.lanes
        ),
        key=lambda waypoint: (dist(point, waypoint.point), waypoint.lane_id),
    )


def waypoint_for_bay(network: AisleNetwork, bay: RackBay) -> Waypoint | None:
    center = (bay.x_m + bay.length_m / 2, bay.y_m + bay.width_m / 2)
    return min(
        (
            project(aisle, lane, center)
            for aisle in network.aisles
            if (lane := adjacent_lane(aisle, bay)) is not None
        ),
        key=lambda waypoint: (dist(center, waypoint.point), waypoint.lane_id),
        default=None,
    )


def _distance(path: tuple[NavEdge, ...]) -> float:
    return fsum(edge.length_m for edge in path)


def _with_forward_lane_changes(
    network: AisleNetwork,
    graph: NavigationGraph,
    policy: SerpentineNavigation,
) -> NavigationGraph:
    """Autorise le changement de voie en marche avant dans une même allée interne."""
    by_lane: dict[str, list[NavNode]] = defaultdict(list)
    for node in graph.nodes:
        by_lane[node.lane_id].append(node)

    extra: list[NavEdge] = []
    for aisle in network.aisles:
        direction = policy.directions.get(aisle.definition.id)
        if direction is None:
            continue
        axis = 0 if aisle.definition.horizontal() else 1
        low_nodes = sorted(
            by_lane.get(aisle.lanes[0].id, ()), key=lambda node: node.position[axis]
        )
        high_nodes = sorted(
            by_lane.get(aisle.lanes[1].id, ()), key=lambda node: node.position[axis]
        )
        for src_list, dst_list in ((low_nodes, high_nodes), (high_nodes, low_nodes)):
            for src in src_list:
                for dst in dst_list:
                    if direction * (dst.position[axis] - src.position[axis]) > 0:
                        extra.append(
                            NavEdge(
                                source=src.id,
                                target=dst.id,
                                kind="lane",
                                points=(src.position, dst.position),
                                length_m=dist(src.position, dst.position),
                            )
                        )
    if not extra:
        return graph
    return NavigationGraph(
        site_id=graph.site_id,
        nodes=graph.nodes,
        edges=tuple(
            sorted(
                (*graph.edges, *extra),
                key=lambda edge: (edge.source, edge.target, edge.kind),
            )
        ),
    )


def optimize_order(
    order: StoreOrder,
    inventory: PalletInventory,
    catalog: dict[str, Product],
    bay_patterns: tuple[RackPattern, ...],
    network: AisleNetwork,
    settings: PrepareOrder,
) -> OrderPlan:
    served = Counter(
        record.receipt.sku
        for record in inventory.picks
        if record.receipt.order_id == order.id
    )
    needs = {line.sku: max(0, line.quantity - served[line.sku]) for line in order.lines}
    if sum(needs.values()) > MAX_ITEMS:
        raise ValueError(
            f"Un plan peut prendre en charge {MAX_ITEMS} unités restantes."
        )
    if not network.aisles:
        raise ValueError("Le site nécessite des allées enregistrées.")

    start = closest_waypoint(network, (settings.start.x_m, settings.start.y_m))
    finish = (
        closest_waypoint(network, (settings.finish.x_m, settings.finish.y_m))
        if settings.finish
        else start
    )
    bays = {bay.id: bay for pattern in bay_patterns for bay in pattern.bays}
    points = defaultdict[str, set[float]](set)
    points[start.lane_id].add(start.along)
    points[finish.lane_id].add(finish.along)
    candidates: list[tuple[str, Pallet, Waypoint]] = []
    for pallet in inventory.pallets:
        location = inventory.locations.get(pallet.id)
        if (
            location is None
            or location.level_id != "N0"
            or not needs.get(pallet.sku, 0)
        ):
            continue
        waypoint = waypoint_for_bay(network, bays[location.bay_id])
        if waypoint is not None:
            candidates.append((location.bay_id, pallet, waypoint))
            points[waypoint.lane_id].add(waypoint.along)

    graph = build_navigation_graph(network, points)
    policy = SerpentineNavigation(network, graph, settings.serpentine)
    graph = _with_forward_lane_changes(network, graph, policy)
    nodes = {(node.lane_id, node.position): node.id for node in graph.nodes}
    current = nodes[start.lane_id, start.point]
    paths: list[NavEdge] = []
    visits: list[OrderStop] = []
    items: list[PackingItem] = []

    while candidates:
        reachable = []
        for bay_id, pallet, waypoint in candidates:
            if not needs[pallet.sku]:
                continue
            target = nodes[waypoint.lane_id, waypoint.point]
            route = graph.shortest_route(current, target, policy.allows)
            if route is not None:
                reachable.append(
                    (_distance(route), bay_id, pallet, waypoint, target, route)
                )
        if not reachable:
            break
        _, bay_id, pallet, waypoint, current, route = min(
            reachable, key=lambda match: (match[0], match[1])
        )
        quantity = min(needs[pallet.sku], pallet.quantity)
        needs[pallet.sku] -= quantity
        first = len(items) + 1
        unit_ids = tuple(f"unit-{number}" for number in range(first, first + quantity))
        for unit_id in unit_ids:
            items.append(PackingItem(id=unit_id, product=catalog[pallet.sku]))
        paths.extend(route)
        visits.append(
            OrderStop(
                bay_id=bay_id, sku=pallet.sku, unit_ids=unit_ids, point=waypoint.point
            )
        )
        candidates.remove((bay_id, pallet, waypoint))

    to_finish = (
        graph.shortest_route(
            current, nodes[finish.lane_id, finish.point], policy.allows
        )
        if settings.finish
        else ()
    )
    if to_finish is not None:
        paths.extend(to_finish)
    path = [start.point]
    for edge in paths:
        for point in edge.points:
            if point != path[-1]:
                path.append(point)
    return OrderPlan(
        order_id=order.id,
        stops=tuple(visits),
        path=tuple(path),
        distance_m=_distance(tuple(paths)),
        finish_reachable=to_finish is not None,
        missing={sku: needed for sku, needed in sorted(needs.items()) if needed},
        packing=pack_stable(PackingRequest(pallet=settings.pallet, items=tuple(items))),
    )


def order_plan_router(
    picking: Picking,
    racks: Callable[[SiteDefinition], tuple[RackPattern, ...]],
    aisles: Callable[[SiteDefinition], AisleNetwork],
) -> APIRouter:
    router = APIRouter(prefix="/api/v1/sites/{site_id}/orders/{order_id}/plan")

    @router.post("")
    async def plan(
        site_id: str, order_id: Identifier, request: PrepareOrder
    ) -> OrderPlan:
        site = require_site(picking.store, site_id)
        with stock_errors():
            orders = picking.orders.read(site.id)
            inventory = picking.files.read(site.id)
            catalog = {item.sku: item for item in picking.products.read().products}
            network, patterns = aisles(site), racks(site)
        order = next((order for order in orders.orders if order.id == order_id), None)
        if order is None:
            raise HTTPException(HTTPStatus.NOT_FOUND, "Commande introuvable.")
        try:
            return await asyncio.to_thread(
                optimize_order, order, inventory, catalog, patterns, network, request
            )
        except ValueError as error:
            raise HTTPException(HTTPStatus.CONFLICT, str(error)) from error

    return router
