"""Positionnement latéral et trajectoires candidates entre voies."""

import math
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from intracore.aisles import Aisle, LaneSide
from intracore.domain import VehiclePose
from intracore.layout import BOUNDARY_TOLERANCE_M
from intracore.vehicle_kinematics import (
    LoadCondition,
    NonNegative,
    VehicleKinematics,
    normalize_heading,
)


class LaneChangeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    start_m: NonNegative
    end_m: NonNegative
    origin: LaneSide
    target: LaneSide
    load: LoadCondition
    clearance_m: NonNegative
    segments: Annotated[int, Field(strict=True, ge=1, le=10_000)]


def lane_for_side(
    aisle: Aisle, *, forward: bool, side: Literal["left", "right"]
) -> LaneSide:
    high_on_left = aisle.definition.horizontal() == forward
    return "high" if high_on_left == (side == "left") else "low"


def plan_lane_change(
    aisle: Aisle, vehicle: VehicleKinematics, request: LaneChangeRequest
) -> tuple[VehiclePose, ...] | None:
    span = request.end_m - request.start_m
    if span == 0 or request.origin == request.target:
        return None

    horizontal = aisle.definition.horizontal()
    bounds = aisle.bounds
    if horizontal:
        start, end = bounds.min_x_m, bounds.max_x_m
        low_side, high_side = bounds.min_y_m, bounds.max_y_m
    else:
        start, end = bounds.min_y_m, bounds.max_y_m
        low_side, high_side = bounds.min_x_m, bounds.max_x_m
    if (
        min(request.start_m, request.end_m) < start
        or max(request.start_m, request.end_m) > end
    ):
        return None

    def center(side: LaneSide) -> float:
        lane = aisle.lanes[0 if side == "low" else 1].bounds
        low, high = (
            (lane.min_y_m, lane.max_y_m) if horizontal else (lane.min_x_m, lane.max_x_m)
        )
        return low + (high - low) / 2

    origin = center(request.origin)
    target = center(request.target)
    margin = vehicle.geometry.width_m / 2 + request.clearance_m
    if (
        low_side - (min(origin, target) - margin) > BOUNDARY_TOLERANCE_M
        or max(origin, target) + margin - high_side > BOUNDARY_TOLERANCE_M
    ):
        return None

    lateral = target - origin
    length = abs(span)
    limits = vehicle.laden if request.load == "laden" else vehicle.unladen
    curvature = 6 * (abs(lateral) / length) / length
    maximum_curvature = math.tan(limits.steering_rad) / vehicle.geometry.wheelbase_m
    if not math.isfinite(curvature) or curvature > maximum_curvature:
        return None

    poses = []
    for index in range(request.segments + 1):
        t = index / request.segments
        along = request.start_m + span * t
        cross = origin + lateral * t * t * (3 - 2 * t)
        cross_derivative = lateral * (6 * t * (1 - t))
        if horizontal:
            x, y = along, cross
            angle = math.atan2(cross_derivative, span)
        else:
            x, y = cross, along
            angle = math.atan2(span, cross_derivative)
        poses.append(VehiclePose(x_m=x, y_m=y, heading_rad=normalize_heading(angle)))
    return tuple(poses)
