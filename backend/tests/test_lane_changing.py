import math

import pytest

from intracore.aisles import build_network
from intracore.lane_changing import LaneChangeRequest, lane_for_side, plan_lane_change
from tests.test_aisles import aisle, definitions
from tests.test_racks import SITE
from tests.test_vehicle_kinematics import kinematics


def test_left_and_right_depend_on_orientation_and_travel_direction() -> None:
    horizontal, vertical = build_network(
        SITE,
        definitions(aisle("a", (2, 8), (20, 8), 4), aisle("b", (22, 2), (22, 20), 4)),
    ).aisles
    assert lane_for_side(horizontal, forward=True, side="left") == "high"
    assert lane_for_side(horizontal, forward=False, side="left") == "low"
    assert lane_for_side(vertical, forward=True, side="left") == "low"
    assert lane_for_side(vertical, forward=False, side="right") == "low"


def test_lane_change_keeps_tangents_and_returns_only_reachable_candidates() -> None:
    road = build_network(SITE, definitions(aisle("a", (2, 8), (20, 8), 4))).aisles[0]
    request = LaneChangeRequest(
        start_m=4,
        end_m=12,
        origin="low",
        target="high",
        load="unladen",
        clearance_m=0,
        segments=8,
    )
    poses = plan_lane_change(road, kinematics(), request)
    assert poses is not None
    assert len(poses) == 9
    assert (poses[0].x_m, poses[0].y_m, poses[0].heading_rad) == (4, 7, 0)
    assert (poses[-1].x_m, poses[-1].y_m, poses[-1].heading_rad) == (12, 9, 0)
    assert (poses[4].x_m, poses[4].y_m, poses[4].heading_rad) == pytest.approx(
        (8, 8, math.atan2(3, 8))
    )
    assert (
        plan_lane_change(
            road, kinematics(), request.model_copy(update={"load": "laden"})
        )
        is None
    )
    assert (
        plan_lane_change(
            road, kinematics(), request.model_copy(update={"clearance_m": 0.1})
        )
        is None
    )
    assert (
        plan_lane_change(road, kinematics(), request.model_copy(update={"end_m": 21}))
        is None
    )


def test_reverse_direction_changes_heading_and_retains_lane_centres() -> None:
    road = build_network(SITE, definitions(aisle("a", (8, 2), (8, 20), 4))).aisles[0]
    request = LaneChangeRequest(
        start_m=12,
        end_m=4,
        origin="high",
        target="low",
        load="unladen",
        clearance_m=0,
        segments=4,
    )
    poses = plan_lane_change(road, kinematics(), request)
    assert poses is not None
    assert (poses[0].x_m, poses[0].y_m, poses[0].heading_rad) == (9, 12, -math.pi / 2)
    assert (poses[-1].x_m, poses[-1].y_m, poses[-1].heading_rad) == (7, 4, -math.pi / 2)
