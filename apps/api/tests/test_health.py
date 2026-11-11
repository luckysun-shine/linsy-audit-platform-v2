def test_live_health_has_standard_envelope_and_trace(client):
    response = client.get("/api/v2/health/live", headers={"X-Request-ID": "test-request-1"})

    assert response.status_code == 200
    assert response.headers["X-Request-ID"] == "test-request-1"
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    body = response.get_json()
    assert body["code"] == "OK"
    assert body["traceId"] == "test-request-1"
    assert body["data"]["status"] == "UP"


def test_ready_health_checks_database(client):
    response = client.get("/api/v2/health/ready")

    assert response.status_code == 200
    assert response.get_json()["data"]["checks"]["database"] == "UP"


def test_api_not_found_uses_standard_error(client):
    response = client.get("/api/v2/not-found")

    assert response.status_code == 404
    body = response.get_json()
    assert body["code"] == "NOT_FOUND"
    assert body["traceId"] == response.headers["X-Request-ID"]

