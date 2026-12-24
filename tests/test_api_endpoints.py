"""
Integration tests for API endpoints.
"""

from fastapi import status


def test_health_check(client):
    """Test health check endpoint."""
    response = client.get("/health")
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert data["status"] == "healthy"
    assert "timestamp" in data


def test_cors_headers(client):
    """Test CORS headers are present."""
    response = client.options("/health")
    assert "access-control-allow-origin" in response.headers


def test_rate_limiting_simulation(client):
    """Several quick requests all succeed in the test environment."""
    codes = [client.get("/health").status_code for _ in range(5)]

    assert codes == [status.HTTP_200_OK] * 5
