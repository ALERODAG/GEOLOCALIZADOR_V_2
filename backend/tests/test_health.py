async def test_health_root(client):
    response = await client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "estado": "ok",
        "base_datos": "ok",
        "version": "0.1.0",
    }
    assert response.headers.get("X-Request-ID")


async def test_health_v1(client):
    response = await client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json()["estado"] == "ok"


async def test_health_preserves_request_id(client):
    response = await client.get("/health", headers={"X-Request-ID": "prueba-123"})

    assert response.status_code == 200
    assert response.headers["X-Request-ID"] == "prueba-123"
