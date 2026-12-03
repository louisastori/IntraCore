"""Règles de circulation en serpentin et patrouille avant pour les chariots 1B."""

from __future__ import annotations

from collections import deque
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from math import cos, dist, pi, sin

from intracore.aisles import Aisle, AisleNetwork, Bounds
from intracore.domain import (
    SiteDefinition,
    VehicleCategory,
    VehiclePose,
    VehicleState,
)
from intracore.layout import AccessSide, LayoutElement, LayoutKind, SiteLayout
from intracore.maneuvers import (
    POSITION_TOLERANCE_M,
    access_heading,
    approach_options,
    clear_poses,
    maneuver_commands,
    minimum_radius,
    point,
    reverse_exit_commands,
    timed_poses,
)
from intracore.vehicle_kinematics import (
    LoadCondition,
    MotionCommand,
    Point,
    VehicleKinematics,
    normalize_heading,
)

PATROL_SPEED_1B_M_S = 1.2
DEPARTURE_SPEED_5_M_S = 1.4
DEPARTURE_REVERSE_SPEED_M_S = 1.5
_HEADING_ALIGN_TOLERANCE_RAD = 0.08
_TURN_TRIGGER_MARGIN_M = 1.8
_RADIUS_CLEARANCE_M = 0.05


def serpentine_rows(network: AisleNetwork) -> tuple[tuple[Aisle, ...], ...]:
    """Regroupe les allées internes parallèles par rangée spatiale ordonnée."""
    internal = [
        aisle for aisle in network.aisles if aisle.definition.kind == "internal"
    ]
    if not internal:
        return ()

    horizontal_groups: dict[float, list[Aisle]] = {}
    vertical_groups: dict[float, list[Aisle]] = {}
    for aisle in internal:
        if aisle.definition.horizontal():
            key = round(aisle.definition.start.y_m, 3)
            horizontal_groups.setdefault(key, []).append(aisle)
        else:
            key = round(aisle.definition.start.x_m, 3)
            vertical_groups.setdefault(key, []).append(aisle)

    rows: list[tuple[Aisle, ...]] = []
    for key in sorted(horizontal_groups):
        rows.append(
            tuple(
                sorted(
                    horizontal_groups[key],
                    key=lambda aisle: (aisle.bounds.min_x_m, aisle.definition.id),
                )
            )
        )
    for key in sorted(vertical_groups):
        rows.append(
            tuple(
                sorted(
                    vertical_groups[key],
                    key=lambda aisle: (aisle.bounds.min_y_m, aisle.definition.id),
                )
            )
        )
    return tuple(rows)


def serpentine_order(network: AisleNetwork) -> tuple[str, ...]:
    """Retourne les identifiants des allées internes dans leur ordre spatial."""
    return tuple(
        aisle.definition.id for row in serpentine_rows(network) for aisle in row
    )


def serpentine_directions(
    network: AisleNetwork, first_forward: bool = True
) -> dict[str, int]:
    """Assigne le sens obligatoire (+1 ou -1) de chaque allée interne."""
    directions: dict[str, int] = {}
    for row_index, row in enumerate(serpentine_rows(network)):
        direction = 1 if first_forward == (row_index % 2 == 0) else -1
        for aisle in row:
            directions[aisle.definition.id] = direction
    return directions


def violates_serpentine(
    poses: Sequence[VehiclePose],
    network: AisleNetwork,
    first_forward: bool = True,
) -> bool:
    """Indique si un déplacement parcourt une allée interne à contre-sens."""
    directions = serpentine_directions(network, first_forward=first_forward)
    if not directions:
        return False
    lanes = [
        (aisle, directions[aisle.definition.id])
        for aisle in network.aisles
        if aisle.definition.id in directions
    ]
    for first, last in zip(poses, poses[1:], strict=False):
        ax, ay = first.x_m, first.y_m
        bx, by = last.x_m, last.y_m
        mx, my = (ax + bx) / 2.0, (ay + by) / 2.0
        for aisle, direction in lanes:
            edge = aisle.bounds
            if edge.min_x_m < mx < edge.max_x_m and edge.min_y_m < my < edge.max_y_m:
                delta = (bx - ax) if aisle.definition.horizontal() else (by - ay)
                if direction * delta < -POSITION_TOLERANCE_M:
                    return True
    return False


@dataclass(frozen=True, slots=True)
class _CorridorGeometry:
    horizontal: bool
    rows: tuple[tuple[Aisle, ...], ...]
    row_coords: tuple[float, ...]
    row_dirs: tuple[int, ...]
    low_main: float | None
    high_main: float | None
    loop_coords: tuple[float, ...]


def _build_corridor(
    site: SiteDefinition,
    network: AisleNetwork | None,
    obstacles: Mapping[str, Bounds],
    first_forward: bool,
) -> _CorridorGeometry | None:
    if network is None:
        return None
    all_rows = serpentine_rows(network)
    if not all_rows:
        return None
    horizontal = all_rows[0][0].definition.horizontal()
    rows = tuple(
        row for row in all_rows if row[0].definition.horizontal() == horizontal
    )
    if not rows:
        return None
    directions = serpentine_directions(network, first_forward=first_forward)
    row_coords = tuple(
        row[0].definition.start.y_m if horizontal else row[0].definition.start.x_m
        for row in rows
    )
    row_dirs = tuple(directions[row[0].definition.id] for row in rows)

    perp_mains = sorted(
        (
            aisle
            for aisle in network.aisles
            if aisle.definition.kind == "main"
            and aisle.definition.horizontal() != horizontal
        ),
        key=lambda aisle: (
            aisle.definition.start.x_m if horizontal else aisle.definition.start.y_m
        ),
    )
    low_main: float | None = None
    high_main: float | None = None
    if len(perp_mains) >= 2:
        low_main = (
            perp_mains[0].definition.start.x_m
            if horizontal
            else perp_mains[0].definition.start.y_m
        )
        high_main = (
            perp_mains[-1].definition.start.x_m
            if horizontal
            else perp_mains[-1].definition.start.y_m
        )

    loop_coords = _candidate_loop_coords(
        site, horizontal, row_coords, low_main, high_main, obstacles
    )
    return _CorridorGeometry(
        horizontal=horizontal,
        rows=rows,
        row_coords=row_coords,
        row_dirs=row_dirs,
        low_main=low_main,
        high_main=high_main,
        loop_coords=loop_coords,
    )


def _candidate_loop_coords(
    site: SiteDefinition,
    horizontal: bool,
    row_coords: tuple[float, ...],
    low_main: float | None,
    high_main: float | None,
    obstacles: Mapping[str, Bounds],
) -> tuple[float, ...]:
    if low_main is None or high_main is None:
        return ()
    cross_limit = site.dimensions.width_m if horizontal else site.dimensions.length_m
    if horizontal:
        band_obstacles = [
            box
            for box in obstacles.values()
            if box.min_x_m < high_main and box.max_x_m > low_main
        ]
        max_block = max(
            (box.max_y_m for box in band_obstacles), default=max(row_coords)
        )
        min_block = min(
            (box.min_y_m for box in band_obstacles), default=min(row_coords)
        )
    else:
        band_obstacles = [
            box
            for box in obstacles.values()
            if box.min_y_m < high_main and box.max_y_m > low_main
        ]
        max_block = max(
            (box.max_x_m for box in band_obstacles), default=max(row_coords)
        )
        min_block = min(
            (box.min_x_m for box in band_obstacles), default=min(row_coords)
        )

    candidates: list[float] = []
    for delta in (2.2, 3.2, 4.5, 6.0):
        high = round(max_block + delta, 3)
        if max_block + 1.0 <= high <= cross_limit - 1.2:
            candidates.append(high)
    mid_high = round((max_block + cross_limit) / 2.0, 3)
    if max_block + 1.0 <= mid_high <= cross_limit - 1.2:
        candidates.append(mid_high)
    for delta in (2.2, 3.5):
        low = round(min_block - delta, 3)
        if 1.2 <= low <= min_block - 1.0:
            candidates.append(low)
    return tuple(dict.fromkeys(candidates))


def _xy(horizontal: bool, along_val: float, cross_val: float) -> Point:
    return (along_val, cross_val) if horizontal else (cross_val, along_val)


def _aligned_corner(
    pose: VehiclePose, horizontal: bool, target_along: float
) -> Point | None:
    """Calcule l’intersection exacte du rayon du chariot avec l’axe principal."""
    dx, dy = cos(pose.heading_rad), sin(pose.heading_rad)
    if horizontal:
        if abs(dx) < 1e-3:
            return None
        distance = (target_along - pose.x_m) / dx
        if distance <= POSITION_TOLERANCE_M:
            return None
        return (target_along, pose.y_m + distance * dy)
    if abs(dy) < 1e-3:
        return None
    distance = (target_along - pose.y_m) / dy
    if distance <= POSITION_TOLERANCE_M:
        return None
    return (pose.x_m + distance * dx, target_along)


def _expected_heading(horizontal: bool, direction: int) -> float:
    if horizontal:
        return 0.0 if direction > 0 else pi
    return pi / 2.0 if direction > 0 else -pi / 2.0


class SerpentinePatrol:
    """Pilote déterministe en serpentin avant pour les chariots de catégorie 1B."""

    def __init__(
        self,
        site: SiteDefinition,
        network: AisleNetwork | None,
        obstacles: Mapping[str, Bounds],
        profiles: Mapping[str, VehicleKinematics],
        step_ms: int,
        *,
        first_forward: bool = True,
        layout: SiteLayout | None = None,
    ) -> None:
        self._site = site
        self._network = network
        self._building = Bounds.rectangle(
            0.0, 0.0, site.dimensions.length_m, site.dimensions.width_m
        )
        self._obstacles = dict(obstacles)
        self._profiles = dict(profiles)
        self._step_ms = step_ms
        self._first_forward = first_forward
        self._corridor = _build_corridor(site, network, obstacles, first_forward)
        self._charging_bays: tuple[LayoutElement, ...] = (
            tuple(
                sorted(
                    (
                        zone
                        for zone in layout.elements
                        if zone.kind == LayoutKind.CHARGING_BAY
                    ),
                    key=lambda zone: (zone.x_m, zone.id),
                )
            )
            if layout is not None
            else ()
        )
        self._departed_checked: set[str] = set()
        self._queues: dict[str, deque[MotionCommand]] = {}

    def commands(self, vehicles: Sequence[VehicleState]) -> dict[str, MotionCommand]:
        """Calcule les commandes de sortie de charge et de patrouille en serpentin."""
        if self._charging_bays:
            self._plan_initial_departures(vehicles)
        result: dict[str, MotionCommand] = {}
        for vehicle in vehicles:
            queue = self._queues.get(vehicle.id)
            if queue:
                result[vehicle.id] = queue[0]
                continue
            if vehicle.category != VehicleCategory.CATEGORY_1B:
                continue
            result[vehicle.id] = self._next_command(vehicle)
        return result

    def update(self, accepted: set[str]) -> None:
        """Fait avancer les files de virages uniquement sur pas acceptés."""
        for vehicle_id, queue in self._queues.items():
            if queue and (vehicle_id in accepted or queue[0].speed_m_s == 0):
                queue.popleft()

    def _next_command(self, vehicle: VehicleState) -> MotionCommand:
        profile = self._profiles[vehicle.id]
        corridor = self._corridor
        if corridor is None:
            return self._open_floor_command(vehicle, profile)

        row_index = self._locate_row(vehicle.pose, corridor)
        if row_index is None:
            return self._enter_corridor_command(vehicle, profile, corridor)

        direction = corridor.row_dirs[row_index]
        expected = _expected_heading(corridor.horizontal, direction)
        if (
            abs(normalize_heading(vehicle.pose.heading_rad - expected))
            > _HEADING_ALIGN_TOLERANCE_RAD
        ):
            return MotionCommand(speed_m_s=0.0, steering_rad=0.0, load="laden")

        along_pos = vehicle.pose.x_m if corridor.horizontal else vehicle.pose.y_m
        if corridor.low_main is None or corridor.high_main is None:
            row_aisles = corridor.rows[row_index]
            end_limit = (
                max(aisle.bounds.max_x_m for aisle in row_aisles)
                if corridor.horizontal
                else max(aisle.bounds.max_y_m for aisle in row_aisles)
            )
            start_limit = (
                min(aisle.bounds.min_x_m for aisle in row_aisles)
                if corridor.horizontal
                else min(aisle.bounds.min_y_m for aisle in row_aisles)
            )
            remaining = (
                (end_limit - along_pos) if direction > 0 else (along_pos - start_limit)
            )
            if remaining > 0.5:
                return MotionCommand(
                    speed_m_s=PATROL_SPEED_1B_M_S, steering_rad=0.0, load="laden"
                )
            return MotionCommand(speed_m_s=0.0, steering_rad=0.0, load="laden")

        exit_coord = corridor.high_main if direction > 0 else corridor.low_main
        dist_to_exit = (exit_coord - along_pos) * direction
        radius_laden = minimum_radius(profile, "laden")
        if dist_to_exit > radius_laden + _TURN_TRIGGER_MARGIN_M:
            return MotionCommand(
                speed_m_s=PATROL_SPEED_1B_M_S, steering_rad=0.0, load="laden"
            )

        planned = self._plan_aisle_transition(
            vehicle, profile, corridor, row_index, direction, exit_coord
        )
        if planned:
            self._queues[vehicle.id] = deque(planned)
            return planned[0]

        if dist_to_exit > minimum_radius(profile, "unladen") + 0.4:
            return MotionCommand(
                speed_m_s=PATROL_SPEED_1B_M_S, steering_rad=0.0, load="laden"
            )
        return MotionCommand(speed_m_s=0.0, steering_rad=0.0, load="laden")

    def _locate_row(self, pose: VehiclePose, corridor: _CorridorGeometry) -> int | None:
        for index, row in enumerate(corridor.rows):
            coord = corridor.row_coords[index]
            half_width = max(aisle.definition.width_m for aisle in row) / 2.0
            if corridor.horizontal:
                min_along = min(aisle.bounds.min_x_m for aisle in row) - 0.5
                max_along = max(aisle.bounds.max_x_m for aisle in row) + 0.5
                if (
                    abs(pose.y_m - coord) <= half_width + 0.05
                    and min_along <= pose.x_m <= max_along
                ):
                    return index
            else:
                min_along = min(aisle.bounds.min_y_m for aisle in row) - 0.5
                max_along = max(aisle.bounds.max_y_m for aisle in row) + 0.5
                if (
                    abs(pose.x_m - coord) <= half_width + 0.05
                    and min_along <= pose.y_m <= max_along
                ):
                    return index
        return None

    def _plan_aisle_transition(
        self,
        vehicle: VehicleState,
        profile: VehicleKinematics,
        corridor: _CorridorGeometry,
        row_index: int,
        direction: int,
        exit_coord: float,
    ) -> tuple[MotionCommand, ...] | None:
        assert corridor.low_main is not None and corridor.high_main is not None
        row_count = len(corridor.rows)
        curr_cross = corridor.row_coords[row_index]
        loads: tuple[LoadCondition, ...] = ("laden", "unladen")

        # 1. Virage 90°+90° sur l'axe principal vers la prochaine allée de sens opposé
        opposite_targets = [
            (row_index + offset) % row_count
            for offset in range(1, row_count)
            if corridor.row_dirs[(row_index + offset) % row_count] == -direction
        ]
        for load in loads:
            radius = minimum_radius(profile, load)
            for target_idx in opposite_targets:
                target_cross = corridor.row_coords[target_idx]
                if abs(target_cross - curr_cross) < 2.0 * radius + _RADIUS_CLEARANCE_M:
                    continue
                for shift in (
                    0.0,
                    0.4 * direction,
                    0.8 * direction,
                    1.2 * direction,
                    1.6 * direction,
                    2.0 * direction,
                    2.4 * direction,
                    -0.4 * direction,
                ):
                    axis_val = exit_coord + shift
                    corner1 = _aligned_corner(
                        vehicle.pose, corridor.horizontal, axis_val
                    )
                    if corner1 is None:
                        continue
                    target_aisles = corridor.rows[target_idx]
                    target_min = (
                        min(a.bounds.min_x_m for a in target_aisles)
                        if corridor.horizontal
                        else min(a.bounds.min_y_m for a in target_aisles)
                    )
                    target_max = (
                        max(a.bounds.max_x_m for a in target_aisles)
                        if corridor.horizontal
                        else max(a.bounds.max_y_m for a in target_aisles)
                    )
                    raw_entry = axis_val - direction * (radius + 0.5)
                    entry_along = (
                        min(raw_entry, target_max - 0.5)
                        if direction > 0
                        else max(raw_entry, target_min + 0.5)
                    )
                    route = (
                        point(vehicle.pose),
                        corner1,
                        _xy(corridor.horizontal, axis_val, target_cross),
                        _xy(corridor.horizontal, entry_along, target_cross),
                    )
                    cmds = self._validate_route(vehicle.pose, route, profile, load)
                    if cmds:
                        return cmds

        # 2. Boucle périphérique avant (ex. site à 1 seule allée interne)
        other_main = corridor.low_main if direction > 0 else corridor.high_main
        same_targets = [
            idx
            for idx in (
                0 if direction > 0 else row_count - 1,
                row_index,
                *(i for i in range(row_count)),
            )
            if corridor.row_dirs[idx] == direction
        ]
        ordered_same = list(dict.fromkeys(same_targets))
        for load in loads:
            radius = minimum_radius(profile, load)
            for loop_cross in corridor.loop_coords:
                if abs(loop_cross - curr_cross) < 2.0 * radius + _RADIUS_CLEARANCE_M:
                    continue
                for target_idx in ordered_same:
                    target_cross = corridor.row_coords[target_idx]
                    if (
                        abs(loop_cross - target_cross)
                        < 2.0 * radius + _RADIUS_CLEARANCE_M
                    ):
                        continue
                    for exit_shift in (
                        0.0,
                        0.8 * direction,
                        1.6 * direction,
                        2.0 * direction,
                    ):
                        exit_axis = exit_coord + exit_shift
                        corner1 = _aligned_corner(
                            vehicle.pose, corridor.horizontal, exit_axis
                        )
                        if corner1 is None:
                            continue
                        for other_shift in (0.0, -0.8 * direction, -1.6 * direction):
                            other_axis = other_main + other_shift
                            target_aisles = corridor.rows[target_idx]
                            target_min = (
                                min(a.bounds.min_x_m for a in target_aisles)
                                if corridor.horizontal
                                else min(a.bounds.min_y_m for a in target_aisles)
                            )
                            target_max = (
                                max(a.bounds.max_x_m for a in target_aisles)
                                if corridor.horizontal
                                else max(a.bounds.max_y_m for a in target_aisles)
                            )
                            raw_entry = other_axis + direction * (radius + 0.5)
                            entry_along = (
                                max(raw_entry, target_min + 0.5)
                                if direction > 0
                                else min(raw_entry, target_max - 0.5)
                            )
                            loop_route = (
                                point(vehicle.pose),
                                corner1,
                                _xy(corridor.horizontal, exit_axis, loop_cross),
                                _xy(corridor.horizontal, other_axis, loop_cross),
                                _xy(corridor.horizontal, other_axis, target_cross),
                                _xy(corridor.horizontal, entry_along, target_cross),
                            )
                            cmds = self._validate_route(
                                vehicle.pose, loop_route, profile, load
                            )
                            if cmds:
                                return cmds
        return None

    def _enter_corridor_command(
        self,
        vehicle: VehicleState,
        profile: VehicleKinematics,
        corridor: _CorridorGeometry,
    ) -> MotionCommand:
        if corridor.low_main is not None and corridor.high_main is not None:
            radius = minimum_radius(profile, "unladen")
            candidates: list[tuple[float, Point, float]] = []
            for idx, cross in enumerate(corridor.row_coords):
                direction = corridor.row_dirs[idx]
                entry_main = corridor.low_main if direction > 0 else corridor.high_main
                entry_along = entry_main + direction * (radius + 0.8)
                target = _xy(corridor.horizontal, entry_along, cross)
                heading = _expected_heading(corridor.horizontal, direction)
                candidates.append((dist(point(vehicle.pose), target), target, heading))
            loads: tuple[LoadCondition, ...] = ("laden", "unladen")
            for _, target, heading in sorted(candidates, key=lambda item: item[0]):
                for load in loads:
                    r = minimum_radius(profile, load)
                    for route in approach_options(vehicle.pose, target, heading, r):
                        cmds = self._validate_route(vehicle.pose, route, profile, load)
                        if cmds:
                            self._queues[vehicle.id] = deque(cmds)
                            return cmds[0]
        return self._open_floor_command(vehicle, profile)

    def _open_floor_command(
        self, vehicle: VehicleState, profile: VehicleKinematics
    ) -> MotionCommand:
        pose = vehicle.pose
        dx, dy = cos(pose.heading_rad), sin(pose.heading_rad)
        radius = minimum_radius(profile, "laden")
        margin = radius + _TURN_TRIGGER_MARGIN_M
        near_wall = (
            (dx > 0.5 and self._site.dimensions.length_m - pose.x_m <= margin)
            or (dx < -0.5 and pose.x_m <= margin)
            or (dy > 0.5 and self._site.dimensions.width_m - pose.y_m <= margin)
            or (dy < -0.5 and pose.y_m <= margin)
        )
        if near_wall:
            opposite = normalize_heading(pose.heading_rad + pi)
            nx, ny = -dy, dx
            for sign in (1.0, -1.0):
                offset = sign * (2.0 * radius + 0.5)
                target = (pose.x_m + nx * offset, pose.y_m + ny * offset)
                for route in approach_options(pose, target, opposite, radius):
                    cmds = self._validate_route(pose, route, profile, "laden")
                    if cmds:
                        self._queues[vehicle.id] = deque(cmds)
                        return cmds[0]
        return MotionCommand(
            speed_m_s=PATROL_SPEED_1B_M_S, steering_rad=0.0, load="laden"
        )

    def _validate_route(
        self,
        pose: VehiclePose,
        route: Sequence[Point],
        profile: VehicleKinematics,
        load: LoadCondition,
    ) -> tuple[MotionCommand, ...] | None:
        try:
            raw = maneuver_commands(
                pose,
                route,
                profile,
                load,
                self._step_ms,
                speed_m_s=PATROL_SPEED_1B_M_S,
            )
        except ValueError:
            return None
        commands = tuple(cmd for cmd in raw if cmd.speed_m_s != 0)
        if not commands:
            return None
        frames = timed_poses(pose, commands, profile, self._step_ms)
        if not clear_poses(frames, profile, self._building, self._obstacles):
            return None
        if self._network is not None and violates_serpentine(
            tuple(frame.pose for frame in frames),
            self._network,
            first_forward=self._first_forward,
        ):
            return None
        return commands

    def _charging_bay_for(self, pose: VehiclePose) -> LayoutElement | None:
        for bay in self._charging_bays:
            if (
                bay.x_m <= pose.x_m <= bay.x_m + bay.length_m
                and bay.y_m <= pose.y_m <= bay.y_m + bay.width_m
            ):
                return bay
        return None

    def _departure_corridor_ys(
        self, bays: Sequence[LayoutElement]
    ) -> tuple[float, ...]:
        corridor = self._corridor
        min_bay_y = min(bay.y_m for bay in bays)
        if (
            corridor is not None
            and corridor.horizontal
            and corridor.low_main is not None
            and corridor.high_main is not None
        ):
            rack_ys = [
                box.max_y_m
                for box in self._obstacles.values()
                if box.min_x_m < corridor.high_main and box.max_x_m > corridor.low_main
            ]
            max_rack_y = max(rack_ys, default=max(corridor.row_coords))
        else:
            max_rack_y = max(
                (box.max_y_m for box in self._obstacles.values()),
                default=0.0,
            )
        candidates = (
            round((max_rack_y + min_bay_y) / 2.0, 3),
            round(max_rack_y + 1.8, 3),
            round(max_rack_y + 2.4, 3),
            round(min_bay_y - 1.2, 3),
        )
        return tuple(
            dict.fromkeys(
                y for y in candidates if max_rack_y + 0.9 < y < min_bay_y + 0.5
            )
        )

    def _plan_initial_departures(self, vehicles: Sequence[VehicleState]) -> None:
        unchecked = [v for v in vehicles if v.id not in self._departed_checked]
        if not unchecked:
            return
        for vehicle in unchecked:
            self._departed_checked.add(vehicle.id)

        parked: list[tuple[VehicleState, LayoutElement]] = []
        for vehicle in unchecked:
            bay = self._charging_bay_for(vehicle.pose)
            if bay is not None and vehicle.id in self._profiles:
                parked.append((vehicle, bay))
        if not parked:
            return

        corridor = self._corridor
        parked_5 = sorted(
            (
                (v, bay)
                for v, bay in parked
                if v.category != VehicleCategory.CATEGORY_1B
            ),
            key=lambda item: (item[0].pose.x_m, item[0].id),
        )
        parked_1b = sorted(
            (
                (v, bay)
                for v, bay in parked
                if v.category == VehicleCategory.CATEGORY_1B
            ),
            key=lambda item: (item[0].pose.x_m, item[0].id),
        )

        corridor_ys = self._departure_corridor_ys([bay for _, bay in parked])
        west_rows = (
            [idx for idx, d in enumerate(corridor.row_dirs) if d == -1]
            if corridor is not None and corridor.horizontal
            else []
        )
        east_rows = (
            [idx for idx, d in enumerate(corridor.row_dirs) if d == 1]
            if corridor is not None and corridor.horizontal
            else []
        )
        use_west_for_1b = bool(west_rows)

        # Répartir les 1B en file indienne : le meneur (gauche) descend plus bas,
        # les suivants bifurquent plus tôt dans les allées hautes -> zéro rattrapage.
        if parked_1b:
            chosen_rows: list[int] = []
            if use_west_for_1b:
                pool = (
                    west_rows[-len(parked_1b) :]
                    if len(west_rows) >= len(parked_1b)
                    else west_rows
                )
                chosen_rows = [pool[i % len(pool)] for i in range(len(parked_1b))]
            elif east_rows:
                chosen_rows = [
                    east_rows[i % len(east_rows)] for i in range(len(parked_1b))
                ]
            for index, (vehicle, bay) in enumerate(parked_1b):
                target_row = chosen_rows[index] if chosen_rows else None
                cmds = self._plan_bay_departure(
                    vehicle,
                    bay,
                    corridor_ys,
                    is_1b=True,
                    target_row=target_row,
                    prefer_high_main=use_west_for_1b,
                )
                if cmds:
                    self._queues[vehicle.id] = deque(cmds)

        # Répartir les 5 : sur un site multi-allées ils rejoignent l'axe ouest (et
        # bifurquent vers des allées distinctes s'ils sont plusieurs) ; sur un site
        # à 1 allée (1B sur l'axe ouest) le 5 emprunte l'axe est.
        if parked_5:
            five_rows: list[int | None] = []
            if not use_west_for_1b:
                five_rows = [None for _ in parked_5]
            elif len(parked_5) == 1:
                five_rows = [None]
            else:
                pool = east_rows or list(
                    range(len(corridor.rows)) if corridor is not None else ()
                )
                if len(pool) >= len(parked_5):
                    # Meneur vers l'allée la plus basse, suivants vers les plus hautes
                    selected = [pool[0], *pool[-(len(parked_5) - 1) :]]
                else:
                    selected = [pool[i % len(pool)] for i in range(len(parked_5))]
                five_rows = list(selected)
            for index, (vehicle, bay) in enumerate(parked_5):
                cmds = self._plan_bay_departure(
                    vehicle,
                    bay,
                    corridor_ys,
                    is_1b=False,
                    target_row=five_rows[index] if five_rows else None,
                    prefer_high_main=not use_west_for_1b,
                )
                if cmds:
                    self._queues[vehicle.id] = deque(cmds)

    def _plan_bay_departure(
        self,
        vehicle: VehicleState,
        bay: LayoutElement,
        corridor_ys: tuple[float, ...],
        *,
        is_1b: bool,
        target_row: int | None,
        prefer_high_main: bool,
    ) -> tuple[MotionCommand, ...] | None:
        profile = self._profiles[vehicle.id]
        corridor = self._corridor
        radius = minimum_radius(profile, "unladen")
        if radius == float("inf"):
            return None
        forward_speed = PATROL_SPEED_1B_M_S if is_1b else DEPARTURE_SPEED_5_M_S

        if (
            bay.access_side == AccessSide.SOUTH
            and abs(normalize_heading(vehicle.pose.heading_rad - access_heading(bay)))
            <= _HEADING_ALIGN_TOLERANCE_RAD
            and corridor is not None
            and corridor.horizontal
            and corridor.low_main is not None
            and corridor.high_main is not None
        ):
            for corridor_y in corridor_ys:
                straight_m = vehicle.pose.y_m - corridor_y - radius
                if straight_m < -POSITION_TOLERANCE_M:
                    continue
                for turn_sign in (1, -1):
                    try:
                        rev_cmds = reverse_exit_commands(
                            max(0.0, straight_m),
                            turn_sign,
                            profile,
                            "unladen",
                            self._step_ms,
                            speed_m_s=DEPARTURE_REVERSE_SPEED_M_S,
                        )
                    except ValueError:
                        continue
                    rev_frames = timed_poses(
                        vehicle.pose, rev_cmds, profile, self._step_ms
                    )
                    if not clear_poses(
                        rev_frames, profile, self._building, self._obstacles
                    ):
                        continue
                    mid_pose = rev_frames[-1].pose
                    routes = self._forward_departure_routes(
                        mid_pose,
                        corridor,
                        corridor_y,
                        radius,
                        is_1b=is_1b,
                        target_row=target_row,
                        prefer_high_main=prefer_high_main,
                    )
                    for route in routes:
                        try:
                            raw_fwd = maneuver_commands(
                                mid_pose,
                                route,
                                profile,
                                "unladen",
                                self._step_ms,
                                speed_m_s=forward_speed,
                            )
                        except ValueError:
                            continue
                        fwd_cmds = tuple(cmd for cmd in raw_fwd if cmd.speed_m_s != 0)
                        if not fwd_cmds:
                            continue
                        combined = (*rev_cmds, *fwd_cmds)
                        frames = timed_poses(
                            vehicle.pose, combined, profile, self._step_ms
                        )
                        if not clear_poses(
                            frames, profile, self._building, self._obstacles
                        ):
                            continue
                        if (
                            is_1b
                            and self._network is not None
                            and violates_serpentine(
                                tuple(frame.pose for frame in frames),
                                self._network,
                                first_forward=self._first_forward,
                            )
                        ):
                            continue
                        return combined
        # Repli générique : recul droit hors de la place + arc 90° sans obstacle
        depth = (
            bay.length_m
            if bay.access_side in (AccessSide.WEST, AccessSide.EAST)
            else bay.width_m
        )
        straight_fallback = max(
            0.0,
            depth / 2.0 + profile.geometry.front_overhang_m + 0.5,
        )
        for turn_sign in (1, -1):
            try:
                rev_cmds = reverse_exit_commands(
                    straight_fallback,
                    turn_sign,
                    profile,
                    "unladen",
                    self._step_ms,
                    speed_m_s=DEPARTURE_REVERSE_SPEED_M_S,
                )
            except ValueError:
                continue
            frames = timed_poses(vehicle.pose, rev_cmds, profile, self._step_ms)
            if clear_poses(frames, profile, self._building, self._obstacles):
                return rev_cmds
        return None

    def _forward_departure_routes(
        self,
        mid_pose: VehiclePose,
        corridor: _CorridorGeometry,
        corridor_y: float,
        radius: float,
        *,
        is_1b: bool,
        target_row: int | None,
        prefer_high_main: bool,
    ) -> list[tuple[Point, ...]]:
        assert corridor.low_main is not None and corridor.high_main is not None
        mid_pt = point(mid_pose)
        heading_west = cos(mid_pose.heading_rad) < -0.5
        routes: list[tuple[Point, ...]] = []

        def can_reach_axis(axis_x: float) -> bool:
            if heading_west:
                return mid_pt[0] - axis_x >= radius + 0.05
            return axis_x - mid_pt[0] >= radius + 0.05

        if is_1b:
            ordered_rows: list[int] = []
            if target_row is not None:
                ordered_rows.append(target_row)
            for idx in reversed(range(len(corridor.rows))):
                if idx not in ordered_rows:
                    ordered_rows.append(idx)
            for row_idx in ordered_rows:
                row_dir = corridor.row_dirs[row_idx]
                axis_x = corridor.high_main if row_dir < 0 else corridor.low_main
                if not can_reach_axis(axis_x):
                    continue
                target_y = corridor.row_coords[row_idx]
                if corridor_y - target_y < 2.0 * radius + _RADIUS_CLEARANCE_M:
                    continue
                entry_x = axis_x + row_dir * (radius + 0.05)
                routes.append(
                    (
                        mid_pt,
                        (axis_x, corridor_y),
                        (axis_x, target_y),
                        (entry_x, target_y),
                    )
                )
            return routes

        # Catégorie 5 : axe principal dédié (ou entrée en allée dédiée si plusieurs 5)
        axes = (
            (corridor.high_main, corridor.low_main)
            if prefer_high_main
            else (corridor.low_main, corridor.high_main)
        )
        for axis_x in axes:
            if not can_reach_axis(axis_x):
                continue
            if target_row is not None:
                target_y = corridor.row_coords[target_row]
                if corridor_y - target_y >= 2.0 * radius + _RADIUS_CLEARANCE_M:
                    direction = 1 if axis_x == corridor.low_main else -1
                    entry_x = axis_x + direction * (radius + 0.4)
                    routes.append(
                        (
                            mid_pt,
                            (axis_x, corridor_y),
                            (axis_x, target_y),
                            (entry_x, target_y),
                        )
                    )
            end_y = max(2.5, corridor_y - radius - 1.0)
            if corridor_y - end_y >= radius + 0.05:
                routes.append((mid_pt, (axis_x, corridor_y), (axis_x, end_y)))
        return routes
