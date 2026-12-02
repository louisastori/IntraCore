"""Contacts conservateurs entre emprises synchronisées."""

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from itertools import combinations
from typing import Literal

from intracore.aisles import Bounds
from intracore.layout import BOUNDARY_TOLERANCE_M, LayoutKind, SiteLayout
from intracore.racks import RackPattern
from intracore.swept_envelope import SweptSlice
from intracore.vehicle_kinematics import Point

type CollisionKind = Literal["vehicle", "obstacle", "boundary"]


@dataclass(frozen=True, slots=True)
class CollisionEvent:
    kind: CollisionKind
    vehicle_id: str
    other_id: str | None
    substep: int


def _projection(polygon: Sequence[Point], axis: Point) -> tuple[float, float]:
    values = [x * axis[0] + y * axis[1] for x, y in polygon]
    return min(values), max(values)


def convex_contact(first: SweptSlice, second: SweptSlice) -> bool:
    if first.bounds.intersection(second.bounds) is None:
        return False
    for polygon in (first.polygon, second.polygon):
        for a, b in zip(polygon, (*polygon[1:], polygon[0]), strict=True):
            dx, dy = b[0] - a[0], b[1] - a[1]
            length = math.hypot(dx, dy)
            if length == 0:
                continue
            axis = (-dy / length, dx / length)
            a_low, a_high = _projection(first.polygon, axis)
            b_low, b_high = _projection(second.polygon, axis)
            if max(a_low, b_low) - min(a_high, b_high) > BOUNDARY_TOLERANCE_M:
                return False
    return True


def _obstacle(bounds: Bounds) -> SweptSlice:
    return SweptSlice(
        polygon=(
            (bounds.min_x_m, bounds.min_y_m),
            (bounds.max_x_m, bounds.min_y_m),
            (bounds.max_x_m, bounds.max_y_m),
            (bounds.min_x_m, bounds.max_y_m),
        ),
        bounds=bounds,
    )


def fixed_obstacles(
    layout: SiteLayout, patterns: Sequence[RackPattern]
) -> dict[str, Bounds]:
    areas = {
        f"zone:{zone.id}": Bounds.rectangle(
            zone.x_m, zone.y_m, zone.length_m, zone.width_m
        )
        for zone in layout.elements
        if zone.kind in (LayoutKind.OBSTACLE, LayoutKind.WRAPPING)
    }
    areas.update(
        {
            f"bay:{bay.id}": Bounds.rectangle(
                bay.x_m, bay.y_m, bay.length_m, bay.width_m
            )
            for pattern in patterns
            for bay in pattern.bays
        }
    )
    return areas


def detect_collisions(
    building: Bounds,
    stationary: Mapping[str, Bounds],
    traces: Mapping[str, Sequence[SweptSlice]],
) -> tuple[CollisionEvent, ...]:
    if not traces:
        return ()
    lengths = {len(trace) for trace in traces.values()}
    if len(lengths) != 1 or 0 in lengths:
        raise ValueError("Les enveloppes doivent contenir des sous-pas synchronisés.")
    count = lengths.pop()
    obstacles = [(key, _obstacle(bounds)) for key, bounds in sorted(stationary.items())]
    vehicles = sorted(traces.items())
    collisions = []
    for substep in range(count):
        scene = [(vehicle_id, trace[substep]) for vehicle_id, trace in vehicles]
        for vehicle_id, swept in scene:
            if not building.contains(swept.bounds):
                collisions.append(CollisionEvent("boundary", vehicle_id, None, substep))
            for key, shape in obstacles:
                if convex_contact(swept, shape):
                    collisions.append(
                        CollisionEvent("obstacle", vehicle_id, key, substep)
                    )
        for (first_id, first), (second_id, second) in combinations(scene, 2):
            if convex_contact(first, second):
                collisions.append(
                    CollisionEvent("vehicle", first_id, second_id, substep)
                )
    return tuple(collisions)
