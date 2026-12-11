"""GET /health. No CoinGecko key."""

from fastapi.testclient import TestClient

from proofline.api.app import create_app


def test_health_ok(tmp_path) -> None:
    response = TestClient(create_app(tmp_path)).get("/health")
    assert response.status_code == 200
    assert response.json() == {"ok": True}
