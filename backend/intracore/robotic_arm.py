"""Géométrie configurée d’un bras de simulation à trois axes."""

from math import pi
from typing import Annotated, Self

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field, model_validator

from intracore.domain import FiniteNumber, PositiveMeters

BoundedAngle = Annotated[float, Field(strict=True, ge=-pi, le=pi)]


class Point3(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    x_m: FiniteNumber
    y_m: FiniteNumber
    z_m: FiniteNumber


class JointLimit(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    min_rad: BoundedAngle
    max_rad: BoundedAngle

    @model_validator(mode="after")
    def ordered_limits(self) -> Self:
        if self.min_rad >= self.max_rad:
            raise ValueError("La limite maximale doit dépasser la limite minimale.")
        return self

    def contains(self, angle_rad: float) -> bool:
        return self.min_rad <= angle_rad <= self.max_rad


class JointAngles(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    yaw_rad: BoundedAngle
    shoulder_rad: BoundedAngle
    elbow_rad: BoundedAngle


class ArmSegment(BaseModel):
    model_config = ConfigDict(frozen=True)

    start: Point3
    end: Point3
    radius_m: PositiveMeters


class ArmModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    mount: Point3
    upper_length_m: PositiveMeters
    forearm_length_m: PositiveMeters
    upper_radius_m: PositiveMeters
    forearm_radius_m: PositiveMeters
    payload_kg: Annotated[float, Field(strict=True, gt=0, allow_inf_nan=False)]
    yaw_limit: JointLimit
    shoulder_limit: JointLimit
    elbow_limit: JointLimit

    def accepts(self, angles: JointAngles) -> bool:
        return (
            self.yaw_limit.contains(angles.yaw_rad)
            and self.shoulder_limit.contains(angles.shoulder_rad)
            and self.elbow_limit.contains(angles.elbow_rad)
        )

    def reference_geometry(self) -> tuple[ArmSegment, ArmSegment]:
        elbow = self.mount.model_copy(
            update={"x_m": self.mount.x_m + self.upper_length_m}
        )
        tip = self.mount.model_copy(update={"x_m": elbow.x_m + self.forearm_length_m})
        return self.segments(elbow, tip)

    def segments(self, elbow: Point3, tip: Point3) -> tuple[ArmSegment, ArmSegment]:
        return (
            ArmSegment(start=self.mount, end=elbow, radius_m=self.upper_radius_m),
            ArmSegment(start=elbow, end=tip, radius_m=self.forearm_radius_m),
        )


def arm_reference_router() -> APIRouter:
    router = APIRouter(prefix="/api/v1/robotic-arm")

    @router.post("/reference")
    async def reference(model: ArmModel) -> tuple[ArmSegment, ArmSegment]:
        return model.reference_geometry()

    return router
