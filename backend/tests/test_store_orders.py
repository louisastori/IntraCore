from http import HTTPStatus
from pathlib import Path

from fastapi.testclient import TestClient

from intracore.main import create_app
from intracore.site_management import SnapshotFile
from tests.test_product_catalog import ARTICLE, PRODUCTS
from tests.test_site_management import EXAMPLE, SITES

ORDERS = f"{SITES}/site-demo/orders"
ORDER = {
    "id": "commande-1",
    "store": "Magasin Centre",
    "lines": [{"sku": "A-001", "quantity": 3}, {"sku": "B-002", "quantity": 1}],
}


def test_order_persists_only_at_its_site(tmp_path: Path) -> None:
    repository = SnapshotFile(tmp_path / "sites.json", EXAMPLE)
    with TestClient(create_app(repository=repository)) as client:
        for sku in ("A-001", "B-002"):
            assert client.put(
                f"{PRODUCTS}/{sku}", json={**ARTICLE, "sku": sku}
            ).is_success
        assert client.post(ORDERS, json=ORDER).status_code == HTTPStatus.CREATED

    with TestClient(create_app(repository=repository)) as client:
        assert client.get(f"{ORDERS}/commande-1").json() == ORDER
        assert client.get(ORDERS).json()["orders"] == [ORDER]
        assert client.get(f"{SITES}/site-reserve/orders").json()["orders"] == []


def test_rejected_orders_leave_earlier_request_unchanged(tmp_path: Path) -> None:
    repository = SnapshotFile(tmp_path / "sites.json", EXAMPLE)
    with TestClient(create_app(repository=repository)) as client:
        assert client.post(ORDERS, json=ORDER).status_code == HTTPStatus.CONFLICT
        for sku in ("A-001", "B-002"):
            assert client.put(
                f"{PRODUCTS}/{sku}", json={**ARTICLE, "sku": sku}
            ).is_success
        assert client.post(ORDERS, json=ORDER).is_success
        assert (
            client.post(ORDERS, json={**ORDER, "store": "Autre"}).status_code
            == HTTPStatus.CONFLICT
        )
        for lines in (
            [],
            [{"sku": "A-001", "quantity": 0}],
            [{"sku": "A-001", "quantity": 1}, {"sku": "A-001", "quantity": 2}],
        ):
            assert (
                client.post(
                    ORDERS, json={**ORDER, "id": "commande-2", "lines": lines}
                ).status_code
                == HTTPStatus.UNPROCESSABLE_ENTITY
            )
        assert client.get(ORDERS).json()["orders"] == [ORDER]
