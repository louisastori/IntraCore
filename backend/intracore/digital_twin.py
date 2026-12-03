"""Rejeu déterministe de préparation d’une commande sur le graphe du site."""

from collections import Counter, defaultdict
from dataclasses import dataclass
from math import ceil, cos, dist, fsum, pi, sin
from typing import Annotated, Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

from intracore.aisles import AisleNetwork, Bounds
from intracore.aisles import Point as MetricPoint
from intracore.arm_kinematics import forward, inverse
from intracore.bidirectional_navigation import route_for_category_five
from intracore.collision_detection import fixed_obstacles
from intracore.domain import Identifier, PositiveQuantity, SiteDefinition, VehiclePose
from intracore.layout import AccessSide, LayoutElement, LayoutKind, SiteLayout
from intracore.maneuvers import (
    TimedPose,
    access_heading,
    along,
    approach_options,
    bay_bounds,
    bearing,
    center,
    clear_poses,
    follows_serpentine,
    footprint_bounds,
    maneuver_commands,
    minimum_radius,
    point,
    reverse_exit_commands,
    timed_poses,
)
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
from intracore.simulation_defaults import (
    PROVISIONAL_KINEMATICS_1B,
    PROVISIONAL_KINEMATICS_5,
)
from intracore.store_orders import StoreOrder
from intracore.vehicle_kinematics import normalize_heading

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
    occupied_dock_bays: tuple[Identifier, ...] = ()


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
    poses: tuple[TimedPose, ...] = ()
    dock_bay_id: Identifier | None = None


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
        for location in edge.points:
            if location != path[-1]:
                path.append(location)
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
        self.obstacles = fixed_obstacles(scenario.layout, scenario.patterns)
        self.building = Bounds.rectangle(
            0, 0, scenario.site.dimensions.length_m, scenario.site.dimensions.width_m
        )
        self.charging_bays = tuple(
            sorted(
                (
                    element
                    for element in scenario.layout.elements
                    if element.kind == LayoutKind.CHARGING_BAY
                ),
                key=lambda element: (element.x_m, element.id),
            )
        )
        self.started_1b = False

    def _charging_bay(self, actor: Vehicle) -> LayoutElement | None:
        if not self.charging_bays:
            return None
        if actor == "5":
            return self.charging_bays[0]
        return (
            self.charging_bays[1]
            if len(self.charging_bays) >= 2
            else self.charging_bays[0]
        )

    def _with_charging_departure(
        self,
        actor: Vehicle,
        destination_path: tuple[Point, ...],
        *,
        allow_direct_target: bool = False,
    ) -> tuple[tuple[Point, ...], tuple[TimedPose, ...]]:
        bay = self._charging_bay(actor)
        if bay is None or not destination_path:
            return destination_path, ()
        bay_center = center(bay)
        vertical_mains = sorted(
            (
                aisle
                for aisle in self.data.aisles.aisles
                if aisle.definition.kind == "main" and not aisle.definition.horizontal()
            ),
            key=lambda aisle: aisle.definition.start.x_m,
        )
        if len(vertical_mains) >= 2:
            low_x = vertical_mains[0].definition.start.x_m
            high_x = vertical_mains[-1].definition.start.x_m
            max_rack_y = max(
                (
                    box.max_y_m
                    for box in self.obstacles.values()
                    if box.min_x_m < high_x and box.max_x_m > low_x
                ),
                default=0.0,
            )
        else:
            max_rack_y = max(
                (box.max_y_m for box in self.obstacles.values()),
                default=0.0,
            )
        corridor_y = round((max_rack_y + bay.y_m) / 2.0, 3)
        axis_x = (
            min(
                (aisle.definition.start.x_m for aisle in vertical_mains),
                key=lambda x: abs(x - destination_path[0][0]),
            )
            if vertical_mains
            else destination_path[0][0]
        )

        speed = (
            self.settings.speed_5_m_s if actor == "5" else self.settings.speed_1b_m_s
        )
        profile = (
            PROVISIONAL_KINEMATICS_5 if actor == "5" else PROVISIONAL_KINEMATICS_1B
        )
        radius = minimum_radius(profile, "unladen")
        if (
            bay.access_side == AccessSide.SOUTH
            and radius != float("inf")
            and bay_center[1] - corridor_y - radius >= 0.0
        ):
            origin = VehiclePose(
                x_m=bay_center[0],
                y_m=bay_center[1],
                heading_rad=access_heading(bay),
            )
            try:
                rev_cmds = reverse_exit_commands(
                    bay_center[1] - corridor_y - radius,
                    1,
                    profile,
                    "unladen",
                    250,
                    speed_m_s=speed,
                )
            except ValueError:
                rev_cmds = ()
            if rev_cmds:
                rev_frames = timed_poses(origin, rev_cmds, profile, 250)
                mid_pose = rev_frames[-1].pose
                mid_pt = point(mid_pose)
                candidates: list[tuple[Point, ...]] = []
                if allow_direct_target:
                    target = destination_path[-1]
                    targets = [target]
                    if actor == "5":
                        containing = next(
                            (
                                aisle
                                for aisle in self.data.aisles.aisles
                                if aisle.definition.kind == "internal"
                                and aisle.definition.horizontal()
                                and aisle.bounds.min_x_m
                                <= target[0]
                                <= aisle.bounds.max_x_m
                                and aisle.bounds.min_y_m
                                <= target[1]
                                <= aisle.bounds.max_y_m
                            ),
                            None,
                        )
                        if containing is not None:
                            centered = (target[0], containing.definition.start.y_m)
                            if dist(centered, target) > 1e-6:
                                targets.append(centered)
                    direct_axes = [axis_x]
                    if actor == "1B" and len(vertical_mains) >= 2:
                        for aisle in vertical_mains:
                            x_val = aisle.definition.start.x_m
                            if x_val not in direct_axes:
                                direct_axes.append(x_val)
                    for goal in targets:
                        for direct_x in direct_axes:
                            candidates.append(
                                (
                                    mid_pt,
                                    (direct_x, corridor_y),
                                    (direct_x, goal[1]),
                                    goal,
                                )
                            )
                candidates.append((mid_pt, (axis_x, corridor_y), *destination_path))
                for route in candidates:
                    try:
                        fwd_cmds = maneuver_commands(
                            mid_pose,
                            route,
                            profile,
                            "unladen",
                            250,
                            speed_m_s=speed,
                        )
                    except ValueError:
                        continue
                    combined = timed_poses(origin, (*rev_cmds, *fwd_cmds), profile, 250)
                    if not clear_poses(
                        combined, profile, self.building, self.obstacles
                    ):
                        continue
                    if actor == "1B" and not follows_serpentine(
                        combined,
                        self.data.aisles,
                        self.settings.serpentine.order,
                        self.settings.serpentine.first_forward,
                    ):
                        continue
                    return tuple(point(frame.pose) for frame in combined), combined

        prefix = (
            bay_center,
            (bay_center[0], corridor_y),
            (axis_x, corridor_y),
            (axis_x, destination_path[0][1]),
        )
        merged: list[Point] = []
        for location in (*prefix, *destination_path):
            if not merged or dist(merged[-1], location) > 1e-6:
                merged.append(location)
        return tuple(merged), ()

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
        poses: tuple[TimedPose, ...] = (),
        dock_bay_id: str | None = None,
    ) -> None:
        speed = (
            self.settings.speed_5_m_s if actor == "5" else self.settings.speed_1b_m_s
        )
        if not poses and len(path) >= 3 and actor is not None:
            angle = bearing(path[0], path[1])
            origin = VehiclePose(x_m=path[0][0], y_m=path[0][1], heading_rad=angle)
            profile = (
                PROVISIONAL_KINEMATICS_5 if actor == "5" else PROVISIONAL_KINEMATICS_1B
            )
            try:
                commands = maneuver_commands(
                    origin, path, profile, "laden", 250, speed_m_s=speed
                )
            except ValueError:
                commands = ()
            if any(command.steering_rad for command in commands):
                candidate = timed_poses(origin, commands, profile, 250)
                if clear_poses(candidate, profile, self.building, self.obstacles) and (
                    actor == "5"
                    or follows_serpentine(
                        candidate,
                        self.data.aisles,
                        self.settings.serpentine.order,
                        self.settings.serpentine.first_forward,
                    )
                ):
                    poses = candidate
        if poses:
            path = tuple(point(frame.pose) for frame in poses)
        travel = poses[-1].elapsed_ms if poses else ceil(1000 * _distance(path) / speed)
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
                poses=poses,
                dock_bay_id=dock_bay_id,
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
            route = (*approach, *delivery[1:])
            poses: tuple[TimedPose, ...] = ()
            if self.five is None and self.charging_bays:
                route, poses = self._with_charging_departure(
                    "5",
                    route,
                    allow_direct_target=dock.point[1] <= receiving.point[1],
                )
            self.event(
                "storage",
                route,
                self.settings.handling_ms,
                actor="5",
                sku=pallet.sku,
                filled=location,
                poses=poses,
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
            route = (*to_pickup, *to_target[1:])
            poses: tuple[TimedPose, ...] = ()
            if self.five is None and self.charging_bays:
                route, poses = self._with_charging_departure("5", route)
            self.event(
                "replenishment",
                route,
                self.settings.handling_ms,
                actor="5",
                sku=choice.sku,
                filled=choice.target,
                vacated=choice.source,
                poses=poses,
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
            approach_poses: tuple[TimedPose, ...] = ()
            if not self.started_1b and self.charging_bays:
                self.started_1b = True
                approach, approach_poses = self._with_charging_departure(
                    "1B",
                    approach,
                    allow_direct_target=True,
                )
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
                    poses=approach_poses if index == 1 else (),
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
        bays = tuple(
            sorted(
                (
                    zone
                    for zone in self.data.layout.elements
                    if zone.kind == LayoutKind.DOCK_BAY
                    and zone.parent_id == self.settings.dispatch_zone
                ),
                key=lambda zone: zone.id,
            )
        )
        if bays:
            self.dispatch_maneuver(wrapping, bays)
            return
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

    def dispatch_maneuver(
        self, wrapping: Waypoint, bays: tuple[LayoutElement, ...]
    ) -> None:
        deck = self.settings.pallet
        offset_x = self.settings.deck_origin.x_m + deck.length_m / 2
        offset_y = self.settings.deck_origin.y_m + deck.width_m / 2
        base = PROVISIONAL_KINEMATICS_1B
        geo = base.geometry
        profile = base.model_copy(
            update={
                "geometry": geo.model_copy(
                    update={
                        "front_overhang_m": max(
                            geo.front_overhang_m, offset_x + deck.length_m / 2
                        ),
                        "rear_overhang_m": max(
                            geo.rear_overhang_m,
                            -offset_x + deck.length_m / 2 - geo.wheelbase_m,
                        ),
                        "width_m": max(geo.width_m, 2 * abs(offset_y) + deck.width_m),
                    }
                )
            }
        )
        wrapped = self.events[-1]
        wrapping_point = wrapping.point
        incoming = next(
            (p for p in reversed(wrapped.path) if dist(p, wrapping_point) > 1e-6), None
        )
        # Pour un filmage sans trajet, reprendre le dernier trajet du même chariot.
        if incoming is None:
            incoming = next(
                (
                    p
                    for event in reversed(self.events[:-1])
                    if event.actor == "1B"
                    for p in reversed(event.path)
                    if dist(p, wrapping_point) > 1e-6
                ),
                None,
            )
        occupied = set(self.settings.occupied_dock_bays)
        obstacles = self.obstacles | {
            f"quai:{bay.id}": bay_bounds(bay) for bay in bays if bay.id in occupied
        }
        for bay in bays:
            if bay.id in occupied:
                continue
            heading = normalize_heading(access_heading(bay) + pi)
            pallet_center = center(bay)
            service = along(
                along(pallet_center, heading, -offset_x), heading + pi / 2, -offset_y
            )
            pose = VehiclePose(x_m=service[0], y_m=service[1], heading_rad=heading)
            if not bay_bounds(bay).contains(footprint_bounds(profile, pose)):
                continue
            half_depth = (
                bay.length_m
                if bay.access_side in (AccessSide.WEST, AccessSide.EAST)
                else bay.width_m
            ) / 2
            reverse_m = (
                half_depth + geo.wheelbase_m + geo.rear_overhang_m + abs(offset_x) + 0.1
            )
            staging = along(service, heading, reverse_m)
            current_heading = (
                bearing(incoming, wrapping_point) if incoming is not None else heading
            )
            origin = VehiclePose(
                x_m=wrapping_point[0],
                y_m=wrapping_point[1],
                heading_rad=current_heading,
            )
            for path in approach_options(
                origin, staging, heading, minimum_radius(profile, "laden")
            ):
                try:
                    commands = maneuver_commands(
                        origin,
                        path,
                        profile,
                        "laden",
                        250,
                        reverse_m=reverse_m,
                        speed_m_s=self.settings.speed_1b_m_s,
                    )
                except ValueError:
                    continue
                poses = timed_poses(origin, commands, profile, 250)
                if not clear_poses(
                    poses, profile, self.building, obstacles
                ) or not follows_serpentine(
                    poses,
                    self.data.aisles,
                    self.settings.serpentine.order,
                    self.settings.serpentine.first_forward,
                ):
                    continue
                if dist(point(poses[-1].pose), service) > 1e-6:
                    continue
                self.event(
                    "dispatch",
                    path,
                    self.settings.handling_ms,
                    actor="1B",
                    poses=poses,
                    dock_bay_id=bay.id,
                )
                return
        raise _Blocked(
            "dispatch",
            "Aucun emplacement de quai libre et accessible en marche arrière.",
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
