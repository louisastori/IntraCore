from http import HTTPStatus
from pathlib import Path

from fastapi.testclient import TestClient

from intracore.main import create_app
from intracore.site_management import SnapshotFile
from tests.test_product_catalog import ARTICLE, PRODUCTS
from tests.test_site_management import EXAMPLE, SITES

PALLETS = f"{SITES}/site-demo/pallets"
PALLET = {
    "id": "pallet-1",
    "sku": "A-001",
    "quantity": 12,
    "length_m": 1.2,
    "width_m": 0.8,
    "height_m": 0.7,
}


def test_received_pallet_persists_in_its_site(tmp_path: Path) -> None:
    repository = SnapshotFile(tmp_path / "sites.json", EXAMPLE)
    with TestClient(create_app(repository=repository)) as client:
        site = client.get(SITES).json()[0]
        assert client.post(SITES, json={**site, "id": "site-second"}).is_success
        assert client.put(f"{PRODUCTS}/A-001", json=ARTICLE).is_success
        response = client.post(PALLETS, json=PALLET)
        assert response.status_code == HTTPStatus.CREATED
        assert response.json() == PALLET

    with TestClient(create_app(repository=repository)) as client:
        assert client.get(PALLETS).json()["pallets"] == [PALLET]
        assert client.get(f"{SITES}/site-second/pallets").json()["pallets"] == []


def test_invalid_receipts_preserve_original_quantity(tmp_path: Path) -> None:
    repository = SnapshotFile(tmp_path / "sites.json", EXAMPLE)
    with TestClient(create_app(repository=repository)) as client:
        assert client.post(PALLETS, json=PALLET).status_code == HTTPStatus.CONFLICT
        assert client.put(f"{PRODUCTS}/A-001", json=ARTICLE).is_success
        assert client.post(PALLETS, json=PALLET).is_success
        assert (
            client.post(PALLETS, json={**PALLET, "quantity": 8}).status_code
            == HTTPStatus.CONFLICT
        )
        for invalid in ({"quantity": 0}, {"quantity": 1.5}, {"height_m": -1}):
            assert (
                client.post(PALLETS, json={**PALLET, **invalid}).status_code
                == HTTPStatus.UNPROCESSABLE_ENTITY
            )
        assert client.get(PALLETS).json()["pallets"] == [PALLET]
