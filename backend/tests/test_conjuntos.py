from app.models.conjunto import Conjunto
from app.utils.text import normalize_text


async def _crear(session, nombre: str, etapa: int, **extra):
    conjunto = Conjunto(
        nombre=nombre,
        nombre_normalizado=normalize_text(nombre),
        etapa=etapa,
        **extra,
    )
    session.add(conjunto)
    await session.commit()
    return conjunto


async def test_buscar_conjuntos_por_nombre(client, session):
    await _crear(session, "Agapanto I", 1)
    await _crear(session, "Agapanto II", 1)
    await _crear(session, "Bambú", 3)

    respuesta = await client.get("/api/v1/conjuntos", params={"q": "agapanto"})

    assert respuesta.status_code == 200
    data = respuesta.json()
    assert data["total"] == 2
    assert [item["nombre"] for item in data["items"]] == [
        "Agapanto I",
        "Agapanto II",
    ]


async def test_busqueda_ignora_acentos(client, session):
    await _crear(session, "Bambú", 3)

    respuesta = await client.get("/api/v1/conjuntos", params={"q": "bambu"})

    assert respuesta.status_code == 200
    assert respuesta.json()["total"] == 1
    assert respuesta.json()["items"][0]["nombre"] == "Bambú"


async def test_busqueda_incluye_referencia(client, session):
    await _crear(session, "Geranio", 1, referencia="calle del sena")
    await _crear(session, "Girasol", 1, referencia="detrás de miraflores")

    respuesta = await client.get("/api/v1/conjuntos", params={"q": "miraflores"})

    assert respuesta.status_code == 200
    assert respuesta.json()["total"] == 1
    assert respuesta.json()["items"][0]["nombre"] == "Girasol"


async def test_busca_numero_dicho_como_romano(client, session):
    await _crear(session, "Conjunto Gardenia II", 1)
    await _crear(session, "Conjunto Gardenia III", 1)

    respuesta = await client.get(
        "/api/v1/conjuntos", params={"q": "gardenia dos"}
    )

    assert respuesta.status_code == 200
    assert [item["nombre"] for item in respuesta.json()["items"]] == [
        "Conjunto Gardenia II"
    ]


async def test_busca_romano_como_cifra(client, session):
    await _crear(session, "Conjunto Gardenia 2", 1)
    await _crear(session, "Conjunto Gardenia 3", 1)

    respuesta = await client.get(
        "/api/v1/conjuntos", params={"q": "gardenia ii"}
    )

    assert respuesta.status_code == 200
    assert [item["nombre"] for item in respuesta.json()["items"]] == [
        "Conjunto Gardenia 2"
    ]


async def test_busca_ordinal_dicho(client, session):
    await _crear(session, "Conjunto Gardenia II", 1)

    respuesta = await client.get(
        "/api/v1/conjuntos", params={"q": "gardenia segunda"}
    )

    assert respuesta.status_code == 200
    assert [item["nombre"] for item in respuesta.json()["items"]] == [
        "Conjunto Gardenia II"
    ]


async def test_filtra_por_etapa_y_limita(client, session):
    await _crear(session, "Agapanto I", 1)
    await _crear(session, "Agapanto II", 1)
    await _crear(session, "Agapanto III", 2)

    respuesta = await client.get(
        "/api/v1/conjuntos",
        params={"etapa": 1, "limit": 1},
    )

    assert respuesta.status_code == 200
    data = respuesta.json()
    assert data["total"] == 2
    assert data["limit"] == 1
    assert len(data["items"]) == 1
    assert data["items"][0]["etapa"] == 1
