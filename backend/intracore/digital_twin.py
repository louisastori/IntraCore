"""Rejeu déterministe de préparation d’une commande sur le graphe du site."""

from collections import Counter, defaultdict
from dataclasses import dataclass
from math import ceil, cos, dist, fsum, pi, sin
from typing import Annotated, Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

from intracore.aisles import AisleNetwork
from intracore.aisles import Point as MetricPoint
from intracore.arm_kinematics import forward, inverse
from intracore.bidirectional_navigation import route_for_category_five
from intracore.domain import Identifier, PositiveQuantity, SiteDefinition, VehiclePose
from intracore.layout import LayoutElement, LayoutKind, SiteLayout
from intracore.mobile_arm_coordination import pick_source
from intracore.navigation_graph import NavEdge, Point, build_navigation_graph
from intracore.order_route_optimization import (
    PrepareOrder,
    Waypoint,
    closest_waypoint,
    optimize_order,
    waypoint_for_bay,
)
from intracore.pallet_inventory import Pallet, PalletInventory, RackLocation
from intracore.pallet_packing import MAX_ITEMS, Deck, PackingResult
from intracore.product_catalog import PositiveMeasure, Product
from intracore.rack_storage import rack_slots
from intracore.racks import RackBay, RackPattern
from intracore.replenishment import plan_replenishment
from intracore.robotic_arm import ArmModel, ArmSegment, Point3
from intracore.serpentine_navigation import SerpentineConfig, SerpentineNavigation
from intracore.store_orders import StoreOrder

type Phase = Literal[
    "receiving", "storage", "replenishment", "picking", "wrapping", "dispatch"
]
type Vehicle = Literal["1B", "5"]


class ReceivingAssignment(BaseModel):
    model_config = ConfigDict(extra="forbid")

    pallet_id: Identifier
    reserve: RackLocation


class TwinParameters(BaseModel):
    model_config = ConfigDict(extra="forbid")

    arrivals: Annotated[
        tuple[ReceivingAssignment, ...], Field(max_length=MAX_ITEMS)
    ] = ()
    receiving_zone: Identifier
    wrapping_zone: Identifier
    dispatch_zone: Identifier
    start_1b: MetricPoint
    serpentine: SerpentineConfig
    pallet: Deck
    deck_origin: Point3
    arm: ArmModel
    speed_1b_m_s: PositiveMeasure
    speed_5_m_s: PositiveMeasure
    handling_ms: PositiveQuantity
    pick_ms: PositiveQuantity
    wrap_ms: PositiveQuantity


@dataclass(frozen=True)
class TwinScenario:
    site: SiteDefinition
    layout: SiteLayout
    patterns: tuple[RackPattern, ...]
    aisles: AisleNetwork
    inventory: PalletInventory
    products: dict[str, Product]
    order: StoreOrder


class TwinEvent(BaseModel):
    phase: Phase
    start_ms: int
    end_ms: int
    travel_ms: int
    path: tuple[Point, ...]
    actor: Vehicle | None = None
    sku: str | None = None
    filled: RackLocation | None = None
    vacated: RackLocation | None = None
    arm: tuple[ArmSegment, ...] = ()


class TwinBlock(BaseModel):
    phase: Phase
    message: str


class TwinStats(BaseModel):
    elapsed_ms: int
    distance_1b_m: float
    distance_5_m: float
    received_pallets: int
    stored_pallets: int
    replenished_pallets: int
    picked_units: int
    wrapped_pallets: int
    dispatched_orders: int


class TwinReplay(BaseModel):
    site: SiteDefinition
    order: StoreOrder
    layout: SiteLayout
    aisles: AisleNetwork
    racks: tuple[RackBay, ...]
    initially_occupied: tuple[RackLocation, ...]
    events: tuple[TwinEvent, ...]
    blocked: TwinBlock | None
    packing: PackingResult | None
    stats: TwinStats


class _Blocked(Exception):
    def __init__(self, phase: Phase, message: str) -> None:
        self.problem = TwinBlock(phase=phase, message=message)
        super().__init__(message)


def _center(zone: LayoutElement) -> Point:
    return zone.x_m + zone.length_m / 2, zone.y_m + zone.width_m / 2


def _distance(path: tuple[Point, ...]) -> float:
    return fsum(
        dist(first, second) for first, second in zip(path, path[1:], strict=False)
    )


def _edge_points(start: Point, edges: tuple[NavEdge, ...]) -> tuple[Point, ...]:
    path = [start]
    for edge in edges:
        for point in edge.points:
            if point != path[-1]:
                path.append(point)
    return tuple(path)


class _Run:
    def __init__(self, scenario: TwinScenario, settings: TwinParameters) -> None:
        self.data = scenario
        self.settings = settings
        self.inventory = scenario.inventory
        self.bays = {
            bay.id: bay for pattern in scenario.patterns for bay in pattern.bays
        }
        self.slots = rack_slots(scenario.site, scenario.patterns)
        self.events: list[TwinEvent] = []
        self.elapsed = 0
        self.five: Waypoint | None = None
        self.packing: PackingResult | None = None

    def zone(self, zone_id: str, kind: LayoutKind, phase: Phase) -> Point:
        zone = next(
            (
                element
                for element in self.data.layout.elements
                if element.id == zone_id and element.kind == kind
            ),
            None,
        )
        if zone is None:
            raise _Blocked(phase, f"Zone {zone_id} introuvable ou de type incorrect.")
        return _center(zone)

    def event(
        self,
        phase: Phase,
        path: tuple[Point, ...],
        duration: int,
        *,
        actor: Vehicle | None = None,
        sku: str | None = None,
        filled: RackLocation | None = None,
        vacated: RackLocation | None = None,
        arm: tuple[ArmSegment, ...] = (),
    ) -> None:
        speed = (
            self.settings.speed_5_m_s if actor == "5" else self.settings.speed_1b_m_s
        )
        travel = ceil(1000 * _distance(path) / speed)
        end = self.elapsed + travel + duration
        self.events.append(
            TwinEvent(
                phase=phase,
                start_ms=self.elapsed,
                end_ms=end,
                travel_ms=travel,
                path=path,
                actor=actor,
                sku=sku,
                filled=filled,
                vacated=vacated,
                arm=arm,
            )
        )
        self.elapsed = end

    def travel(
        self, start: Waypoint, end: Waypoint, phase: Phase, *, forklift: bool
    ) -> tuple[Point, ...]:
        stops = defaultdict[str, set[float]](set)
        stops[start.lane_id].add(start.along)
        stops[end.lane_id].add(end.along)
        graph = build_navigation_graph(self.data.aisles, stops)
        ids = {(node.lane_id, node.position): node.id for node in graph.nodes}
        origin, goal = ids[start.lane_id, start.point], ids[end.lane_id, end.point]
        if forklift:
            handling = route_for_category_five(graph, origin, (goal,))
            edges = handling.edges if handling is not None else None
        else:
            policy = SerpentineNavigation(
                self.data.aisles, graph, self.settings.serpentine
            )
            edges = graph.shortest_route(origin, goal, policy.allows)
        if edges is None:
            raise _Blocked(phase, "Une voie nécessaire à la commande est inaccessible.")
        return _edge_points(start.point, edges)

    def dock(self, bay_id: str, phase: Phase) -> Waypoint:
        bay = self.bays.get(bay_id)
        waypoint = waypoint_for_bay(self.data.aisles, bay) if bay is not None else None
        if waypoint is None:
            raise _Blocked(phase, f"Aucun accès de manutention pour {bay_id}.")
        return waypoint

    def receive_and_store(self, receiving: Waypoint) -> None:
        pallet_by_id = {pallet.id: pallet for pallet in self.inventory.pallets}
        pending: dict[str, Pallet] = {}
        for arrival in self.settings.arrivals:
            pallet = pallet_by_id.get(arrival.pallet_id)
            if (
                pallet is None
                or pallet.quantity == 0
                or pallet.id in pending
                or pallet.id in self.inventory.locations
            ):
                raise _Blocked(
                    "receiving",
                    f"Palette {arrival.pallet_id} indisponible en réception.",
                )
            pending[pallet.id] = pallet
            self.event(
                "receiving",
                (receiving.point,),
                self.settings.handling_ms,
                sku=pallet.sku,
            )
        locations = self.inventory.locations.copy()
        for arrival in self.settings.arrivals:
            pallet = pending[arrival.pallet_id]
            location = arrival.reserve
            space = self.slots.get(location)
            if (
                space is None
                or space.level.role != "reserve"
                or location in locations.values()
                or not space.fits(pallet)
                or self.inventory.assignments.get(location.bay_id) != pallet.sku
            ):
                raise _Blocked(
                    "storage", f"Emplacement de réserve incompatible pour {pallet.id}."
                )
            dock = self.dock(location.bay_id, "storage")
            approach = self.travel(
                self.five or receiving, receiving, "storage", forklift=True
            )
            delivery = self.travel(receiving, dock, "storage", forklift=True)
            self.event(
                "storage",
                (*approach, *delivery[1:]),
                self.settings.handling_ms,
                actor="5",
                sku=pallet.sku,
                filled=location,
            )
            locations[pallet.id] = location
            self.five = dock
        self.inventory = self.inventory.model_copy(update={"locations": locations})

    def replenish(self, receiving: Waypoint) -> None:
        prior = Counter(
            entry.receipt.sku
            for entry in self.inventory.picks
            if entry.receipt.order_id == self.data.order.id
        )
        needs = {
            line.sku: line.quantity - prior[line.sku] for line in self.data.order.lines
        }
        supplies: Counter[str] = Counter()
        for pallet in self.inventory.pallets:
            location = self.inventory.locations.get(pallet.id)
            if location is not None and location.level_id == "N0":
                supplies[pallet.sku] += pallet.quantity
        pallets = {pallet.id: pallet for pallet in self.inventory.pallets}
        while True:
            choices = plan_replenishment(self.inventory, self.slots)
            choice = next(
                (
                    request
                    for request in choices
                    if request.pallet_id is not None
                    and request.source is not None
                    and supplies[request.sku] < needs.get(request.sku, 0)
                ),
                None,
            )
            if choice is None or choice.source is None or choice.pallet_id is None:
                return
            pickup = self.dock(choice.source.bay_id, "replenishment")
            delivery = self.dock(choice.target.bay_id, "replenishment")
            to_pickup = self.travel(
                self.five or receiving, pickup, "replenishment", forklift=True
            )
            to_target = self.travel(pickup, delivery, "replenishment", forklift=True)
            self.event(
                "replenishment",
                (*to_pickup, *to_target[1:]),
                self.settings.handling_ms,
                actor="5",
                sku=choice.sku,
                filled=choice.target,
                vacated=choice.source,
            )
            self.five = delivery
            locations = {**self.inventory.locations, choice.pallet_id: choice.target}
            self.inventory = self.inventory.model_copy(update={"locations": locations})
            supplies[choice.sku] += pallets[choice.pallet_id].quantity

    def heading(self, dock: Waypoint) -> float:
        aisle = next(
            aisle
            for aisle in self.data.aisles.aisles
            if dock.lane_id in {lane.id for lane in aisle.lanes}
        )
        rank = self.settings.serpentine.order.index(aisle.definition.id)
        positive = self.settings.serpentine.first_forward == (rank % 2 == 0)
        if aisle.definition.horizontal():
            return 0.0 if positive else pi
        return pi / 2 if positive else -pi / 2

    def prepare(self, wrapping: Waypoint) -> tuple[Point, ...]:
        plan = optimize_order(
            self.data.order,
            self.inventory,
            self.data.products,
            self.data.patterns,
            self.data.aisles,
            PrepareOrder(
                start=self.settings.start_1b,
                finish=MetricPoint(x_m=wrapping.point[0], y_m=wrapping.point[1]),
                serpentine=self.settings.serpentine,
                pallet=self.settings.pallet,
            ),
        )
        self.packing = plan.packing
        if plan.missing:
            shortages = ", ".join(
                f"{sku} × {count}" for sku, count in plan.missing.items()
            )
            raise _Blocked(
                "picking", f"Unités indisponibles au N0 ou inaccessibles · {shortages}."
            )
        if plan.packing.unplaced:
            raise _Blocked(
                "picking", "La palette ne peut pas recevoir toutes les unités."
            )
        if not plan.finish_reachable:
            raise _Blocked("wrapping", "La station de filmage est inaccessible au 1B.")
        products = self.data.products
        placed = {
            placement.item.id: placement.box for placement in plan.packing.placements
        }
        occupied = {
            location: pallet
            for pallet in self.inventory.pallets
            if (location := self.inventory.locations.get(pallet.id)) is not None
        }
        path_index = 0
        for visit in plan.stops:
            bay = self.bays[visit.bay_id]
            target = RackLocation(bay_id=bay.id, level_id="N0")
            pallet = occupied[target]
            dock = self.dock(bay.id, "picking")
            heading = self.heading(dock)
            pose = VehiclePose(
                x_m=dock.point[0], y_m=dock.point[1], heading_rad=heading
            )
            dx = bay.x_m + bay.length_m / 2 - pose.x_m
            dy = bay.y_m + bay.width_m / 2 - pose.y_m
            side: Literal["left", "right"] = (
                "left" if -dx * sin(heading) + dy * cos(heading) > 0 else "right"
            )
            try:
                source = pick_source(pose, self.data.aisles, bay, pallet, side)
            except HTTPException as error:
                raise _Blocked("picking", str(error.detail)) from error
            take = inverse(self.settings.arm, source)
            if not take or products[visit.sku].mass_kg > self.settings.arm.payload_kg:
                raise _Blocked(
                    "picking", f"Prise ou charge hors des limites pour {visit.sku}."
                )
            arrived = plan.path.index(visit.point, path_index)
            approach = plan.path[path_index : arrived + 1]
            for index, unit in enumerate(visit.unit_ids, start=1):
                box = placed[unit]
                origin = self.settings.deck_origin
                destination = Point3(
                    x_m=origin.x_m + box.x_m + box.length_m / 2,
                    y_m=origin.y_m + box.y_m + box.width_m / 2,
                    z_m=origin.z_m + box.max_z,
                )
                place = inverse(self.settings.arm, destination, take[0])
                if not place:
                    raise _Blocked("picking", f"Dépôt hors de portée pour {visit.sku}.")
                self.event(
                    "picking",
                    approach if index == 1 else (dock.point,),
                    self.settings.pick_ms,
                    actor="1B",
                    sku=visit.sku,
                    vacated=target if index == pallet.quantity else None,
                    arm=forward(self.settings.arm, place[0]).segments,
                )
            path_index = arrived
        return plan.path[path_index:]

    def execute(self) -> None:
        if any(
            record.receipt.order_id == self.data.order.id
            for record in self.inventory.picks
        ):
            raise _Blocked(
                "picking", "La préparation de cette commande a déjà commencé."
            )
        if not self.data.aisles.aisles:
            raise _Blocked("receiving", "Le site ne contient aucune allée enregistrée.")
        receiving = closest_waypoint(
            self.data.aisles,
            self.zone(self.settings.receiving_zone, LayoutKind.RECEIVING, "receiving"),
        )
        self.receive_and_store(receiving)
        self.replenish(receiving)
        wrapping = closest_waypoint(
            self.data.aisles,
            self.zone(self.settings.wrapping_zone, LayoutKind.WRAPPING, "wrapping"),
        )
        approach = self.prepare(wrapping)
        self.event("wrapping", approach, self.settings.wrap_ms, actor="1B")
        dispatch = closest_waypoint(
            self.data.aisles,
            self.zone(self.settings.dispatch_zone, LayoutKind.DISPATCH, "dispatch"),
        )
        self.event(
            "dispatch",
            self.travel(wrapping, dispatch, "dispatch", forklift=False),
            self.settings.handling_ms,
            actor="1B",
        )


def run_twin(scenario: TwinScenario, settings: TwinParameters) -> TwinReplay:
    run = _Run(scenario, settings)
    blocked = None
    try:
        run.execute()
    except _Blocked as error:
        blocked = error.problem
    counts = Counter(event.phase for event in run.events)
    return TwinReplay(
        site=scenario.site,
        order=scenario.order,
        layout=scenario.layout,
        aisles=scenario.aisles,
        racks=tuple(run.bays.values()),
        initially_occupied=tuple(scenario.inventory.locations.values()),
        events=tuple(run.events),
        blocked=blocked,
        packing=run.packing,
        stats=TwinStats(
            elapsed_ms=run.elapsed,
            distance_1b_m=fsum(
                _distance(event.path) for event in run.events if event.actor == "1B"
            ),
            distance_5_m=fsum(
                _distance(event.path) for event in run.events if event.actor == "5"
            ),
            received_pallets=counts["receiving"],
            stored_pallets=counts["storage"],
            replenished_pallets=counts["replenishment"],
            picked_units=counts["picking"],
            wrapped_pallets=counts["wrapping"],
            dispatched_orders=counts["dispatch"],
        ),
    )
