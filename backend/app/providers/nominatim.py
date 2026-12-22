import logging

import httpx

from app.core.config import get_settings
from app.providers.base import GeocodeResult, ProviderError

logger = logging.getLogger(__name__)


class NominatimGeocodingProvider:
    name = "nominatim"

    def __init__(self, base_url: str, user_agent: str) -> None:
        self._client = httpx.AsyncClient(
            base_url=base_url.rstrip("/"),
            headers={"User-Agent": user_agent, "Accept-Language": "es"},
            timeout=httpx.Timeout(12.0),
        )

    async def geocode(
        self,
        direccion: str,
        ciudad: str | None = None,
        pais: str | None = None,
    ) -> GeocodeResult | None:
        query = ", ".join(part for part in (direccion, ciudad, pais) if part)
        settings = get_settings()
        params = {
            "q": query,
            "format": "jsonv2",
            "addressdetails": 1,
            "limit": 1,
        }
        if settings.geocoding_bbox:
            try:
                min_lon, min_lat, max_lon, max_lat = (
                    float(valor.strip())
                    for valor in settings.geocoding_bbox.split(",")
                )
            except ValueError:
                logger.warning("GEOCODING_BBOX inválido: %s", settings.geocoding_bbox)
            else:
                params["viewbox"] = f"{min_lon},{max_lat},{max_lon},{min_lat}"
                params["bounded"] = 1
        try:
            response = await self._client.get("/search", params=params)
            response.raise_for_status()
        except httpx.HTTPError as exc:
            logger.warning("Error consultando Nominatim: %s", exc)
            raise ProviderError("No fue posible consultar Nominatim.") from exc

        data = response.json()
        if not data:
            return None

        item = data[0]
        address = item.get("address", {})
        try:
            return GeocodeResult(
                direccion_normalizada=item.get("display_name", query),
                latitud=float(item["lat"]),
                longitud=float(item["lon"]),
                proveedor=self.name,
                identificador=str(item.get("place_id") or ""),
                ciudad=(
                    address.get("city")
                    or address.get("town")
                    or address.get("village")
                    or address.get("municipality")
                ),
                departamento=address.get("state") or address.get("region"),
                pais=address.get("country"),
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise ProviderError("Nominatim devolvió una respuesta inválida.") from exc

    async def aclose(self) -> None:
        await self._client.aclose()


class GoogleGeocodingProvider:
    name = "google"

    def __init__(self, api_key: str) -> None:
        self._api_key = api_key
        self._client = httpx.AsyncClient(
            base_url="https://maps.googleapis.com",
            timeout=httpx.Timeout(12.0),
        )

    async def geocode(
        self,
        direccion: str,
        ciudad: str | None = None,
        pais: str | None = None,
    ) -> GeocodeResult | None:
        query = ", ".join(part for part in (direccion, ciudad, pais) if part)
        try:
            response = await self._client.get(
                "/maps/api/geocode/json",
                params={"address": query, "key": self._api_key, "language": "es"},
            )
            response.raise_for_status()
        except httpx.HTTPError as exc:
            logger.warning("Error consultando Google Geocoding: %s", exc)
            raise ProviderError("No fue posible consultar Google Geocoding.") from exc

        data = response.json()
        if data.get("status") == "ZERO_RESULTS" or not data.get("results"):
            return None
        if data.get("status") != "OK":
            raise ProviderError(
                f"Google Geocoding respondió con estado {data.get('status')}."
            )

        item = data["results"][0]
        components = {
            component["types"][0]: component["long_name"]
            for component in item.get("address_components", [])
            if component.get("types")
        }
        location = item["geometry"]["location"]
        return GeocodeResult(
            direccion_normalizada=item.get("formatted_address", query),
            latitud=float(location["lat"]),
            longitud=float(location["lng"]),
            proveedor=self.name,
            identificador=item.get("place_id"),
            ciudad=components.get("locality") or components.get("administrative_area_level_2"),
            departamento=components.get("administrative_area_level_1"),
            pais=components.get("country"),
        )

    async def aclose(self) -> None:
        await self._client.aclose()


def build_geocoding_provider():
    settings = get_settings()
    if settings.geocoding_provider == "google" and settings.google_maps_api_key:
        return GoogleGeocodingProvider(settings.google_maps_api_key)
    return NominatimGeocodingProvider(
        settings.nominatim_url,
        settings.nominatim_user_agent,
    )
