from http import HTTPStatus
from pathlib import Path

from fastapi.testclient import TestClient

from intracore.main import create_app
from intracore.site_management import SnapshotFile

EXAMPLE = (
    Path(__file__).resolve().parents[2]
    / "contracts/examples/warehouse-snapshot-v1.json"
)
SITES = "/api/v1/sites"


def test_demo_edit_persists_and_preserves_vehicles(tmp_path: Path) -> None:
    repository = SnapshotFile(tmp_path / "state.json", EXAMPLE)
    with TestClient(create_app(repository=repository)) as client:
        demo = client.get(SITES).json()[0]
        assert demo["id"] == "site-demo"
        vehicles = client.get("/api/v1/snapshot").json()["vehicles"]
        demo["name"] = "Mon entrepôt"
        demo["dimensions"]["length_m"] = 52.0
        response = client.put(f"{SITES}/site-demo", json=demo)
        assert response.status_code == HTTPStatus.OK
        assert response.json()["sites"][0] == demo
        assert response.json()["vehicles"] == vehicles

    with TestClient(create_app(repository=repository)) as client:
        assert client.get(SITES).json()[0] == demo


def test_add_site_rejects_a_duplicate_and_invalid_dimensions(tmp_path: Path) -> None:
    repository = SnapshotFile(tmp_path / "state.json", EXAMPLE)
    with TestClient(create_app(repository=repository)) as client:
        original = client.get(SITES).json()[0]
        created = {**original, "id": "site-atelier", "name": "Atelier"}
        assert client.post(SITES, json=created).status_code == HTTPStatus.CREATED
        assert client.post(SITES, json=created).status_code == HTTPStatus.CONFLICT
        assert (
            client.put(
                f"{SITES}/site-atelier",
                json={
                    **created,
                    "dimensions": {**created["dimensions"], "length_m": 0},
                },
            ).status_code
            == HTTPStatus.UNPROCESSABLE_ENTITY
        )
        assert client.get(SITES).json().count(created) == 1

    with TestClient(create_app(repository=repository)) as client:
        assert created in client.get(SITES).json()


def test_failed_file_write_retains_previous_state(tmp_path: Path) -> None:
    blocked = tmp_path / "blocked"
    blocked.write_text("file", encoding="utf-8")
    repository = SnapshotFile(blocked / "state.json", EXAMPLE)
    with TestClient(create_app(repository=repository)) as client:
        original = client.get(SITES).json()[0]
        response = client.put(
            f"{SITES}/site-demo", json={**original, "name": "Autre nom"}
        )
        assert response.status_code == HTTPStatus.INTERNAL_SERVER_ERROR
        assert client.get(SITES).json()[0] == original
