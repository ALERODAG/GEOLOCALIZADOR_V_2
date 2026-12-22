import logging
from urllib.parse import quote

import httpx

from app.core.config import get_settings
from app.providers.base import (
    GeocodeResult,
    MatrixResult,
    ProviderError,
    RouteLeg,
    RouteResult,
)
from app.utils.geo import haversine_m
from app.utils.text import normalize_text

logger = logging.getLogger(__name__)

_PALABRAS_GENERICAS = {
    "calle",
    "carrera",
    "carr",
    "cra",
    "cll",
    "avenida",
    "av",
    "transversal",
    "diagonal",
    "via",
    "centro",
    "comercial",
    "parque",
    "principal",
    "conjunto",
    "residencial",
    "barrio",
    "urbanizacion",
    "etapa",
    "torre",
    "bloque",
    "manzana",
}


def _tokens(texto: str) -> set[str]:
    partes = normalize_text(texto).replace("-", " ").split()
    return {
        token
        for token in partes
        if len(token) >= 2 and (token.isalnum())
    }


def _coincidencia_relevante(texto_candidato: str, consulta: str) -> bool:
    comunes = _tokens(texto_candidato) & _tokens(consulta)
    if not comunes:
        return False
    return any(
        token.isdigit() or token not in _PALABRAS_GENERICAS
        for token in comunes
    )


class MapboxGeocodingProvider:
    name = "mapbox"

    def __init__(self, access_token: str) -> None:
        if not access_token:
            raise ValueError("MAPBOX_ACCESS_TOKEN is required for Mapbox geocoding.")
        self._token = access_token
        self._client = httpx.AsyncClient(
            base_url="https://api.mapbox.com",
            timeout=httpx.Timeout(12.0),
        )

    async def geocode(self, direccion: str, ciudad: str | None = None, pais: str | None = None) -> GeocodeResult | None:
        query = direccion
        if ciudad:
            query += f", {ciudad}"
        if pais and pais != "Colombia":
            query += f", {pais}"

        encoded = quote(query, safe="")
        params: dict[str, str] = {
            "access_token": self._token,
            "limit": "5",
            "types": "address,poi,neighborhood",
        }
        settings = get_settings()
        if not pais or pais.strip().lower() in ("colombia", "co"):
            params["country"] = "co"
            if settings.geocoding_bbox:
                params["bbox"] = settings.geocoding_bbox
            if settings.geocoding_proximity:
                params["proximity"] = settings.geocoding_proximity

        try:
            response = await self._client.get(
                f"/geocoding/v5/mapbox.places/{encoded}.json",
                params=params,
            )
            response.raise_for_status()
        except httpx.HTTPError as exc:
            logger.warning("Error consultando Mapbox Geocoding: %s", exc)
            raise ProviderError("No fue posible consultar Mapbox Geocoding.") from exc

        data = response.json()
        features = data.get("features") or []
        feature = next(
            (
                candidato
                for candidato in features
                if _coincidencia_relevante(
                    candidato.get("text")
                    or candidato.get("place_name")
                    or "",
                    direccion,
                )
            ),
            None,
        )
        if feature is None:
            return None

        props = feature.get("properties", {})
        center = feature.get("center", [])  # [lon, lat]

        geocode_result = GeocodeResult(
            direccion_normalizada=(
                feature.get("place_name") or props.get("label", query)
            ),
            latitud=float(center[1]) if len(center) > 1 else 0.0,
            longitud=float(center[0]) if len(center) > 0 else 0.0,
            proveedor=self.name,
            identificador=feature.get("id"),
            ciudad=props.get("city") or props.get("town") or props.get("neighborhood"),
            departamento=props.get("region"),
            pais=props.get("country"),
        )
        return geocode_result

    async def aclose(self) -> None:
        await self._client.aclose()


def build_mapbox_geocoding_provider() -> MapboxGeocodingProvider:
    settings = get_settings()
    return MapboxGeocodingProvider(settings.mapbox_access_token)


class MapboxRoutingProvider:
    name = "mapbox"

    def __init__(self, access_token: str) -> None:
        if not access_token:
            raise ValueError("MAPBOX_ACCESS_TOKEN is required for Mapbox routing.")
        self._token = access_token
        self._client = httpx.AsyncClient(
            base_url="https://api.mapbox.com",
            timeout=httpx.Timeout(10.0),
        )

    @staticmethod
    def _coordinates(coordenadas: list[tuple[float, float]]) -> str:
        return ";".join(f"{lon:.7f},{lat:.7f}" for lat, lon in coordenadas)

    async def matrix(
        self,
        coordenadas: list[tuple[float, float]],
        perfil: str = "driving",
        fuentes: list[int] | None = None,
        destinos: list[int] | None = None,
    ) -> MatrixResult:
        if not coordenadas:
            return MatrixResult([], [], self.name)

        coords_str = self._coordinates(coordenadas)
        url = f"/directions-matrix/v1/mapbox/{perfil}/{coords_str}"
        params: dict[str, str] = {
            "access_token": self._token,
            "annotations": "distance,duration",
        }
        if fuentes is not None:
            params["sources"] = ";".join(str(indice) for indice in fuentes)
        if destinos is not None:
            params["destinations"] = ";".join(str(indice) for indice in destinos)

        try:
            response = await self._client.get(url, params=params)
            response.raise_for_status()
        except httpx.HTTPError as exc:
            logger.warning("Error consultando Mapbox Directions matrix: %s", exc)
            raise ProviderError("No fue posible calcular la matriz con Mapbox.") from exc

        data = response.json()
        if data.get("code") != "Ok":
            raise ProviderError(
                f"Mapbox respondió con código {data.get('code', 'desconocido')}."
            )

        distances = data.get("distances", [])
        durations = data.get("durations", [])

        return MatrixResult(
            distancias=[[float(valor) for valor in fila] for fila in distances],
            duraciones=[[float(valor) for valor in fila] for fila in durations],
            proveedor=self.name,
            estimada=False,
        )

    async def route(
        self,
        coordenadas: list[tuple[float, float]],
        perfil: str = "driving",
    ) -> RouteResult:
        if len(coordenadas) < 2:
            return RouteResult(0, 0, None, [], self.name)

        coords_str = ";".join(f"{lon:.7f},{lat:.7f}" for lat, lon in coordenadas)
        url = f"/directions/v5/mapbox/{perfil}/{coords_str}"
        params = {
            "access_token": self._token,
            "overview": "full",
            "geometries": "geojson",
        }

        try:
            response = await self._client.get(url, params=params)
            response.raise_for_status()
        except httpx.HTTPError as exc:
            logger.warning("Error consultando Mapbox Directions route: %s", exc)
            raise ProviderError("No fue posible calcular la ruta con Mapbox.") from exc

        data = response.json()
        if data.get("code") != "Ok" or not data.get("routes"):
            raise ProviderError(
                f"Mapbox respondió con código {data.get('code', 'desconocido')}."
            )

        route = data["routes"][0]
        legs = route.get("legs", [])
        total_distance = route.get("distance", 0)
        total_duration = route.get("duration", 0)

        route_geometry = route.get("geometry")

        legs_list: list[RouteLeg] = []
        for leg in legs:
            legs_list.append(
                RouteLeg(
                    distancia_metros=int(round(leg.get("distance", 0))),
                    duracion_segundos=int(round(leg.get("duration", 0))),
                )
            )

        return RouteResult(
            distancia_metros=int(round(total_distance)),
            duracion_segundos=int(round(total_duration)),
            geometria=route_geometry,
            tramos=legs_list,
            proveedor=self.name,
        )

    async def aclose(self) -> None:
        await self._client.aclose()


def build_mapbox_routing_provider() -> MapboxRoutingProvider:
    settings = get_settings()
    return MapboxRoutingProvider(settings.mapbox_access_token)