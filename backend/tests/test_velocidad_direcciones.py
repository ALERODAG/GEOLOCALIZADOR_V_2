import time

from app.models.direccion import Direccion


def _segundos(inicio: float) -> float:
    return time.perf_counter() - inicio


async def test_velocidad_crear_direccion(client):
    inicio = time.perf_counter()
    response = await client.post(
        "/api/v1/direcciones",
        json={
            "nombre": "Casa",
            "direccion_original": "Calle 10 # 20-30",
            "ciudad": "Bogotá",
            "pais": "Colombia",
        },
    )
    transcurrido = _segundos(inicio)

    print(f"[velocidad] crear dirección: {transcurrido * 1000:.1f} ms")
    assert response.status_code == 201
    assert transcurrido < 1.0


async def test_velocidad_listar_direcciones(client, session):
    session.add_all(
        Direccion(
            nombre=f"Conjunto {indice}",
            direccion_original=f"Dirección {indice}",
            direccion_normalizada=f"direccion {indice}",
            hash_dedupe=f"velocidad-{indice}",
            latitud=4.6 + indice / 100000,
            longitud=-74.1 - indice / 100000,
            activo=True,
        )
        for indice in range(200)
    )
    await session.commit()

    inicio = time.perf_counter()
    response = await client.get("/api/v1/direcciones", params={"limit": 200})
    transcurrido = _segundos(inicio)

    print(f"[velocidad] listar 200 direcciones: {transcurrido * 1000:.1f} ms")
    assert response.status_code == 200
    assert len(response.json()["items"]) == 200
    assert transcurrido < 1.5


async def test_velocidad_buscar_direcciones(client, session):
    session.add_all(
        Direccion(
            nombre=f"Conjunto {indice}",
            direccion_original=f"Dirección {indice}",
            direccion_normalizada=f"direccion {indice}",
            hash_dedupe=f"busqueda-{indice}",
            activo=True,
        )
        for indice in range(200)
    )
    await session.commit()

    inicio = time.perf_counter()
    response = await client.get(
        "/api/v1/direcciones/buscar", params={"q": "conjunto", "limit": 200}
    )
    transcurrido = _segundos(inicio)

    print(f"[velocidad] buscar 200 direcciones: {transcurrido * 1000:.1f} ms")
    assert response.status_code == 200
    assert len(response.json()["items"]) == 200
    assert transcurrido < 1.0


async def test_velocidad_recalcular_ruta(client):
    direccion_ids = []
    for indice in range(5):
        respuesta = await client.post(
            "/api/v1/direcciones",
            json={
                "nombre": f"Conjunto {indice}",
                "direccion_original": f"Dirección {indice}",
                "latitud": 4.62 + indice / 1000,
                "longitud": -74.12 - indice / 1000,
            },
        )
        direccion_ids.append(respuesta.json()["id"])

    recorrido = (
        await client.post(
            "/api/v1/recorridos",
            json={
                "nombre": "Ruta velocidad",
                "latitud_origen": 4.61,
                "longitud_origen": -74.11,
                "direccion_ids": direccion_ids,
                "modalidad": "distancia",
                "volver_origen": False,
            },
        )
    ).json()

    inicio = time.perf_counter()
    response = await client.post(
        f"/api/v1/recorridos/{recorrido['id']}/recalcular",
        json={"ubicacion": {"latitud": 4.615, "longitud": -74.115}},
    )
    transcurrido = _segundos(inicio)

    print(f"[velocidad] recalcular ruta con 5 destinos: {transcurrido * 1000:.1f} ms")
    assert response.status_code == 200
    assert transcurrido < 1.5
