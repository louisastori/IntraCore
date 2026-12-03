"""Transforme un trajet de référence en mouvements continus et horodatés."""

from collections.abc import Iterator, Mapping, Sequence
from math import atan2, ceil, cos, dist, pi, sin, tan

from pydantic import BaseModel

from intracore.aisles import AisleNetwork, Bounds
from intracore.collision_detection import convex_contact
from intracore.domain import VehiclePose
from intracore.layout import AccessSide, LayoutElement
from intracore.swept_envelope import SweptSlice, swept_envelope
from intracore.vehicle_kinematics import (
    LoadCondition,
    MotionCommand,
    Point,
    SteeredAxle,
    VehicleKinematics,
    normalize_heading,
)

POSITION_TOLERANCE_M = 1e-6
ANGLE_TOLERANCE_RAD = 1e-6
MAX_MANEUVER_TICKS = 2400


class TimedPose(BaseModel):
    elapsed_ms: int
    pose: VehiclePose
    speed_m_s: float


def point(pose: VehiclePose) -> Point:
    return pose.x_m, pose.y_m


def bearing(start: Point, end: Point) -> float:
    return atan2(end[1] - start[1], end[0] - start[0])


def along(origin: Point, heading: float, distance_m: float) -> Point:
    return origin[0] + distance_m * cos(heading), origin[1] + distance_m * sin(heading)


def access_heading(bay: LayoutElement) -> float:
    """Cap orienté depuis l'ouverture vers le fond de l'emplacement."""
    match bay.access_side:
        case AccessSide.WEST:
            return 0
        case AccessSide.EAST:
            return -pi
        case AccessSide.SOUTH:
            return pi / 2
        case AccessSide.NORTH:
            return -pi / 2
        case None:
            raise ValueError(f"L’accès de {bay.id} n’est pas défini.")


def center(element: LayoutElement) -> Point:
    return element.x_m + element.length_m / 2, element.y_m + element.width_m / 2


def minimum_radius(profile: VehicleKinematics, load: LoadCondition) -> float:
    limits = profile.laden if load == "laden" else profile.unladen
    if limits.steering_rad <= ANGLE_TOLERANCE_RAD:
        return float("inf")
    return profile.geometry.wheelbase_m / tan(limits.steering_rad)


def _simplify(points: Sequence[Point]) -> list[Point]:
    result: list[Point] = []
    for location in points:
        if result and dist(result[-1], location) <= POSITION_TOLERANCE_M:
            continue
        if (
            len(result) > 1
            and abs(
                normalize_heading(
                    bearing(result[-2], result[-1]) - bearing(result[-1], location)
                )
            )
            <= ANGLE_TOLERANCE_RAD
        ):
            result[-1] = location
        else:
            result.append(location)
    return result


def maneuver_commands(
    initial: VehiclePose,
    route: Sequence[Point],
    profile: VehicleKinematics,
    load: LoadCondition,
    step_ms: int,
    *,
    reverse_m: float = 0,
    speed_m_s: float = 1,
) -> tuple[MotionCommand, ...]:
    route = _simplify(route)
    if not route or dist(point(initial), route[0]) > POSITION_TOLERANCE_M:
        raise ValueError("La trajectoire doit commencer à la pose du chariot.")
    limits = profile.laden if load == "laden" else profile.unladen
    radius = minimum_radius(profile, load)
    headings = [bearing(a, b) for a, b in zip(route, route[1:], strict=False)]
    if (
        headings
        and abs(normalize_heading(headings[0] - initial.heading_rad))
        > ANGLE_TOLERANCE_RAD
    ):
        raise ValueError("L’approche n’est pas alignée sur le cap du chariot.")
    turns = [
        normalize_heading(b - a) for a, b in zip(headings, headings[1:], strict=False)
    ]
    if any(abs(turn) >= pi - ANGLE_TOLERANCE_RAD for turn in turns) or (
        turns and radius == float("inf")
    ):
        raise ValueError("La géométrie dépasse la limite de braquage.")
    cuts = [0.0, *(radius * tan(abs(turn) / 2) for turn in turns), 0.0]
    commands: list[MotionCommand] = []
    duration_s = step_ms / 1000

    def append(distance_m: float, steering_rad: float, turn_rad: float = 0.0) -> None:
        if abs(distance_m) <= POSITION_TOLERANCE_M:
            return
        speed_limit = limits.forward_m_s if distance_m > 0 else limits.reverse_m_s
        if speed_limit <= 0:
            raise ValueError("Le profil interdit ce sens de déplacement.")
        cruise = min(speed_limit, speed_m_s)
        count = max(
            ceil(abs(distance_m) / (cruise * duration_s)),
            ceil(abs(turn_rad) / (pi / 18)),
        )
        if count + len(commands) >= MAX_MANEUVER_TICKS:
            raise ValueError("La manœuvre dépasse le nombre maximal de pas.")
        command = MotionCommand(
            speed_m_s=distance_m / (count * duration_s),
            steering_rad=steering_rad,
            load=load,
        )
        commands.extend((command,) * count)

    for index, (start, end) in enumerate(zip(route, route[1:], strict=False)):
        straight = dist(start, end) - cuts[index] - cuts[index + 1]
        if straight < -POSITION_TOLERANCE_M:
            raise ValueError("La jonction est trop courte pour le rayon de braquage.")
        append(max(0, straight), 0)
        if index < len(turns):
            turn = turns[index]
            sign = 1 if turn > 0 else -1
            axle_sign = 1 if profile.geometry.steered_axle == SteeredAxle.FRONT else -1
            append(radius * abs(turn), sign * axle_sign * limits.steering_rad, turn)
    stop = MotionCommand(speed_m_s=0, steering_rad=0, load=load)
    if reverse_m > 0:
        commands.append(stop)
        append(-reverse_m, 0)
    commands.append(stop)
    return tuple(commands)


def reverse_exit_commands(
    straight_m: float,
    turn_sign: int,
    profile: VehicleKinematics,
    load: LoadCondition,
    step_ms: int,
    *,
    speed_m_s: float = 1.5,
) -> tuple[MotionCommand, ...]:
    """Recule en ligne droite puis effectue un arc de 90° en marche arrière sans arrêt final."""
    if straight_m < -POSITION_TOLERANCE_M:
        raise ValueError("La distance de recul droit doit être positive ou nulle.")
    if turn_sign not in (-1, 1):
        raise ValueError("Le sens de rotation doit valoir +1 ou -1.")
    limits = profile.laden if load == "laden" else profile.unladen
    radius = minimum_radius(profile, load)
    if radius == float("inf") or limits.reverse_m_s <= 0:
        raise ValueError("Le profil interdit la sortie en marche arrière.")
    duration_s = step_ms / 1000
    cruise = min(limits.reverse_m_s, speed_m_s)
    if cruise <= 0:
        raise ValueError("La vitesse de recul doit être strictement positive.")
    commands: list[MotionCommand] = []
    if straight_m > POSITION_TOLERANCE_M:
        count = ceil(straight_m / (cruise * duration_s))
        commands.extend(
            (
                MotionCommand(
                    speed_m_s=-straight_m / (count * duration_s),
                    steering_rad=0.0,
                    load=load,
                ),
            )
            * count
        )
    arc_m = radius * (pi / 2)
    arc_count = max(
        ceil(arc_m / (cruise * duration_s)),
        ceil((pi / 2) / (pi / 18)),
    )
    axle_sign = 1 if profile.geometry.steered_axle == SteeredAxle.FRONT else -1
    steering = -axle_sign * turn_sign * limits.steering_rad
    commands.extend(
        (
            MotionCommand(
                speed_m_s=-arc_m / (arc_count * duration_s),
                steering_rad=steering,
                load=load,
            ),
        )
        * arc_count
    )
    return tuple(commands)


def timed_poses(
    origin: VehiclePose,
    commands: Sequence[MotionCommand],
    profile: VehicleKinematics,
    step_ms: int,
) -> tuple[TimedPose, ...]:
    pose = origin
    frames = [TimedPose(elapsed_ms=0, pose=pose, speed_m_s=0)]
    for index, command in enumerate(commands, 1):
        pose = profile.advance(pose, command, step_ms / 1000)
        frames.append(
            TimedPose(
                elapsed_ms=index * step_ms, pose=pose, speed_m_s=command.speed_m_s
            )
        )
    return tuple(frames)


def approach_options(
    initial: VehiclePose, target: Point, heading: float, radius: float
) -> Iterator[tuple[Point, ...]]:
    """Raccordements possibles dans l'aire libre, avec cap initial et final imposés."""
    start = point(initial)
    if dist(start, target) < POSITION_TOLERANCE_M:
        if abs(normalize_heading(initial.heading_rad - heading)) < ANGLE_TOLERANCE_RAD:
            yield (start,)
        return
    if (
        abs(normalize_heading(initial.heading_rad - heading)) < ANGLE_TOLERANCE_RAD
        and abs(normalize_heading(bearing(start, target) - heading))
        < ANGLE_TOLERANCE_RAD
    ):
        yield start, target

    initial_ray = cos(initial.heading_rad), sin(initial.heading_rad)
    terminal_ray = cos(heading), sin(heading)
    determinant = initial_ray[0] * terminal_ray[1] - initial_ray[1] * terminal_ray[0]
    if abs(determinant) > ANGLE_TOLERANCE_RAD:
        dx, dy = target[0] - start[0], target[1] - start[1]
        first = (dx * terminal_ray[1] - dy * terminal_ray[0]) / determinant
        second = (initial_ray[0] * dy - initial_ray[1] * dx) / determinant
        if first > 0 and second > 0:
            yield start, along(start, initial.heading_rad, first), target

    if radius == float("inf"):
        return
    for leave_c, enter_c in (
        (1.25 * radius, 1.25 * radius),
        (2.5 * radius, 2.5 * radius),
        (4 * radius, 4 * radius),
        (1.25 * radius, 4 * radius),
        (2.5 * radius, 4 * radius),
        (4 * radius, 1.25 * radius),
        (4 * radius, 2.5 * radius),
    ):
        leave = along(start, initial.heading_rad, leave_c)
        enter = along(target, heading, -enter_c)
        for between in ((leave[0], enter[1]), (enter[0], leave[1])):
            yield start, leave, between, enter, target


def footprint_bounds(profile: VehicleKinematics, pose: VehiclePose) -> Bounds:
    xs, ys = zip(*profile.geometry.footprint(pose), strict=True)
    return Bounds(min_x_m=min(xs), min_y_m=min(ys), max_x_m=max(xs), max_y_m=max(ys))


def bay_bounds(bay: LayoutElement) -> Bounds:
    return Bounds.rectangle(bay.x_m, bay.y_m, bay.length_m, bay.width_m)


def clear_poses(
    frames: Sequence[TimedPose],
    profile: VehicleKinematics,
    building: Bounds,
    obstacles: Mapping[str, Bounds],
) -> bool:
    if not frames:
        return True
    # La marge couvre l'écart de l'arc suivi par l'essieu à la corde entre deux pas.
    pad = max(
        (
            dist(point(a.pose), point(b.pose))
            * abs(normalize_heading(b.pose.heading_rad - a.pose.heading_rad))
            / 7
            for a, b in zip(frames, frames[1:], strict=False)
        ),
        default=0.0,
    )
    trace = swept_envelope(
        profile.geometry, tuple(frame.pose for frame in frames), clearance_m=pad
    )
    overall = Bounds(
        min_x_m=min(item.bounds.min_x_m for item in trace),
        max_x_m=max(item.bounds.max_x_m for item in trace),
        min_y_m=min(item.bounds.min_y_m for item in trace),
        max_y_m=max(item.bounds.max_y_m for item in trace),
    )
    if not building.contains(overall):
        return False
    nearby = [
        SweptSlice(
            polygon=(
                (box.min_x_m, box.min_y_m),
                (box.max_x_m, box.min_y_m),
                (box.max_x_m, box.max_y_m),
                (box.min_x_m, box.max_y_m),
            ),
            bounds=box,
        )
        for box in obstacles.values()
        if overall.intersection(box) is not None
    ]
    if not nearby:
        return True
    for swept in trace:
        for shape in nearby:
            if convex_contact(swept, shape):
                return False
    return True


def follows_serpentine(
    frames: Sequence[TimedPose],
    network: AisleNetwork,
    order: Sequence[str],
    first_forward: bool,
) -> bool:
    directions = {
        identifier: 1 if first_forward == (index % 2 == 0) else -1
        for index, identifier in enumerate(order)
    }
    lanes = [
        (aisle, directions[aisle.definition.id])
        for aisle in network.aisles
        if aisle.definition.id in directions
    ]
    for first, last in zip(frames, frames[1:], strict=False):
        a, b = point(first.pose), point(last.pose)
        for aisle, direction in lanes:
            axis = 0 if aisle.definition.horizontal() else 1
            edge = aisle.bounds
            if direction * (b[axis] - a[axis]) < -POSITION_TOLERANCE_M and (
                edge.min_x_m < (a[0] + b[0]) / 2 < edge.max_x_m
                and edge.min_y_m < (a[1] + b[1]) / 2 < edge.max_y_m
            ):
                return False
    return True
