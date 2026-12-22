from app.models.conjunto import Conjunto


async def crear_direccion(client, **overrides):
    payload = {
        "nombre": "Casa",
        "direccion_original": "Calle 10 # 20-30",
        "ciudad": "Bogotá",
        "pais": "Colombia",
    }
    payload.update(overrides)
    return await client.post("/api/v1/direcciones", json=payload)


async def test_crear_direccion_con_geocodificacion(client, fake_providers):
    response = await crear_direccion(client)

    assert response.status_code == 201
    data = response.json()
    assert data["nombre"] == "Casa"
    assert data["latitud"] is not None
    assert data["longitud"] is not None
    assert data["proveedor_geocodificacion"] == "fake"
    assert fake_providers.geocoder.calls == 1


async def test_crear_direccion_manual_no_geocodifica(client, fake_providers):
    response = await crear_direccion(
        client,
        latitud=4.65,
        longitud=-74.05,
        direccion_original="Carrera 7 # 45-10",
    )

    assert response.status_code == 201
    data = response.json()
    assert data["proveedor_geocodificacion"] == "manual"
    assert data["latitud"] == 4.65
    assert fake_providers.geocoder.calls == 0


async def test_direccion_duplicada_no_duplica(client):
    first = await crear_direccion(client)
    second = await crear_direccion(client, nombre="Otra casa")

    assert first.status_code == 201
    assert second.status_code == 201
    assert first.json()["id"] == second.json()["id"]


async def test_listar_buscar_y_obtener(client):
    first = (await crear_direccion(client)).json()
    second = (
        await crear_direccion(
            client,
            nombre="Oficina",
            direccion_original="Avenida 68 # 22-11",
        )
    ).json()

    listado = await client.get("/api/v1/direcciones")
    assert listado.status_code == 200
    assert listado.json()["total"] == 2

    busqueda = await client.get("/api/v1/direcciones/buscar", params={"q": "Oficina"})
    assert busqueda.status_code == 200
    assert busqueda.json()["total"] == 1
    assert busqueda.json()["items"][0]["id"] == second["id"]

    detalle = await client.get(f"/api/v1/direcciones/{first['id']}")
    assert detalle.status_code == 200
    assert detalle.json()["nombre"] == "Casa"


async def test_actualizar_direccion_regeocodifica(client, fake_providers):
    direccion = (await crear_direccion(client)).json()
    anteriores = fake_providers.geocoder.calls

    response = await client.put(
        f"/api/v1/direcciones/{direccion['id']}",
        json={
            "direccion_original": "Calle 100 # 15-20",
            "ciudad": "Bogotá",
        },
    )

    assert response.status_code == 200
    assert response.json()["direccion_original"] == "Calle 100 # 15-20"
    assert fake_providers.geocoder.calls == anteriores + 1


async def test_actualizar_solo_nombre_no_regeocodifica(client, fake_providers):
    direccion = (await crear_direccion(client)).json()
    anteriores = fake_providers.geocoder.calls

    response = await client.put(
        f"/api/v1/direcciones/{direccion['id']}",
        json={
            "nombre": "Casa principal",
            "direccion_original": direccion["direccion_original"],
            "ciudad": direccion["ciudad"],
            "departamento": direccion["departamento"],
            "pais": direccion["pais"],
        },
    )

    assert response.status_code == 200
    assert response.json()["nombre"] == "Casa principal"
    assert fake_providers.geocoder.calls == anteriores


async def test_actualizar_coordenadas_manuales(client):
    direccion = (await crear_direccion(client)).json()
    response = await client.put(
        f"/api/v1/direcciones/{direccion['id']}",
        json={"latitud": 4.7, "longitud": -74.0},
    )

    assert response.status_code == 200
    assert response.json()["latitud"] == 4.7
    assert response.json()["proveedor_geocodificacion"] == "manual"


async def test_eliminar_direccion_es_logico(client):
    direccion = (await crear_direccion(client)).json()

    response = await client.delete(f"/api/v1/direcciones/{direccion['id']}")
    assert response.status_code == 204

    detalle = await client.get(f"/api/v1/direcciones/{direccion['id']}")
    assert detalle.status_code == 404

    listado = await client.get("/api/v1/direcciones")
    assert listado.json()["total"] == 0


async def test_eliminar_direccion_la_desvincula_de_recorridos(client):
    direccion = (
        await crear_direccion(client, latitud=4.65, longitud=-74.05)
    ).json()
    recorrido = (
        await client.post(
            "/api/v1/recorridos",
            json={
                "nombre": "Ruta",
                "latitud_origen": 4.6,
                "longitud_origen": -74.1,
                "direccion_ids": [direccion["id"]],
                "modalidad": "distancia",
                "volver_origen": False,
            },
        )
    ).json()

    response = await client.delete(f"/api/v1/direcciones/{direccion['id']}")

    assert response.status_code == 204
    detalle = await client.get(f"/api/v1/recorridos/{recorrido['id']}")
    assert detalle.json()["destinos"] == []


async def test_eliminar_todas_las_direcciones(client):
    primera = (await crear_direccion(client, latitud=4.65, longitud=-74.05)).json()
    segunda = (await crear_direccion(client, latitud=4.66, longitud=-74.06)).json()
    recorrido = (
        await client.post(
            "/api/v1/recorridos",
            json={
                "nombre": "Ruta",
                "latitud_origen": 4.6,
                "longitud_origen": -74.1,
                "direccion_ids": [primera["id"], segunda["id"]],
                "modalidad": "distancia",
                "volver_origen": False,
            },
        )
    ).json()

    response = await client.delete("/api/v1/direcciones")

    assert response.status_code == 204
    listado = await client.get("/api/v1/direcciones")
    assert listado.json()["total"] == 0
    detalle = await client.get(f"/api/v1/recorridos/{recorrido['id']}")
    assert detalle.json()["destinos"] == []


async def test_error_proveedor_geografico(client, fake_providers):
    fake_providers.geocoder.error = True
    response = await crear_direccion(client)

    assert response.status_code == 502
    assert response.json()["error"]["codigo"] == "PROVEEDOR_GEOGRAFICO_NO_DISPONIBLE"


async def test_crear_direccion_usa_coordenadas_del_catalogo(
    client,
    session,
    fake_providers,
):
    session.add(
        Conjunto(
            nombre="Caobo",
            nombre_normalizado="caobo",
            etapa=10,
            latitud=4.600592008979107,
            longitud=-74.21388204906259,
        )
    )
    await session.commit()

    response = await client.post(
        "/api/v1/direcciones",
        json={
            "nombre": "Caobo",
            "direccion_original": "caobo",
            "pais": "Colombia",
        },
    )

    assert response.status_code == 201
    data = response.json()
    assert data["latitud"] == 4.600592008979107
    assert data["longitud"] == -74.21388204906259
    assert data["proveedor_geocodificacion"] == "catalogo"
    assert data["identificador_geografico"] == "conjunto:1"
    assert fake_providers.geocoder.calls == 0


async def test_geocodificacion_reintenta_con_ciudad(client, fake_providers):
    fake_providers.geocoder.requires_city = True

    response = await client.post(
        "/api/v1/direcciones",
        json={
            "nombre": "Caobo",
            "direccion_original": "caobo",
            "pais": "Colombia",
        },
    )

    assert response.status_code == 201
    data = response.json()
    assert data["latitud"] is not None
    assert data["longitud"] is not None
    assert fake_providers.geocoder.calls == 2


async def test_direccion_no_encontrada(client, fake_providers):
    fake_providers.geocoder.empty = True
    response = await crear_direccion(client)

    assert response.status_code == 422
    assert response.json()["error"]["codigo"] == "DIRECCION_NO_ENCONTRADA"


async def test_validacion_de_coordenadas_incompletas(client):
    response = await crear_direccion(client, latitud=4.6)

    assert response.status_code == 422
    assert response.json()["error"]["codigo"] == "ERROR_VALIDACION"
