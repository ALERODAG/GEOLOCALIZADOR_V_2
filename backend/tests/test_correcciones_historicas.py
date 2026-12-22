import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.models.recorrido_calculo import RecorridoCalculo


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


async def preparar_recorrido(client):
    d1 = await crear_direccion(client, "Uno", 4.61, -74.11)
    d2 = await crear_direccion(client, "Dos", 4.62, -74.12)
    d3 = await crear_direccion(client, "Tres", 4.63, -74.13)
    response = await client.post(
        "/api/v1/recorridos",
        json={
            "nombre": "Recorrido histórico",
            "latitud_origen": 4.60,
            "longitud_origen": -74.10,
            "direccion_ids": [d1["id"], d2["id"], d3["id"]],
            "modalidad": "distancia",
            "volver_origen": False,
        },
    )
    assert response.status_code == 201
    recorrido = response.json()
    optimizada = await client.post(
        f"/api/v1/recorridos/{recorrido['id']}/optimizar",
        json={},
    )
    assert optimizada.status_code == 200
    return recorrido, optimizada.json()


async def obtener_calculo(client, recorrido_id):
    listado = await client.get(f"/api/v1/recorridos/{recorrido_id}/calculos")
    assert listado.status_code == 200
    return listado.json()["items"][0]


async def proponer(client, recorrido_id, **overrides):
    payload = {"motivo": "Regla de cálculo mal configurada"}
    payload.update(overrides)
    return await client.post(
        f"/api/v1/recorridos/{recorrido_id}/correcciones",
        json=payload,
    )


async def test_optimizar_registra_calculo_historico(client):
    recorrido, ruta = await preparar_recorrido(client)
    item = await obtener_calculo(client, recorrido["id"])

    assert item["version"] == ruta["version"]
    assert item["tipo"] == "operativo"
    assert item["superado"] is False
    assert item["regla_version"]

    detalle = await client.get(
        f"/api/v1/recorridos/{recorrido['id']}/calculos/{item['id']}"
    )
    assert detalle.status_code == 200
    calculo = detalle.json()
    assert calculo["matriz_disponible"] is True
    assert calculo["matriz_hash"]
    assert calculo["hash_insumos"]
    assert calculo["hash_resultado"]
    assert calculo["regla_config"]["modalidad"] == "distancia"
    assert len(calculo["destinos"]) == 3
    assert len(calculo["orden_resultante"]) == 3


async def test_proponer_no_modifica_recorrido(client):
    recorrido, _ = await preparar_recorrido(client)
    antes = (
        await client.get(f"/api/v1/recorridos/{recorrido['id']}")
    ).json()

    response = await proponer(client, recorrido["id"], modalidad="tiempo")
    assert response.status_code == 201
    correccion = response.json()
    assert correccion["estado"] == "propuesta"
    assert correccion["regla_corregida"]["modalidad"] == "tiempo"
    assert "delta_distancia" in correccion["diff"]
    assert correccion["calculo_corregido_id"] is not None

    despues = (
        await client.get(f"/api/v1/recorridos/{recorrido['id']}")
    ).json()
    assert despues["version"] == antes["version"]
    assert despues["distancia_total"] == antes["distancia_total"]
    assert despues["tiempo_estimado"] == antes["tiempo_estimado"]
    assert despues["estado"] == antes["estado"]
    assert [
        (d["direccion_id"], d["estado_visita"], d["orden_visita"])
        for d in despues["destinos"]
    ] == [
        (d["direccion_id"], d["estado_visita"], d["orden_visita"])
        for d in antes["destinos"]
    ]


async def test_flujo_aprobar_aplicar_y_revertir(client):
    recorrido, _ = await preparar_recorrido(client)
    calculo = await obtener_calculo(client, recorrido["id"])

    propuesta = (await proponer(client, recorrido["id"])).json()
    correccion_id = propuesta["id"]

    sin_aprobar = await client.post(
        f"/api/v1/correcciones/{correccion_id}/aplicar",
        json={"actor": "auditor"},
    )
    assert sin_aprobar.status_code == 409

    aprobada = await client.post(
        f"/api/v1/correcciones/{correccion_id}/aprobar",
        json={"actor": "comité", "observaciones": "Revisado"},
    )
    assert aprobada.status_code == 200
    assert aprobada.json()["estado"] == "aprobada"
    assert aprobada.json()["aprobado_por"] == "comité"

    aplicada = await client.post(
        f"/api/v1/correcciones/{correccion_id}/aplicar",
        json={"actor": "operador"},
    )
    assert aplicada.status_code == 200
    assert aplicada.json()["estado"] == "aplicada"

    original = await client.get(
        f"/api/v1/recorridos/{recorrido['id']}/calculos/{calculo['id']}"
    )
    assert original.json()["superado"] is True

    detalle = await client.get(f"/api/v1/correcciones/{correccion_id}")
    eventos = detalle.json()["eventos"]
    assert [evento["accion"] for evento in eventos] == [
        "propuesta",
        "aprobada",
        "aplicada",
    ]
    assert eventos[0]["hash_anterior"] is None
    assert eventos[1]["hash_anterior"] == eventos[0]["hash_evento"]
    assert eventos[2]["hash_anterior"] == eventos[1]["hash_evento"]

    revertida = await client.post(
        f"/api/v1/correcciones/{correccion_id}/revertir",
        json={"actor": "comité", "motivo": "Se revierte la decisión"},
    )
    assert revertida.status_code == 200
    assert revertida.json()["estado"] == "revertida"

    original = await client.get(
        f"/api/v1/recorridos/{recorrido['id']}/calculos/{calculo['id']}"
    )
    assert original.json()["superado"] is False

    detalle = await client.get(f"/api/v1/correcciones/{correccion_id}")
    eventos = detalle.json()["eventos"]
    assert [evento["accion"] for evento in eventos] == [
        "propuesta",
        "aprobada",
        "aplicada",
        "revertida",
    ]
    for anterior, actual in zip(eventos, eventos[1:]):
        assert actual["hash_anterior"] == anterior["hash_evento"]


async def test_correccion_rechazada_no_se_aplica(client):
    recorrido, _ = await preparar_recorrido(client)
    correccion = (await proponer(client, recorrido["id"])).json()

    rechazada = await client.post(
        f"/api/v1/correcciones/{correccion['id']}/rechazar",
        json={"actor": "comité", "motivo": "No hay error demostrado"},
    )
    assert rechazada.status_code == 200
    assert rechazada.json()["estado"] == "rechazada"

    aplicar = await client.post(
        f"/api/v1/correcciones/{correccion['id']}/aplicar",
        json={"actor": "operador"},
    )
    assert aplicar.status_code == 409

    detalle = await client.get(f"/api/v1/correcciones/{correccion['id']}")
    assert [e["accion"] for e in detalle.json()["eventos"]] == [
        "propuesta",
        "rechazada",
    ]


async def test_no_se_aplican_dos_correcciones_al_mismo_calculo(client):
    recorrido, _ = await preparar_recorrido(client)
    primera = (await proponer(client, recorrido["id"])).json()
    segunda = (await proponer(client, recorrido["id"])).json()

    for correccion in (primera, segunda):
        await client.post(
            f"/api/v1/correcciones/{correccion['id']}/aprobar",
            json={"actor": "comité"},
        )

    ok = await client.post(
        f"/api/v1/correcciones/{primera['id']}/aplicar",
        json={"actor": "operador"},
    )
    assert ok.status_code == 200

    conflicto = await client.post(
        f"/api/v1/correcciones/{segunda['id']}/aplicar",
        json={"actor": "operador"},
    )
    assert conflicto.status_code == 409
    assert conflicto.json()["error"]["codigo"] == "CALCULO_YA_CORREGIDO"


async def test_regla_invalida_no_crea_correccion(client):
    recorrido, _ = await preparar_recorrido(client)
    response = await proponer(client, recorrido["id"], max_destinos=1)
    assert response.status_code == 422
    assert response.json()["error"]["codigo"] == "REGLA_INVALIDA"

    listado = await client.get("/api/v1/correcciones")
    assert listado.json()["total"] == 0


async def test_eliminar_recorrido_conserva_historico(client, session):
    recorrido, _ = await preparar_recorrido(client)
    calculo = await obtener_calculo(client, recorrido["id"])

    eliminado = await client.delete(f"/api/v1/recorridos/{recorrido['id']}")
    assert eliminado.status_code == 204

    guardado = (
        await session.execute(
            select(RecorridoCalculo).where(RecorridoCalculo.id == calculo["id"])
        )
    ).scalar_one()
    assert guardado.recorrido_id is None
    assert guardado.recorrido_nombre == "Recorrido histórico"
    assert guardado.distancia_total == calculo["distancia_total"]


async def test_calculo_historico_es_inmutable(client, session):
    recorrido, _ = await preparar_recorrido(client)
    item = await obtener_calculo(client, recorrido["id"])

    calculo = (
        await session.execute(
            select(RecorridoCalculo).where(RecorridoCalculo.id == item["id"])
        )
    ).scalar_one()

    calculo.distancia_total = 1
    with pytest.raises(IntegrityError):
        await session.commit()
    await session.rollback()

    calculo = (
        await session.execute(
            select(RecorridoCalculo).where(RecorridoCalculo.id == item["id"])
        )
    ).scalar_one()
    await session.delete(calculo)
    with pytest.raises(IntegrityError):
        await session.commit()
    await session.rollback()
