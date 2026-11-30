from http import HTTPStatus

from fastapi.testclient import TestClient

from intracore.main import app


def test_health_reports_process_status() -> None:
    with TestClient(app) as client:
        response = client.get("/health")

    assert response.status_code == HTTPStatus.OK
    assert response.json() == {"status": "ok"}


def test_health_rejects_post() -> None:
    with TestClient(app) as client:
        response = client.post("/health")

    assert response.status_code == HTTPStatus.METHOD_NOT_ALLOWED
