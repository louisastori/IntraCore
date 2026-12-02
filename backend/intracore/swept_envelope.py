"""Emprises conservatives entre des poses successives."""

import math
from collections.abc import Sequence
from dataclasses import dataclass

from intracore.aisles import Bounds
from intracore.domain import VehiclePose
from intracore.vehicle_kinematics import KinematicGeometry, Point, normalize_heading


@dataclass(frozen=True, slots=True)
class SweptSlice:
    polygon: tuple[Point, ...]
    bounds: Bounds


def _cross(a: Point, b: Point, c: Point) -> float:
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _hull(points: Sequence[Point]) -> tuple[Point, ...]:
    ordered = sorted(set(points))

    def chain(vertices: Sequence[Point]) -> list[Point]:
        boundary: list[Point] = []
        for vertex in vertices:
            while (
                len(boundary) >= 2 and _cross(boundary[-2], boundary[-1], vertex) <= 0
            ):
                boundary.pop()
            boundary.append(vertex)
        return boundary

    polygon = tuple(chain(ordered)[:-1] + chain(ordered[::-1])[:-1])
    if len(polygon) < 3:
        raise ValueError("L’enveloppe est trop petite pour être représentée.")
    return polygon


def swept_envelope(
    geometry: KinematicGeometry,
    poses: Sequence[VehiclePose],
    *,
    clearance_m: float = 0,
) -> tuple[SweptSlice, ...]:
    if not poses:
        raise ValueError("Une enveloppe requiert au moins une pose.")
    if not math.isfinite(clearance_m) or clearance_m < 0:
        raise ValueError("La marge d’enveloppe doit être finie et positive ou nulle.")

    neutral = VehiclePose(x_m=0, y_m=0, heading_rad=0)
    radius = max(math.hypot(*corner) for corner in geometry.footprint(neutral))
    checkpoints = tuple(poses) if len(poses) > 1 else (poses[0], poses[0])
    slices = []
    start_footprint = geometry.footprint(checkpoints[0])
    for start, end in zip(checkpoints, checkpoints[1:], strict=False):
        end_footprint = geometry.footprint(end)
        delta = normalize_heading(
            normalize_heading(end.heading_rad) - normalize_heading(start.heading_rad)
        )
        # A corner has a rotational second derivative of norm r × delta².
        padding = clearance_m + radius * (delta * delta / 8)
        vertices = [
            (x + dx, y + dy)
            for x, y in (*start_footprint, *end_footprint)
            for dx in (-padding, padding)
            for dy in (-padding, padding)
        ]
        if not all(math.isfinite(value) for point in vertices for value in point):
            raise ValueError("L’enveloppe dépasse la précision numérique du moteur.")
        polygon = _hull(vertices)
        xs, ys = zip(*polygon, strict=True)
        slices.append(
            SweptSlice(
                polygon=polygon,
                bounds=Bounds(
                    min_x_m=min(xs), max_x_m=max(xs), min_y_m=min(ys), max_y_m=max(ys)
                ),
            )
        )
        start_footprint = end_footprint
    return tuple(slices)
