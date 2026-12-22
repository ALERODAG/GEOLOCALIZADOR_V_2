from sqlalchemy import func, select

from app.models.cache_rutas import CacheRutas
from app.services.routing_service import RoutingService


async def test_matriz_y_cache_de_tramos(session, fake_providers):
    service = RoutingService(fake_providers.router)
    coordenadas = [
        (4.60, -74.10),
        (4.61, -74.11),
        (4.62, -74.12),
    ]

    first = await service.obtener_matriz(session, coordenadas)
    await session.commit()

    assert len(first.distancias) == 3
    assert first.distancias[0][1] > 0
    assert first.duraciones[0][1] > 0
    assert fake_providers.router.matrix_calls == 1

    total = await session.execute(select(func.count(CacheRutas.id)))
    assert total.scalar_one() == 6

    second = await service.obtener_matriz(session, coordenadas)
    assert second.distancias == first.distancias
    assert fake_providers.router.matrix_calls == 1


async def test_matriz_grande_por_bloques_cubre_todas_las_distancias(
    session, fake_providers
):
    service = RoutingService(fake_providers.router)
    coordenadas = [
        (4.60 + indice * 0.0001, -74.10 - indice * 0.0001)
        for indice in range(91)
    ]

    result = await service.obtener_matriz(session, coordenadas)

    assert len(result.distancias) == 91
    assert fake_providers.router.matrix_calls == 9
    assert all(
        result.distancias[i][j] > 0
        for i in range(91)
        for j in range(91)
        if i != j
    )


async def test_matriz_de_un_solo_punto(session, fake_providers):
    service = RoutingService(fake_providers.router)
    result = await service.obtener_matriz(session, [(4.6, -74.1)])

    assert result.distancias == [[0.0]]
    assert fake_providers.router.matrix_calls == 0


async def test_matriz_pequena_para_optimizacion_usa_tramos_reales_y_cache(
    session,
    fake_providers,
):
    service = RoutingService(fake_providers.router)
    coordenadas = [
        (4.60, -74.10),
        (4.61, -74.11),
        (4.62, -74.12),
    ]

    first = await service.obtener_matriz_para_optimizacion(session, coordenadas)
    await session.commit()

    assert fake_providers.router.matrix_calls == 0
    assert fake_providers.router.route_calls == 6
    assert first.distancias[0][1] > 0
    assert first.duraciones[0][1] > 0

    total = await session.execute(select(func.count(CacheRutas.id)))
    assert total.scalar_one() == 6

    second = await service.obtener_matriz_para_optimizacion(session, coordenadas)
    assert second.distancias == first.distancias
    assert fake_providers.router.route_calls == 6


async def test_matriz_grande_para_optimizacion_usa_matriz(
    session,
    fake_providers,
):
    service = RoutingService(fake_providers.router)
    coordenadas = [
        (4.60 + indice * 0.0001, -74.10 - indice * 0.0001)
        for indice in range(9)
    ]

    result = await service.obtener_matriz_para_optimizacion(session, coordenadas)

    assert len(result.distancias) == 9
    assert fake_providers.router.matrix_calls == 1
    assert fake_providers.router.route_calls == 0
