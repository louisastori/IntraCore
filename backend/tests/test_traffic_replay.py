from pathlib import Path

from fastapi.testclient import TestClient

from intracore.main import create_app
from intracore.site_management import SnapshotFile
from tests.environments.traffic_fixtures import (
    prepare_maneuver_fixture,
    prepare_traffic_fixtures,
)
from tests.test_layout import EXAMPLE


def test_maneuver_fixture_has_parallel_dock_lanes_with_a_clear_approach(
    tmp_path: Path,
) -> None:
    repository = SnapshotFile(tmp_path / "sites-v1.json", EXAMPLE)
    prepare_maneuver_fixture(repository)
    site = "/api/v1/sites/site-scenario"
    with TestClient(create_app(repository=repository)) as client:
        layout = client.get(f"{site}/layout").json()
        for parent_id, access_side in (("reception", "east"), ("expedition", "west")):
            lanes = sorted(
                (
                    zone
                    for zone in layout["elements"]
                    if zone.get("parent_id") == parent_id
                ),
                key=lambda zone: zone["y_m"],
            )
            assert len(lanes) == 5
            assert {zone["access_side"] for zone in lanes} == {access_side}
            assert len({(zone["x_m"], zone["length_m"]) for zone in lanes}) == 1
            assert all(
                a["y_m"] + a["width_m"] <= b["y_m"]
                for a, b in zip(lanes, lanes[1:], strict=False)
            )
        shipped = client.post(f"{site}/orders/commande-demo/simulation/default").json()
        assert shipped["blocked"] is None
        assert shipped["events"][-1]["dock_bay_id"] == "depot-a"
        assert any(pose["speed_m_s"] < 0 for pose in shipped["events"][-1]["poses"])


def test_traffic_replay_is_deterministic_and_leaves_session_intact(
    tmp_path: Path,
) -> None:
    repository = SnapshotFile(tmp_path / "sites-v1.json", EXAMPLE)
    prepare_traffic_fixtures(repository)
    stored = {file: file.read_bytes() for file in tmp_path.rglob("*.json")}
    fleet = "/api/v1/sites/test-flotte-simultanee/simulation"
    stop = "/api/v1/sites/test-arret-preventif/simulation"
    with TestClient(create_app(repository=repository)) as client:
        assert client.get(f"{fleet}/scenarios").json()["scenarios"][0]["id"] == "flotte"
        assert client.post(f"{fleet}/autopilot/start").status_code == 201
        active = client.get(f"{fleet}/supervision").json()
        uri = f"{fleet}/scenarios/flotte/replay"
        response = client.post(uri)
        assert response.status_code == 200, response.text
        report = response.json()
        assert report == client.post(uri).json()
        frames = report["frames"]
        assert report["step_ms"] == 250 and len(frames) == 49
        for old, new in zip(frames, frames[1:], strict=False):
            previous = old["frame"]["snapshot"]["vehicles"]
            latest = new["frame"]["snapshot"]["vehicles"]
            assert len(latest) == 4 and len(new["paths"]) == 4
            assert all(path["accepted"] for path in new["paths"])
            assert all(
                a["pose"] != b["pose"] for a, b in zip(previous, latest, strict=True)
            )
            assert not new["alerts"]
        assert client.get(f"{fleet}/supervision").json() == active

        refused = client.post(f"{stop}/scenarios/arret/replay")
        assert refused.status_code == 200, refused.text
        frames = refused.json()["frames"]
        assert len(frames) > 2
        assert all(not frame["alerts"] for frame in frames[:-1])
        assert frames[-1]["frame"]["snapshot"] == frames[-2]["frame"]["snapshot"]
        assert not frames[-1]["paths"][0]["accepted"]
        assert frames[-1]["alerts"][0]["other_id"] == "zone:barriere-avant"
        assert client.get(f"{stop}/supervision").json()["frame"] is None
    assert {file: file.read_bytes() for file in tmp_path.rglob("*.json")} == stored


def test_traffic_replay_configuration_is_optional_and_validated(tmp_path: Path) -> None:
    repository = SnapshotFile(tmp_path / "sites-v1.json", EXAMPLE)
    document = tmp_path / "sites-v1-traffic-scenarios" / "site-demo.json"
    site = "/api/v1/sites/site-demo/simulation/scenarios"
    with TestClient(create_app(repository=repository)) as client:
        assert client.get(site).json()["scenarios"] == []
        assert client.post(f"{site}/missing/replay").status_code == 404
        assert (
            client.get("/api/v1/sites/missing/simulation/scenarios").status_code == 404
        )
        document.parent.mkdir()
        document.write_text(
            '{"schema_version":"1","site_id":"site-demo",'
            '"scenarios":[{"id":"long","label":"Trop long","max_ticks":49}]}',
            encoding="utf-8",
        )
        assert client.get(site).status_code == 422


def test_traffic_fixture_sites_share_unified_docks_racks_and_charging(
    tmp_path: Path,
) -> None:
    repository = SnapshotFile(tmp_path / "sites-v1.json", EXAMPLE)
    prepare_traffic_fixtures(repository)
    prepare_maneuver_fixture(repository)
    with TestClient(create_app(repository=repository)) as client:
        for site_id, expected_lanes, min_charging in (
            ("test-flotte-simultanee", 5, 4),
            ("test-arret-preventif", 4, 2),
            ("site-scenario", 5, 2),
        ):
            layout = client.get(f"/api/v1/sites/{site_id}/layout").json()["elements"]
            rec = next(zone for zone in layout if zone["kind"] == "receiving")
            exp = next(zone for zone in layout if zone["kind"] == "dispatch")
            for parent, side in ((rec["id"], "east"), (exp["id"], "west")):
                lanes = sorted(
                    (
                        zone
                        for zone in layout
                        if zone["kind"] == "dock_bay"
                        and zone.get("parent_id") == parent
                    ),
                    key=lambda zone: zone["y_m"],
                )
                assert len(lanes) == expected_lanes, site_id
                assert {zone["access_side"] for zone in lanes} == {side}, site_id
                assert len({(zone["x_m"], zone["length_m"]) for zone in lanes}) == 1
                assert all(
                    a["y_m"] + a["width_m"] <= b["y_m"] + 1e-6
                    for a, b in zip(lanes, lanes[1:], strict=False)
                )
            patterns = client.get(f"/api/v1/sites/{site_id}/rack-patterns").json()[
                "patterns"
            ]
            assert len(patterns) >= 3, site_id
            assert sum(len(pattern["bays"]) for pattern in patterns) >= 24, site_id
            charging_bays = [zone for zone in layout if zone["kind"] == "charging_bay"]
            assert len(charging_bays) >= min_charging, site_id
            diagnostics = client.get(f"/api/v1/sites/{site_id}/validation").json()[
                "diagnostics"
            ]
            assert diagnostics == [], f"{site_id}: {diagnostics}"
            scenarios = client.get(
                f"/api/v1/sites/{site_id}/simulation/scenarios"
            ).json()["scenarios"]
            assert scenarios, site_id
