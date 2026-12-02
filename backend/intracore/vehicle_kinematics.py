"""Mouvement plan déterministe au centre de l’essieu fixe."""

import math
from enum import StrEnum
from typing import TYPE_CHECKING, Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field

from intracore.domain import FiniteNumber, PositiveMeters, VehiclePose

if TYPE_CHECKING:
    from intracore.vehicle_catalog import VehicleProfile

NonNegative = Annotated[float, Field(strict=True, ge=0, allow_inf_nan=False)]
SteeringLimit = Annotated[
    float, Field(strict=True, ge=0, lt=math.pi / 2, allow_inf_nan=False)
]
type Point = tuple[float, float]
type Footprint = tuple[Point, Point, Point, Point]
type LoadCondition = Literal["laden", "unladen"]


class _MotionModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class SteeredAxle(StrEnum):
    FRONT = "front"
    REAR = "rear"


def normalize_heading(angle: float) -> float:
    normalized = math.remainder(angle, math.tau)
    return -math.pi if normalized == math.pi else normalized


class KinematicGeometry(_MotionModel):
    steered_axle: SteeredAxle
    wheelbase_m: PositiveMeters
    width_m: PositiveMeters
    front_overhang_m: NonNegative
    rear_overhang_m: NonNegative

    @classmethod
    def from_profile(cls, profile: "VehicleProfile", steered_axle: SteeredAxle) -> Self:
        nominal = profile.nominal
        measurements = {
            "wheelbase_m": nominal.wheelbase_m,
            "width_m": nominal.width_m,
            "front_overhang_m": nominal.front_overhang_m,
            "rear_overhang_m": nominal.rear_overhang_m,
        }
        missing = [name for name, value in measurements.items() if value is None]
        if missing:
            raise ValueError(f"{profile.id} · cotes à préciser : {', '.join(missing)}.")
        values = {
            name: measure.value
            for name, measure in measurements.items()
            if measure is not None
        }
        return cls.model_validate({"steered_axle": steered_axle, **values})

    def footprint(self, pose: VehiclePose) -> Footprint:
        front, rear = self.front_overhang_m, -self.rear_overhang_m
        if self.steered_axle == SteeredAxle.FRONT:
            front += self.wheelbase_m
        else:
            rear -= self.wheelbase_m
        angle = normalize_heading(pose.heading_rad)
        cosine, sine = math.cos(angle), math.sin(angle)
        side = self.width_m / 2

        def transform(x: float, y: float) -> Point:
            point = (pose.x_m + x * cosine - y * sine, pose.y_m + x * sine + y * cosine)
            if not all(math.isfinite(value) for value in point):
                raise ValueError("L’emprise dépasse la précision numérique du moteur.")
            return point

        return (
            transform(front, side),
            transform(rear, side),
            transform(rear, -side),
            transform(front, -side),
        )


class MotionLimits(_MotionModel):
    forward_m_s: NonNegative
    reverse_m_s: NonNegative
    steering_rad: SteeringLimit


class MotionCommand(_MotionModel):
    speed_m_s: FiniteNumber
    steering_rad: FiniteNumber
    load: LoadCondition


class VehicleKinematics(_MotionModel):
    geometry: KinematicGeometry
    laden: MotionLimits
    unladen: MotionLimits

    def advance(
        self, pose: VehiclePose, command: MotionCommand, duration_s: float
    ) -> VehiclePose:
        if not math.isfinite(duration_s) or duration_s < 0:
            raise ValueError(
                "La durée du mouvement doit être finie et positive ou nulle."
            )
        limits = self.laden if command.load == "laden" else self.unladen
        if not -limits.reverse_m_s <= command.speed_m_s <= limits.forward_m_s:
            raise ValueError("La vitesse dépasse la limite pour cet état de charge.")
        if abs(command.steering_rad) > limits.steering_rad:
            raise ValueError("Le braquage dépasse la limite pour cet état de charge.")

        heading = normalize_heading(pose.heading_rad)
        distance = command.speed_m_s * duration_s
        direction = 1 if self.geometry.steered_axle == SteeredAxle.FRONT else -1
        turn = (
            direction
            * distance
            * math.tan(command.steering_rad)
            / self.geometry.wheelbase_m
        )
        if not math.isfinite(distance) or not math.isfinite(turn):
            raise ValueError("Le déplacement dépasse la précision numérique du moteur.")

        half_turn = turn / 2
        chord = (
            distance if half_turn == 0 else distance * (math.sin(half_turn) / half_turn)
        )
        midpoint_heading = heading + half_turn
        return VehiclePose(
            x_m=pose.x_m + chord * math.cos(midpoint_heading),
            y_m=pose.y_m + chord * math.sin(midpoint_heading),
            heading_rad=normalize_heading(heading + turn),
        )
