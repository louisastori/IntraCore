"""Affectation et charge des places de fin de journée, limitée à une session."""

from collections import defaultdict, deque
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from math import dist, pi
from typing import Literal

from pydantic import BaseModel

from intracore.aisles import AisleNetwork, Bounds
from intracore.domain import SiteDefinition, VehicleCategory, VehiclePose, VehicleState
from intracore.layout import AccessSide, LayoutElement, LayoutKind, SiteLayout
from intracore.maneuvers import (
    TimedPose,
    access_heading,
    along,
    approach_options,
    bay_bounds,
    center,
    clear_poses,
    footprint_bounds,
    maneuver_commands,
    minimum_radius,
    point,
    timed_poses,
)
from intracore.navigation_graph import NavEdge, build_navigation_graph
from intracore.order_route_optimization import closest_waypoint
from intracore.serpentine_patrol import (
    serpentine_directions,
    serpentine_rows,
    violates_serpentine,
)
from intracore.simulation_clock import SimulationFrame
from intracore.vehicle_kinematics import (
    MotionCommand,
    Point,
    VehicleKinematics,
    normalize_heading,
)

DEFAULT_CHARGE_DURATION_MS = 6_000


class Destination(BaseModel):
    vehicle_id: str
    target_id: str | None = None
    target: Point | None = None
    points: tuple[Point, ...] = ()
    state: Literal[
        "charging_route",
        "charging",
        "charged",
        "waiting",
        "unreachable",
        "leaving",
        "parked",
    ]
    charge_percent: int | None = None
    message: str | None = None


@dataclass(slots=True)
class _Assignment:
    bay: LayoutElement
    commands: deque[MotionCommand]
    frames: deque[TimedPose]
    since_ms: int | None = None
    leaving: bool = False


class ChargingRun:
    def __init__(
        self,
        site: SiteDefinition,
        layout: SiteLayout,
        network: AisleNetwork,
        profiles: Mapping[str, VehicleKinematics],
        obstacles: Mapping[str, Bounds],
        *,
        step_ms: int,
        charge_duration_ms: int,
    ) -> None:
        self.bays = tuple(
            sorted(
                (
                    zone
                    for zone in layout.elements
                    if zone.kind == LayoutKind.CHARGING_BAY
                ),
                key=lambda zone: zone.id,
            )
        )
        self.building = Bounds.rectangle(
            0, 0, site.dimensions.length_m, site.dimensions.width_m
        )
        self.network = network
        self.profiles = profiles
        self.obstacles = obstacles
        self.step_ms = step_ms
        self.charge_duration_ms = charge_duration_ms
        self.assigned: dict[str, _Assignment] = {}
        self.unassigned: dict[str, Destination] = {}
        self.departed: set[str] = set()

    def _plan(self, vehicle: VehicleState, bay: LayoutElement) -> _Assignment | None:
        profile = self.profiles[vehicle.id]
        target = center(bay)
        heading = access_heading(bay)
        goal = VehiclePose(x_m=target[0], y_m=target[1], heading_rad=heading)
        if not bay_bounds(bay).contains(footprint_bounds(profile, goal)):
            return None
        radius = minimum_radius(profile, "unladen")
        route = self._graph_route(vehicle, target)
        options: list[tuple[Point, ...]] = [route] if route else []
        options.extend(approach_options(vehicle.pose, target, heading, radius))
        options.extend(self._corridor_options(vehicle.pose, bay, target, radius))
        for points in options:
            try:
                commands = maneuver_commands(
                    vehicle.pose, points, profile, "unladen", self.step_ms
                )
            except ValueError:
                continue
            frames = timed_poses(vehicle.pose, commands, profile, self.step_ms)
            final = frames[-1].pose
            if dist(point(final), target) > 1e-6 or not bay_bounds(bay).contains(
                footprint_bounds(profile, final)
            ):
                continue
            if abs(normalize_heading(final.heading_rad - heading)) > 1e-6:
                continue
            if vehicle.category == VehicleCategory.CATEGORY_1B and violates_serpentine(
                tuple(frame.pose for frame in frames), self.network
            ):
                continue
            if clear_poses(frames, profile, self.building, self.obstacles):
                return _Assignment(bay, deque(commands), deque(frames))
        return None

    def _corridor_options(
        self,
        pose: VehiclePose,
        bay: LayoutElement,
        target: Point,
        radius: float,
    ) -> Iterator[tuple[Point, ...]]:
        """Propose des itinéraires orthogonaux par les axes principaux et le couloir supérieur."""
        if bay.access_side != AccessSide.SOUTH or radius == float("inf"):
            return
        vertical_mains = sorted(
            (
                aisle
                for aisle in self.network.aisles
                if aisle.definition.kind == "main" and not aisle.definition.horizontal()
            ),
            key=lambda aisle: aisle.definition.start.x_m,
        )
        if len(vertical_mains) < 2:
            return
        low_x = vertical_mains[0].definition.start.x_m
        high_x = vertical_mains[-1].definition.start.x_m
        rack_ys = [
            bounds.max_y_m
            for bounds in self.obstacles.values()
            if bounds.min_x_m < high_x and bounds.max_x_m > low_x
        ]
        top_ref = max(rack_ys, default=0.0)
        corridor_ys = tuple(
            dict.fromkeys(
                round(y, 3)
                for y in (
                    bay.y_m - 0.5,
                    bay.y_m - 1.5,
                    target[1] - 2.0 * radius,
                    target[1] - 1.5 * radius,
                    top_ref + 1.2,
                    top_ref + 2.0,
                    top_ref + 3.0,
                    (top_ref + bay.y_m) / 2.0,
                )
                if top_ref + 0.45 < y < target[1] - radius - 0.05
            )
        )
        start = point(pose)
        heading = pose.heading_rad
        if abs(normalize_heading(heading - pi)) < 1e-3:
            for offset in (0.0, -1.6, -2.0, -0.8, -1.2, -0.4, -2.4, 0.4):
                exit_x = low_x + offset
                if exit_x < 1.2 or start[0] - exit_x < radius + 0.05:
                    continue
                exit_pt = along(start, heading, start[0] - exit_x)
                for cy in corridor_ys:
                    yield (start, exit_pt, (exit_pt[0], cy), (target[0], cy), target)
        elif abs(normalize_heading(heading)) < 1e-3:
            for offset in (0.0, 1.6, 2.0, 0.8, 1.2, 0.4, 2.4, -0.4):
                exit_x = high_x + offset
                if (
                    exit_x > self.building.max_x_m - 1.2
                    or exit_x - start[0] < radius + 0.05
                ):
                    continue
                exit_pt = along(start, heading, exit_x - start[0])
                for cy in corridor_ys:
                    yield (start, exit_pt, (exit_pt[0], cy), (target[0], cy), target)
        elif abs(normalize_heading(heading - pi / 2)) < 1e-3:
            for cy in corridor_ys:
                if cy - start[1] >= radius + 0.05:
                    turn_pt = along(start, heading, cy - start[1])
                    yield (start, turn_pt, (target[0], turn_pt[1]), target)
        elif abs(normalize_heading(heading + pi / 2)) < 1e-3:
            rows = serpentine_rows(self.network)
            if rows and rows[0][0].definition.horizontal():
                first_y = rows[0][0].definition.start.y_m
                if start[1] - first_y >= radius + 0.05:
                    low_pt = along(start, heading, start[1] - first_y)
                    for cy in corridor_ys:
                        yield (
                            start,
                            low_pt,
                            (high_x, low_pt[1]),
                            (high_x, cy),
                            (target[0], cy),
                            target,
                        )

    def _graph_route(self, vehicle: VehicleState, target: Point) -> tuple[Point, ...]:
        if not self.network.aisles:
            return ()
        start = closest_waypoint(self.network, point(vehicle.pose))
        end = closest_waypoint(self.network, target)
        stops: defaultdict[str, set[float]] = defaultdict(set)
        stops[start.lane_id].add(start.along)
        stops[end.lane_id].add(end.along)
        graph = build_navigation_graph(self.network, stops)
        nodes = {(node.lane_id, node.position): node.id for node in graph.nodes}
        policy = None
        directions = serpentine_directions(self.network)
        if directions and vehicle.category == VehicleCategory.CATEGORY_1B:
            by_id = {node.id: node for node in graph.nodes}
            aisle_axis = {
                aisle.definition.id: 0 if aisle.definition.horizontal() else 1
                for aisle in self.network.aisles
            }

            def _serpentine_allows(edge: NavEdge) -> bool:
                source, dest = by_id[edge.source], by_id[edge.target]
                direction = directions.get(source.aisle_id)
                if edge.kind != "lane" or direction is None:
                    return True
                axis = aisle_axis[source.aisle_id]
                return direction * (dest.position[axis] - source.position[axis]) > 0

            policy = _serpentine_allows
        edges = graph.shortest_route(
            nodes[(start.lane_id, start.point)], nodes[(end.lane_id, end.point)], policy
        )
        if edges is None:
            return ()
        return (
            point(vehicle.pose),
            start.point,
            *(p for edge in edges for p in edge.points),
            end.point,
            target,
        )

    def assign(self, vehicles: Sequence[VehicleState]) -> None:
        occupied = {value.bay.id for value in self.assigned.values()}
        self.unassigned.clear()
        for vehicle in sorted(vehicles, key=lambda item: item.id):
            if vehicle.id in self.assigned or vehicle.id in self.departed:
                continue
            free = [bay for bay in self.bays if bay.id not in occupied]
            for bay in sorted(
                free, key=lambda bay: (dist(point(vehicle.pose), center(bay)), bay.id)
            ):
                plan = self._plan(vehicle, bay)
                if plan is not None:
                    self.assigned[vehicle.id] = plan
                    occupied.add(bay.id)
                    break
            if vehicle.id not in self.assigned:
                waiting = bool(self.bays) and not free
                self.unassigned[vehicle.id] = Destination(
                    vehicle_id=vehicle.id,
                    state="waiting" if waiting else "unreachable",
                    message="Toutes les places sont réservées ou occupées."
                    if waiting
                    else "Aucune place de recharge accessible.",
                )

    def commands(self) -> dict[str, MotionCommand]:
        return {
            vehicle: assignment.commands[0]
            for vehicle, assignment in self.assigned.items()
            if assignment.commands
        }

    def update(self, frame: SimulationFrame, accepted: set[str]) -> None:
        released = []
        for identifier, item in self.assigned.items():
            if item.commands and (
                identifier in accepted or item.commands[0].speed_m_s == 0
            ):
                item.commands.popleft()
                item.frames.popleft()
            if not item.commands and item.leaving:
                released.append(identifier)
            elif not item.commands and item.since_ms is None:
                item.since_ms = frame.elapsed_ms
        for identifier in released:
            del self.assigned[identifier]
            self.departed.add(identifier)
        if released:
            self.assign(frame.snapshot.vehicles)

    def release(self, vehicle: VehicleState, elapsed_ms: int) -> bool:
        assignment = self.assigned.get(vehicle.id)
        if (
            assignment is None
            or assignment.since_ms is None
            or elapsed_ms - assignment.since_ms < self.charge_duration_ms
            or assignment.leaving
        ):
            return False
        bay = assignment.bay
        profile = self.profiles[vehicle.id]
        exit_distance = (
            (bay.length_m if bay.access_side in ("west", "east") else bay.width_m) / 2
            + profile.geometry.wheelbase_m
            + profile.geometry.front_overhang_m
            + 0.1
        )
        commands = maneuver_commands(
            vehicle.pose,
            (point(vehicle.pose),),
            profile,
            "unladen",
            self.step_ms,
            reverse_m=exit_distance,
        )
        frames = timed_poses(vehicle.pose, commands, profile, self.step_ms)
        if not clear_poses(frames, profile, self.building, self.obstacles):
            return False
        assignment.commands = deque(commands)
        assignment.frames = deque(frames)
        assignment.leaving = True
        return True

    def destinations(self, elapsed_ms: int) -> tuple[Destination, ...]:
        targets = list(self.unassigned.values())
        for identifier, item in self.assigned.items():
            percent = (
                None
                if item.since_ms is None
                else min(
                    100, (elapsed_ms - item.since_ms) * 100 // self.charge_duration_ms
                )
            )
            state: Literal["charging_route", "charging", "charged", "leaving"] = (
                "charging_route"
            )
            if item.leaving:
                state = "leaving"
            elif percent is not None:
                state = "charged" if percent == 100 else "charging"
            targets.append(
                Destination(
                    vehicle_id=identifier,
                    target_id=item.bay.id,
                    target=point(item.frames[-1].pose),
                    points=tuple(point(frame.pose) for frame in item.frames),
                    state=state,
                    charge_percent=percent,
                )
            )
        targets.extend(
            Destination(vehicle_id=identifier, state="parked")
            for identifier in sorted(self.departed)
        )
        return tuple(sorted(targets, key=lambda target: target.vehicle_id))
