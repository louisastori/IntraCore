import math

import pytest

from intracore.domain import VehiclePose
from intracore.swept_envelope import swept_envelope
from intracore.vehicle_kinematics import Point
from tests.test_vehicle_kinematics import ORIGIN, geometry


def contains(polygon: tuple[Point, ...], point: Point) -> bool:
    return all(
        (b[0] - a[0]) * (point[1] - a[1]) - (b[1] - a[1]) * (point[0] - a[0]) >= -1e-10
        for a, b in zip(polygon, (*polygon[1:], polygon[0]), strict=True)
    )


def test_straight_and_single_pose_extents() -> None:
    model = geometry()
    end = VehiclePose(x_m=5, y_m=0, heading_rad=0)
    (straight,) = swept_envelope(model, (ORIGIN, end))
    assert set(straight.polygon) == {(-0.5, -1), (-0.5, 1), (8, -1), (8, 1)}
    (static,) = swept_envelope(model, (end,))
    assert set(static.polygon) == set(model.footprint(end))
    (padded,) = swept_envelope(model, (end,), clearance_m=0.25)
    assert padded.bounds.min_x_m == 4.25
    assert padded.bounds.max_y_m == 1.25


def test_envelope_covers_intermediate_corners_and_clearance() -> None:
    model = geometry()
    end = VehiclePose(x_m=4, y_m=3, heading_rad=math.pi / 2)
    (sweep,) = swept_envelope(model, (ORIGIN, end), clearance_m=0.4)
    for step in range(101):
        t = step / 100
        pose = VehiclePose(
            x_m=end.x_m * t, y_m=end.y_m * t, heading_rad=end.heading_rad * t
        )
        for x, y in model.footprint(pose):
            assert all(
                contains(sweep.polygon, point)
                for point in [(x, y), (x + 0.4, y), (x, y - 0.4)]
            )


def test_wrapped_heading_and_polyline_keep_separate_segments() -> None:
    model = geometry()
    first = VehiclePose(x_m=4, y_m=4, heading_rad=math.pi - 0.01)
    second = VehiclePose(x_m=4, y_m=4, heading_rad=-math.pi + 0.01)
    third = VehiclePose(x_m=12, y_m=4, heading_rad=-math.pi + 0.01)
    spin, straight = swept_envelope(model, (first, second, third))
    assert spin.bounds.max_x_m - spin.bounds.min_x_m < 3.6
    assert straight.bounds.max_x_m > spin.bounds.max_x_m


@pytest.mark.parametrize("margin", [-0.1, math.inf, math.nan])
def test_invalid_margin(margin: float) -> None:
    with pytest.raises(ValueError):
        swept_envelope(geometry(), (ORIGIN,), clearance_m=margin)


def test_requires_a_pose() -> None:
    with pytest.raises(ValueError):
        swept_envelope(geometry(), ())
