"""Tests du départ systématique depuis la base de charge dans toutes les simulations."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from intracore.aisles import AisleNetwork
from intracore.digital_twin import run_twin
from intracore.digital_twin_demo import demo_scenario
from intracore.domain import VehiclePose
from intracore.layout import LayoutKind, SiteLayout
from intracore.main import create_app
from intracore.serpentine_patrol import violates_serpentine
from intracore.site_management import SnapshotFile
from tests.environments.backend_writer import write_backend_environment
from tests.environments.scenarios import build_environments
from tests.environments.traffic_fixtures import (
    prepare_maneuver_fixture,
    prepare_traffic_fixtures,
)


def _point_in_any_charging_bay(point: tuple[float, float], layout: SiteLayout) -> bool:
    for zone in layout.elements:
        if zone.kind != LayoutKind.CHARGING_BAY:
            continue
        if (
            zone.x_m <= point[0] <= zone.x_m + zone.length_m
            and zone.y_m <= point[1] <= zone.y_m + zone.width_m
        ):
            return True
    return False


def test_order_simulations_depart_from_charging_bays_for_1b_and_5() -> None:
    scenario, params = demo_scenario()
    replay = run_twin(scenario, params)
    assert replay.blocked is None, replay.blocked

    first_5 = next(ev for ev in replay.events if ev.actor == "5" and ev.path)
    first_1b = next(ev for ev in replay.events if ev.actor == "1B" and ev.path)
    assert _point_in_any_charging_bay(first_5.path[0], scenario.layout), (
        f"Le chariot 5 ne part pas de la base de charge : {first_5.path[0]}"
    )
    assert _point_in_any_charging_bay(first_1b.path[0], scenario.layout), (
        f"Le chariot 1B ne part pas de la base de charge : {first_1b.path[0]}"
    )
    assert any(pose.speed_m_s < 0 for pose in first_5.poses), (
        "La sortie de base du chariot 5 doit commencer en marche arrière"
    )
    assert any(pose.speed_m_s < 0 for pose in first_1b.poses), (
        "La sortie de base du chariot 1B doit commencer en marche arrière"
    )


def test_precomputed_site_order_simulations_depart_from_charging_bays(
    tmp_path: Path,
) -> None:
    import json

    env = build_environments()
    out_dir = tmp_path / "env"
    write_backend_environment(env, out_dir)
    by_id = {scenario.site.id: scenario for scenario in env.sites}

    for slug in (
        "test-mini-complet",
        "test-stock-reappro-chariot-5",
        "test-stock-cycle-6-phases",
        "test-standard-multi-allees",
        "test-commandes-contention",
    ):
        payload = json.loads(
            (out_dir / "simulations" / f"{slug}.json").read_text(encoding="utf-8")
        )
        replay = payload["replay"]
        layout = by_id[payload["site_id"]].layout
        for actor in ("5", "1B"):
            first = next(
                (
                    event
                    for event in replay["events"]
                    if event["actor"] == actor and event["path"]
                ),
                None,
            )
            if first is not None:
                start = (float(first["path"][0][0]), float(first["path"][0][1]))
                assert _point_in_any_charging_bay(start, layout), (
                    f"{slug} chariot {actor} ne part pas de la base de charge : {start}"
                )


def test_all_test_sites_with_charging_bays_park_vehicles_in_distinct_bays(
    tmp_path: Path,
) -> None:
    env = build_environments()
    out_dir = tmp_path / "env"
    write_backend_environment(env, out_dir)
    state_path = out_dir / "backend" / "sites-v1.json"
    repository = SnapshotFile(state_path, state_path)
    prepare_traffic_fixtures(repository)
    prepare_maneuver_fixture(repository)

    with TestClient(create_app(repository=repository)) as client:
        snapshot = client.get("/api/v1/snapshot").json()
        by_site: dict[str, list[dict[str, object]]] = {}
        for vehicle in snapshot["vehicles"]:
            by_site.setdefault(str(vehicle["site_id"]), []).append(vehicle)

        for site in snapshot["sites"]:
            sid = str(site["id"])
            layout = SiteLayout.model_validate(
                client.get(f"/api/v1/sites/{sid}/layout").json()
            )
            charging_bays = [
                z for z in layout.elements if z.kind == LayoutKind.CHARGING_BAY
            ]
            if not charging_bays:
                continue
            vehicles = by_site.get(sid, [])
            assert vehicles, sid
            used_bays: set[str] = set()
            for v in vehicles:
                pose = VehiclePose.model_validate(v["pose"])
                matched = [
                    bay.id
                    for bay in charging_bays
                    if bay.x_m <= pose.x_m <= bay.x_m + bay.length_m
                    and bay.y_m <= pose.y_m <= bay.y_m + bay.width_m
                ]
                assert len(matched) == 1, (
                    f"{sid} {v['id']} n'est pas stationné dans une place de charge : {pose}"
                )
                used_bays.add(matched[0])
            assert len(used_bays) == len(vehicles), (
                f"{sid}: plusieurs chariots partagent la même place de charge"
            )

        # Vérifier en direct que le pilote automatique fait sortir les 1B et 5 de la base de charge
        # puis les fait circuler (serpentin pour 1B, libre pour 5) sans contre-sens.
        for sid, ticks in (("test-mini", 200), ("test-standard", 240)):
            layout = SiteLayout.model_validate(
                client.get(f"/api/v1/sites/{sid}/layout").json()
            )
            net = AisleNetwork.model_validate(
                client.get(f"/api/v1/sites/{sid}/aisles").json()
            )
            started = client.post(
                f"/api/v1/sites/{sid}/simulation/autopilot/start",
                json={"step_ms": 250},
            )
            assert started.status_code == 201, started.text
            session_id = started.json()["session_id"]
            prev = {
                v["id"]: VehiclePose.model_validate(v["pose"])
                for v in started.json()["frame"]["snapshot"]["vehicles"]
            }
            left_charging: set[str] = set()
            entered_aisle_1b: set[str] = set()
            internal = [a for a in net.aisles if a.definition.kind == "internal"]
            for _ in range(ticks):
                stepped = client.post(
                    f"/api/v1/sites/{sid}/simulation/autopilot/step",
                    json={"session_id": session_id},
                )
                assert stepped.status_code == 200, stepped.text
                body = stepped.json()
                for alert in body["alerts"]:
                    msg = alert["message"].lower()
                    other = alert["other_id"] or ""
                    assert "serpentin" not in msg, f"{sid}: {alert}"
                    assert "emprise" not in msg, f"{sid}: {alert}"
                    assert not other.startswith(("zone:", "bay:")), f"{sid}: {alert}"
                for v in body["frame"]["snapshot"]["vehicles"]:
                    vid = v["id"]
                    curr = VehiclePose.model_validate(v["pose"])
                    if not _point_in_any_charging_bay((curr.x_m, curr.y_m), layout):
                        left_charging.add(vid)
                    if v["category"] == "1B":
                        assert not violates_serpentine((prev[vid], curr), net), (
                            f"{sid} {vid} contre-sens : {prev[vid]} -> {curr}"
                        )
                        if any(
                            a.bounds.min_x_m <= curr.x_m <= a.bounds.max_x_m
                            and a.bounds.min_y_m <= curr.y_m <= a.bounds.max_y_m
                            for a in internal
                        ):
                            entered_aisle_1b.add(vid)
                    prev[vid] = curr
            assert left_charging == set(prev.keys()), (
                f"{sid}: tous les véhicules doivent quitter la base de charge"
            )
            assert entered_aisle_1b, f"{sid}: aucun 1B n'est entré en allée interne"
            client.delete(
                f"/api/v1/sites/{sid}/simulation",
                params={"session_id": session_id},
            )
