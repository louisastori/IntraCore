from http import HTTPStatus
from pathlib import Path

from fastapi.testclient import TestClient

from intracore.main import create_app
from intracore.site_management import SnapshotFile
from tests.test_site_management import EXAMPLE, SITES

GUIDED = f"{SITES}/guided"
REQUEST = {
    "creation_key": "test-key-0001",
    "name": "Entrepôt pilote",
    "dimensions": {"length_m": 42.5, "width_m": 24.5, "height_m": 4.5},
    "template": "warehouse",
}


def test_preview_is_read_only_and_matches_the_reopened_site(tmp_path: Path) -> None:
    repository = SnapshotFile(tmp_path / "sites.json", EXAMPLE)
    with TestClient(create_app(repository=repository)) as client:
        original = client.get(SITES).json()
        preview = client.post(f"{GUIDED}/preview", json=REQUEST)
        assert preview.is_success, preview.text
        design = preview.json()
        assert client.get(SITES).json() == original
        assert list(tmp_path.iterdir()) == []
        assert design["racks"]
        kinds = {zone["kind"] for zone in design["layout"]["elements"]}
        assert kinds == {"receiving", "dispatch", "rack_area", "wrapping"}
        internal = [
            aisle
            for aisle in design["aisles"]["aisles"]
            if aisle["definition"]["kind"] == "internal"
        ]
        assert len(design["aisles"]["junctions"]) == 2 * len(internal)
        response = client.post(GUIDED, json=REQUEST)
        assert response.status_code == HTTPStatus.CREATED, response.text
        created = response.json()
        site_id = created["site_id"]
        assert created["snapshot"]["sites"][-1] == design["site"]
        assert client.post(GUIDED, json=REQUEST).json() == created

    with TestClient(create_app(repository=repository)) as client:
        assert client.get(SITES).json() == [*original, design["site"]]
        assert client.get(f"{SITES}/{site_id}/layout").json() == design["layout"]
        assert (
            client.get(f"{SITES}/{site_id}/rack-patterns").json()["patterns"]
            == design["racks"]
        )
        assert client.get(f"{SITES}/{site_id}/aisles").json() == design["aisles"]
        assert client.post(GUIDED, json=REQUEST).json() == created


def test_small_building_can_use_a_blank_plan(tmp_path: Path) -> None:
    repository = SnapshotFile(tmp_path / "sites.json", EXAMPLE)
    small = {**REQUEST, "dimensions": {"length_m": 6, "width_m": 4, "height_m": 2}}
    with TestClient(create_app(repository=repository)) as client:
        preview = client.post(f"{GUIDED}/preview", json=small)
        assert preview.status_code == HTTPStatus.CONFLICT
        assert "Plan vierge" in preview.json()["detail"]
        response = client.post(GUIDED, json={**small, "template": "blank"})
        assert response.is_success
        site_id = response.json()["site_id"]
        assert client.get(f"{SITES}/{site_id}/layout").json()["elements"] == []


def test_failed_geometry_write_leaves_site_unpublished_and_retry_works(
    tmp_path: Path,
) -> None:
    repository = SnapshotFile(tmp_path / "sites.json", EXAMPLE)
    blocked = tmp_path / "sites-aisles"
    blocked.write_text("test file", encoding="utf-8")
    with TestClient(create_app(repository=repository)) as client:
        original = client.get(SITES).json()
        response = client.post(GUIDED, json=REQUEST)
        assert response.status_code == HTTPStatus.INTERNAL_SERVER_ERROR
        assert client.get(SITES).json() == original
        assert not repository.path.exists()
        blocked.unlink()
        assert client.post(GUIDED, json=REQUEST).is_success
        assert len(client.get(SITES).json()) == len(original) + 1
