async def test_ubicacion_sin_registro(client):
    response = await client.get("/api/v1/ubicacion/actual")
    assert response.status_code == 404


async def test_actualizar_y_consultar_ubicacion_global(client):
    response = await client.post(
        "/api/v1/ubicacion/actualizar",
        json={"latitud": 4.65, "longitud": -74.05, "precision_metros": 12},
    )
    assert response.status_code == 200
    assert response.json()["latitud"] == 4.65

    consulta = await client.get("/api/v1/ubicacion/actual")
    assert consulta.status_code == 200
    assert consulta.json()["longitud"] == -74.05
    assert consulta.json()["precision_metros"] == 12


async def test_ubicacion_asociada_a_recorrido(client):
    direccion = (
        await client.post(
            "/api/v1/direcciones",
            json={
                "nombre": "Punto",
                "direccion_original": "Calle 1",
                "latitud": 4.61,
                "longitud": -74.11,
            },
        )
    ).json()
    recorrido = (
        await client.post(
            "/api/v1/recorridos",
            json={
                "nombre": "Ruta ubicación",
                "latitud_origen": 4.6,
                "longitud_origen": -74.1,
                "direccion_ids": [direccion["id"]],
            },
        )
    ).json()

    response = await client.post(
        "/api/v1/ubicacion/actualizar",
        json={
            "latitud": 4.62,
            "longitud": -74.12,
            "recorrido_id": recorrido["id"],
        },
    )
    assert response.status_code == 200

    consulta = await client.get(
        "/api/v1/ubicacion/actual",
        params={"recorrido_id": recorrido["id"]},
    )
    assert consulta.status_code == 200
    assert consulta.json()["recorrido_id"] == recorrido["id"]
