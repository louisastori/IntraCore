from http import HTTPStatus
from pathlib import Path

from fastapi.testclient import TestClient

from intracore.main import create_app
from intracore.site_management import SnapshotFile

EXAMPLE = (
    Path(__file__).resolve().parents[2]
    / "contracts/examples/warehouse-snapshot-v1.json"
)
LAYOUT_ROUTE = "/api/v1/sites/site-demo/layout"
ZONE = {
    "id": "reception",
    "kind": "receiving",
    "x_m": 2.0,
    "y_m": 3.0,
    "length_m": 5.0,
    "width_m": 4.0,
}
LAYOUT = {"schema_version": "1", "site_id": "site-demo", "elements": [ZONE]}


def test_layout_is_empty_until_saved_and_returns_after_restart(tmp_path: Path) -> None:
    repository = SnapshotFile(tmp_path / "state.json", EXAMPLE)
    with TestClient(create_app(repository=repository)) as client:
        assert client.get(LAYOUT_ROUTE).json() == {**LAYOUT, "elements": []}
        assert client.put(LAYOUT_ROUTE, json=LAYOUT).json() == LAYOUT
        assert client.get("/api/v1/sites/site-reserve/layout").json()["elements"] == []

    with TestClient(create_app(repository=repository)) as client:
        assert client.get(LAYOUT_ROUTE).json() == LAYOUT


def test_layout_bounds_and_duplicate_ids_preserve_the_saved_plan(
    tmp_path: Path,
) -> None:
    repository = SnapshotFile(tmp_path / "state.json", EXAMPLE)
    with TestClient(create_app(repository=repository)) as client:
        assert client.put(LAYOUT_ROUTE, json=LAYOUT).status_code == HTTPStatus.OK
        for invalid in (
            [{**ZONE, "x_m": 39.0}],
            [ZONE, ZONE],
            [{**ZONE, "width_m": 0.0}],
        ):
            response = client.put(LAYOUT_ROUTE, json={**LAYOUT, "elements": invalid})
            assert response.status_code == HTTPStatus.UNPROCESSABLE_ENTITY
        assert client.get(LAYOUT_ROUTE).json() == LAYOUT


def test_site_resize_cannot_cut_a_saved_zone(tmp_path: Path) -> None:
    repository = SnapshotFile(tmp_path / "state.json", EXAMPLE)
    with TestClient(create_app(repository=repository)) as client:
        assert client.put(LAYOUT_ROUTE, json=LAYOUT).status_code == HTTPStatus.OK
        site = client.get("/api/v1/sites").json()[0]
        resized = {**site, "dimensions": {**site["dimensions"], "length_m": 6.0}}
        response = client.put("/api/v1/sites/site-demo", json=resized)
        assert response.status_code == HTTPStatus.CONFLICT
        assert client.get("/api/v1/sites").json()[0] == site


def test_save_rejects_overlaps_and_accepts_touching_and_contained_wrapping(
    tmp_path: Path,
) -> None:
    repository = SnapshotFile(tmp_path / "state.json", EXAMPLE)
    dispatch = {**ZONE, "id": "expedition", "kind": "dispatch", "x_m": 7.0}
    wrapping = {
        **ZONE,
        "id": "filmage",
        "kind": "wrapping",
        "x_m": 8.0,
        "y_m": 4.0,
        "length_m": 1.0,
        "width_m": 1.0,
    }
    valid = {**LAYOUT, "elements": [ZONE, dispatch, wrapping]}
    with TestClient(create_app(repository=repository)) as client:
        assert client.put(LAYOUT_ROUTE, json=valid).json() == valid
        for elements in (
            [ZONE, {**dispatch, "x_m": 6.0}],
            [ZONE, dispatch, {**wrapping, "x_m": 11.5}],
        ):
            response = client.put(LAYOUT_ROUTE, json={**LAYOUT, "elements": elements})
            assert response.status_code == HTTPStatus.CONFLICT
            assert client.get(LAYOUT_ROUTE).json() == valid


def test_dock_and_charging_places_are_persisted_and_protect_parent_geometry(
    tmp_path: Path,
) -> None:
    repository = SnapshotFile(tmp_path / "state.json", EXAMPLE)
    dock = {**ZONE, "id": "quai", "kind": "dispatch", "x_m": 8.0}
    charge = {**ZONE, "id": "charge", "kind": "charging", "x_m": 14.0}
    wrapping = {
        **dock,
        "id": "filmage",
        "kind": "wrapping",
        "x_m": 12.0,
        "length_m": 1.0,
    }
    dock_bay = {
        **dock,
        "id": "depot",
        "kind": "dock_bay",
        "parent_id": "quai",
        "access_side": "west",
        "length_m": 2.0,
        "width_m": 1.5,
    }
    charge_bay = {
        **charge,
        "id": "charge-a",
        "kind": "charging_bay",
        "parent_id": "charge",
        "access_side": "south",
        "length_m": 3.0,
        "width_m": 1.5,
    }
    valid = {**LAYOUT, "elements": [ZONE, dock, charge, wrapping, dock_bay, charge_bay]}
    with TestClient(create_app(repository=repository)) as client:
        response = client.put(LAYOUT_ROUTE, json=valid)
        assert response.status_code == HTTPStatus.OK, response.text
        assert response.json() == valid
        for invalid in (
            [ZONE, dock, {**charge, "length_m": 2.0}, wrapping, dock_bay, charge_bay],
            [
                ZONE,
                dock,
                charge,
                wrapping,
                {**dock_bay, "parent_id": "charge"},
                charge_bay,
            ],
            [ZONE, dock, charge, wrapping, {**dock_bay, "x_m": 11.0}, charge_bay],
            [*valid["elements"], {**charge_bay, "id": "charge-b"}],
        ):
            assert (
                client.put(
                    LAYOUT_ROUTE, json={**LAYOUT, "elements": invalid}
                ).status_code
                >= 400
            )
            assert client.get(LAYOUT_ROUTE).json() == valid
    with TestClient(create_app(repository=repository)) as reopened:
        assert reopened.get(LAYOUT_ROUTE).json() == valid
