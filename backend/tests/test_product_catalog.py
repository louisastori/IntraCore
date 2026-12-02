from http import HTTPStatus
from pathlib import Path

from fastapi.testclient import TestClient

from intracore.main import create_app
from intracore.site_management import SnapshotFile
from tests.test_site_management import EXAMPLE

PRODUCTS = "/api/v1/products"
ARTICLE = {
    "sku": "A-001",
    "name": "Article d’essai",
    "length_m": 0.3,
    "width_m": 0.2,
    "height_m": 0.1,
    "mass_kg": 1.1,
    "orientation": "upright",
    "max_top_load_kg": 0.0,
}


def test_catalog_is_ordered_and_persistent(tmp_path: Path) -> None:
    repository = SnapshotFile(tmp_path / "sites.json", EXAMPLE)
    with TestClient(create_app(repository=repository)) as client:
        assert client.get(PRODUCTS).json() == []
        assert client.put(f"{PRODUCTS}/B", json={**ARTICLE, "sku": "B"}).is_success
        assert client.put(f"{PRODUCTS}/A-001", json=ARTICLE).json() == ARTICLE

    with TestClient(create_app(repository=repository)) as client:
        assert [item["sku"] for item in client.get(PRODUCTS).json()] == ["A-001", "B"]
        assert client.get(f"{PRODUCTS}/A-001").json() == ARTICLE
        assert client.get(f"{PRODUCTS}/a-001").status_code == HTTPStatus.NOT_FOUND


def test_invalid_update_leaves_catalog_unchanged(tmp_path: Path) -> None:
    repository = SnapshotFile(tmp_path / "sites.json", EXAMPLE)
    with TestClient(create_app(repository=repository)) as client:
        url = f"{PRODUCTS}/A-001"
        assert client.put(url, json=ARTICLE).is_success
        for invalid in (
            {"length_m": 0.0},
            {"height_m": "inf"},
            {"mass_kg": 0.0},
            {"max_top_load_kg": -1},
            {"sku": "A B"},
        ):
            response = client.put(url, json={**ARTICLE, **invalid})
            assert response.status_code == HTTPStatus.UNPROCESSABLE_ENTITY
        assert (
            client.put(url, json={**ARTICLE, "sku": "B"}).status_code
            == HTTPStatus.CONFLICT
        )
        assert client.get(url).json() == ARTICLE


def test_corrupt_storage_is_not_overwritten(tmp_path: Path) -> None:
    repository = SnapshotFile(tmp_path / "sites.json", EXAMPLE)
    catalog = tmp_path / "products-v1.json"
    catalog.write_text("invalid", encoding="utf-8")
    with TestClient(create_app(repository=repository)) as client:
        response = client.put(f"{PRODUCTS}/A-001", json=ARTICLE)
        assert response.status_code == HTTPStatus.INTERNAL_SERVER_ERROR
    assert catalog.read_text(encoding="utf-8") == "invalid"
