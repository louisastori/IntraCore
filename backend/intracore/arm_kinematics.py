"""Cinématique de position d’un bras à base rotative et deux segments."""

from itertools import product
from math import acos, atan2, cos, dist, hypot, isfinite, sin, tau

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict

from intracore.robotic_arm import ArmModel, ArmSegment, JointAngles, JointLimit, Point3

ANGLE_TOLERANCE = 1e-12


class ArmPose(BaseModel):
    tip: Point3
    segments: tuple[ArmSegment, ArmSegment]


def forward(model: ArmModel, angles: JointAngles) -> ArmPose:
    if not model.accepts(angles):
        raise ValueError("Un angle dépasse les butées du bras.")
    yaw_x, yaw_y = cos(angles.yaw_rad), sin(angles.yaw_rad)
    shoulder = angles.shoulder_rad
    elbow_offset = model.upper_length_m * cos(shoulder)
    elbow = Point3(
        x_m=model.mount.x_m + elbow_offset * yaw_x,
        y_m=model.mount.y_m + elbow_offset * yaw_y,
        z_m=model.mount.z_m + model.upper_length_m * sin(shoulder),
    )
    pitch = shoulder + angles.elbow_rad
    tip_offset = model.forearm_length_m * cos(pitch)
    tip = Point3(
        x_m=elbow.x_m + tip_offset * yaw_x,
        y_m=elbow.y_m + tip_offset * yaw_y,
        z_m=elbow.z_m + model.forearm_length_m * sin(pitch),
    )
    return ArmPose(tip=tip, segments=model.segments(elbow, tip))


def _clamp(angle: float, limit: JointLimit) -> float:
    return max(limit.min_rad, min(angle, limit.max_rad))


def _allowed(angle: float, limit: JointLimit) -> tuple[float, ...]:
    return tuple(
        _clamp(value, limit)
        for value in (angle, angle + tau, angle - tau)
        if limit.min_rad - ANGLE_TOLERANCE <= value <= limit.max_rad + ANGLE_TOLERANCE
    )


def _xyz(point: Point3) -> tuple[float, float, float]:
    return point.x_m, point.y_m, point.z_m


def _joint_values(angles: JointAngles) -> tuple[float, float, float]:
    return angles.yaw_rad, angles.shoulder_rad, angles.elbow_rad


def inverse(
    model: ArmModel, target: Point3, reference: JointAngles | None = None
) -> tuple[JointAngles, ...]:
    nominal = reference or JointAngles(yaw_rad=0, shoulder_rad=0, elbow_rad=0)
    scale = max(model.upper_length_m, model.forearm_length_m)
    upper = model.upper_length_m / scale
    forearm = model.forearm_length_m / scale
    dx, dy, dz = (
        (value - origin) / scale
        for value, origin in zip(_xyz(target), _xyz(model.mount), strict=True)
    )
    radius = hypot(dx, dy)
    reach = hypot(radius, dz)
    if not isfinite(reach) or reach > upper + forearm + ANGLE_TOLERANCE:
        return ()
    denominator = 2 * upper * forearm
    if denominator == 0:
        return ()
    cosine = (reach**2 - upper**2 - forearm**2) / denominator
    if abs(cosine) > 1 + ANGLE_TOLERANCE:
        return ()
    bend = acos(min(1.0, max(-1.0, cosine)))
    planes: tuple[tuple[float, float], ...]
    if radius <= ANGLE_TOLERANCE:
        planes = ((0.0, _clamp(nominal.yaw_rad, model.yaw_limit)),)
    else:
        azimuth = atan2(dy, dx)
        planes = ((radius, azimuth), (-radius, atan2(-dy, -dx)))
    solutions: set[JointAngles] = set()
    for (radial, yaw), elbow in product(planes, (bend, -bend)):
        if reach <= ANGLE_TOLERANCE:
            shoulder = _clamp(nominal.shoulder_rad, model.shoulder_limit)
        else:
            shoulder = atan2(dz, radial) - atan2(
                forearm * sin(elbow), upper + forearm * cos(elbow)
            )
        for y, s, e in product(
            _allowed(yaw, model.yaw_limit),
            _allowed(shoulder, model.shoulder_limit),
            _allowed(elbow, model.elbow_limit),
        ):
            angles = JointAngles(yaw_rad=y, shoulder_rad=s, elbow_rad=e)
            if dist(_xyz(forward(model, angles).tip), _xyz(target)) <= 1e-8 * scale:
                solutions.add(angles)
    return tuple(
        sorted(
            solutions,
            key=lambda angles: (
                dist(_joint_values(angles), _joint_values(nominal)),
                _joint_values(angles),
            ),
        )
    )


class ForwardRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    model: ArmModel
    angles: JointAngles


class InverseRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    model: ArmModel
    target: Point3
    reference: JointAngles | None = None


def arm_kinematics_router() -> APIRouter:
    router = APIRouter(prefix="/api/v1/robotic-arm")

    @router.post("/forward")
    async def direct(request: ForwardRequest) -> ArmPose:
        try:
            return forward(request.model, request.angles)
        except ValueError as error:
            raise HTTPException(422, "Configuration articulaire invalide.") from error

    @router.post("/inverse")
    async def solve(request: InverseRequest) -> tuple[JointAngles, ...]:
        try:
            return inverse(request.model, request.target, request.reference)
        except ValueError as error:
            raise HTTPException(
                422, "La géométrie dépasse la résolution numérique."
            ) from error

    return router
