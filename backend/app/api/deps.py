from __future__ import annotations

from functools import lru_cache

from fastapi import Depends

from app.providers.base import CatalogAIProvider, GeocodingProvider, RoutingProvider
from app.providers.registry import (
    get_address_ai_provider,
    get_catalog_ai_provider,
)
from app.providers.registry import get_geocoding_provider as _build_geocoder
from app.providers.registry import get_routing_provider as _build_router
from app.services.address_service import AddressService
from app.services.conjunto_catalogo import (
    ConjuntoCatalogoExcel,
    get_catalogo_excel,
)
from app.services.correccion_service import CorreccionService
from app.services.geocoding_service import GeocodingService
from app.services.ia_conjuntos_service import IAConjuntosService
from app.services.ia_geocoding_service import IAGeocodingService
from app.services.location_service import location_service
from app.services.recorrido_service import RecorridoService
from app.services.routing_service import RoutingService


def geocoding_provider() -> GeocodingProvider:
    return _build_geocoder()


def routing_provider() -> RoutingProvider:
    return _build_router()


def get_conjunto_catalogo() -> ConjuntoCatalogoExcel | None:
    return get_catalogo_excel()


@lru_cache
def get_ia_conjuntos_service() -> IAConjuntosService:
    provider: CatalogAIProvider | None = get_catalog_ai_provider()
    return IAConjuntosService(provider)


@lru_cache
def get_ia_geocoding_service() -> IAGeocodingService:
    return IAGeocodingService(get_address_ai_provider())


def get_address_service(
    provider: GeocodingProvider = Depends(geocoding_provider),
    catalogo: ConjuntoCatalogoExcel | None = Depends(get_conjunto_catalogo),
    ia: IAConjuntosService | None = Depends(get_ia_conjuntos_service),
    ia_geocoding: IAGeocodingService | None = Depends(get_ia_geocoding_service),
) -> AddressService:
    return AddressService(
        geocoding_service=GeocodingService(provider, ia_service=ia_geocoding),
        conjunto_catalogo=catalogo,
        ia_conjuntos=ia,
    )



def get_recorrido_service(
    provider: RoutingProvider = Depends(routing_provider),
) -> RecorridoService:
    return RecorridoService(
        routing_service=RoutingService(provider),
        location_service=location_service,
    )


def get_correccion_service() -> CorreccionService:
    return CorreccionService()
