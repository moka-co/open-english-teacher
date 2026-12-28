from pathlib import Path

from fastapi.testclient import TestClient

from open_english_teacher.main import create_app


def test_health_endpoint_when_requested_returns_ok(tmp_path: Path) -> None:
    # Arrange
    client = TestClient(create_app(data_dir=tmp_path))

    # Act
    response = client.get("/health")

    # Assert
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
