from functools import lru_cache
from typing import cast

from app.core.config import get_settings
from app.providers.base import (
    AddressAIProvider,
    CatalogAIProvider,
    GeocodingProvider,
    RoutingProvider,
)
from app.providers.gemini import build_gemini_catalog_provider
from app.providers.mapbox_provider import (
    build_mapbox_geocoding_provider,
    build_mapbox_routing_provider,
)
from app.providers.nominatim import (
    GoogleGeocodingProvider,
    NominatimGeocodingProvider,
)


@lru_cache
def get_geocoding_provider() -> GeocodingProvider:
    settings = get_settings()
    proveedor = settings.geocoding_provider.strip().lower()
    if proveedor == "google" and settings.google_maps_api_key:
        return GoogleGeocodingProvider(settings.google_maps_api_key)
    if proveedor == "nominatim":
        return NominatimGeocodingProvider(
            settings.nominatim_url,
            settings.nominatim_user_agent,
        )
    return build_mapbox_geocoding_provider()


@lru_cache
def get_routing_provider() -> RoutingProvider:
    return build_mapbox_routing_provider()


@lru_cache
def get_catalog_ai_provider() -> CatalogAIProvider | None:
    settings = get_settings()
    if not settings.gemini_enabled or not settings.gemini_api_key.strip():
        return None
    return build_gemini_catalog_provider()


@lru_cache
def get_address_ai_provider() -> AddressAIProvider | None:
    return cast(AddressAIProvider | None, get_catalog_ai_provider())


async def close_providers() -> None:
    geocoder = get_geocoding_provider()
    router = get_routing_provider()
    ai = get_catalog_ai_provider()
    await geocoder.aclose()
    await router.aclose()
    if ai is not None:
        await ai.aclose()
    get_geocoding_provider.cache_clear()
    get_routing_provider.cache_clear()
    get_catalog_ai_provider.cache_clear()
    get_address_ai_provider.cache_clear()