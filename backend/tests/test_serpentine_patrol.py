"""Tests de la circulation obligatoire en serpentin pour les chariots 1B."""

from __future__ import annotations

from math import pi
from pathlib import Path

from fastapi.testclient import TestClient

from intracore.aisles import AislePlan, build_network
from intracore.collision_detection import fixed_obstacles
from intracore.domain import (
    SiteDefinition,
    SiteDimensions,
    VehicleCategory,
    VehiclePose,
    VehicleState,
    WarehouseSnapshot,
)
from intracore.fleet_supervision import TrafficController
from intracore.layout import LayoutElement, LayoutKind, SiteLayout
from intracore.main import create_app
from intracore.serpentine_patrol import serpentine_directions, violates_serpentine
from intracore.simulation_clock import SimulationClock, SimulationEngine
from intracore.simulation_defaults import default_fleet_profiles
from intracore.site_management import SnapshotFile
from intracore.vehicle_kinematics import MotionCommand
from tests.environments.backend_writer import write_backend_environment
from tests.environments.scenarios import build_environments


def _serpentine_site() -> tuple[SiteDefinition, SiteLayout, AislePlan]:
    site = SiteDefinition(
        id="site-serpentin",
        name="Site Serpentin",
        dimensions=SiteDimensions(length_m=44.0, width_m=24.0, height_m=6.0),
    )
    layout = SiteLayout(
        schema_version="1",
        site_id=site.id,
        elements=(
            LayoutElement(
                id="recep",
                kind=LayoutKind.RECEIVING,
                x_m=0.0,
                y_m=1.0,
                length_m=4.0,
                width_m=20.0,
            ),
            LayoutElement(
                id="exp",
                kind=LayoutKind.DISPATCH,
                x_m=32.0,
                y_m=1.0,
                length_m=10.0,
                width_m=20.0,
            ),
        ),
    )
    aisles = AislePlan.model_validate(
        {
            "schema_version": "1",
            "site_id": site.id,
            "aisles": [
                {
                    "id": "axe-rec",
                    "kind": "main",
                    "start": {"x_m": 5.0, "y_m": 1.0},
                    "end": {"x_m": 5.0, "y_m": 21.0},
                    "width_m": 2.0,
                },
                {
                    "id": "axe-exp",
                    "kind": "main",
                    "start": {"x_m": 31.0, "y_m": 1.0},
                    "end": {"x_m": 31.0, "y_m": 21.0},
                    "width_m": 2.0,
                },
                {
                    "id": "allee-1",
                    "kind": "internal",
                    "start": {"x_m": 6.0, "y_m": 5.0},
                    "end": {"x_m": 30.0, "y_m": 5.0},
                    "width_m": 2.0,
                },
                {
                    "id": "allee-2",
                    "kind": "internal",
                    "start": {"x_m": 6.0, "y_m": 9.0},
                    "end": {"x_m": 30.0, "y_m": 9.0},
                    "width_m": 2.0,
                },
                {
                    "id": "allee-3",
                    "kind": "internal",
                    "start": {"x_m": 6.0, "y_m": 13.0},
                    "end": {"x_m": 30.0, "y_m": 13.0},
                    "width_m": 2.0,
                },
                {
                    "id": "allee-4",
                    "kind": "internal",
                    "start": {"x_m": 6.0, "y_m": 17.0},
                    "end": {"x_m": 30.0, "y_m": 17.0},
                    "width_m": 2.0,
                },
            ],
        }
    )
    return site, layout, aisles


def test_traffic_controller_blocks_1b_wrong_way_and_allows_category_5_bidirectional() -> (
    None
):
    site, layout, aisle_plan = _serpentine_site()
    network = build_network(site, aisle_plan, layout, ())
    directions = serpentine_directions(network)
    assert directions == {
        "allee-1": 1,
        "allee-2": -1,
        "allee-3": 1,
        "allee-4": -1,
    }

    vehicles = (
        VehicleState(
            id="chariot-1b",
            site_id=site.id,
            model_id="jungheinrich-ece-225",
            category=VehicleCategory.CATEGORY_1B,
            pose=VehiclePose(x_m=15.0, y_m=5.0, heading_rad=0.0),
        ),
        VehicleState(
            id="chariot-5",
            site_id=site.id,
            model_id="jungheinrich-etv-216",
            category=VehicleCategory.CATEGORY_5,
            pose=VehiclePose(x_m=15.0, y_m=13.0, heading_rad=0.0),
        ),
    )
    profiles = default_fleet_profiles(vehicles)
    engine = SimulationEngine(SimulationClock(step_ms=250), profiles)
    frame = engine.initial(
        WarehouseSnapshot(schema_version="1", sites=(site,), vehicles=vehicles)
    )
    controller = TrafficController(
        site, fixed_obstacles(layout, ()), profiles, network=network
    )

    # 1B marche arrière en allée interne (+1) -> refusé ; 5 marche arrière -> autorisé !
    frame_after, telemetry = controller.advance(
        engine,
        frame,
        {
            "chariot-1b": MotionCommand(speed_m_s=-1.0, steering_rad=0.0, load="laden"),
            "chariot-5": MotionCommand(
                speed_m_s=-1.2, steering_rad=0.0, load="unladen"
            ),
        },
    )
    paths = {path.vehicle_id: path for path in telemetry.paths}
    assert not paths["chariot-1b"].accepted
    assert paths["chariot-5"].accepted
    assert any(
        alert.vehicle_id == "chariot-1b" and "serpentin" in alert.message.lower()
        for alert in telemetry.alerts
    )
    poses_after = {v.id: v.pose for v in frame_after.snapshot.vehicles}
    assert poses_after["chariot-1b"].x_m == 15.0
    assert poses_after["chariot-5"].x_m < 15.0

    # 1B marche avant dans le bon sens (+1) -> autorisé ; 5 marche avant -> autorisé !
    frame_ok, telemetry_ok = controller.advance(
        engine,
        frame_after,
        {
            "chariot-1b": MotionCommand(speed_m_s=1.2, steering_rad=0.0, load="laden"),
            "chariot-5": MotionCommand(speed_m_s=1.4, steering_rad=0.0, load="unladen"),
        },
    )
    paths_ok = {path.vehicle_id: path for path in telemetry_ok.paths}
    assert paths_ok["chariot-1b"].accepted
    assert paths_ok["chariot-5"].accepted
    assert not telemetry_ok.alerts
    poses_ok = {v.id: v.pose for v in frame_ok.snapshot.vehicles}
    assert poses_ok["chariot-1b"].x_m > 15.0


def test_autopilot_drives_1b_in_serpentine_loop_without_ever_reversing_in_aisles(
    tmp_path: Path,
) -> None:
    env = build_environments()
    out_dir = tmp_path / "env"
    write_backend_environment(env, out_dir)
    state_path = out_dir / "backend" / "sites-v1.json"
    repository = SnapshotFile(state_path, state_path)

    with TestClient(create_app(repository=repository)) as client:
        for site_id, ticks in (
            ("test-mini", 140),
            ("test-standard", 160),
            ("test-stock", 160),
        ):
            scenario = next(s for s in env.sites if s.site.id == site_id)
            network = build_network(
                scenario.site, scenario.aisle_plan, scenario.layout, scenario.patterns
            )
            started = client.post(
                f"/api/v1/sites/{site_id}/simulation/autopilot/start",
                json={"step_ms": 250},
            )
            assert started.status_code == 201, started.text
            session_id = started.json()["session_id"]
            previous_poses = {
                v["id"]: VehiclePose.model_validate(v["pose"])
                for v in started.json()["frame"]["snapshot"]["vehicles"]
                if v["category"] == "1B"
            }
            turned = False
            for _ in range(ticks):
                stepped = client.post(
                    f"/api/v1/sites/{site_id}/simulation/autopilot/step",
                    json={"session_id": session_id},
                )
                assert stepped.status_code == 200, stepped.text
                body = stepped.json()
                for alert in body["alerts"]:
                    message = alert["message"].lower()
                    other = alert["other_id"] or ""
                    assert "serpentin" not in message, f"{site_id}: {alert}"
                    assert "emprise" not in message, f"{site_id}: {alert}"
                    assert not other.startswith(("zone:", "bay:")), (
                        f"{site_id}: {alert}"
                    )
                for v in body["frame"]["snapshot"]["vehicles"]:
                    if v["category"] != "1B":
                        continue
                    curr = VehiclePose.model_validate(v["pose"])
                    prev = previous_poses[v["id"]]
                    assert not violates_serpentine((prev, curr), network), (
                        f"{site_id} {v['id']} a fait un contre-sens : {prev} -> {curr}"
                    )
                    if (
                        abs(curr.heading_rad) > 0.2
                        and abs(abs(curr.heading_rad) - pi) > 0.2
                    ):
                        turned = True
                    previous_poses[v["id"]] = curr
            assert turned, f"{site_id}: aucun virage en serpentin observé pour les 1B"
            client.delete(
                f"/api/v1/sites/{site_id}/simulation",
                params={"session_id": session_id},
            )


def test_spatial_serpentine_order_handles_double_digit_aisle_ids() -> None:
    env = build_environments()
    grand = next(s for s in env.sites if s.site.id == "test-grand")
    network = build_network(grand.site, grand.aisle_plan, grand.layout, grand.patterns)
    directions = serpentine_directions(network)
    for index in range(1, 20):
        expected = 1 if index % 2 == 1 else -1
        assert directions[f"allee-{index}"] == expected, f"allee-{index}"
