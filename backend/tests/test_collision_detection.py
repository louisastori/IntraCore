import pytest

from intracore.aisles import Bounds
from intracore.collision_detection import (
    CollisionEvent,
    convex_contact,
    detect_collisions,
)
from intracore.domain import VehiclePose
from intracore.swept_envelope import SweptSlice, swept_envelope
from tests.test_vehicle_kinematics import geometry


def pose(x: float, y: float) -> VehiclePose:
    return VehiclePose(x_m=x, y_m=y, heading_rad=0)


def test_swept_vehicles_collide_between_separate_endpoints() -> None:
    model = geometry()
    building = Bounds.rectangle(0, 0, 30, 30)
    first = swept_envelope(model, (pose(5, 10), pose(12, 10)))
    second = swept_envelope(model, (pose(12, 10), pose(5, 10)))
    assert detect_collisions(building, {}, {"second": second, "first": first}) == (
        CollisionEvent("vehicle", "first", "second", 0),
    )
    assert (
        detect_collisions(
            building,
            {},
            {
                "first": swept_envelope(model, (pose(12, 10),)),
                "second": swept_envelope(model, (pose(5, 10),)),
            },
        )
        == ()
    )


def test_overlapping_bounding_rectangles_are_not_enough() -> None:
    first = SweptSlice(((0, 0), (2, 0), (0, 2)), Bounds.rectangle(0, 0, 2, 2))
    second = SweptSlice(
        ((2, 2), (1.1, 2), (2, 1.1)), Bounds.rectangle(1.1, 1.1, 0.9, 0.9)
    )
    assert first.bounds.overlaps(second.bounds)
    assert not convex_contact(first, second)


def test_obstacle_contact_and_site_exit_are_separate_events() -> None:
    model = geometry()
    building = Bounds.rectangle(0, 0, 30, 30)
    fixed = {"obstacle": Bounds.rectangle(8, 8, 2, 1)}
    checked = {
        "first": swept_envelope(model, (pose(7, 7),)),
        "outside": swept_envelope(model, (pose(29, 15),)),
        "distant": swept_envelope(model, (pose(10, 23),)),
    }
    assert detect_collisions(building, fixed, checked) == (
        CollisionEvent("obstacle", "first", "obstacle", 0),
        CollisionEvent("boundary", "outside", None, 0),
    )


def test_needs_synchronized_substeps() -> None:
    model = geometry()
    building = Bounds.rectangle(0, 0, 30, 30)
    first = swept_envelope(model, (pose(5, 10), pose(6, 10), pose(9, 10)))
    second = swept_envelope(model, (pose(12, 10), pose(11, 10)))
    with pytest.raises(ValueError, match="synchron"):
        detect_collisions(building, {}, {"first": first, "second": second})
