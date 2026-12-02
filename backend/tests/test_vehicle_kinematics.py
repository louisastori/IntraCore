import math
from pathlib import Path

import pytest
from pydantic import ValidationError

from intracore.domain import VehiclePose
from intracore.vehicle_kinematics import (
    KinematicGeometry,
    MotionCommand,
    MotionLimits,
    SteeredAxle,
    VehicleKinematics,
)
from tests.test_vehicle_catalog import catalog_files

ORIGIN = VehiclePose(x_m=0, y_m=0, heading_rad=0)


def geometry(steered_axle: SteeredAxle = SteeredAxle.FRONT) -> KinematicGeometry:
    return KinematicGeometry(
        steered_axle=steered_axle,
        wheelbase_m=2,
        width_m=2,
        front_overhang_m=1,
        rear_overhang_m=0.5,
    )


def kinematics(steered_axle: SteeredAxle = SteeredAxle.FRONT) -> VehicleKinematics:
    return VehicleKinematics(
        geometry=geometry(steered_axle),
        unladen=MotionLimits(forward_m_s=3, reverse_m_s=2, steering_rad=0.9),
        laden=MotionLimits(forward_m_s=1, reverse_m_s=0.5, steering_rad=0.3),
    )


def test_straight_and_reverse_motion_keep_heading() -> None:
    model = kinematics()
    forward = MotionCommand(speed_m_s=2, steering_rad=0, load="unladen")
    reverse = forward.model_copy(update={"speed_m_s": -1})
    assert model.advance(ORIGIN, forward, 1) == VehiclePose(x_m=2, y_m=0, heading_rad=0)
    north = ORIGIN.model_copy(update={"heading_rad": math.pi / 2})
    result = model.advance(north, reverse, 2)
    assert (result.x_m, result.y_m, result.heading_rad) == pytest.approx(
        (0, -2, math.pi / 2)
    )
    assert model.advance(north, forward, 0) == north


@pytest.mark.parametrize(
    ("axle", "sign"), [(SteeredAxle.FRONT, 1), (SteeredAxle.REAR, -1)]
)
def test_exact_arc_and_split_timesteps(axle: SteeredAxle, sign: int) -> None:
    model = kinematics(axle)
    command = MotionCommand(speed_m_s=2, steering_rad=math.pi / 4, load="unladen")
    result = model.advance(ORIGIN, command, math.pi / 2)
    assert (result.x_m, result.y_m, result.heading_rad) == pytest.approx(
        (2, 2 * sign, sign * math.pi / 2)
    )
    assert model.advance(ORIGIN, command, math.pi / 2) == result
    split = model.advance(
        model.advance(ORIGIN, command, math.pi / 4), command, math.pi / 4
    )
    assert (split.x_m, split.y_m, split.heading_rad) == pytest.approx(
        (result.x_m, result.y_m, result.heading_rad)
    )


def test_normalizes_large_headings_and_preserves_small_turns() -> None:
    model = kinematics()
    start = ORIGIN.model_copy(update={"heading_rad": 4 * math.pi})
    command = MotionCommand(speed_m_s=2, steering_rad=1e-12, load="unladen")
    result = model.advance(start, command, 1)
    assert result.x_m == pytest.approx(2)
    assert result.y_m == pytest.approx(1e-12, abs=1e-15)
    assert -math.pi <= result.heading_rad < math.pi


@pytest.mark.parametrize(
    ("speed", "steering", "duration"),
    [(2, 0.1, 1), (-0.6, 0.1, 1), (1, 0.4, 1), (1, 0.1, -1), (1, 0.1, math.inf)],
)
def test_rejects_commands_outside_laden_limits(
    speed: float, steering: float, duration: float
) -> None:
    command = MotionCommand(speed_m_s=speed, steering_rad=steering, load="laden")
    with pytest.raises(ValueError):
        kinematics().advance(ORIGIN, command, duration)


def test_rejects_invalid_geometry_and_steering_limit() -> None:
    with pytest.raises(ValidationError):
        KinematicGeometry.model_validate({**geometry().model_dump(), "wheelbase_m": 0})
    with pytest.raises(ValidationError):
        MotionLimits(forward_m_s=1, reverse_m_s=0, steering_rad=math.pi / 2)
    with pytest.raises(ValidationError):
        MotionCommand(speed_m_s=0, steering_rad=math.nan, load="unladen")


def test_footprint_depends_on_fixed_axle_and_rotates() -> None:
    front = geometry().footprint(ORIGIN)
    assert front == ((3, 1), (-0.5, 1), (-0.5, -1), (3, -1))
    rear = geometry(SteeredAxle.REAR).footprint(ORIGIN)
    assert rear == ((1, 1), (-2.5, 1), (-2.5, -1), (1, -1))
    rotated = geometry().footprint(VehiclePose(x_m=5, y_m=8, heading_rad=math.pi / 2))
    for corner, expected in zip(
        rotated, [(4, 11), (4, 7.5), (6, 7.5), (6, 11)], strict=True
    ):
        assert corner == pytest.approx(expected)


def test_catalog_conversion_requires_documented_overhangs(tmp_path: Path) -> None:
    profile = catalog_files(tmp_path).load().profiles[0]
    with pytest.raises(ValueError, match="front_overhang_m.*rear_overhang_m"):
        KinematicGeometry.from_profile(profile, SteeredAxle.FRONT)
    nominal = profile.nominal.model_validate(
        {
            **profile.nominal.model_dump(),
            "front_overhang_m": {"value": 0.1, "source_id": "vdidata"},
            "rear_overhang_m": {"value": 0.2, "source_id": "vdidata"},
        }
    )
    configured = KinematicGeometry.from_profile(
        profile.model_copy(update={"nominal": nominal}), SteeredAxle.REAR
    )
    assert configured.wheelbase_m == pytest.approx(2.57)
    assert configured.rear_overhang_m == pytest.approx(0.2)
