from math import pi
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from intracore.aisles import Bounds
from intracore.domain import VehiclePose
from intracore.main import create_app
from intracore.maneuvers import clear_poses, maneuver_commands, timed_poses
from intracore.simulation_defaults import PROVISIONAL_KINEMATICS_1B
from intracore.site_management import SnapshotFile
from tests.test_layout import EXAMPLE, LAYOUT_ROUTE

SESSION = "/api/v1/sites/site-demo/simulation"


def test_orthogonal_route_turns_in_an_arc_and_reverses_without_heading_jump() -> None:
    profile = PROVISIONAL_KINEMATICS_1B
    origin = VehiclePose(x_m=4, y_m=4, heading_rad=0)
    commands = maneuver_commands(
        origin,
        ((4, 4), (12, 4), (12, 12)),
        profile,
        "laden",
        250,
        reverse_m=2,
    )
    frames = timed_poses(origin, commands, profile, 250)
    turns = [f for f in frames if 0.1 < f.pose.heading_rad < pi / 2 - 0.1]
    assert len(turns) > 2
    assert all(f.pose.x_m < 12 and f.pose.y_m > 4 for f in turns)
    assert frames[-1].pose.x_m == pytest.approx(12)
    assert frames[-1].pose.y_m == pytest.approx(10)
    assert frames[-1].pose.heading_rad == pytest.approx(pi / 2)
    reverse = next(index for index, frame in enumerate(frames) if frame.speed_m_s < 0)
    assert frames[reverse - 1].speed_m_s == 0
    assert frames[reverse - 1].pose.heading_rad == frames[reverse].pose.heading_rad


def test_too_short_a_corner_is_rejected() -> None:
    with pytest.raises(ValueError, match="braquage"):
        maneuver_commands(
            VehiclePose(x_m=4, y_m=4, heading_rad=0),
            ((4, 4), (4.5, 4), (4.5, 4.5)),
            PROVISIONAL_KINEMATICS_1B,
            "laden",
            250,
        )


def test_obstacle_crossed_during_turn_is_detected_between_free_endpoints() -> None:
    profile = PROVISIONAL_KINEMATICS_1B
    origin = VehiclePose(x_m=4, y_m=4, heading_rad=0)
    frames = timed_poses(
        origin,
        maneuver_commands(origin, ((4, 4), (12, 4), (12, 12)), profile, "laden", 250),
        profile,
        250,
    )
    turning = next(frame for frame in frames if 0.6 < frame.pose.heading_rad < 0.9)
    barrier = {
        "obstacle": Bounds.rectangle(
            turning.pose.x_m - 0.05, turning.pose.y_m - 0.05, 0.1, 0.1
        )
    }
    building = Bounds.rectangle(0, 0, 24, 24)
    assert clear_poses(frames[:1], profile, building, barrier)
    assert clear_poses(frames[-1:], profile, building, barrier)
    assert not clear_poses(frames, profile, building, barrier)


def test_end_of_shift_assigns_charge_only_on_arrival_and_respects_capacity(
    tmp_path: Path,
) -> None:
    repository = SnapshotFile(tmp_path / "state.json", EXAMPLE)
    with TestClient(create_app(repository=repository)) as client:
        snapshot = repository.load()
        first, second = snapshot.vehicles[:2]
        repository.save(
            snapshot.model_copy(
                update={
                    "vehicles": (
                        first.model_copy(
                            update={"pose": VehiclePose(x_m=6, y_m=4, heading_rad=0)}
                        ),
                        second.model_copy(
                            update={"pose": VehiclePose(x_m=6, y_m=8, heading_rad=0)}
                        ),
                    )
                }
            )
        )
    layout = {
        "schema_version": "1",
        "site_id": "site-demo",
        "elements": [
            {
                "id": "charge",
                "kind": "charging",
                "x_m": 12,
                "y_m": 7,
                "length_m": 8,
                "width_m": 8,
            },
            {
                "id": "place-a",
                "kind": "charging_bay",
                "x_m": 13,
                "y_m": 9,
                "length_m": 4,
                "width_m": 5,
                "parent_id": "charge",
                "access_side": "south",
            },
        ],
    }
    with TestClient(create_app(repository=repository)) as client:
        assert client.put(LAYOUT_ROUTE, json=layout).is_success
        active = client.post(f"{SESSION}/autopilot/start").json()
        request = {"session_id": active["session_id"]}
        result = client.post(
            f"{SESSION}/autopilot/end-shift",
            json={**request, "charge_duration_ms": 500},
        )
        assert result.status_code == 200, result.text
        assert {entry["state"] for entry in result.json()["destinations"]} == {
            "charging_route",
            "waiting",
        }
        result_body = result.json()
        states = set()
        seen_turn = False
        for _ in range(110):
            advanced = client.post(f"{SESSION}/autopilot/step", json=request)
            assert advanced.status_code == 200, advanced.text
            result_body = advanced.json()
            destinations = result_body["destinations"]
            assert (
                len([item for item in destinations if item["target_id"] == "place-a"])
                == 1
            )
            state = next(
                item["state"] for item in destinations if item["vehicle_id"] == first.id
            )
            states.add(state)
            pose = result_body["frame"]["snapshot"]["vehicles"][0]["pose"]
            seen_turn |= 0.1 < pose["heading_rad"] < pi / 2 - 0.1
            if state == "charged":
                assert (pose["x_m"], pose["y_m"]) == pytest.approx((15, 11.5))
                break
        assert states >= {"charging_route", "charging", "charged"}
        assert seen_turn
        release = client.post(
            f"{SESSION}/autopilot/charging/release",
            json={**request, "vehicle_id": first.id},
        )
        assert release.is_success, release.text
        assert (
            next(
                item["state"]
                for item in release.json()["destinations"]
                if item["vehicle_id"] == first.id
            )
            == "leaving"
        )
        for _ in range(50):
            advanced = client.post(f"{SESSION}/autopilot/step", json=request)
            destinations = advanced.json()["destinations"]
            if (
                next(
                    item["state"]
                    for item in destinations
                    if item["vehicle_id"] == first.id
                )
                == "parked"
            ):
                assert (
                    next(
                        item["target_id"]
                        for item in destinations
                        if item["vehicle_id"] == second.id
                    )
                    == "place-a"
                )
                break
        else:
            pytest.fail("La place n’a pas été libérée.")


def test_end_of_shift_without_reachable_place_does_not_move(tmp_path: Path) -> None:
    repository = SnapshotFile(tmp_path / "state.json", EXAMPLE)
    with TestClient(create_app(repository=repository)) as client:
        active = client.post(f"{SESSION}/autopilot/start").json()
        request = {"session_id": active["session_id"]}
        shift = client.post(f"{SESSION}/autopilot/end-shift", json=request)
        assert shift.is_success
        assert shift.json()["destinations"]
        report = client.post(f"{SESSION}/autopilot/step", json=request).json()
        assert report["frame"]["snapshot"] == active["frame"]["snapshot"]
        assert all(item["state"] == "unreachable" for item in report["destinations"])
