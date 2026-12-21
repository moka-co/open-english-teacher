from fastapi.testclient import TestClient

from open_english_teacher.main import create_app


def test_health_endpoint_when_requested_returns_ok() -> None:
    # Arrange
    client = TestClient(create_app())

    # Act
    response = client.get("/health")

    # Assert
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
