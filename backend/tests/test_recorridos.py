async def crear_direccion(client, nombre, latitud, longitud):
    response = await client.post(
        "/api/v1/direcciones",
        json={
            "nombre": nombre,
            "direccion_original": f"Dirección {nombre}",
            "latitud": latitud,
            "longitud": longitud,
        },
    )
    assert response.status_code == 201
    return response.json()


async def crear_recorrido(client, direccion_ids, *, nombre="Recorrido de prueba"):
    response = await client.post(
        "/api/v1/recorridos",
        json={
            "nombre": nombre,
            "latitud_origen": 4.60,
            "longitud_origen": -74.10,
            "direccion_ids": direccion_ids,
            "modalidad": "distancia",
            "volver_origen": False,
        },
    )
    assert response.status_code == 201
    return response.json()


async def preparar_recorrido(client):
    d1 = await crear_direccion(client, "Uno", 4.61, -74.11)
    d2 = await crear_direccion(client, "Dos", 4.62, -74.12)
    d3 = await crear_direccion(client, "Tres", 4.63, -74.13)
    recorrido = await crear_recorrido(client, [d1["id"], d2["id"], d3["id"]])
    return recorrido, [d1, d2, d3]


async def test_crear_y_optimizar_recorrido(client):
    recorrido, _ = await preparar_recorrido(client)
    assert recorrido["version"] == 1
    assert len(recorrido["destinos"]) == 3

    response = await client.post(
        f"/api/v1/recorridos/{recorrido['id']}/optimizar",
        json={},
    )

    assert response.status_code == 200
    ruta = response.json()
    assert ruta["version"] == 2
    assert ruta["estado"] == "planificado"
    assert len(ruta["destinos"]) == 3
    assert ruta["geometria"]["type"] == "LineString"
    assert ruta["distancia_total"] > 0
    assert ruta["tiempo_estimado"] > 0
    assert ruta["siguiente_destino"] is not None
    assert sum(1 for d in ruta["destinos"] if d["es_siguiente"]) == 1


async def test_agregar_destino_durante_recorrido(client, fake_providers):
    recorrido, _ = await preparar_recorrido(client)
    await client.post(f"/api/v1/recorridos/{recorrido['id']}/optimizar", json={})
    extra = await crear_direccion(client, "Cuatro", 4.59, -74.09)

    response = await client.post(
        f"/api/v1/recorridos/{recorrido['id']}/agregar-destino",
        json={"direccion_id": extra["id"]},
    )

    assert response.status_code == 200
    ruta = response.json()
    assert len(ruta["destinos"]) == 4
    assert any(d["direccion_id"] == extra["id"] for d in ruta["destinos"])
    assert ruta["version"] == 3


async def test_marcar_visitado_y_eliminar_destino(client):
    recorrido, _ = await preparar_recorrido(client)
    ruta = (
        await client.post(f"/api/v1/recorridos/{recorrido['id']}/optimizar", json={})
    ).json()
    siguiente = ruta["siguiente_destino"]

    response = await client.post(
        f"/api/v1/recorridos/{recorrido['id']}/marcar-visitado",
        json={"direccion_id": siguiente["direccion_id"]},
    )
    actualizada = response.json()
    visitado = next(
        d for d in actualizada["destinos"] if d["direccion_id"] == siguiente["direccion_id"]
    )
    assert visitado["estado_visita"] == "visitado"
    assert actualizada["siguiente_destino"]["direccion_id"] != siguiente["direccion_id"]

    pendiente = next(
        d for d in actualizada["destinos"] if d["estado_visita"] == "pendiente"
    )
    response = await client.request(
        "DELETE",
        f"/api/v1/recorridos/{recorrido['id']}/destinos/{pendiente['direccion_id']}",
        json={"version_esperada": actualizada["version"]},
    )

    assert response.status_code == 200
    assert all(
        d["direccion_id"] != pendiente["direccion_id"]
        for d in response.json()["destinos"]
    )


async def test_recalcular_desde_nueva_ubicacion(client):
    recorrido, _ = await preparar_recorrido(client)
    ruta = (
        await client.post(f"/api/v1/recorridos/{recorrido['id']}/optimizar", json={})
    ).json()

    response = await client.post(
        f"/api/v1/recorridos/{recorrido['id']}/recalcular",
        json={
            "version_esperada": ruta["version"],
            "ubicacion": {"latitud": 4.50, "longitud": -74.20},
        },
    )

    assert response.status_code == 200
    nueva = response.json()
    assert nueva["latitud_origen"] == 4.50
    assert nueva["longitud_origen"] == -74.20
    assert nueva["version"] > ruta["version"]


async def test_recalcular_usa_una_sola_matriz(client, fake_providers):
    recorrido, _ = await preparar_recorrido(client)
    await client.post(f"/api/v1/recorridos/{recorrido['id']}/optimizar", json={})

    matriz_antes = fake_providers.router.matrix_calls
    rutas_antes = fake_providers.router.route_calls

    response = await client.post(
        f"/api/v1/recorridos/{recorrido['id']}/recalcular",
        json={"ubicacion": {"latitud": 4.50, "longitud": -74.20}},
    )

    assert response.status_code == 200
    assert fake_providers.router.matrix_calls - matriz_antes == 1
    assert fake_providers.router.route_calls - rutas_antes == 1


async def test_version_desactualizada(client):
    recorrido, _ = await preparar_recorrido(client)
    response = await client.post(
        f"/api/v1/recorridos/{recorrido['id']}/optimizar",
        json={"version_esperada": 999},
    )

    assert response.status_code == 409
    assert response.json()["error"]["codigo"] == "VERSION_DESACTUALIZADA"


async def test_fallo_de_rutas_conserva_ultima_ruta(client, fake_providers):
    recorrido, _ = await preparar_recorrido(client)
    ruta = (
        await client.post(f"/api/v1/recorridos/{recorrido['id']}/optimizar", json={})
    ).json()
    geometria = ruta["geometria"]

    fake_providers.router.fail_route = True
    response = await client.post(
        f"/api/v1/recorridos/{recorrido['id']}/recalcular",
        json={"ubicacion": {"latitud": 4.50, "longitud": -74.20}},
    )

    assert response.status_code == 200
    fallback = response.json()
    assert fallback["stale"] is True
    assert fallback["geometria"] == geometria
    assert fallback["advertencias"]


async def test_fallo_de_rutas_sin_ruta_previa(client, fake_providers):
    recorrido, _ = await preparar_recorrido(client)
    fake_providers.router.fail_route = True

    response = await client.post(
        f"/api/v1/recorridos/{recorrido['id']}/optimizar",
        json={},
    )

    assert response.status_code == 502


async def test_transiciones_de_estado(client):
    recorrido, _ = await preparar_recorrido(client)
    await client.post(f"/api/v1/recorridos/{recorrido['id']}/optimizar", json={})

    for estado in ("en_curso", "pausado", "en_curso", "finalizado"):
        response = await client.put(
            f"/api/v1/recorridos/{recorrido['id']}",
            json={"estado": estado},
        )
        assert response.status_code == 200
        assert response.json()["estado"] == estado

    response = await client.post(
        f"/api/v1/recorridos/{recorrido['id']}/optimizar",
        json={},
    )
    assert response.status_code == 409


async def test_unico_destino_marcado_finaliza_recorrido(client):
    direccion = await crear_direccion(client, "Única", 4.61, -74.11)
    recorrido = await crear_recorrido(client, [direccion["id"]])
    ruta = (
        await client.post(f"/api/v1/recorridos/{recorrido['id']}/optimizar", json={})
    ).json()

    response = await client.post(
        f"/api/v1/recorridos/{recorrido['id']}/marcar-visitado",
        json={"direccion_id": direccion["id"], "version_esperada": ruta["version"]},
    )

    assert response.status_code == 200
    assert response.json()["estado"] == "finalizado"


async def test_get_ruta_y_listado(client):
    recorrido, _ = await preparar_recorrido(client)
    await client.post(f"/api/v1/recorridos/{recorrido['id']}/optimizar", json={})

    ruta = await client.get(f"/api/v1/recorridos/{recorrido['id']}/ruta")
    assert ruta.status_code == 200
    assert ruta.json()["recorrido_id"] == recorrido["id"]

    listado = await client.get("/api/v1/recorridos")
    assert listado.status_code == 200
    assert listado.json()["total"] == 1


async def test_eliminar_recorrido(client):
    recorrido, _ = await preparar_recorrido(client)
    response = await client.delete(f"/api/v1/recorridos/{recorrido['id']}")
    assert response.status_code == 204

    detalle = await client.get(f"/api/v1/recorridos/{recorrido['id']}")
    assert detalle.status_code == 404
