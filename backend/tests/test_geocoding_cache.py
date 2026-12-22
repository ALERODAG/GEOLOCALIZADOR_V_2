import pytest

from app.core.exceptions import AppError
from app.services.geocoding_service import GeocodingService


async def test_cache_geografico_evita_segunda_consulta(session, fake_providers):
    service = GeocodingService(fake_providers.geocoder)

    first = await service.geocodificar(
        session,
        direccion="Calle 1 # 2-3",
        ciudad="Bogotá",
        pais="Colombia",
    )
    await session.commit()

    second = await service.geocodificar(
        session,
        direccion="Calle 1 # 2-3",
        ciudad="Bogotá",
        pais="Colombia",
    )

    assert first.latitud == second.latitud
    assert fake_providers.geocoder.calls == 1


async def test_fallo_de_proveedor_geografico(session, fake_providers):
    fake_providers.geocoder.error = True
    service = GeocodingService(fake_providers.geocoder)

    with pytest.raises(AppError) as exc_info:
        await service.geocodificar(session, direccion="Calle 1")

    assert exc_info.value.status_code == 502


async def test_direccion_inexistente(session, fake_providers):
    fake_providers.geocoder.empty = True
    service = GeocodingService(fake_providers.geocoder)

    with pytest.raises(AppError) as exc_info:
        await service.geocodificar(session, direccion="Dirección inexistente")

    assert exc_info.value.status_code == 422
