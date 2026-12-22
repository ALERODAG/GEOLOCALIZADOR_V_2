from types import SimpleNamespace

import pytest

from app.core.exceptions import AppError
from app.providers import registry
from app.providers.base import AddressSugerida
from app.services.geocoding_service import GeocodingService
from app.services.ia_geocoding_service import IAGeocodingService
from tests.fakes import FakeCatalogAIProvider


def _sugerencia(
    normalizada: str | None = "Calle 1 # 2-3, Bogotá, Colombia",
    latitud: float | None = 4.60,
    longitud: float | None = -74.10,
    confianza: float = 0.9,
) -> AddressSugerida:
    return AddressSugerida(
        direccion_normalizada=normalizada,
        latitud=latitud,
        longitud=longitud,
        confianza=confianza,
    )


def _ia(
    sugerencia: AddressSugerida | None,
) -> tuple[IAGeocodingService, FakeCatalogAIProvider]:
    provider = FakeCatalogAIProvider()
    provider.geocode_result = sugerencia
    return IAGeocodingService(provider), provider


async def test_sin_proveedor_no_esta_habilitado():
    servicio = IAGeocodingService(None)

    assert servicio.habilitado is False
    assert await servicio.resolver("Calle 1 # 2-3") is None


async def test_descarta_coordenadas_fuera_del_area():
    servicio, _ = _ia(_sugerencia(latitud=10.0, longitud=-60.0))

    resultado = await servicio.resolver("Calle 1 # 2-3")

    assert resultado is not None
    assert resultado.latitud is None
    assert resultado.longitud is None
    assert resultado.direccion_normalizada == "Calle 1 # 2-3, Bogotá, Colombia"


async def test_descarta_coordenadas_de_baja_confianza():
    servicio, _ = _ia(_sugerencia(confianza=0.2))

    resultado = await servicio.resolver("Calle 1 # 2-3")

    assert resultado is not None
    assert resultado.latitud is None
    assert resultado.longitud is None


async def test_cachea_resultados():
    servicio, provider = _ia(_sugerencia())

    primero = await servicio.resolver("Calle 1 # 2-3")
    segundo = await servicio.resolver("Calle 1 # 2-3")

    assert primero == segundo
    assert len(provider.geocode_consultas) == 1


async def test_geocoding_service_ancla_la_direccion_normalizada_con_el_mapa(
    session,
    fake_providers,
):
    fake_providers.geocoder.empty = True
    fake_providers.geocoder.resolver_solo = "# 2-3"
    ia, _ = _ia(_sugerencia(latitud=None, longitud=None))
    service = GeocodingService(fake_providers.geocoder, ia_service=ia)

    resultado = await service.geocodificar(
        session,
        direccion="calle 1 numeral 2 3",
        ciudad="Bogotá",
    )

    assert resultado.proveedor == fake_providers.geocoder.name
    assert resultado.direccion_normalizada.startswith("Calle 1 # 2-3")


async def test_geocoding_service_prefiere_coordenadas_de_ia_para_lugares(
    session,
    fake_providers,
):
    fake_providers.geocoder.empty = True
    fake_providers.geocoder.resolver_solo = "cundinamarca"
    ia, _ = _ia(
        _sugerencia(
            normalizada="Centro Comercial Mercurio, Soacha, Cundinamarca",
            latitud=4.5786,
            longitud=-74.2163,
        )
    )
    service = GeocodingService(fake_providers.geocoder, ia_service=ia)

    resultado = await service.geocodificar(
        session,
        direccion="centro comercial mercurio",
        ciudad="Soacha",
    )

    assert resultado.proveedor == "gemini"
    assert resultado.latitud == 4.5786
    assert resultado.longitud == -74.2163


async def test_geocoding_service_usa_coordenadas_de_ia_si_el_mapa_falla(
    session,
    fake_providers,
):
    fake_providers.geocoder.empty = True
    ia, _ = _ia(_sugerencia())
    service = GeocodingService(fake_providers.geocoder, ia_service=ia)

    resultado = await service.geocodificar(
        session,
        direccion="calle 1 numeral 2 3",
        ciudad="Bogotá",
    )

    assert resultado.proveedor == "gemini"
    assert resultado.latitud == 4.60
    assert resultado.longitud == -74.10
    assert resultado.confianza == 0.9


async def test_resultado_anclado_se_reutiliza_desde_cache(
    session,
    fake_providers,
):
    fake_providers.geocoder.empty = True
    fake_providers.geocoder.resolver_solo = "# 2-3"
    ia, provider = _ia(_sugerencia(latitud=None, longitud=None))
    service = GeocodingService(fake_providers.geocoder, ia_service=ia)

    await service.geocodificar(session, direccion="calle 1 numeral 2 3")
    await session.commit()
    consultas = len(provider.geocode_consultas)
    await service.geocodificar(session, direccion="calle 1 numeral 2 3")

    assert len(provider.geocode_consultas) == consultas


async def test_no_consulta_ia_si_el_proveedor_resuelve(session, fake_providers):
    ia, provider = _ia(_sugerencia())
    service = GeocodingService(fake_providers.geocoder, ia_service=ia)

    await service.geocodificar(session, direccion="Calle 1 # 2-3")

    assert provider.geocode_consultas == []


async def test_fallo_de_ia_no_bloquea_y_devuelve_422(session, fake_providers):
    fake_providers.geocoder.empty = True
    ia, provider = _ia(None)
    provider.geocode_error = True
    service = GeocodingService(fake_providers.geocoder, ia_service=ia)

    with pytest.raises(AppError) as exc_info:
        await service.geocodificar(session, direccion="Calle 1 # 2-3")

    assert exc_info.value.status_code == 422


async def test_registry_usa_google_si_esta_configurado(monkeypatch):
    settings = SimpleNamespace(
        geocoding_provider="google",
        google_maps_api_key="clave-de-prueba",
        nominatim_url="https://nominatim.example",
        nominatim_user_agent="prueba",
    )
    monkeypatch.setattr(registry, "get_settings", lambda: settings)
    registry.get_geocoding_provider.cache_clear()
    try:
        provider = registry.get_geocoding_provider()
        assert provider.name == "google"
        await provider.aclose()
    finally:
        registry.get_geocoding_provider.cache_clear()
